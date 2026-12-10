"""Captcha-assist behaviour through real Playwright against FakeVghtpeServer (headless)."""

from __future__ import annotations

import contextlib
import glob
import inspect
import json
import logging
import os
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from tests.fake_gemini_server import FAKE_KEY, FakeGeminiServer, ok_body
from tests.fake_vghtpe_server import FakeVghtpeServer
from tests.test_browser import _make_request
from vghtpe_booking import browser as browser_module
from vghtpe_booking.browser import PlaywrightHitlBookingClient
from vghtpe_booking.captcha_assist import (
    NOTICE_NO_KEY,
    REASON_BAD_FORMAT,
    REASON_FIELD_NOT_EMPTY,
    REASON_NO_IMAGE,
    REASON_NO_KEY,
    REASON_SERVICE_ERROR,
    REASON_TIMEOUT,
    CaptchaAssistError,
    GeminiCaptchaRecognizer,
)
from vghtpe_booking.models import BookingRequest, FailureReason
from vghtpe_booking.vghtpe_config import VghtpeConfig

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
            sleep_fn=kwargs.pop("sleep_fn", lambda _s: None),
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
    assert seen["others"]["pbirth_dd"] == "20"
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
# Real GeminiCaptchaRecognizer against the local fake service, end to end through the browser.

_BIG = b'{"candidates":[],"pad":"' + b"x" * (256 * 1024) + b'"}'
_ERR400 = json.dumps(
    {"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "API key not valid"}}
).encode()
_REFUSAL = (
    "I cannot solve or read CAPTCHA images or assist with bypassing anti-bot challenges. "
    "Please complete the CAPTCHA directly yourself."
)
_AC6: list[tuple[str, dict[str, Any], str]] = [
    ("c-slow", dict(delay=30.0), REASON_TIMEOUT),
    ("d-400", dict(status=400, body=_ERR400), REASON_SERVICE_ERROR),
    ("e-429", dict(status=429, body=b'{"error":{"code":429}}'), REASON_SERVICE_ERROR),
    ("f-500", dict(status=500, body=b'{"error":{"code":500}}'), REASON_SERVICE_ERROR),
    ("g-not-json", dict(body=b"<html>x</html>", content_type="text/html"), REASON_SERVICE_ERROR),
    ("h-array", dict(body=b'["1234"]'), REASON_SERVICE_ERROR),
    ("i-blocked", dict(body=json.dumps({"promptFeedback": {"blockReason": "SAFETY"}}).encode()),
     REASON_BAD_FORMAT),
    ("j-no-content", dict(body=json.dumps({"candidates": [{"finishReason": "STOP"}]}).encode()),
     REASON_BAD_FORMAT),
    ("j-parts-empty",
     dict(body=json.dumps({"candidates": [{"content": {"parts": []}}]}).encode()),
     REASON_BAD_FORMAT),
    ("k-refusal", dict(body=ok_body(_REFUSAL)), REASON_BAD_FORMAT),
    ("l-inner-space", dict(body=ok_body("12 34")), REASON_BAD_FORMAT),
    ("l-symbol", dict(body=ok_body("12-34")), REASON_BAD_FORMAT),
    ("l-explanation", dict(body=ok_body("The text is 1234")), REASON_BAD_FORMAT),
    ("m-len2", dict(body=ok_body("12")), REASON_BAD_FORMAT),
    ("n-len9", dict(body=ok_body("123456789")), REASON_BAD_FORMAT),
    ("p-redirect", dict(status=302, body=b"", headers={"Location": "http://127.0.0.1:1/x"}),
     REASON_SERVICE_ERROR),
    ("r-oversize", dict(body=_BIG), REASON_SERVICE_ERROR),
]


def _real(
    gem: FakeGeminiServer, *, env: dict[str, str] | None = None, **kw: Any
) -> GeminiCaptchaRecognizer:
    return GeminiCaptchaRecognizer(
        base_url=gem.base_url,
        env={"GEMINI_API_KEY": FAKE_KEY} if env is None else env,
        **kw,
    )


@pytest.fixture
def gem() -> Iterator[FakeGeminiServer]:
    with FakeGeminiServer() as g:
        yield g


def _fallback_run(
    server: FakeVghtpeServer, rec: Any, timeout: float = 10.0
) -> tuple[Harness, Any, list[str]]:
    cfg = VghtpeConfig(
        base_url=server.base_url,
        browser_channel=None,
        headless=True,
        allow_live_hospital=False,
        hitl_timeout_seconds=30.0,
        captcha_assist_timeout_seconds=timeout,
    )
    h = Harness(server)
    field_at_manual: list[str] = []

    def manual(stage: str) -> None:
        field_at_manual.append(_field(h.page, "inputCode"))
        h.type_code_and_submit(stage, server.state.expected_captcha)

    h.on_manual_extra = manual
    client = h.make_client(rec, config=cfg)
    with _req() as req, client:
        result = client.book(req)
    return h, result, field_at_manual


@pytest.mark.parametrize(("label", "behavior", "reason"), _AC6, ids=[c[0] for c in _AC6])
def test_ac6_service_failures_leave_field_empty_print_reason_then_manual_and_booking_succeeds(
    server: FakeVghtpeServer,
    gem: FakeGeminiServer,
    label: str,
    behavior: dict[str, Any],
    reason: str,
) -> None:
    gem.set(**behavior)
    budget = 1.0 if label == "c-slow" else 10.0
    h, result, field_at_manual = _fallback_run(server, _real(gem), budget)
    assert h.failed == [reason]
    assert h.events == ["failed", "manual"]
    assert field_at_manual == [""]
    assert h.assisted == []
    assert result.success is True
    assert gem.count() == 1  # AC15: one request, no retry


@pytest.mark.parametrize("env", [{}, {"GEMINI_API_KEY": "  \t "}], ids=["a-unset", "b-blank"])
def test_ac6ab_missing_key_falls_back_without_any_request(
    server: FakeVghtpeServer, gem: FakeGeminiServer, env: dict[str, str]
) -> None:
    h, result, field_at_manual = _fallback_run(server, _real(gem, env=env))
    assert h.failed == [REASON_NO_KEY]
    assert field_at_manual == [""]
    assert result.success is True
    assert gem.count() == 0


def test_ac6o_connection_refused_falls_back(server: FakeVghtpeServer) -> None:
    import socket

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    rec = GeminiCaptchaRecognizer(
        base_url=f"http://127.0.0.1:{port}", env={"GEMINI_API_KEY": FAKE_KEY}
    )
    h, result, _ = _fallback_run(server, rec)
    assert h.failed == [REASON_SERVICE_ERROR]
    assert result.success is True


_FAKE_RECOGNIZER_FAILURES: list[tuple[str, str | BaseException, str]] = [
    ("empty", "", REASON_BAD_FORMAT),
    ("explanation", "The text is 1234", REASON_BAD_FORMAT),
    ("coded-error", CaptchaAssistError(REASON_TIMEOUT), REASON_TIMEOUT),
    ("unexpected-exception", RuntimeError("boom 1234"), REASON_SERVICE_ERROR),
]


@pytest.mark.parametrize(
    ("reply", "reason"),
    [(c[1], c[2]) for c in _FAKE_RECOGNIZER_FAILURES],
    ids=[c[0] for c in _FAKE_RECOGNIZER_FAILURES],
)
def test_browser_maps_recognizer_failures_with_a_test_double(
    server: FakeVghtpeServer, reply: str | BaseException, reason: str
) -> None:
    h, result, field_at_manual = _fallback_run(server, FakeRecognizer(reply))
    assert h.failed == [reason]
    assert field_at_manual == [""]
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


def test_ac9_stop_event_during_recognition_aborts_fast(
    server: FakeVghtpeServer, gem: FakeGeminiServer, capsys: pytest.CaptureFixture[str]
) -> None:
    gem.set(delay=20.0)
    h = Harness(server)
    stop = threading.Event()
    rec = _real(gem)
    client = h.make_client(rec, stop_event=stop)
    marks: dict[str, float] = {}
    orig = rec.recognize

    def recognize(png: bytes, timeout: float, ev: threading.Event | None = None) -> str:
        def fire() -> None:
            marks["set"] = time.monotonic()
            stop.set()

        threading.Timer(0.8, fire).start()
        return orig(png, timeout, ev)

    rec.recognize = recognize  # type: ignore[method-assign]
    with _req() as req, client:
        result = client.book(req)
        marks["returned"] = time.monotonic()
    assert result.success is False
    assert result.failure_reason == FailureReason.USER_ABORTED
    assert marks["returned"] - marks["set"] < 1.0
    assert h.failed == [] and h.manual == [] and h.assisted == []  # M4: no fallback wording
    assert capsys.readouterr().out == ""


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
    server: FakeVghtpeServer, gem: FakeGeminiServer
) -> None:
    server.state.booked_keys.add("2026122004601")
    gem.set(body=ok_body("0000"))
    h = Harness(server)
    h.on_assisted_extra = lambda stage: h.submit(stage)
    client = h.make_client(_real(gem))
    with _req() as req, client:
        first = client.cancel(req)
        assert first.success is False
        assert first.failure_reason == FailureReason.CAPTCHA_INVALID
        assert gem.count() == 1
        gem.set(body=ok_body("1234"))
        second = client.cancel(req)  # the user chose "retry": new image, new assist
        assert second.success is True
    assert gem.count() == 2

    server.state.booked_keys.clear()
    gem2_before = gem.count()
    gem.set(body=ok_body("0000"))
    h2 = Harness(server)
    h2.on_assisted_extra = lambda stage: h2.submit(stage)
    client2 = h2.make_client(_real(gem))
    with _req() as req, client2:
        res = client2.book(req)
    assert res.success is False and res.failure_reason == FailureReason.CAPTCHA_INVALID
    assert gem.count() - gem2_before == 1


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


# ---------------------------------------------------------------- AC13 / AC14 / AC16 e2e


class _Spy:
    """Delegates to a real recognizer and keeps the PNG the browser actually screenshotted."""

    def __init__(self, inner: GeminiCaptchaRecognizer) -> None:
        self.inner = inner
        self.pngs: list[bytes] = []

    def start(self) -> None:
        self.inner.start()

    def recognize(
        self, png: bytes, timeout_seconds: float, stop_event: threading.Event | None = None
    ) -> str:
        self.pngs.append(png)
        return self.inner.recognize(png, timeout_seconds, stop_event)

    def close(self) -> None:
        self.inner.close()


def test_ac13_ac14_service_gets_the_element_screenshot_and_nothing_private(
    server: FakeVghtpeServer, gem: FakeGeminiServer
) -> None:
    import base64

    spy = _Spy(_real(gem))
    h = Harness(server)
    h.on_assisted_extra = lambda stage: h.submit(stage)
    client = h.make_client(spy)
    with _req() as req, client:
        client.prewarm()
        result = client.book(req)
    assert result.success is True
    assert gem.count() == 1
    sent = gem.requests[0]
    body = json.loads(sent.body)
    inline = body["contents"][0]["parts"][0]["inline_data"]
    assert base64.b64decode(inline["data"]) == spy.pngs[0]
    assert spy.pngs[0].startswith(b"\x89PNG")
    blob = (sent.path + json.dumps(sent.headers)).encode() + sent.body
    for private in ("A123456789", "Pass1234", "FAKEJSESSION", server.base_url, "王小明"):
        assert private.encode() not in blob, private
    assert "cookie" not in sent.headers
    assert FAKE_KEY not in sent.path and FAKE_KEY.encode() not in sent.body


def test_ac16_nothing_secret_reaches_logs_output_repr_or_disk(
    server: FakeVghtpeServer,
    gem: FakeGeminiServer,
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
    rec = _real(gem)
    h = Harness(server)

    def extra(stage: str) -> None:
        browser_module._default_captcha_assisted_prompt(stage, h.page.url)
        h.type_code_and_submit(stage, server.state.expected_captcha)

    h.on_assisted_extra = extra
    gem.set(body=ok_body(secret))
    client = h.make_client(rec)
    with _req() as req, client:
        result = client.book(req)
    # second run: the service answers with a unique error body that must never be echoed
    unique = "UNIQUE-ERROR-BODY-5511"
    gem.set(status=400, body=json.dumps({"error": {"message": f"{unique} {FAKE_KEY}"}}).encode())
    h2 = Harness(server)
    h2.on_manual_extra = lambda stage: h2.type_code_and_submit(stage, server.state.expected_captcha)
    client2 = h2.make_client(rec)
    with _req() as req, client2:
        result2 = client2.book(req)
    out = capsys.readouterr().out
    everything = caplog.text + out + repr(result) + repr(result2) + repr(rec) + str(rec)
    for forbidden in (secret, FAKE_KEY, unique):
        assert forbidden not in everything
    assert h2.failed == [REASON_SERVICE_ERROR]
    images = [p for p in tmp_path.rglob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg"}]
    assert images == []


# ---------------------------------------------------------------- AC17 / AC18 / lifecycle


def test_ac17_no_key_prewarm_announces_once_and_never_connects(
    server: FakeVghtpeServer,
    gem: FakeGeminiServer,
    capsys: pytest.CaptureFixture[str],
) -> None:
    notices: list[str] = []
    rec = _real(gem, env={}, notice=notices.append)
    h, result, _ = _fallback_run_with_prewarm(server, rec)
    assert notices == [NOTICE_NO_KEY]
    assert h.failed == [REASON_NO_KEY]
    assert result.success is True
    assert gem.count() == 0


def _fallback_run_with_prewarm(
    server: FakeVghtpeServer, rec: Any
) -> tuple[Harness, Any, list[str]]:
    h = Harness(server)
    field_at_manual: list[str] = []

    def manual(stage: str) -> None:
        field_at_manual.append(_field(h.page, "inputCode"))
        h.type_code_and_submit(stage, server.state.expected_captcha)

    h.on_manual_extra = manual
    client = h.make_client(rec)
    with _req() as req, client:
        client.prewarm()
        result = client.book(req)
    return h, result, field_at_manual


def test_ac18_prewarm_with_key_sends_no_request_and_recognizer_adds_under_a_second(
    server: FakeVghtpeServer, gem: FakeGeminiServer
) -> None:
    # Wall-clock prewarm differences are dominated by browser start-up jitter on a loaded
    # machine, so measure the recognizer's own contribution: the time spent inside start().
    rec = _real(gem)
    spent: list[float] = []
    orig_start = rec.start

    def timed_start() -> None:
        t0 = time.monotonic()
        orig_start()
        spent.append(time.monotonic() - t0)

    rec.start = timed_start  # type: ignore[method-assign]
    h = Harness(server)
    client = h.make_client(rec)
    with client:
        client.prewarm()
    assert gem.count() == 0
    assert len(spent) == 1 and spent[0] < 1.0


def test_prewarm_starts_a_test_double_recognizer(server: FakeVghtpeServer) -> None:
    h = Harness(server)
    fake = FakeRecognizer("1234")
    client = h.make_client(fake)
    with client:
        client.prewarm()
    assert fake.started == 1


def test_recognizer_used_after_client_close_does_not_raise(
    server: FakeVghtpeServer, gem: FakeGeminiServer
) -> None:
    h = Harness(server)
    h.on_assisted_extra = lambda stage: h.submit(stage)
    client = h.make_client(_real(gem))
    client.close()
    client.close()
    with _req() as req, client:
        result = client.book(req)
    assert result.success is True
    assert h.failed == [] and len(h.assisted) == 1  # close() is a no-op for this recognizer


def test_no_captcha_on_the_page_takes_the_plain_submit_branch_with_zero_requests(
    server: FakeVghtpeServer, gem: FakeGeminiServer
) -> None:
    drop = (
        "document.addEventListener('DOMContentLoaded',()=>{"
        "document.querySelectorAll('img[src*=\"captcha.jpg\"], input[name=\"inputCode\"]')"
        ".forEach(e=>e.remove());});"
    )
    h = Harness(server, init_script=drop)
    notices: list[str] = []
    client = h.make_client(_real(gem, notice=notices.append))
    with _req() as req, client:
        client.book(req)
    assert gem.count() == 0
    assert h.assisted == [] and h.failed == [] and h.manual == []
    assert any(m == "POST" for m, _p in server.state.request_log)


# ---------------------------------------------------------------- AC20 + config


def test_ac20_captcha_branch_never_clicks_presses_or_submits() -> None:
    wait_src = inspect.getsource(PlaywrightHitlBookingClient._wait_for_captcha_submission)
    marker = "Image CAPTCHA detected"
    assert marker in wait_src
    captcha_branch = wait_src[wait_src.index(marker):]  # excludes the no-captcha submit branch
    pieces = [
        captcha_branch,
        inspect.getsource(PlaywrightHitlBookingClient._assist_captcha),
        inspect.getsource(PlaywrightHitlBookingClient._announce_captcha),
        inspect.getsource(browser_module._AbortEvent),
        browser_module._FILL_FORM_JS,
    ]
    for src in pieces:
        for needle in (".click(", "press(", "Enter\"", "submit(", "keyboard", "dispatch_event",
                       "requestSubmit", "fetch(", "XMLHttpRequest", "sendBeacon", "form."):
            assert needle not in src, needle


def test_config_captcha_assist_timeout_default_and_validation() -> None:
    assert VghtpeConfig().captcha_assist_timeout_seconds == 10.0
    for bad in (0.0, -1.0, float("inf"), float("nan")):
        with pytest.raises(ValueError, match="captcha_assist_timeout_seconds"):
            VghtpeConfig(captcha_assist_timeout_seconds=bad)


# ---------------------------------------------------------------- review r1: M1 / M2 / M3


def _cfg(server: FakeVghtpeServer, **kw: Any) -> VghtpeConfig:
    base: dict[str, Any] = dict(
        base_url=server.base_url, browser_channel=None, headless=True,
        allow_live_hospital=False, hitl_timeout_seconds=30.0,
    )
    base.update(kw)
    return VghtpeConfig(**base)


def test_ac2b_book_filled_but_nobody_submits_times_out_with_zero_posts(
    server: FakeVghtpeServer, gem: FakeGeminiServer
) -> None:
    h = Harness(server)
    seen: list[str] = []
    h.on_assisted_extra = lambda _stage: seen.append(_field(h.page, "inputCode"))
    client = h.make_client(_real(gem), config=_cfg(server, hitl_timeout_seconds=2.0))
    with _req() as req, client:
        result = client.book(req)
    assert seen == ["1234"]
    assert result.success is False and result.failure_reason == FailureReason.TIMEOUT
    assert h.posts() == []
    assert gem.count() == 1


def test_ac2b_cancel_filled_but_nobody_submits_times_out_with_zero_posts(
    server: FakeVghtpeServer, gem: FakeGeminiServer
) -> None:
    server.state.booked_keys.add("2026122004601")
    h = Harness(server)
    seen: list[str] = []
    h.on_assisted_extra = lambda _stage: seen.append(_field(h.page, "inputCode"))
    client = h.make_client(_real(gem), config=_cfg(server, hitl_timeout_seconds=2.0))
    with _req() as req, client:
        result = client.cancel(req)
    assert seen == ["1234"]
    assert result.success is False and result.failure_reason == FailureReason.TIMEOUT
    assert h.posts() == []


@pytest.mark.parametrize(
    "change",
    [
        "document.querySelector('img[src*=\"captcha.jpg\"]').src += '&n=2'",
        "history.pushState({}, '', location.pathname + '?renewed=1')",
    ],
    ids=["img-src-changed", "url-changed"],
)
def test_ac8b_new_captcha_form_during_recognition_discards_old_result(
    server: FakeVghtpeServer, change: str
) -> None:
    h = Harness(server)
    seen: dict[str, Any] = {}

    def renew() -> None:
        h.page.evaluate(change)
        seen["renewed"] = True

    rec = FakeRecognizer("9999", hook=renew)

    def on_sleep(_s: float) -> None:  # the human's turn: runs only once the form was renewed
        if seen.get("renewed") and "value" not in seen:
            seen["value"] = _field(h.page, "inputCode")
            h.type_code_and_submit("book", server.state.expected_captcha)

    client = h.make_client(rec, sleep_fn=on_sleep)
    with _req() as req, client:
        result = client.book(req)
    assert seen["value"] == ""  # stale result was not written into the new form
    assert h.assisted == [] and h.failed == [] and h.manual == []
    assert result.success is True


def test_m3_unchanged_form_still_fills(server: FakeVghtpeServer) -> None:
    h = Harness(server)
    seen: list[str] = []

    def extra(stage: str) -> None:
        seen.append(_field(h.page, "inputCode"))
        h.submit(stage)

    h.on_assisted_extra = extra
    client = h.make_client(FakeRecognizer("1234", hook=lambda: h.page.evaluate("1+1")))
    with _req() as req, client:
        client.book(req)
    assert seen == ["1234"]


def _close_page_then_recognize(
    h: Harness, rec: GeminiCaptchaRecognizer, marks: dict[str, float]
) -> None:
    orig = rec.recognize

    def recognize(png: bytes, timeout: float, ev: threading.Event | None = None) -> str:
        h.page.close()
        marks["closed"] = time.monotonic()
        return orig(png, timeout, ev)

    rec.recognize = recognize  # type: ignore[method-assign]


def test_ac9b_page_closed_during_recognition_returns_fast_like_base_without_fallback_text(
    server: FakeVghtpeServer, gem: FakeGeminiServer, capsys: pytest.CaptureFixture[str]
) -> None:
    # base behaviour: the user closes the page while waiting to submit (no recognizer)
    hb = Harness(server)
    hb.on_manual_extra = lambda _stage: hb.page.close()
    base_client = hb.make_client(None)
    with _req() as req, base_client:
        base = base_client.book(req)
    capsys.readouterr()

    gem.set(delay=30.0)
    h = Harness(server)
    rec = _real(gem)
    marks: dict[str, float] = {}
    client = h.make_client(rec)
    _close_page_then_recognize(h, rec, marks)
    with _req() as req, client:
        result = client.book(req)
        marks["returned"] = time.monotonic()
    assert marks["returned"] - marks["closed"] < 1.0
    assert (result.success, result.failure_reason) == (base.success, base.failure_reason)
    assert result.failure_reason == FailureReason.USER_ABORTED
    assert h.failed == [] and h.manual == [] and h.assisted == []
    assert capsys.readouterr().out == ""


def test_keyboard_interrupt_during_recognition_is_user_abort_without_fallback_text(
    server: FakeVghtpeServer, capsys: pytest.CaptureFixture[str]
) -> None:
    h = Harness(server)
    client = h.make_client(FakeRecognizer(KeyboardInterrupt()))
    with _req() as req, client:
        result = client.book(req)
    assert result.failure_reason == FailureReason.USER_ABORTED
    assert h.failed == [] and h.manual == []
    assert capsys.readouterr().out == ""


def test_screenshot_step_does_not_hold_abort_longer_than_one_second(
    server: FakeVghtpeServer,
) -> None:
    # An invisible captcha img makes the element screenshot wait for its timeout. Compare with
    # the same page flow without a recognizer so machine load cancels out.
    def run(recognizer: Any) -> float:
        h = Harness(server, init_script=_HIDE_CAPTCHA)
        cfg = _cfg(server, captcha_assist_timeout_seconds=10.0)
        client = h.make_client(recognizer, config=cfg)
        with _req() as req, client:
            t0 = time.monotonic()
            client.book(req)
            elapsed = time.monotonic() - t0
        if recognizer is not None:
            assert h.failed == [REASON_NO_IMAGE]
        return elapsed

    base = run(None)
    assisted = run(FakeRecognizer("1234"))
    assert assisted - base < 2.5  # capped at ~1 s; a 5 s wait would exceed 4 s


# ---------------------------------------------------------------- review r1: m4 / cli wiring


def test_m4_request_never_contains_any_form_of_the_birth_date(
    server: FakeVghtpeServer, gem: FakeGeminiServer
) -> None:
    h = Harness(server)
    h.on_assisted_extra = lambda stage: h.submit(stage)
    client = h.make_client(_real(gem))
    with _req() as req, client:
        client.book(req)
    sent = gem.requests[0]
    blob = (sent.path + json.dumps(sent.headers)).encode() + sent.body
    for text in ("1990-05-20", "19900520", "1990/05/20", "79/05/20", "790520", "0790520"):
        assert text.encode() not in blob, text


def test_cli_default_path_wires_the_gemini_recognizer_and_the_exact_user_texts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from vghtpe_booking import cli

    captured: dict[str, Any] = {}

    class Capture:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

    monkeypatch.setattr(cli, "PlaywrightHitlBookingClient", Capture)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    out: list[str] = []
    cli._make_default_client(VghtpeConfig(), out.append, None, None)
    rec = captured["captcha_recognizer"]
    assert isinstance(rec, GeminiCaptchaRecognizer)
    rec.start()
    assert out == [NOTICE_NO_KEY]
    captured["on_captcha_assisted"]("book", "U")
    captured["on_captcha_assist_failed"]("辨識逾時")
    assert out[1:] == [
        "[人機協作] 已代填圖形驗證碼，請核對後按 Enter 送出（book）：U",
        "[驗證碼代填] 無法自動辨識（辨識逾時），請手動輸入。",
    ]


# ---------------------------------------------------------------- second round: n1 / n2 / n3


class _StubPage:
    def __init__(self, wait_error: BaseException | None = None, closed: bool = False) -> None:
        self.wait_error = wait_error
        self.closed = closed
        self.waits = 0

    def wait_for_timeout(self, _ms: float) -> None:
        self.waits += 1
        if self.wait_error is not None:
            raise self.wait_error

    def is_closed(self) -> bool:
        return self.closed


class TargetClosedError(Exception):
    """Same class name Playwright uses; the browser code classifies by name."""


def test_n1_abort_event_ignores_unrelated_errors_and_stays_unset() -> None:
    page = _StubPage(wait_error=RuntimeError("something else broke"))
    event = browser_module._AbortEvent(threading.Event(), page)
    assert event.is_set() is False
    assert event.is_set() is False


def test_n1_abort_event_sets_when_the_page_is_closed() -> None:
    assert browser_module._AbortEvent(threading.Event(), _StubPage(closed=True)).is_set() is True
    closed_error = TargetClosedError("Target page, context or browser has been closed")
    assert browser_module._AbortEvent(
        threading.Event(), _StubPage(wait_error=closed_error)
    ).is_set() is True
    # an unrelated error while the page IS closed still means abort
    assert browser_module._AbortEvent(
        threading.Event(), _StubPage(wait_error=RuntimeError("x"), closed=True)
    ).is_set() is True


def test_n1_abort_event_follows_the_stop_event() -> None:
    stop = threading.Event()
    event = browser_module._AbortEvent(stop, _StubPage())
    assert event.is_set() is False
    stop.set()
    assert event.is_set() is True


def test_n1_recognize_docstring_states_the_thread_rule() -> None:
    from vghtpe_booking.captcha_assist import CaptchaRecognizer

    doc = CaptchaRecognizer.recognize.__doc__ or ""
    assert "is_set()" in doc and "thread" in doc


def test_n2_abort_event_wait_agrees_with_is_set() -> None:
    stop = threading.Event()
    event = browser_module._AbortEvent(stop, _StubPage())
    t0 = time.monotonic()
    assert event.wait(0.2) is False
    assert 0.15 <= time.monotonic() - t0 < 1.0
    threading.Timer(0.2, stop.set).start()
    t0 = time.monotonic()
    assert event.wait(5.0) is True
    assert time.monotonic() - t0 < 1.5
    assert browser_module._AbortEvent(threading.Event(), _StubPage(closed=True)).wait(5.0) is True


def test_n3_fill_dispatches_an_input_event_and_does_not_submit(server: FakeVghtpeServer) -> None:
    h = Harness(server)
    seen: dict[str, Any] = {}

    def on_assisted(stage: str) -> None:
        seen["input_events"] = h.page.evaluate("window.__inputEvents || 0")
        seen["posts"] = h.posts()
        h.submit(stage)

    h.on_assisted_extra = on_assisted
    init = (
        "document.addEventListener('DOMContentLoaded',()=>{window.__inputEvents=0;"
        "const i=document.querySelector('input[name=\"inputCode\"]');"
        "i.addEventListener('input',()=>{window.__inputEvents++;});});"
    )
    h.init_script = init
    client = h.make_client(FakeRecognizer("1234"))
    with _req() as req, client:
        result = client.book(req)
    assert seen["input_events"] >= 1
    assert seen["posts"] == []
    assert result.success is True


def test_n3_fill_is_one_page_evaluate_and_never_resolves_the_field_twice() -> None:
    src = inspect.getsource(PlaywrightHitlBookingClient._assist_captcha)
    assert src.count("page.evaluate(") == 1
    for step in (".fill(", ".focus(", ".select_text(", ".input_value("):
        assert step not in src, step


# ------------------------------------------------ review r1 (supplementary): behaviour tests

_EVENT_PROBE = """
(() => {
  const rec = [], calls = [];
  window.__rec = rec; window.__calls = calls;
  window.__reset = () => { rec.length = 0; calls.length = 0; };
  const types = ['input', 'beforeinput', 'change', 'keydown', 'keypress', 'keyup', 'click',
    'dblclick', 'mousedown', 'mouseup', 'pointerdown', 'pointerup', 'submit', 'reset',
    'focus', 'focusin', 'blur', 'focusout', 'select'];
  for (const t of types) {
    document.addEventListener(t, (e) => {
      const n = e.target && (e.target.name || e.target.id || e.target.tagName) || '';
      rec.push(t + ':' + n);
    }, true);
  }
  const wrap = (obj, name, label) => {
    const orig = obj[name];
    obj[name] = function (...args) { calls.push(label); return orig.apply(this, args); };
  };
  wrap(HTMLFormElement.prototype, 'submit', 'form.submit');
  wrap(HTMLFormElement.prototype, 'requestSubmit', 'form.requestSubmit');
  wrap(window, 'fetch', 'fetch');
  wrap(XMLHttpRequest.prototype, 'send', 'xhr.send');
  wrap(navigator, 'sendBeacon', 'sendBeacon');
})();
"""
_ALLOWED_FILL_EVENTS = {"input", "focus", "focusin", "blur", "focusout", "select"}
_CANCEL_KEY = "2026122004601"


def _run_stage(h: Harness, server: FakeVghtpeServer, stage: str, **cfg: Any) -> Any:
    if stage == "cancel_query":
        server.state.booked_keys.add(_CANCEL_KEY)
    client = h.make_client(FakeRecognizer("1234"), config=_cfg(server, **cfg))
    with _req() as req, client:
        return client.book(req) if stage == "book" else client.cancel(req)


@pytest.mark.parametrize("stage", ["book", "cancel_query"])
def test_r1_fill_step_emits_only_input_and_focus_events_and_calls_nothing_that_sends(
    server: FakeVghtpeServer, stage: str
) -> None:
    h = Harness(server, init_script=_EVENT_PROBE)
    seen: dict[str, Any] = {}

    def on_assisted(_stage: str) -> None:
        seen["rec"] = h.page.evaluate("window.__rec")
        seen["calls"] = h.page.evaluate("window.__calls")
        seen["value"] = _field(h.page, "inputCode")
        seen["posts"] = h.posts()

    h.on_assisted_extra = on_assisted
    recognizer = FakeRecognizer("1234", hook=lambda: h.page.evaluate("window.__reset()"))
    if stage == "cancel_query":
        server.state.booked_keys.add(_CANCEL_KEY)
    client = h.make_client(recognizer, config=_cfg(server, hitl_timeout_seconds=2.0))
    with _req() as req, client:
        result = client.book(req) if stage == "book" else client.cancel(req)
    assert seen["value"] == "1234"
    # Moving focus makes the browser itself commit the previously edited field (a native
    # ``change`` on that other field, same as the old fill()+focus() flow); anything else, and
    # any ``change`` on the captcha field, must not appear.
    events = [tuple(entry.split(":", 1)) for entry in seen["rec"]]
    types = [t for t, target in events if not (t == "change" and target != "inputCode")]
    assert "input" in types, seen["rec"]
    assert set(types) <= _ALLOWED_FILL_EVENTS, seen["rec"]
    assert [t for t, target in events if t == "change" and target == "inputCode"] == []
    assert seen["calls"] == []
    assert seen["posts"] == []
    assert result.success is False and result.failure_reason == FailureReason.TIMEOUT


_SUBMIT_ON_EVENT = """
document.addEventListener('DOMContentLoaded', () => {
  const i = document.querySelector('input[name="inputCode"]');
  if (!i || !i.form) { return; }
  i.addEventListener('change', () => { HTMLFormElement.prototype.submit.call(i.form); });
  i.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { HTMLFormElement.prototype.submit.call(i.form); }
  });
});
"""


@pytest.mark.parametrize("stage", ["book", "cancel_query"])
def test_r1_page_that_submits_on_change_or_enter_keydown_still_gets_zero_posts(
    server: FakeVghtpeServer, stage: str
) -> None:
    h = Harness(server, init_script=_SUBMIT_ON_EVENT)
    seen: dict[str, Any] = {}
    h.on_assisted_extra = lambda _s: seen.update(value=_field(h.page, "inputCode"))
    result = _run_stage(h, server, stage, hitl_timeout_seconds=2.0)
    assert seen["value"] == "1234"
    assert result.success is False and result.failure_reason == FailureReason.TIMEOUT
    assert h.posts() == []
