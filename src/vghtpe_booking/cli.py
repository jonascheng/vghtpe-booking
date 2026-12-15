"""Interactive CLI input flow and entry point for VGHTPE auto-booking."""

from __future__ import annotations

import argparse
import contextlib
import getpass
import math
import os
import signal
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from vghtpe_booking.browser import BookingClient, PlaywrightHitlBookingClient
from vghtpe_booking.captcha_assist import (
    ASSIST_FAILED_FORMAT,
    ASSISTED_FORMAT,
    GeminiCaptchaRecognizer,
)
from vghtpe_booking.console import (
    InputFn,
    OutputFn,
    SecretInputFn,
    notify_booking_summary,
    notify_schedule_plan,
)
from vghtpe_booking.models import (
    BirthDate,
    BookingRequest,
    PatientCredentials,
    SessionPeriod,
    ValidationError,
)
from vghtpe_booking.orchestrator import BookingOrchestrator
from vghtpe_booking.scheduler import (
    DEFAULT_PREWARM_SECONDS,
    TAIPEI_TZ,
    BookingScheduler,
    Clock,
    SleepFn,
    compute_schedule,
    taipei_now,
)
from vghtpe_booking.security import SecretRegistry, SecretValue, safe_logging_scope
from vghtpe_booking.validation import (
    parse_birth_date,
    parse_session,
    parse_visit_date,
    validate_department,
    validate_doctor_name,
    validate_taiwan_id,
    validate_web_password,
)
from vghtpe_booking.vghtpe_config import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_VGHTPE_BASE_URL,
    MIN_SAFE_REQUEST_INTERVAL_SECONDS,
    EnvConfigError,
    VghtpeConfig,
    load_dotenv_file,
)

ClientFactory = Callable[[VghtpeConfig], BookingClient]


class EnvValidationError(ValidationError):
    """Raised when an environment/.env booking field fails validation (fail-fast)."""


class EnvScheduleError(ValidationError):
    """Raised when an environment/.env visit_date/session fails schedule check (fail-fast)."""


def _parse_env_field[T](
    source: Mapping[str, str],
    key: str,
    parser: Callable[[str], T],
) -> T | None:
    raw = source.get(key)
    if raw is None or not raw.strip():
        return None
    try:
        return parser(raw)
    except ValidationError as exc:
        raise EnvValidationError(f"設定錯誤（{key}）：{exc}") from None


def _prompt_until_valid[T](
    prompt: str,
    parser: Callable[[str], T],
    input_fn: InputFn,
    output_fn: OutputFn,
) -> T:
    """Repeatedly prompt until parser succeeds without echoing sensitive raw input."""
    while True:
        raw = input_fn(prompt)
        try:
            return parser(raw)
        except ValidationError as exc:
            output_fn(f"輸入錯誤：{exc}")


def prompt_booking_request(
    input_fn: InputFn = input,
    secret_input_fn: SecretInputFn = getpass.getpass,
    output_fn: OutputFn = print,
    today: date | None = None,
    now: datetime | None = None,
    check_schedule: bool = False,
    env: Mapping[str, str] | None = None,
) -> BookingRequest:
    """Interactively collect missing booking fields while pre-filling valid env values."""
    if now is not None and (now.tzinfo is None or now.utcoffset() is None):
        raise ValueError("now must be timezone-aware.")

    ref_today = today
    if ref_today is None and now is not None:
        ref_today = now.astimezone(TAIPEI_TZ).date()

    source = os.environ if env is None else env
    id_secret: SecretValue | None = None
    birth_date: BirthDate | None = None
    pwd_secret: SecretValue | None = None

    try:
        # Validate all env-provided fields up front (fail-fast before any interactive prompt).
        env_id = _parse_env_field(source, "VGHTPE_NATIONAL_ID", validate_taiwan_id)
        if env_id is not None:
            id_secret = SecretValue(env_id)

        birth_date = _parse_env_field(
            source,
            "VGHTPE_BIRTH_DATE",
            lambda raw: parse_birth_date(raw, today=ref_today),
        )
        env_department = _parse_env_field(source, "VGHTPE_DEPARTMENT", validate_department)
        env_visit_date = _parse_env_field(source, "VGHTPE_VISIT_DATE", parse_visit_date)
        env_doctor_name = _parse_env_field(source, "VGHTPE_DOCTOR_NAME", validate_doctor_name)
        env_session = _parse_env_field(source, "VGHTPE_SESSION", parse_session)

        env_pwd_defined = "VGHTPE_WEB_PASSWORD" in source
        if env_pwd_defined:
            raw_env_pwd = source["VGHTPE_WEB_PASSWORD"]
            if raw_env_pwd != "":
                try:
                    validated_pwd = validate_web_password(raw_env_pwd)
                except ValidationError as exc:
                    raise EnvValidationError(
                        f"設定錯誤（VGHTPE_WEB_PASSWORD）：{exc}"
                    ) from None
                if validated_pwd is not None:
                    pwd_secret = SecretValue(validated_pwd)

        if check_schedule and env_visit_date is not None:
            target_session = env_session if env_session is not None else SessionPeriod.ANY
            plan = compute_schedule(visit_date=env_visit_date, session=target_session, now=now)
            if not plan.is_schedulable:
                raise EnvScheduleError(f"排程檢查未通過：{plan.error_message}")

        if id_secret is None:
            id_secret = SecretValue(
                _prompt_until_valid(
                    "請輸入身分證字號或新式居留證號：",
                    validate_taiwan_id,
                    input_fn,
                    output_fn,
                )
            )
        if birth_date is None:
            birth_date = _prompt_until_valid(
                "請輸入出生年月日（西元 YYYY-MM-DD / 民國 YYY-MM-DD）：",
                lambda raw: parse_birth_date(raw, today=ref_today),
                input_fn,
                output_fn,
            )
        department = (
            env_department
            if env_department is not None
            else _prompt_until_valid(
                "請輸入掛號科別（名稱或代碼）：",
                validate_department,
                input_fn,
                output_fn,
            )
        )

        visit_date: date
        doctor_name = env_doctor_name if env_doctor_name is not None else ""
        session: SessionPeriod
        doctor_asked = env_doctor_name is not None
        attempt = 0

        while True:
            prefix = "請重新輸入" if attempt > 0 else "請輸入"
            if env_visit_date is not None:
                visit_date = env_visit_date
            else:
                visit_date = _prompt_until_valid(
                    f"{prefix}複診日期（西元 YYYY-MM-DD / 民國 YYY-MM-DD）：",
                    parse_visit_date,
                    input_fn,
                    output_fn,
                )
            if not doctor_asked:
                doctor_name = _prompt_until_valid(
                    "請輸入看診醫師姓名：",
                    validate_doctor_name,
                    input_fn,
                    output_fn,
                )
                doctor_asked = True
            if env_session is not None:
                session = env_session
            else:
                session = _prompt_until_valid(
                    f"{prefix}看診午別（上午 / 下午 / 夜診 / 不限，預設不限）：",
                    parse_session,
                    input_fn,
                    output_fn,
                )
            if not check_schedule:
                break
            plan = compute_schedule(visit_date=visit_date, session=session, now=now)
            if plan.is_schedulable:
                break
            output_fn(f"排程檢查未通過：{plan.error_message}")
            attempt += 1

        if not env_pwd_defined:
            raw_pwd = _prompt_until_valid(
                "請輸入網路掛號密碼（選填 5–10 碼英數，無設定請直接按 Enter）：",
                validate_web_password,
                secret_input_fn,
                output_fn,
            )
            if raw_pwd is not None:
                pwd_secret = SecretValue(raw_pwd)

        credentials = PatientCredentials(
            national_id=id_secret,
            birth_date=birth_date,
            web_password=pwd_secret,
        )
        return BookingRequest(
            credentials=credentials,
            department=department,
            visit_date=visit_date,
            doctor_name=doctor_name,
            session=session,
        )
    except BaseException:
        if id_secret is not None:
            id_secret.clear()
        if birth_date is not None:
            birth_date.clear()
        if pwd_secret is not None:
            pwd_secret.clear()
        raise


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vghtpe-booking",
        description="臺北榮總（VGHTPE）複診自動排程與人機協作掛號 CLI",
    )
    parser.add_argument(
        "--prewarm-seconds",
        type=float,
        default=None,
        help="開搶前提前預熱喚醒秒數（預設 180 秒；可由 VGHTPE_PREWARM_SECONDS 設定）",
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default=None,
        help="臺北榮總掛號系統基底 URL（預設為官網正式入口；可由 VGHTPE_BASE_URL 設定）",
    )
    parser.add_argument(
        "--browser-channel",
        type=str,
        choices=("chrome", "chromium"),
        default=None,
        help=(
            "Playwright 啟動瀏覽器通道（chrome 或 chromium，預設 chrome；"
            "可由 VGHTPE_BROWSER_CHANNEL 設定）"
        ),
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        default=False,
        help="無頭模式（僅限測試伺服器使用；實院禁止啟用）",
    )
    parser.add_argument(
        "--open-retry-attempts",
        type=int,
        default=None,
        help=(
            "剛開放時尚未刷新時段之重試次數（預設 3 次，至少 1；"
            "可由 VGHTPE_OPEN_RETRY_ATTEMPTS 設定）"
        ),
    )
    parser.add_argument(
        "--open-retry-interval",
        type=float,
        default=None,
        help="開放重試間隔秒數（預設 1.5 秒，須 >= 1.2；可由 VGHTPE_OPEN_RETRY_INTERVAL 設定）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="僅驗證輸入與計算排程計畫，不開啟瀏覽器",
    )
    env_group = parser.add_mutually_exclusive_group()
    env_group.add_argument(
        "--env-file",
        type=Path,
        default=None,
        help="指定 .env 設定檔路徑（預設自動讀取工作目錄 ./.env）",
    )
    env_group.add_argument(
        "--no-env",
        action="store_true",
        default=False,
        help="略過讀取 .env 檔案，僅使用環境變數與互動輸入",
    )
    return parser


def _load_effective_env(
    args: argparse.Namespace,
    env: Mapping[str, str] | None,
    cwd: Path | None,
    output_fn: OutputFn,
) -> dict[str, str] | None:
    """Load optional .env and merge with process env (`os.environ > .env`)."""
    os_env = os.environ if env is None else env
    base_dir = Path.cwd() if cwd is None else cwd

    dotenv_values: dict[str, str] = {}
    warning: str | None = None

    if not args.no_env:
        env_path: Path | None = None
        if args.env_file is not None:
            env_path = args.env_file if args.env_file.is_absolute() else base_dir / args.env_file
            if not env_path.is_file():
                output_fn(f"參數錯誤：找不到指定的 .env 設定檔：{env_path}")
                return None
        else:
            candidate = base_dir / ".env"
            if candidate.is_file():
                env_path = candidate

        if env_path is not None:
            try:
                dotenv_values, warning = load_dotenv_file(env_path)
            except EnvConfigError as exc:
                output_fn(f"設定錯誤：{exc}")
                return None

    if warning is not None:
        output_fn(warning)

    return {**dotenv_values, **dict(os_env)}


@dataclass(frozen=True)
class _RuntimeSettings:
    """Resolved runtime configuration and retry parameters."""

    config: VghtpeConfig
    prewarm_seconds: float
    open_retry_attempts: int
    open_retry_interval: float


def _parse_browser_channel(raw: str) -> str:
    channel = raw.strip().lower()
    if channel not in {"chrome", "chromium"}:
        raise ValueError("invalid browser channel")
    return channel


def _resolve_param[T](
    cli_value: T | None,
    source: Mapping[str, str],
    env_key: str,
    cli_flag: str,
    default: T,
    parser: Callable[[str], T],
    error_detail: str,
) -> tuple[T, str]:
    """Resolve parameter via `CLI > env > default`, returning `(value, source_label)`."""
    if cli_value is not None:
        return cli_value, cli_flag
    raw = source.get(env_key)
    if raw is not None and raw.strip():
        try:
            return parser(raw), env_key
        except ValueError:
            raise EnvConfigError(f"參數錯誤：{env_key} {error_detail}") from None
    return default, cli_flag


def _validate_cli_args(
    args: argparse.Namespace,
    output_fn: OutputFn,
    effective_env: Mapping[str, str] | None = None,
) -> _RuntimeSettings | None:
    """Resolve CLI > env > defaults and validate runtime parameters and HITL safety guard."""
    source = {} if effective_env is None else effective_env
    interval_detail = f"必須為有限數且大於或等於 {MIN_SAFE_REQUEST_INTERVAL_SECONDS} 秒。"

    try:
        prewarm_seconds, prewarm_src = _resolve_param(
            args.prewarm_seconds,
            source,
            "VGHTPE_PREWARM_SECONDS",
            "--prewarm-seconds",
            DEFAULT_PREWARM_SECONDS,
            lambda s: float(s.strip()),
            "必須為非負的有限數值。",
        )
        open_retry_attempts, attempts_src = _resolve_param(
            args.open_retry_attempts,
            source,
            "VGHTPE_OPEN_RETRY_ATTEMPTS",
            "--open-retry-attempts",
            3,
            lambda s: int(s.strip()),
            "必須為大於或等於 1 的整數。",
        )
        open_retry_interval, interval_src = _resolve_param(
            args.open_retry_interval,
            source,
            "VGHTPE_OPEN_RETRY_INTERVAL",
            "--open-retry-interval",
            1.5,
            lambda s: float(s.strip()),
            interval_detail,
        )
        base_url, _ = _resolve_param(
            args.base_url,
            source,
            "VGHTPE_BASE_URL",
            "--base-url",
            DEFAULT_VGHTPE_BASE_URL,
            lambda s: s,
            "",
        )
        browser_channel_raw, _ = _resolve_param(
            args.browser_channel,
            source,
            "VGHTPE_BROWSER_CHANNEL",
            "--browser-channel",
            "chrome",
            _parse_browser_channel,
            "必須為 chrome 或 chromium。",
        )
    except EnvConfigError as exc:
        output_fn(str(exc))
        return None

    if not math.isfinite(prewarm_seconds) or prewarm_seconds < 0:
        output_fn(f"參數錯誤：{prewarm_src} 必須為非負的有限數值。")
        return None
    if open_retry_attempts < 1:
        output_fn(f"參數錯誤：{attempts_src} 必須大於或等於 1。")
        return None
    if (
        not math.isfinite(open_retry_interval)
        or open_retry_interval < MIN_SAFE_REQUEST_INTERVAL_SECONDS
    ):
        output_fn(f"參數錯誤：{interval_src} {interval_detail}")
        return None

    channel: str | None = None if browser_channel_raw == "chromium" else browser_channel_raw
    gemini_model = source.get("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL

    try:
        config = VghtpeConfig(
            base_url=base_url,
            browser_channel=channel,
            headless=args.headless,
            gemini_model=gemini_model,
        )
    except ValueError as exc:
        output_fn(f"參數錯誤：{exc}")
        return None

    if not args.dry_run and config.is_live_hospital_url() and config.headless:
        output_fn(
            "安全錯誤：連線真實臺北榮總站台時嚴禁使用 --headless，"
            "必須開啟可見瀏覽器進行人機協作驗證。"
        )
        return None

    return _RuntimeSettings(
        config=config,
        prewarm_seconds=prewarm_seconds,
        open_retry_attempts=open_retry_attempts,
        open_retry_interval=open_retry_interval,
    )


def _make_default_client(
    config: VghtpeConfig,
    output_fn: OutputFn,
    stop_event: threading.Event | None,
    sleep_fn: SleepFn | None,
    env: Mapping[str, str] | None = None,
) -> PlaywrightHitlBookingClient:
    """Production client: manual prompts plus the Gemini captcha-assist recognizer."""
    return PlaywrightHitlBookingClient(
        config=config,
        on_cloudflare_challenge=lambda stage, url: output_fn(
            f"[人機協作] 偵測到 Cloudflare 驗證（{stage}），請於開啟的瀏覽器手動完成驗證：{url}"
        ),
        on_captcha_required=lambda stage, url: output_fn(
            f"[人機協作] 請於開啟的瀏覽器手動輸入圖形驗證碼並送出（{stage}）：{url}"
        ),
        on_status=output_fn,
        captcha_recognizer=GeminiCaptchaRecognizer(
            base_url=config.gemini_api_base_url,
            model=config.gemini_model,
            env=env,
            notice=output_fn,
        ),
        on_captcha_assisted=lambda stage, url: output_fn(
            ASSISTED_FORMAT.format(stage=stage, url=url)
        ),
        on_captcha_assist_failed=lambda reason: output_fn(
            ASSIST_FAILED_FORMAT.format(reason=reason)
        ),
        stop_event=stop_event,
        sleep_fn=sleep_fn,
    )


@contextlib.contextmanager
def _install_signal_handlers(stop_event: threading.Event) -> Iterator[None]:
    """Install SIGINT/SIGTERM handlers on main thread to set stop_event promptly."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    prev_sigint = signal.getsignal(signal.SIGINT)
    prev_sigterm = signal.getsignal(signal.SIGTERM) if hasattr(signal, "SIGTERM") else None

    def _on_sigint(_signum: int, _frame: Any) -> None:
        stop_event.set()
        raise KeyboardInterrupt()

    def _on_sigterm(_signum: int, _frame: Any) -> None:
        stop_event.set()

    signal.signal(signal.SIGINT, _on_sigint)
    if prev_sigterm is not None:
        signal.signal(signal.SIGTERM, _on_sigterm)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, prev_sigint)
        if prev_sigterm is not None:
            signal.signal(signal.SIGTERM, prev_sigterm)


def main(
    argv: Sequence[str] | None = None,
    input_fn: InputFn = input,
    secret_input_fn: SecretInputFn = getpass.getpass,
    output_fn: OutputFn = print,
    clock: Clock = taipei_now,
    client_factory: ClientFactory | None = None,
    sleep_fn: SleepFn | None = None,
    stop_event: threading.Event | None = None,
    env: Mapping[str, str] | None = None,
    cwd: Path | None = None,
) -> int:
    """CLI entry point for interactive input, .env config, scheduling, and HITL booking."""
    args = _build_arg_parser().parse_args(list(argv) if argv is not None else None)
    effective_env = _load_effective_env(args, env=env, cwd=cwd, output_fn=output_fn)
    if effective_env is None:
        return 2

    settings = _validate_cli_args(args, output_fn, effective_env=effective_env)
    if settings is None:
        return 2

    effective_stop_event = stop_event if stop_event is not None else threading.Event()
    registry = SecretRegistry()
    try:
        with (
            safe_logging_scope(registry) as logger,
            _install_signal_handlers(effective_stop_event),
        ):
            output_fn(
                "臺北榮總自動排程掛號 CLI（記憶體敏感資料結束即清除；"
                "本機 .env 設定檔由使用者自行保管）"
            )
            now_dt = clock()
            try:
                request_ctx = prompt_booking_request(
                    input_fn=input_fn,
                    secret_input_fn=secret_input_fn,
                    output_fn=output_fn,
                    now=now_dt,
                    check_schedule=True,
                    env=effective_env,
                )
            except EnvValidationError as exc:
                output_fn(str(exc))
                return 2
            except EnvScheduleError as exc:
                output_fn(str(exc))
                return 1

            with request_ctx as request:
                request.register_secrets(registry)
                notify_booking_summary(request, output_fn=output_fn)
                scheduler = BookingScheduler(
                    clock=clock,
                    sleep_fn=sleep_fn,
                    stop_event=effective_stop_event,
                )

                if args.dry_run:
                    plan = scheduler.plan(
                        visit_date=request.visit_date,
                        session=request.session,
                        prewarm_seconds=settings.prewarm_seconds,
                    )
                    notify_schedule_plan(plan, output_fn=output_fn)
                    if not plan.is_schedulable:
                        return 1
                    logger.info(
                        "Prepared dry-run schedule for department=%s doctor=%s visit_date=%s",
                        request.department,
                        request.doctor_name,
                        request.visit_date.isoformat(),
                    )
                    return 0

                if client_factory is not None:
                    client = client_factory(settings.config)
                else:
                    client = _make_default_client(
                        settings.config,
                        output_fn,
                        effective_stop_event,
                        sleep_fn,
                        env=effective_env,
                    )

                with contextlib.closing(client):
                    orchestrator = BookingOrchestrator(
                        scheduler=scheduler,
                        client=client,
                        input_fn=input_fn,
                        output_fn=output_fn,
                        prewarm_seconds=settings.prewarm_seconds,
                        open_retry_attempts=settings.open_retry_attempts,
                        open_retry_interval_seconds=settings.open_retry_interval,
                        sleep_fn=sleep_fn,
                        stop_event=effective_stop_event,
                    )
                    outcome = orchestrator.run(request)
                logger.info("Orchestrator completed with status=%s", outcome.status.value)
                return outcome.exit_code
    except (KeyboardInterrupt, EOFError):
        output_fn("\n已中斷並清除記憶體敏感資料。")
        return 130
    finally:
        registry.clear()
