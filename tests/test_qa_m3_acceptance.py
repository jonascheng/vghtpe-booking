"""Final end-to-end QA acceptance tests covering M1-M3 goals and security boundaries."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from tests.fake_vghtpe_server import FakeVghtpeServer
from vghtpe_booking.browser import PlaywrightHitlBookingClient
from vghtpe_booking.cli import main
from vghtpe_booking.models import FailureReason
from vghtpe_booking.vghtpe_config import VghtpeConfig

TAIPEI_TZ = ZoneInfo("Asia/Taipei")
REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src" / "vghtpe_booking"


def _uv_cmd(*args: str) -> list[str]:
    uv_bin = shutil.which("uv")
    if uv_bin is not None:
        return [uv_bin, "run", "--project", str(REPO_ROOT), "--no-sync", *args]
    if args and args[0] == "python":
        return [sys.executable, *args[1:]]
    return [str(Path(sys.executable).with_name(args[0])), *args[1:]]


def _subprocess_env() -> dict[str, str]:
    env = dict(os.environ)
    env.setdefault("UV_CACHE_DIR", "/tmp/uv-cache")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


class _FakeClock:
    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


def test_qa_m3_goal1_project_packaging_and_help_entrypoints(tmp_path: Path) -> None:
    """Goal 1: Verify uv packaging artifacts and both CLI --help entrypoints exit 0."""
    assert (REPO_ROOT / "pyproject.toml").is_file()
    assert (REPO_ROOT / "uv.lock").is_file()

    for cmd in (
        _uv_cmd("vghtpe-booking", "--help"),
        _uv_cmd("python", "-m", "vghtpe_booking", "--help"),
    ):
        proc = subprocess.run(
            cmd,
            cwd=tmp_path,
            env=_subprocess_env(),
            text=True,
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert proc.returncode == 0, f"cmd={cmd!r} stderr={proc.stderr!r}"
        assert "--prewarm-seconds" in proc.stdout
        assert "--dry-run" in proc.stdout
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "cli_args",
    [
        ["--base-url", "https://www6.vghtpe.gov.tw./reg", "--headless"],
        ["--base-url", "www6.vghtpe.gov.tw/reg", "--headless"],
        ["--base-url", "ftp://127.0.0.1/reg"],
        ["--open-retry-interval", "0.5"],
        ["--open-retry-attempts", "0"],
    ],
)
def test_qa_m3_subprocess_rejects_unsafe_url_and_invalid_retry_args_with_exit_2(
    tmp_path: Path,
    cli_args: list[str],
) -> None:
    """Subprocess CLI must reject trailing-dot live headless, bad scheme, and invalid retry args."""
    proc = subprocess.run(
        [*_uv_cmd("vghtpe-booking"), *cli_args],
        input="",
        cwd=tmp_path,
        env=_subprocess_env(),
        text=True,
        capture_output=True,
        start_new_session=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 2, f"args={cli_args!r} stdout={proc.stdout!r} stderr={proc.stderr!r}"
    assert "Traceback" not in proc.stdout
    assert "Traceback" not in proc.stderr
    assert list(tmp_path.iterdir()) == []


def test_qa_m3_goals_2_3_4_arc_roc_page2_schedule_book_notify_cancel_and_keep(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Goals 2-4 E2E with New ARC + ROC DOB + page-2 slot + real Chrome + cancel/keep flows."""
    monkeypatch.chdir(tmp_path)
    with FakeVghtpeServer() as server:
        server.state.cloudflare_active = True
        server.state.require_web_password = "Pass1234"

        # Page-2 slot 2027-01-03 afternoon opens at 2026-12-07 00:00:00 (27 days prior).
        clock = _FakeClock(datetime(2026, 12, 6, 23, 56, 0, tzinfo=TAIPEI_TZ))
        holder: list[PlaywrightHitlBookingClient] = []

        def on_cf(_stage: str, _url: str) -> None:
            server.state.cloudflare_active = False
            page = holder[-1].page
            assert page is not None
            page.reload(wait_until="domcontentloaded")

        def on_captcha(stage: str, _url: str) -> None:
            page = holder[-1].page
            assert page is not None
            page.locator('input[name="inputCode"]').fill(server.state.expected_captcha)
            if stage == "book":
                page.locator('input[name="btn"]').click()
            else:
                page.locator('input[type="submit"]').click()

        def factory(cfg: VghtpeConfig) -> PlaywrightHitlBookingClient:
            c = PlaywrightHitlBookingClient(
                config=cfg,
                on_cloudflare_challenge=on_cf,
                on_captcha_required=on_captcha,
                sleep_fn=lambda _: None,
            )
            holder.append(c)
            return c

        # Flow A: New ARC + ROC birth date + optional web password -> wait -> book -> cancel
        inputs_cancel = iter(
            [
                "a800000014",   # New ARC (lowercase normalized)
                "79/05/02",     # ROC birth date (2-digit year)
                "心臟內科",
                "116-01-03",    # ROC visit date (2027-01-03, page 2)
                "王小明",
                "下午",
                "取消",
            ]
        )
        outputs_cancel: list[str] = []
        rc_cancel = main(
            argv=[
                "--base-url",
                server.base_url,
                "--browser-channel",
                "chrome",
                "--headless",
                "--prewarm-seconds",
                "180",
            ],
            input_fn=lambda _: next(inputs_cancel),
            secret_input_fn=lambda _: "Pass1234",
            output_fn=outputs_cancel.append,
            clock=clock,
            client_factory=factory,
            sleep_fn=clock.sleep,
        )

        assert rc_cancel == 0
        assert "2027010304602" not in server.state.booked_keys
        rendered_cancel = "\n".join(outputs_cancel)
        assert "掛號成功" in rendered_cancel
        assert "看診號：15" in rendered_cancel
        assert "208診間" in rendered_cancel
        assert "取消成功" in rendered_cancel
        for secret in (
            "a800000014",
            "A800000014",
            "79/05/02",
            "79-05-02",
            "790502",
            "079-05-02",
            "1990-05-02",
            "Pass1234",
        ):
            assert secret not in rendered_cancel

        # Flow B: Book 2026-12-20 morning and keep ("保留") -> stays booked on server
        inputs_keep = iter(
            ["A800000014", "1990-05-02", "心臟內科", "2026-12-20", "王小明", "上午", "保留"]
        )
        outputs_keep: list[str] = []
        rc_keep = main(
            argv=[
                "--base-url",
                server.base_url,
                "--browser-channel",
                "chrome",
                "--headless",
            ],
            input_fn=lambda _: next(inputs_keep),
            secret_input_fn=lambda _: "Pass1234",
            output_fn=outputs_keep.append,
            clock=clock,
            client_factory=factory,
        )
        assert rc_keep == 0
        assert "2026122004601" in server.state.booked_keys
        assert any("已保留掛號" in line for line in outputs_keep)
        assert list(tmp_path.iterdir()) == []


def test_qa_m3_failure_notification_and_ctrl_c_during_cancel_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify CLOSED_OR_LEAVE failure reporting and KeyboardInterrupt during cancel -> exit 130."""
    monkeypatch.chdir(tmp_path)
    with FakeVghtpeServer() as server:
        clock = _FakeClock(datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ))
        holder: list[PlaywrightHitlBookingClient] = []

        def on_captcha(stage: str, _url: str) -> None:
            page = holder[-1].page
            assert page is not None
            page.locator('input[name="inputCode"]').fill(server.state.expected_captcha)
            if stage == "book":
                page.locator('input[name="btn"]').click()
            else:
                page.locator('input[type="submit"]').click()

        def factory(cfg: VghtpeConfig) -> PlaywrightHitlBookingClient:
            c = PlaywrightHitlBookingClient(
                config=cfg,
                on_captcha_required=on_captcha,
                sleep_fn=lambda _: None,
            )
            holder.append(c)
            return c

        # 1) On-leave slot -> CLOSED_OR_LEAVE notification & exit code 1
        inputs_leave = iter(
            ["A123456789", "1990-05-20", "心臟內科", "2026-12-21", "陳美麗", "上午"]
        )
        outputs_leave: list[str] = []
        rc_leave = main(
            argv=["--base-url", server.base_url, "--headless"],
            input_fn=lambda _: next(inputs_leave),
            secret_input_fn=lambda _: "",
            output_fn=outputs_leave.append,
            clock=clock,
            client_factory=factory,
        )
        assert rc_leave == 1
        rendered_leave = "\n".join(outputs_leave)
        assert "掛號失敗" in rendered_leave
        assert FailureReason.CLOSED_OR_LEAVE.value in rendered_leave
        assert "A123456789" not in rendered_leave

        # 2) Ctrl+C during cancel confirmation -> keeps booking (exit 0)
        inputs_abort = iter(
            ["A123456789", "1990-05-20", "心臟內科", "2026-12-20", "王小明", "上午"]
        )

        def input_or_ctrl_c(prompt: str) -> str:
            if "取消" in prompt:
                raise KeyboardInterrupt()
            return next(inputs_abort)

        outputs_abort: list[str] = []
        rc_abort = main(
            argv=["--base-url", server.base_url, "--headless"],
            input_fn=input_or_ctrl_c,
            secret_input_fn=lambda _: "",
            output_fn=outputs_abort.append,
            clock=clock,
            client_factory=factory,
        )
        # Note: prompt_cancel_confirmation handles KeyboardInterrupt by keeping booking (exit 0),
        # while KeyboardInterrupt raised outside confirmation (e.g. during wait/retry) returns 130.
        assert rc_abort == 0
        assert any("已保留掛號" in line for line in outputs_abort)

        # 3) KeyboardInterrupt during cancel retry prompt -> exit 130
        server.state.booked_keys.clear()
        wrong_once = [True]

        def on_captcha_wrong_cancel(stage: str, _url: str) -> None:
            page = holder[-1].page
            assert page is not None
            code = "0000" if (stage == "cancel_query" and wrong_once[0]) else "1234"
            if stage == "cancel_query" and wrong_once[0]:
                wrong_once[0] = False
            page.locator('input[name="inputCode"]').fill(code)
            if stage == "book":
                page.locator('input[name="btn"]').click()
            else:
                page.locator('input[type="submit"]').click()

        def factory_wrong(cfg: VghtpeConfig) -> PlaywrightHitlBookingClient:
            c = PlaywrightHitlBookingClient(
                config=cfg,
                on_captcha_required=on_captcha_wrong_cancel,
                sleep_fn=lambda _: None,
            )
            holder.append(c)
            return c

        inputs_retry_abort = iter(
            ["A123456789", "1990-05-20", "心臟內科", "2026-12-20", "王小明", "上午", "取消"]
        )

        def input_interrupt_on_retry(prompt: str) -> str:
            if "重試" in prompt:
                raise KeyboardInterrupt()
            return next(inputs_retry_abort)

        outputs_retry_abort: list[str] = []
        rc_retry_abort = main(
            argv=["--base-url", server.base_url, "--headless"],
            input_fn=input_interrupt_on_retry,
            secret_input_fn=lambda _: "",
            output_fn=outputs_retry_abort.append,
            clock=clock,
            client_factory=factory_wrong,
        )
        assert rc_retry_abort == 130
        assert any("已中斷" in line for line in outputs_retry_abort)
        assert list(tmp_path.iterdir()) == []


def test_qa_m3_final_compliance_check_across_all_source_files() -> None:
    """Confirm no local OCR package, listed solver service, or stealth code exists in src/.

    ADR 0001 allows the Gemini recognizer (fill-only, human submits); it is not on this list.
    """
    forbidden = re.compile(
        r"(tesseract|ddddocr|easyocr|paddleocr|2captcha|anticaptcha|capsolver|"
        r"undetected_chromedriver|playwright_stealth|webdriver\s*=)",
        re.IGNORECASE,
    )
    py_files = sorted(SRC_ROOT.glob("*.py"))
    assert len(py_files) == 13
    for py_file in py_files:
        assert not forbidden.search(py_file.read_text(encoding="utf-8")), py_file
