"""Captcha-assist behaviour through real Playwright against FakeVghtpeServer (headless)."""

from __future__ import annotations

import contextlib
import glob
import inspect
import logging
import os
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from tests.fake_vghtpe_server import FakeVghtpeServer
from tests.test_browser import _make_request
from vghtpe_booking import browser as browser_module
from vghtpe_booking.browser import PlaywrightHitlBookingClient
from vghtpe_booking.captcha_assist import (
    REASON_BAD_FORMAT,
    REASON_FIELD_NOT_EMPTY,
    REASON_NO_IMAGE,
    REASON_NOT_FOUND,
    REASON_NOT_LOGGED_IN,
    REASON_STOPPED,
    REASON_TIMEOUT,
    AcpCaptchaRecognizer,
    CaptchaAssistError,
)
from vghtpe_booking.models import BookingRequest, FailureReason
from vghtpe_booking.vghtpe_config import VghtpeConfig

FAKE_AGENT = str(Path(__file__).parent / "fake_acp_agent.py")
_SUBMIT = {"book": 'input[name="btn"]', "cancel_query": 'input[type="submit"]'}
_HIDE_CAPTCHA = (
    "document.addEventListener('DOMContentLoaded',()=>{"
    "const i=document.querySelector('img[src*=\"captcha.jpg\"]');"
    "if(i){i.style.display='none';}});"
)


def _find_chromium() -> str | None:
    override = os.environ.get("VGHTPE_TEST_CHROMIUM")
    if override and Path(override).exists():
        return override
    root = Path.home() / "Library/Caches/ms-playwright"
    found = sorted(glob.glob(str(root / "chromium_headless_shell-*/*/chrome-headless-shell")))
    return found[-1] if found else None


_CHROMIUM = _find_chromium()
pytestmark = pytest.mark.skipif(_CHROMIUM is None, reason="no local Chromium for Playwright")


def _launcher(init_script: str | None = None) -> Callable[[VghtpeConfig], tuple[Any, Any]]:
    def launch(cfg: VghtpeConfig) -> tuple[Callable[[], None], Any]:
        from playwright.sync_api import sync_playwright

        pw = sync_playwright().start()
        browser = pw.chromium.launch(headless=True, executable_path=_CHROMIUM)
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(cfg.navigation_timeout_ms)
        if init_script:
            page.add_init_script(init_script)

        def cleanup() -> None:
            for closer in (context.close, browser.close, pw.stop):
                with contextlib.suppress(Exception):
                    closer()

        return cleanup, page

    return launch


class FakeRecognizer:
    """Injected test double: returns scripted replies or raises scripted errors."""

    def __init__(self, *replies: str | BaseException, hook: Callable[[], None] | None = None):
        self._replies = list(replies)
        self.hook = hook
        self.calls = 0
        self.started = 0
        self.closed = 0
        self.timeouts: list[float] = []

    def start(self) -> None:
        self.started += 1

    def recognize(
        self, png: bytes, timeout_seconds: float, stop_event: threading.Event | None = None
    ) -> str:
        assert png.startswith(b"\x89PNG")
        self.calls += 1
        self.timeouts.append(timeout_seconds)
        if self.hook is not None:
            self.hook()
        reply = self._replies.pop(0) if len(self._replies) > 1 else self._replies[0]
        if isinstance(reply, BaseException):
            raise reply
        return reply

    def close(self) -> None:
        self.closed += 1


class Harness:
    def __init__(self, server: FakeVghtpeServer, init_script: str | None = None) -> None:
        self.server = server
        self.assisted: list[tuple[str, str]] = []
        self.failed: list[str] = []
        self.manual: list[str] = []
        self.events: list[str] = []
        self.on_assisted_extra: Callable[[str], None] | None = None
        self.on_manual_extra: Callable[[str], None] | None = None
        self.config = VghtpeConfig(
            base_url=server.base_url,
            browser_channel=None,
            headless=True,
            allow_live_hospital=False,
            hitl_timeout_seconds=30.0,
        )
        self.init_script = init_script
        self.client: PlaywrightHitlBookingClient | None = None

    def make_client(
        self, recognizer: Any, *, config: VghtpeConfig | None = None, **kwargs: Any
    ) -> PlaywrightHitlBookingClient:
        def on_assisted(stage: str, url: str) -> None:
            self.events.append("assisted")
            self.assisted.append((stage, url))
            if self.on_assisted_extra is not None:
                self.on_assisted_extra(stage)

        def on_failed(reason: str) -> None:
            self.events.append("failed")
            self.failed.append(reason)

        def on_manual(stage: str, _url: str) -> None:
            self.events.append("manual")
            self.manual.append(stage)
            if self.on_manual_extra is not None:
                self.on_manual_extra(stage)
            else:
                self.type_code_and_submit(stage, self.server.state.expected_captcha)

        self.client = PlaywrightHitlBookingClient(
            config=config or self.config,
            captcha_recognizer=recognizer,
            on_captcha_assisted=kwargs.pop("on_captcha_assisted", on_assisted),
            on_captcha_assist_failed=on_failed,
            on_captcha_required=on_manual,
            sleep_fn=lambda _s: None,
            browser_launcher=_launcher(self.init_script),
            **kwargs,
        )
        return self.client

    @property
    def page(self) -> Any:
        assert self.client is not None and self.client.page is not None
        return self.client.page

    def type_code_and_submit(self, stage: str, code: str) -> None:
        self.page.locator('input[name="inputCode"]').fill(code)
        self.submit(stage)

    def submit(self, stage: str) -> None:
        self.page.locator(_SUBMIT[stage]).click()

    def posts(self) -> list[str]:
        return [p for m, p in self.server.state.request_log if m == "POST"]

    def captcha_requests(self) -> int:
        return sum(1 for _m, p in self.server.state.request_log if "captcha.jpg" in p)


@pytest.fixture
def server() -> Iterator[FakeVghtpeServer]:
    with FakeVghtpeServer() as srv:
        yield srv


def _req() -> BookingRequest:
    return _make_request(
        visit_date=date(2026, 12, 20), doctor_name="王小明", web_password="Pass1234"
    )


def _field(page: Any, name: str) -> str:
    value: str = page.locator(f'input[name="{name}"]').first.input_value()
    return value


# ---------------------------------------------------------------- AC1-5 happy path


def test_ac1_to_ac5_book_assist_fills_focuses_waits_for_human_and_prints_exact_line(
    server: FakeVghtpeServer, capsys: pytest.CaptureFixture[str]
) -> None:
    h = Harness(server)
    rec = FakeRecognizer("1234")
    seen: dict[str, Any] = {}
    before: dict[str, int] = {}
    rec.hook = lambda: before.update(captcha=h.captcha_requests())

    def on_assisted(stage: str, url: str) -> None:
        page = h.page
        seen["value"] = _field(page, "inputCode")
        seen["active"] = page.evaluate("document.activeElement.name")
        seen["selection"] = page.evaluate(
            "[document.activeElement.selectionStart, document.activeElement.selectionEnd]"
        )
        seen["posts"] = h.posts()
        seen["url"] = page.url
        seen["captcha_after"] = h.captcha_requests()
        seen["others"] = {n: _field(page, n) for n in ("pid", "pbirth_mm", "pbirth_dd")}
        browser_module._default_captcha_assisted_prompt(stage, url)
        h.submit("book")

    client = h.make_client(rec, on_captcha_assisted=on_assisted)
    with _req() as req, client:
        result = client.book(req)

    assert seen["value"] == "1234"  # AC1
    assert seen["active"] == "inputCode"
    assert seen["selection"] == [0, 4]
    assert seen["posts"] == []  # AC2
    assert "opdTimetable.do" in seen["url"]
    assert result.success is True and result.queue_number == "23"  # AC3
    assert seen["captcha_after"] == before["captcha"]  # AC4
    out = capsys.readouterr().out
    assert out == (
        f"[人機協作] 已代填圖形驗證碼，請核對後按 Enter 送出（book）：{seen['url']}\n"
    )  # AC5
    assert "手動輸入" not in out
    assert h.manual == [] and h.failed == []
    assert rec.calls == 1
    assert seen["others"]["pid"] == "A123456789"  # same-write: other fields untouched
    assert seen["others"]["pbirth_mm"] == "05"
    assert 0 < rec.timeouts[0] <= 10.0


@pytest.mark.parametrize("raw", ["  1234\n", "\tAbC12\r\n", "abc", "ABCDEFGH"])
def test_assist_accepts_whitespace_and_length_3_and_8(
    server: FakeVghtpeServer, raw: str
) -> None:
    h = Harness(server)
    seen: list[str] = []

    def extra(stage: str) -> None:
        seen.append(_field(h.page, "inputCode"))
        h.submit(stage)

    h.on_assisted_extra = extra
    client = h.make_client(FakeRecognizer(raw))
    with _req() as req, client:
        client.book(req)
    assert seen == [raw.strip()]
    assert h.failed == []


# ---------------------------------------------------------------- AC6 fall back


_FALLBACKS: list[tuple[str, str | BaseException, str, str | None]] = [
    ("a-not-found", CaptchaAssistError(REASON_NOT_FOUND), REASON_NOT_FOUND, None),
    ("b-not-logged-in", CaptchaAssistError(REASON_NOT_LOGGED_IN), REASON_NOT_LOGGED_IN, None),
    ("c-timeout", CaptchaAssistError(REASON_TIMEOUT), REASON_TIMEOUT, None),
    ("d-stopped", CaptchaAssistError(REASON_STOPPED), REASON_STOPPED, None),
    ("e-empty", "", REASON_BAD_FORMAT, None),
    ("f-space-inside", "12 34", REASON_BAD_FORMAT, None),
    ("f-explanation", "The text is 1234", REASON_BAD_FORMAT, None),
    ("g-len2", "12", REASON_BAD_FORMAT, None),
    ("h-len9", "123456789", REASON_BAD_FORMAT, None),
    ("unexpected-exception", RuntimeError("boom 1234"), REASON_STOPPED, None),
]


@pytest.mark.parametrize(
    ("reply", "reason"),
    [(c[1], c[2]) for c in _FALLBACKS],
    ids=[c[0] for c in _FALLBACKS],
)
def test_ac6_failures_leave_field_empty_print_reason_then_manual_and_booking_succeeds(
    server: FakeVghtpeServer, reply: str | BaseException, reason: str
) -> None:
    h = Harness(server)
    field_at_manual: list[str] = []

    def manual(stage: str) -> None:
        field_at_manual.append(_field(h.page, "inputCode"))
        h.type_code_and_submit(stage, server.state.expected_captcha)

    h.on_manual_extra = manual
    client = h.make_client(FakeRecognizer(reply))
    with _req() as req, client:
        result = client.book(req)
    assert h.failed == [reason]
    assert h.events == ["failed", "manual"]
    assert field_at_manual == [""]
    assert h.assisted == []
    assert result.success is True
    assert "boom" not in repr(result)


def test_ac6i_screenshot_failure_falls_back(server: FakeVghtpeServer) -> None:
    config = VghtpeConfig(
        base_url=server.base_url,
        browser_channel=None,
        headless=True,
        allow_live_hospital=False,
        hitl_timeout_seconds=30.0,
        captcha_assist_timeout_seconds=1.0,
    )
    h = Harness(server, init_script=_HIDE_CAPTCHA)
    rec = FakeRecognizer("1234")
    client = h.make_client(rec, config=config)
    with _req() as req, client:
        result = client.book(req)
    assert h.failed == [REASON_NO_IMAGE]
    assert rec.calls == 0
    assert result.success is True


# ---------------------------------------------------------------- AC7 / AC8 / AC9


def test_ac7_existing_user_input_is_not_overwritten(server: FakeVghtpeServer) -> None:
    h = Harness(server)
    rec = FakeRecognizer("1234", hook=lambda: h.page.locator('input[name="inputCode"]').fill("zz"))
    seen: list[str] = []

    def manual(stage: str) -> None:
        seen.append(_field(h.page, "inputCode"))
        h.type_code_and_submit(stage, server.state.expected_captcha)

    h.on_manual_extra = manual
    client = h.make_client(rec)
    with _req() as req, client:
        result = client.book(req)
    assert h.failed == [REASON_FIELD_NOT_EMPTY]
    assert seen == ["zz"]
    assert result.success is True


def test_ac8_user_submits_during_recognition_result_is_discarded(
    server: FakeVghtpeServer,
) -> None:
    h = Harness(server)

    def user_submits() -> None:
        h.type_code_and_submit("book", server.state.expected_captcha)
        h.page.wait_for_load_state("domcontentloaded")

    client = h.make_client(FakeRecognizer("9999", hook=user_submits))
    started = time.monotonic()
    with _req() as req, client:
        result = client.book(req)
    # explicit "page left the form" check: no waiting on a vanished input field
    assert time.monotonic() - started < 15.0
    assert result.success is True and result.queue_number == "23"
    assert h.assisted == [] and h.failed == [] and h.manual == []


def test_ac9_stop_event_during_recognition_aborts_fast_and_reaps_child(
    server: FakeVghtpeServer, tmp_path: Path
) -> None:
    h = Harness(server)
    stop = threading.Event()
    rec = AcpCaptchaRecognizer((sys.executable, FAKE_AGENT, "--prompt-delay", "8"))
    client = h.make_client(rec, stop_event=stop)
    marks: dict[str, float] = {}

    def arm() -> None:
        def fire() -> None:
            marks["set"] = time.monotonic()
            stop.set()

        threading.Timer(0.8, fire).start()

    h.on_assisted_extra = None
    orig = rec.recognize

    def recognize(png: bytes, timeout: float, ev: threading.Event | None = None) -> str:
        arm()
        return orig(png, timeout, ev)

    rec.recognize = recognize  # type: ignore[method-assign]
    with _req() as req, client:
        result = client.book(req)
        marks["returned"] = time.monotonic()
        # child must already be gone when book() returns, before any close()
        assert rec._proc is not None and rec._proc.poll() is not None
    assert result.success is False
    assert result.failure_reason == FailureReason.USER_ABORTED
    assert marks["returned"] - marks["set"] < 1.0


# ---------------------------------------------------------------- AC10 / AC11 cancel


def test_ac10_cancel_stage_assist_fills_and_waits_for_human(server: FakeVghtpeServer) -> None:
    server.state.booked_keys.add("2026122004601")
    h = Harness(server)
    seen: dict[str, Any] = {}

    def extra(stage: str) -> None:
        seen["stage"] = stage
        seen["value"] = _field(h.page, "inputCode")
        seen["active"] = h.page.evaluate("document.activeElement.name")
        seen["posts"] = h.posts()
        h.submit(stage)

    h.on_assisted_extra = extra
    client = h.make_client(FakeRecognizer("1234"))
    with _req() as req, client:
        result = client.cancel(req)
    assert seen == {"stage": "cancel_query", "value": "1234", "active": "inputCode", "posts": []}
    assert result.success is True


def test_ac11_cancel_retry_reassists_but_book_invalid_does_not_rerecognize(
    server: FakeVghtpeServer,
) -> None:
    server.state.booked_keys.add("2026122004601")
    h = Harness(server)
    h.on_assisted_extra = lambda stage: h.submit(stage)
    rec = FakeRecognizer("0000", "1234")
    client = h.make_client(rec)
    with _req() as req, client:
        first = client.cancel(req)
        assert first.success is False
        assert first.failure_reason == FailureReason.CAPTCHA_INVALID
        second = client.cancel(req)  # the user chose "retry": new image, new assist
        assert second.success is True
    assert rec.calls == 2

    server.state.booked_keys.clear()
    rec2 = FakeRecognizer("0000")
    h2 = Harness(server)
    h2.on_assisted_extra = lambda stage: h2.submit(stage)
    client2 = h2.make_client(rec2)
    with _req() as req, client2:
        res = client2.book(req)
    assert res.success is False and res.failure_reason == FailureReason.CAPTCHA_INVALID
    assert rec2.calls == 1


# ---------------------------------------------------------------- AC12 / AC16 / AC17


def test_ac12_without_recognizer_behaviour_is_the_manual_flow(
    server: FakeVghtpeServer, capsys: pytest.CaptureFixture[str]
) -> None:
    h = Harness(server)
    client = h.make_client(None)
    with _req() as req, client:
        result = client.book(req)
    assert result.success is True
    assert h.manual == ["book"] and h.assisted == [] and h.failed == []
    assert capsys.readouterr().out == ""


def test_ac16_result_and_image_never_reach_logs_output_or_disk(
    server: FakeVghtpeServer,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = "ZQ7X4"
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    h = Harness(server)

    def extra(stage: str) -> None:
        browser_module._default_captcha_assisted_prompt(stage, h.page.url)
        h.type_code_and_submit(stage, server.state.expected_captcha)

    h.on_assisted_extra = extra
    client = h.make_client(FakeRecognizer(secret))
    with _req() as req, client:
        result = client.book(req)
    assert secret not in caplog.text
    assert secret not in capsys.readouterr().out
    assert secret not in repr(result)
    images = [p for p in tmp_path.rglob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg"}]
    assert images == []


def test_ac17_keyboard_interrupt_path_and_close_leave_no_child_or_tempdir(
    server: FakeVghtpeServer,
) -> None:
    h = Harness(server)
    rec = AcpCaptchaRecognizer((sys.executable, FAKE_AGENT))

    def interrupt(_stage: str, _url: str) -> None:
        raise KeyboardInterrupt

    client = h.make_client(rec, on_captcha_assisted=interrupt)
    with _req() as req:
        result = client.book(req)
    assert result.failure_reason == FailureReason.USER_ABORTED
    proc, workdir = rec._proc, rec._workdir
    assert proc is not None and workdir is not None and Path(workdir).exists()
    client.close()
    client.close()
    assert proc.poll() is not None
    assert not Path(workdir).exists()


def test_acp_fake_agent_end_to_end_one_prompt_per_captcha(
    server: FakeVghtpeServer, tmp_path: Path
) -> None:
    import json

    log = tmp_path / "agent.jsonl"
    h = Harness(server)
    h.on_assisted_extra = lambda stage: h.submit(stage)
    rec = AcpCaptchaRecognizer((sys.executable, FAKE_AGENT, "--log", str(log), "--reply", "1234"))
    client = h.make_client(rec)
    with _req() as req, client:
        client.prewarm()
        result = client.book(req)
    assert result.success is True
    prompts = [
        e for e in map(json.loads, log.read_text().splitlines())
        if e["kind"] == "in" and e["msg"].get("method") == "session/prompt"
    ]
    assert len(prompts) == 1


def test_recognizer_used_after_client_close_falls_back_to_manual(
    server: FakeVghtpeServer,
) -> None:
    h = Harness(server)
    rec = AcpCaptchaRecognizer((sys.executable, FAKE_AGENT))
    client = h.make_client(rec)
    client.close()
    with _req() as req, client:
        result = client.book(req)
    assert h.failed == [REASON_STOPPED]
    assert h.manual == ["book"]
    assert result.success is True


def test_prewarm_starts_recognizer_without_waiting(server: FakeVghtpeServer) -> None:
    h = Harness(server)
    slow = AcpCaptchaRecognizer((sys.executable, FAKE_AGENT, "--init-delay", "5"))
    fast = FakeRecognizer("1234")
    durations: list[float] = []
    for rec in (fast, slow):
        client = h.make_client(rec)
        with client:
            t0 = time.monotonic()
            client.prewarm()
            durations.append(time.monotonic() - t0)
    assert durations[1] - durations[0] < 1.0  # AC18
    assert fast.started == 1


# ---------------------------------------------------------------- AC20 + config


def test_ac20_assist_code_never_clicks_presses_or_submits() -> None:
    src = inspect.getsource(PlaywrightHitlBookingClient._assist_captcha) + inspect.getsource(
        PlaywrightHitlBookingClient._announce_captcha
    )
    for needle in (".click(", "press(", "Enter\"", "submit(", "keyboard", "dispatch_event"):
        assert needle not in src


def test_config_captcha_assist_timeout_default_and_validation() -> None:
    assert VghtpeConfig().captcha_assist_timeout_seconds == 10.0
    for bad in (0.0, -1.0, float("inf"), float("nan")):
        with pytest.raises(ValueError, match="captcha_assist_timeout_seconds"):
            VghtpeConfig(captcha_assist_timeout_seconds=bad)
