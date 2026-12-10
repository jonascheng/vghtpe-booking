"""Interactive CLI input flow and entry point for VGHTPE auto-booking."""

from __future__ import annotations

import argparse
import contextlib
import getpass
import math
import threading
from collections.abc import Callable, Sequence
from datetime import date, datetime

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
    DEFAULT_VGHTPE_BASE_URL,
    MIN_SAFE_REQUEST_INTERVAL_SECONDS,
    VghtpeConfig,
)

ClientFactory = Callable[[VghtpeConfig], BookingClient]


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
) -> BookingRequest:
    """Interactively collect and validate all booking fields in memory."""
    if now is not None and (now.tzinfo is None or now.utcoffset() is None):
        raise ValueError("now must be timezone-aware.")

    ref_today = today
    if ref_today is None and now is not None:
        ref_today = now.astimezone(TAIPEI_TZ).date()

    id_secret: SecretValue | None = None
    birth_date: BirthDate | None = None
    pwd_secret: SecretValue | None = None

    try:
        id_secret = SecretValue(
            _prompt_until_valid(
                "請輸入身分證字號或新式居留證號：",
                validate_taiwan_id,
                input_fn,
                output_fn,
            )
        )
        birth_date = _prompt_until_valid(
            "請輸入出生年月日（西元 YYYY-MM-DD / 民國 YYY-MM-DD）：",
            lambda raw: parse_birth_date(raw, today=ref_today),
            input_fn,
            output_fn,
        )
        department = _prompt_until_valid(
            "請輸入掛號科別（名稱或代碼）：",
            validate_department,
            input_fn,
            output_fn,
        )

        visit_date: date
        doctor_name = ""
        session: SessionPeriod
        doctor_asked = False

        while True:
            prefix = "請重新輸入" if doctor_asked else "請輸入"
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
        default=DEFAULT_PREWARM_SECONDS,
        help="開搶前提前預熱喚醒秒數（預設 180 秒）",
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default=DEFAULT_VGHTPE_BASE_URL,
        help="臺北榮總掛號系統基底 URL（預設為官網正式入口）",
    )
    parser.add_argument(
        "--browser-channel",
        type=str,
        choices=("chrome", "chromium"),
        default="chrome",
        help="Playwright 啟動瀏覽器通道（chrome 或 chromium，預設 chrome）",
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
        default=3,
        help="剛開放時尚未刷新時段之重試次數（預設 3 次，至少 1）",
    )
    parser.add_argument(
        "--open-retry-interval",
        type=float,
        default=1.5,
        help="開放重試間隔秒數（預設 1.5 秒，須 >= 1.2）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="僅驗證輸入與計算排程計畫，不開啟瀏覽器",
    )
    return parser


def _validate_cli_args(
    args: argparse.Namespace,
    output_fn: OutputFn,
) -> VghtpeConfig | None:
    """Validate numeric CLI parameters and live-hospital HITL safety guard."""
    if not math.isfinite(args.prewarm_seconds) or args.prewarm_seconds < 0:
        output_fn("參數錯誤：--prewarm-seconds 必須為非負的有限數值。")
        return None
    if args.open_retry_attempts < 1:
        output_fn("參數錯誤：--open-retry-attempts 必須大於或等於 1。")
        return None
    if (
        not math.isfinite(args.open_retry_interval)
        or args.open_retry_interval < MIN_SAFE_REQUEST_INTERVAL_SECONDS
    ):
        output_fn(
            "參數錯誤：--open-retry-interval 必須為有限數且大於或等於 "
            f"{MIN_SAFE_REQUEST_INTERVAL_SECONDS} 秒。"
        )
        return None

    channel: str | None = None if args.browser_channel == "chromium" else args.browser_channel
    try:
        config = VghtpeConfig(
            base_url=args.base_url,
            browser_channel=channel,
            headless=args.headless,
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

    return config


def _make_default_client(
    config: VghtpeConfig,
    output_fn: OutputFn,
    stop_event: threading.Event | None,
    sleep_fn: SleepFn | None,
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


def main(
    argv: Sequence[str] | None = None,
    input_fn: InputFn = input,
    secret_input_fn: SecretInputFn = getpass.getpass,
    output_fn: OutputFn = print,
    clock: Clock = taipei_now,
    client_factory: ClientFactory | None = None,
    sleep_fn: SleepFn | None = None,
    stop_event: threading.Event | None = None,
) -> int:
    """CLI entry point for interactive input, scheduling, and HITL booking/cancellation."""
    args = _build_arg_parser().parse_args(list(argv) if argv is not None else None)
    config = _validate_cli_args(args, output_fn)
    if config is None:
        return 2

    registry = SecretRegistry()
    try:
        with safe_logging_scope(registry) as logger:
            output_fn("臺北榮總自動排程掛號 CLI（所有敏感個資僅存於記憶體，結束即清除）")
            now_dt = clock()
            with prompt_booking_request(
                input_fn=input_fn,
                secret_input_fn=secret_input_fn,
                output_fn=output_fn,
                now=now_dt,
                check_schedule=True,
            ) as request:
                request.register_secrets(registry)
                scheduler = BookingScheduler(
                    clock=clock,
                    sleep_fn=sleep_fn,
                    stop_event=stop_event,
                )

                if args.dry_run:
                    plan = scheduler.plan(
                        visit_date=request.visit_date,
                        session=request.session,
                        prewarm_seconds=args.prewarm_seconds,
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
                    client = client_factory(config)
                else:
                    client = _make_default_client(config, output_fn, stop_event, sleep_fn)

                with contextlib.closing(client):
                    orchestrator = BookingOrchestrator(
                        scheduler=scheduler,
                        client=client,
                        input_fn=input_fn,
                        output_fn=output_fn,
                        prewarm_seconds=args.prewarm_seconds,
                        open_retry_attempts=args.open_retry_attempts,
                        open_retry_interval_seconds=args.open_retry_interval,
                        sleep_fn=sleep_fn,
                        stop_event=stop_event,
                    )
                    outcome = orchestrator.run(request)
                logger.info("Orchestrator completed with status=%s", outcome.status.value)
                return outcome.exit_code
    except (KeyboardInterrupt, EOFError):
        output_fn("\n已中斷並清除記憶體敏感資料。")
        return 130
    finally:
        registry.clear()
