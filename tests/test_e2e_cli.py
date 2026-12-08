from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from tests.fake_vghtpe_server import FakeVghtpeServer
from vghtpe_booking.browser import PlaywrightHitlBookingClient
from vghtpe_booking.cli import main
from vghtpe_booking.models import BookingRequest, BookingResult, CancelResult, FailureReason
from vghtpe_booking.vghtpe_config import VghtpeConfig

TAIPEI_TZ = ZoneInfo("Asia/Taipei")


class _FakeClock:
    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


def test_e2e_cli_real_chrome_wait_prewarm_book_and_cancel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Full E2E: CLI -> 27-day wait -> prewarm CF HITL -> book HITL -> reply cancel -> cancel."""
    monkeypatch.chdir(tmp_path)
    with FakeVghtpeServer() as server:
        server.state.cloudflare_active = True
        server.state.require_web_password = "Pass1234"
        clock = _FakeClock(datetime(2026, 11, 22, 23, 55, 0, tzinfo=TAIPEI_TZ))

        client_holder: list[PlaywrightHitlBookingClient] = []

        def on_cf(_stage: str, _url: str) -> None:
            server.state.cloudflare_active = False
            page = client_holder[0].page
            assert page is not None
            page.reload(wait_until="domcontentloaded")

        def on_captcha(stage: str, _url: str) -> None:
            page = client_holder[0].page
            assert page is not None
            page.locator('input[name="inputCode"]').fill(server.state.expected_captcha)
            if stage == "book":
                page.locator('input[name="btn"]').click()
            else:
                page.locator('input[type="submit"]').click()

        def client_factory(cfg: VghtpeConfig) -> PlaywrightHitlBookingClient:
            client = PlaywrightHitlBookingClient(
                config=cfg,
                on_cloudflare_challenge=on_cf,
                on_captcha_required=on_captcha,
                sleep_fn=lambda _: None,
            )
            client_holder.append(client)
            return client

        inputs = iter(
            [
                "A123456789",
                "1990-05-20",
                "心臟內科",
                "2026-12-20",
                "王小明",
                "上午",
                "取消",
            ]
        )
        outputs: list[str] = []

        exit_code = main(
            argv=[
                "--base-url",
                server.base_url,
                "--browser-channel",
                "chrome",
                "--headless",
                "--prewarm-seconds",
                "180",
            ],
            input_fn=lambda _: next(inputs),
            secret_input_fn=lambda _: "Pass1234",
            output_fn=outputs.append,
            clock=clock,
            client_factory=client_factory,
            sleep_fn=clock.sleep,
        )

        assert exit_code == 0
        assert "2026122004601" not in server.state.booked_keys
        rendered = "\n".join(outputs)
        assert "排程倒數" in rendered
        assert "掛號成功" in rendered
        assert "看診號：23" in rendered
        assert "取消成功" in rendered
        for secret in ("A123456789", "1990-05-20", "Pass1234"):
            assert secret not in rendered
        assert list(tmp_path.iterdir()) == []


def test_e2e_cli_real_chrome_keep_booking_and_cancel_retry_flow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E2E: (1) book & keep, (2) wrong captcha on cancel -> retry -> succeed, (3) FULL fail."""
    monkeypatch.chdir(tmp_path)
    with FakeVghtpeServer() as server:
        # 1. Book & Keep
        clock = _FakeClock(datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ))
        holder: list[PlaywrightHitlBookingClient] = []
        wrong_cancel_once = [True]

        def on_captcha(stage: str, _url: str) -> None:
            page = holder[-1].page
            assert page is not None
            code = server.state.expected_captcha
            if stage == "cancel_query" and wrong_cancel_once[0]:
                wrong_cancel_once[0] = False
                code = "0000"
            page.locator('input[name="inputCode"]').fill(code)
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

        inputs_keep = iter(
            ["A123456789", "1990-05-20", "心臟內科", "2026-12-20", "王小明", "上午", ""]
        )
        outputs_keep: list[str] = []
        rc_keep = main(
            argv=["--base-url", server.base_url, "--headless"],
            input_fn=lambda _: next(inputs_keep),
            secret_input_fn=lambda _: "",
            output_fn=outputs_keep.append,
            clock=clock,
            client_factory=factory,
        )
        assert rc_keep == 0
        assert "2026122004601" in server.state.booked_keys
        assert any("已保留掛號" in line for line in outputs_keep)

        # 2. New booking on 2026-12-22 evening -> cancel fails once -> retry succeeds
        inputs_retry = iter(
            ["A123456789", "1990-05-20", "心臟內科", "2026-12-22", "王小明", "夜診", "y", "重試"]
        )
        outputs_retry: list[str] = []
        rc_retry = main(
            argv=["--base-url", server.base_url, "--headless"],
            input_fn=lambda _: next(inputs_retry),
            secret_input_fn=lambda _: "",
            output_fn=outputs_retry.append,
            clock=clock,
            client_factory=factory,
        )
        assert rc_retry == 0
        assert "2026122204609" not in server.state.booked_keys
        rendered_retry = "\n".join(outputs_retry)
        assert "CAPTCHA_INVALID" in rendered_retry
        assert "取消成功" in rendered_retry

        # 3. Server FULL failure notification -> exit code 1
        server.state.booking_override_failure = FailureReason.FULL
        inputs_full = iter(["A123456789", "1990-05-20", "心臟內科", "2027-01-03", "王小明", "下午"])
        outputs_full: list[str] = []
        rc_full = main(
            argv=["--base-url", server.base_url, "--headless"],
            input_fn=lambda _: next(inputs_full),
            secret_input_fn=lambda _: "",
            output_fn=outputs_full.append,
            clock=clock,
            client_factory=factory,
        )
        assert rc_full == 1
        rendered_full = "\n".join(outputs_full)
        assert "掛號失敗" in rendered_full
        assert "FULL" in rendered_full
        assert list(tmp_path.iterdir()) == []


def test_e2e_cli_h3_retry_and_abort_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E2E via cli.main(): H3 SLOT_NOT_FOUND retry succeeds, and USER_ABORTED returns 130."""
    monkeypatch.chdir(tmp_path)
    clock = _FakeClock(datetime(2026, 11, 23, 0, 0, 0, tzinfo=TAIPEI_TZ))

    class _RetryThenSuccessClient:
        def __init__(self) -> None:
            self.book_calls = 0
            self.closed = False

        def prewarm(self) -> None:
            return

        def book(self, _req: BookingRequest) -> BookingResult:
            self.book_calls += 1
            if self.book_calls < 3:
                return BookingResult(
                    success=False,
                    failure_reason=FailureReason.SLOT_NOT_FOUND,
                    detail="尚未刷新",
                )
            return BookingResult(success=True, queue_number="03", detail="掛號成功")

        def cancel(
            self,
            _req: BookingRequest,
            _res: BookingResult | None = None,
        ) -> CancelResult:
            return CancelResult(success=True)

        def close(self) -> None:
            self.closed = True

    stub = _RetryThenSuccessClient()
    inputs = iter(["A123456789", "1990-05-20", "心臟內科", "2026-12-20", "王小明", "上午", "n"])
    outputs: list[str] = []
    rc = main(
        argv=[
            "--base-url",
            "http://127.0.0.1:8080/reg",
            "--open-retry-attempts",
            "3",
            "--open-retry-interval",
            "1.5",
        ],
        input_fn=lambda _: next(inputs),
        secret_input_fn=lambda _: "Pass1234",
        output_fn=outputs.append,
        clock=clock,
        client_factory=lambda _c: stub,
        sleep_fn=clock.sleep,
    )
    assert rc == 0
    assert stub.book_calls == 3
    assert stub.closed is True
    assert "Pass1234" not in "\n".join(outputs)

    # Browser closed / USER_ABORTED -> exit 130 and close() called
    class _AbortClient:
        def __init__(self) -> None:
            self.closed = False

        def prewarm(self) -> None:
            return

        def book(self, _req: BookingRequest) -> BookingResult:
            return BookingResult(
                success=False,
                failure_reason=FailureReason.USER_ABORTED,
                detail="瀏覽器視窗已被手動關閉。",
            )

        def cancel(
            self,
            _req: BookingRequest,
            _res: BookingResult | None = None,
        ) -> CancelResult:
            return CancelResult(success=False)

        def close(self) -> None:
            self.closed = True

    abort_stub = _AbortClient()
    inputs2 = iter(["A123456789", "1990-05-20", "心臟內科", "2026-12-20", "王小明", "上午"])
    rc_abort = main(
        argv=["--base-url", "http://127.0.0.1:8080/reg"],
        input_fn=lambda _: next(inputs2),
        secret_input_fn=lambda _: "",
        output_fn=lambda _: None,
        clock=clock,
        client_factory=lambda _c: abort_stub,
    )
    assert rc_abort == 130
    assert abort_stub.closed is True
    assert list(tmp_path.iterdir()) == []
