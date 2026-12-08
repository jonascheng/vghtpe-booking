from __future__ import annotations

import io
import logging
import threading
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from tests.fake_vghtpe_server import FakeVghtpeServer
from vghtpe_booking.browser import BookingClient, PlaywrightHitlBookingClient
from vghtpe_booking.models import (
    BookingRequest,
    BookingResult,
    FailureReason,
    PatientCredentials,
    SessionPeriod,
)
from vghtpe_booking.security import SecretRegistry, SecretValue, safe_logging_scope
from vghtpe_booking.validation import parse_birth_date
from vghtpe_booking.vghtpe_config import VghtpeConfig

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _make_request(
    visit_date: date = date(2026, 12, 20),
    doctor_name: str = "王小明",
    session: SessionPeriod = SessionPeriod.MORNING,
    web_password: str | None = "Pass1234",
) -> BookingRequest:
    return BookingRequest(
        credentials=PatientCredentials(
            national_id=SecretValue("A123456789"),
            birth_date=parse_birth_date("1990-05-20", today=date(2026, 12, 8)),
            web_password=SecretValue(web_password) if web_password is not None else None,
        ),
        department="心臟內科",
        visit_date=visit_date,
        doctor_name=doctor_name,
        session=session,
    )


class _FakeResponse:
    def __init__(self, status: int = 200) -> None:
        self.status = status


class _FakeLocator:
    def __init__(self, page: _FakePage, selector: str) -> None:
        self._page = page
        self._selector = selector

    def count(self) -> int:
        return self._page.selector_counts.get(self._selector, 0)

    def is_visible(self) -> bool:
        return self.count() > 0

    @property
    def first(self) -> _FakeLocator:
        return self

    def fill(self, value: str) -> None:
        self._page.filled[self._selector] = value

    def check(self) -> None:
        self._page.checked.append(self._selector)

    def click(self) -> None:
        self._page.clicked.append(self._selector)
        if self._page.on_click is not None:
            self._page.on_click(self._selector)


class _FakePage:
    """Minimal in-memory Playwright Page double for fast sandboxed controller tests."""

    def __init__(self, routes: dict[str, list[tuple[int, str, str]]]) -> None:
        self._routes = routes
        self.url = "about:blank"
        self._title = ""
        self._content = ""
        self.selector_counts: dict[str, int] = {}
        self.filled: dict[str, str] = {}
        self.checked: list[str] = []
        self.clicked: list[str] = []
        self.dialog_handlers: list[Any] = []
        self.closed = False
        self.on_click: Any = None
        self.on_goto: Any = None

    def set_default_timeout(self, _timeout: float) -> None:
        return

    def goto(self, url: str, wait_until: str = "domcontentloaded") -> _FakeResponse:
        del wait_until
        self.url = url
        if self.on_goto is not None:
            self.on_goto(url, self)
        queue = self._routes.get(url)
        if not queue:
            return _FakeResponse(404)
        status, title, html = queue.pop(0) if len(queue) > 1 else queue[0]
        self._title = title
        self._content = html
        self._refresh_selectors()
        return _FakeResponse(status)

    def _refresh_selectors(self) -> None:
        self.selector_counts = {}
        for name in ("pid", "pbirth_mm", "pbirth_dd", "ppwd", "inputCode"):
            marker = f'name="{name}"'
            if marker in self._content or f"name='{name}'" in self._content:
                self.selector_counts[f'input[name="{name}"]'] = 1
        if 'name="ppwd"' in self._content:
            pwd_sel = (
                'input[name="ppwd"], input[name="pwd"], '
                'input[name="password"], input[type="password"]'
            )
            self.selector_counts[pwd_sel] = 1
        if 'name="oregForm"' in self._content:
            self.selector_counts['form[name="oregForm"]'] = 1
        if 'data-cancel-token="2026122004601"' in self._content:
            self.selector_counts['button[data-cancel-token="2026122004601"]'] = 1

    def set_page_state(self, url: str, title: str, html: str) -> None:
        self.url = url
        self._title = title
        self._content = html
        self._refresh_selectors()

    def content(self) -> str:
        return self._content

    def title(self) -> str:
        return self._title

    def locator(self, selector: str) -> _FakeLocator:
        return _FakeLocator(self, selector)

    def once(self, event: str, handler: Any) -> None:
        if event == "dialog":
            self.dialog_handlers.append(handler)

    def remove_listener(self, event: str, handler: Any) -> None:
        if event == "dialog" and handler in self.dialog_handlers:
            self.dialog_handlers.remove(handler)

    def wait_for_load_state(self, state: str = "domcontentloaded") -> None:
        del state
        return

    def is_closed(self) -> bool:
        return self.closed


def test_playwright_client_implements_protocol_and_blocks_live_when_disallowed() -> None:
    cfg = VghtpeConfig(allow_live_hospital=False)
    client = PlaywrightHitlBookingClient(config=cfg)
    assert isinstance(client, BookingClient)

    with pytest.raises(RuntimeError, match="allow_live_hospital"):
        client.prewarm()


def test_fake_page_prewarm_cloudflare_and_book_page2_with_redacted_logging() -> None:
    cf_html = (FIXTURES_DIR / "cloudflare_challenge.html").read_text(encoding="utf-8")
    sect_html = (FIXTURES_DIR / "sect_list_return.html").read_text(encoding="utf-8")
    p1_html = (FIXTURES_DIR / "opd_timetable_page1.html").read_text(encoding="utf-8")
    p2_html = (FIXTURES_DIR / "opd_timetable_page2.html").read_text(encoding="utf-8")
    success_html = (FIXTURES_DIR / "booking_success.html").read_text(encoding="utf-8")

    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    routes = {
        cfg.home_url(): [(200, "Just a moment...", cf_html)],
        cfg.sect_list_url(): [(200, "科別", sect_html)],
        cfg.opd_timetable_url("046-146-246", page=1): [(200, "時段表1", p1_html)],
        cfg.opd_timetable_url("046-146-246", page=2): [(200, "時段表2", p2_html)],
    }
    page = _FakePage(routes)
    now = [0.0]
    sleeps: list[float] = []

    def fake_sleep(dt: float) -> None:
        sleeps.append(dt)
        now[0] += dt

    cf_prompts: list[str] = []
    captcha_prompts: list[str] = []

    def on_cf(stage: str, url: str) -> None:
        cf_prompts.append(f"{stage}:{url}")
        # Simulate user solving Cloudflare Managed Challenge in visible browser.
        page.set_page_state(cfg.home_url(), "臺北榮總網路掛號", "<html><body>OK</body></html>")

    def on_captcha(stage: str, url: str) -> None:
        captcha_prompts.append(f"{stage}:{url}")
        # Simulate user entering CAPTCHA and submitting oregForm.
        page.set_page_state(cfg.reg_result_url(), "掛號結果", success_html)

    req = _make_request(
        visit_date=date(2027, 1, 3),
        doctor_name="王小明",
        session=SessionPeriod.AFTERNOON,
    )
    registry = SecretRegistry()
    req.register_secrets(registry)
    log_stream = io.StringIO()
    handler = logging.StreamHandler(log_stream)

    with (
        req,
        safe_logging_scope(registry, handler=handler),
        PlaywrightHitlBookingClient(
            config=cfg,
            on_cloudflare_challenge=on_cf,
            on_captcha_required=on_captcha,
            sleep_fn=fake_sleep,
            monotonic_fn=lambda: now[0],
            browser_launcher=lambda _c: (lambda: None, page),
        ) as client,
    ):
        client.prewarm()
        result = client.book(req)

    assert len(cf_prompts) == 1
    assert len(captcha_prompts) == 1
    assert 'input[name="regKey"][value="2027010304602"]' in page.checked
    assert page.filled['input[name="pid"]'] == "A123456789"
    assert page.filled['input[name="pbirth_mm"]'] == "05"
    assert page.filled['input[name="pbirth_dd"]'] == "20"
    assert result.success is True
    assert result.queue_number == "23"
    # Verify throttling (>= 1.2s between HTTP requests)
    assert any(dt >= 1.2 for dt in sleeps)

    logs = log_stream.getvalue()
    assert "A123456789" not in logs
    assert "Pass1234" not in logs
    assert "1990-05-20" not in logs


def test_fake_page_full_slot_returns_failure_without_captcha_prompt() -> None:
    sect_html = (FIXTURES_DIR / "sect_list_return.html").read_text(encoding="utf-8")
    p1_html = (FIXTURES_DIR / "opd_timetable_page1.html").read_text(encoding="utf-8")
    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    routes = {
        cfg.home_url(): [(200, "Home", "<html><body>OK</body></html>")],
        cfg.sect_list_url(): [(200, "科別", sect_html)],
        cfg.opd_timetable_url("046-146-246", page=1): [(200, "時段表1", p1_html)],
    }
    page = _FakePage(routes)
    captcha_called = False

    def on_captcha(_s: str, _u: str) -> None:
        nonlocal captcha_called
        captcha_called = True

    req = _make_request(
        visit_date=date(2026, 12, 20),
        doctor_name="李大華",
        session=SessionPeriod.MORNING,
    )
    with (
        req,
        PlaywrightHitlBookingClient(
            config=cfg,
            on_captcha_required=on_captcha,
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, page),
        ) as client,
    ):
        result = client.book(req)

    assert not captcha_called
    assert result.success is False
    assert result.failure_reason == FailureReason.FULL


def test_fake_page_rate_limit_429_and_cancel_flow() -> None:
    qry_login = (FIXTURES_DIR / "qry_res_login.html").read_text(encoding="utf-8")
    qry_list = (FIXTURES_DIR / "qry_res_list.html").read_text(encoding="utf-8")
    cancel_ok = (FIXTURES_DIR / "cancel_success.html").read_text(encoding="utf-8")

    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    routes = {
        cfg.qry_res_url(): [
            (429, "429", "Too Many Requests"),
            (200, "查詢登入", qry_login),
        ],
    }
    page = _FakePage(routes)

    def on_captcha(_s: str, _u: str) -> None:
        page.set_page_state(cfg.qry_res_url(), "預約清單", qry_list)

    def on_click(sel: str) -> None:
        if "2026122004601" in sel:
            assert len(page.dialog_handlers) == 1
            page.set_page_state(cfg.qry_res_url(), "取消結果", cancel_ok)

    page.on_click = on_click
    req = _make_request(
        visit_date=date(2026, 12, 20),
        doctor_name="王小明",
        session=SessionPeriod.MORNING,
    )
    with (
        req,
        PlaywrightHitlBookingClient(
            config=cfg,
            on_captcha_required=on_captcha,
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, page),
        ) as client,
    ):
        cancel_res = client.cancel(
            req,
            BookingResult(
                success=True,
                visit_date=date(2026, 12, 20),
                doctor_name="王小明",
            ),
        )

    assert cancel_res.success is True


def test_fake_page_stop_event_cancels_hitl_gracefully() -> None:
    cf_html = (FIXTURES_DIR / "cloudflare_challenge.html").read_text(encoding="utf-8")
    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    page = _FakePage({cfg.home_url(): [(200, "Just a moment...", cf_html)]})
    stop_event = threading.Event()

    def abort_during_cf(_s: str, _u: str) -> None:
        stop_event.set()

    with (
        PlaywrightHitlBookingClient(
            config=cfg,
            on_cloudflare_challenge=abort_during_cf,
            stop_event=stop_event,
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, page),
        ) as client,
        pytest.raises(InterruptedError),
    ):
        client.prewarm()


def test_real_playwright_chrome_hitl_against_fake_vghtpe_server() -> None:
    """Real Playwright Chrome integration test against local FakeVghtpeServer (127.0.0.1:0)."""
    with FakeVghtpeServer() as server:
        server.state.cloudflare_active = True
        server.state.require_web_password = "Pass1234"
        cfg = VghtpeConfig(
            base_url=server.base_url,
            browser_channel="chrome",
            headless=True,
            allow_live_hospital=False,
        )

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

        req = _make_request(
            visit_date=date(2026, 12, 20),
            doctor_name="王小明",
            session=SessionPeriod.MORNING,
            web_password="Pass1234",
        )
        with (
            req,
            PlaywrightHitlBookingClient(
                config=cfg,
                on_cloudflare_challenge=on_cf,
                on_captcha_required=on_captcha,
                sleep_fn=lambda _: None,
            ) as client,
        ):
            client_holder.append(client)
            client.prewarm()
            book_res = client.book(req)
            assert book_res.success is True
            assert book_res.queue_number == "23"
            assert "2026122004601" in server.state.booked_keys

            cancel_res = client.cancel(req, book_res)
            assert cancel_res.success is True
            assert "2026122004601" not in server.state.booked_keys


def test_browser_exception_detail_redacts_birth_date_and_password_and_maps_playwright_errors() -> (
    None
):
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    page = _FakePage({})

    def raise_pw_timeout(_url: str, _page: _FakePage) -> None:
        raise PlaywrightTimeoutError("Timeout for A123456789 dob=1990-05-20 pwd=Pass1234")

    page.on_goto = raise_pw_timeout
    req = _make_request()
    with (
        req,
        PlaywrightHitlBookingClient(
            config=cfg,
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, page),
        ) as client,
    ):
        book_res = client.book(req)
        assert book_res.success is False
        assert book_res.failure_reason == FailureReason.TIMEOUT
        for secret in ("A123456789", "1990-05-20", "Pass1234"):
            assert secret not in book_res.detail

        cancel_res = client.cancel(req)
        assert cancel_res.success is False
        assert cancel_res.failure_reason == FailureReason.TIMEOUT
        for secret in ("A123456789", "1990-05-20", "Pass1234"):
            assert secret not in cancel_res.detail

    class TargetClosedError(Exception):
        pass

    def raise_target_closed(_url: str, _page: _FakePage) -> None:
        raise TargetClosedError("Target page closed with 790520 Pass1234")

    page.on_goto = raise_target_closed
    req2 = _make_request()
    with (
        req2,
        PlaywrightHitlBookingClient(
            config=cfg,
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, page),
        ) as client2,
    ):
        aborted = client2.book(req2)
        assert aborted.success is False
        assert aborted.failure_reason == FailureReason.USER_ABORTED
        assert "790520" not in aborted.detail
        assert "Pass1234" not in aborted.detail


def test_hitl_polling_retries_transient_navigating_errors_and_handles_no_reg_word_error_page() -> (
    None
):
    cf_html = (FIXTURES_DIR / "cloudflare_challenge.html").read_text(encoding="utf-8")
    sect_html = (FIXTURES_DIR / "sect_list_return.html").read_text(encoding="utf-8")
    p1_html = (FIXTURES_DIR / "opd_timetable_page1.html").read_text(encoding="utf-8")
    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    routes = {
        cfg.home_url(): [(200, "Just a moment...", cf_html)],
        cfg.sect_list_url(): [(200, "科別", sect_html)],
        cfg.opd_timetable_url("046-146-246", page=1): [(200, "時段表1", p1_html)],
    }
    page = _FakePage(routes)
    orig_content = page.content
    nav_flaps = [0]

    def flaky_content() -> str:
        nav_flaps[0] += 1
        if nav_flaps[0] in (2, 8):
            raise RuntimeError(
                "Page.content: Unable to retrieve content because page is navigating"
            )
        return orig_content()

    page.content = flaky_content  # type: ignore[method-assign]

    def on_cf(_s: str, _u: str) -> None:
        page.set_page_state(cfg.home_url(), "OK", "<html><body>OK</body></html>")

    def on_captcha(_s: str, _u: str) -> None:
        # Error page without the word "掛號" must still terminate CAPTCHA polling immediately
        page.set_page_state(
            cfg.reg_result_url(),
            "系統訊息",
            "<html><body><div>系統維護中，請稍後再試。</div></body></html>",
        )

    req = _make_request(visit_date=date(2026, 12, 20), doctor_name="王小明")
    with (
        req,
        PlaywrightHitlBookingClient(
            config=cfg,
            on_cloudflare_challenge=on_cf,
            on_captcha_required=on_captcha,
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, page),
        ) as client,
    ):
        client.prewarm()
        res = client.book(req)
        assert res.success is False
        assert res.failure_reason == FailureReason.UNKNOWN_ERROR
        assert "系統維護中" in res.detail


def test_cancel_targets_exact_row_without_falling_back_to_first_on_multiple_rows() -> None:
    qry_login = (FIXTURES_DIR / "qry_res_login.html").read_text(encoding="utf-8")
    cancel_ok = (FIXTURES_DIR / "cancel_success.html").read_text(encoding="utf-8")
    multi_html_no_data_token = """
    <html><body>
      <table class="reservation-table"><tbody>
        <tr data-reg-key="KEY_FIRST">
          <td>2026-12-20</td><td>上午</td><td>心臟內科</td><td>李大華</td><td>101</td><td>1</td>
          <td><input type="hidden" name="regKey" value="KEY_FIRST" /><button>取消掛號</button></td>
        </tr>
        <tr data-reg-key="KEY_SECOND">
          <td>2026-12-25</td><td>下午</td><td>心臟內科</td><td>王小明</td><td>105</td><td>23</td>
          <td><input type="hidden" name="regKey" value="KEY_SECOND" /><button>取消掛號</button></td>
        </tr>
      </tbody></table>
    </body></html>
    """
    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    page = _FakePage({cfg.qry_res_url(): [(200, "查詢登入", qry_login)]})

    def on_captcha(_s: str, _u: str) -> None:
        page.set_page_state(cfg.qry_res_url(), "預約清單", multi_html_no_data_token)
        # Only expose row-scoped selector for KEY_SECOND, NOT button[data-cancel-token]
        page.selector_counts['tr[data-reg-key="KEY_SECOND"] button'] = 1

    def on_click(sel: str) -> None:
        assert "KEY_SECOND" in sel
        assert "KEY_FIRST" not in sel
        page.set_page_state(cfg.qry_res_url(), "取消結果", cancel_ok)

    page.on_click = on_click
    req = _make_request(
        visit_date=date(2026, 12, 25),
        doctor_name="王小明",
        session=SessionPeriod.AFTERNOON,
    )
    with (
        req,
        PlaywrightHitlBookingClient(
            config=cfg,
            on_captcha_required=on_captcha,
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, page),
        ) as client,
    ):
        res = client.cancel(req)
        assert res.success is True
        assert page.dialog_handlers == []

    # When multiple rows exist and exact row locator cannot be found, must refuse instead of .first
    page2 = _FakePage({cfg.qry_res_url(): [(200, "查詢登入", qry_login)]})

    def on_captcha2(_s: str, _u: str) -> None:
        page2.set_page_state(cfg.qry_res_url(), "預約清單", multi_html_no_data_token)
        # No row-scoped cancel selector available!

    req2 = _make_request(
        visit_date=date(2026, 12, 25),
        doctor_name="王小明",
        session=SessionPeriod.AFTERNOON,
    )
    with (
        req2,
        PlaywrightHitlBookingClient(
            config=cfg,
            on_captcha_required=on_captcha2,
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, page2),
        ) as client2,
    ):
        res2 = client2.cancel(req2)
        assert res2.success is False
        assert page2.clicked == []


def test_browser_lifecycle_throttle_abort_rate_limit_and_error_paths() -> None:
    cf_html = (FIXTURES_DIR / "cloudflare_challenge.html").read_text(encoding="utf-8")
    sect_html = (FIXTURES_DIR / "sect_list_return.html").read_text(encoding="utf-8")
    p1_html = (FIXTURES_DIR / "opd_timetable_page1.html").read_text(encoding="utf-8")
    p2_html = (FIXTURES_DIR / "opd_timetable_page2.html").read_text(encoding="utf-8")

    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
        hitl_timeout_seconds=1.0,
    )

    with pytest.raises(ValueError, match="poll_interval_seconds"):
        PlaywrightHitlBookingClient(config=cfg, poll_interval_seconds=0)

    # 1. Re-launching after page.is_closed() cleans up old resources first
    cleaned: list[str] = []
    p_closed = _FakePage({cfg.home_url(): [(200, "Home", "<html><body>OK</body></html>")]})
    p_fresh = _FakePage({cfg.home_url(): [(200, "Home", "<html><body>OK</body></html>")]})
    pages = iter(
        [
            (lambda: cleaned.append("old"), p_closed),
            (lambda: cleaned.append("new"), p_fresh),
        ]
    )
    with PlaywrightHitlBookingClient(
        config=cfg,
        sleep_fn=lambda _: None,
        browser_launcher=lambda _c: next(pages),
    ) as client:
        client.prewarm()
        p_closed.closed = True
        client.prewarm()
        assert "old" in cleaned
    assert "new" in cleaned

    # 2. Abort during _throttle sleep must not call page.goto()
    stop_event = threading.Event()
    p_abort = _FakePage(
        {
            cfg.home_url(): [(200, "Home", "<html><body>OK</body></html>")],
            cfg.sect_list_url(): [(200, "科別", sect_html)],
        }
    )

    def sleep_and_abort(_dt: float) -> None:
        stop_event.set()

    req_abort = _make_request()
    with (
        req_abort,
        PlaywrightHitlBookingClient(
            config=cfg,
            stop_event=stop_event,
            sleep_fn=sleep_and_abort,
            monotonic_fn=lambda: 0.0,
            browser_launcher=lambda _c: (lambda: None, p_abort),
        ) as client,
    ):
        client.prewarm()
        res_abort = client.book(req_abort)
        assert res_abort.failure_reason == FailureReason.USER_ABORTED
        assert p_abort.url == cfg.home_url()

    # 3. Exhausted HTTP 429 retries -> RATE_LIMITED (prewarm raises RuntimeError)
    p_429 = _FakePage({cfg.home_url(): [(429, "429", "Too Many")] * 4})
    with (
        PlaywrightHitlBookingClient(
            config=cfg,
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, p_429),
        ) as client,
        pytest.raises(RuntimeError, match="429"),
    ):
        client.prewarm()

    # 4. Cloudflare HITL timeout -> TIMEOUT
    now = [0.0]

    def advance_sleep(dt: float) -> None:
        now[0] += dt

    p_cf = _FakePage({cfg.home_url(): [(200, "Just a moment...", cf_html)]})
    with (
        PlaywrightHitlBookingClient(
            config=cfg,
            on_cloudflare_challenge=lambda _s, _u: None,
            sleep_fn=advance_sleep,
            monotonic_fn=lambda: now[0],
            browser_launcher=lambda _c: (lambda: None, p_cf),
        ) as client,
        pytest.raises(TimeoutError),
    ):
        client.prewarm()

    # 5. Missing department / missing slot / missing reservation
    p_missing = _FakePage(
        {
            cfg.sect_list_url(): [(200, "科別", sect_html)],
            cfg.opd_timetable_url("046-146-246", page=1): [(200, "時段表1", p1_html)],
            cfg.opd_timetable_url("046-146-246", page=2): [(200, "時段表2", p2_html)],
            cfg.qry_res_url(): [
                (
                    200,
                    "查詢",
                    "<html><body><table class='reservation-table'></table></body></html>",
                )
            ],
        }
    )
    req_bad_dept = BookingRequest(
        credentials=PatientCredentials(
            national_id=SecretValue("A123456789"),
            birth_date=parse_birth_date("1990-05-20", today=date(2026, 12, 8)),
        ),
        department="不存在科別",
        visit_date=date(2026, 12, 20),
        doctor_name="王小明",
        session=SessionPeriod.MORNING,
    )
    req_bad_slot = _make_request(visit_date=date(2027, 1, 5), doctor_name="無此醫師")
    with (
        req_bad_dept,
        req_bad_slot,
        PlaywrightHitlBookingClient(
            config=cfg,
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, p_missing),
        ) as client,
    ):
        assert client.book(req_bad_dept).failure_reason == FailureReason.UNKNOWN_ERROR
        assert client.book(req_bad_slot).failure_reason == FailureReason.SLOT_NOT_FOUND
        assert client.cancel(req_bad_slot).failure_reason == FailureReason.UNKNOWN_ERROR

    # 6. Captcha HITL timeout -> TIMEOUT
    now_cap = [0.0]

    def advance_cap_sleep(dt: float) -> None:
        now_cap[0] += dt

    p_cap_timeout = _FakePage(
        {
            cfg.sect_list_url(): [(200, "科別", sect_html)],
            cfg.opd_timetable_url("046-146-246", page=1): [(200, "時段表1", p1_html)],
        }
    )
    req_cap = _make_request(visit_date=date(2026, 12, 20), doctor_name="王小明")
    with (
        req_cap,
        PlaywrightHitlBookingClient(
            config=cfg,
            on_captcha_required=lambda _s, _u: None,
            sleep_fn=advance_cap_sleep,
            monotonic_fn=lambda: now_cap[0],
            browser_launcher=lambda _c: (lambda: None, p_cap_timeout),
        ) as client,
    ):
        cap_res = client.book(req_cap)
        assert cap_res.failure_reason == FailureReason.TIMEOUT


def test_default_browser_launcher_cleans_up_on_new_page_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import playwright.sync_api as pw_sync_api

    from vghtpe_booking.browser import _default_browser_launcher

    closed_events: list[str] = []

    class _FakeContext:
        def new_page(self) -> Any:
            raise RuntimeError("new_page failed")

        def close(self) -> None:
            closed_events.append("context.close")

    class _FakeBrowser:
        def new_context(self) -> _FakeContext:
            return _FakeContext()

        def close(self) -> None:
            closed_events.append("browser.close")

    class _FakeChromium:
        def launch(self, **_kwargs: Any) -> _FakeBrowser:
            return _FakeBrowser()

    class _FakePw:
        chromium = _FakeChromium()

        def stop(self) -> None:
            closed_events.append("pw.stop")

    class _FakePwManager:
        def start(self) -> _FakePw:
            return _FakePw()

    monkeypatch.setattr(pw_sync_api, "sync_playwright", _FakePwManager)

    with pytest.raises(RuntimeError, match="new_page failed"):
        _default_browser_launcher(VghtpeConfig(headless=True))

    assert closed_events == ["context.close", "browser.close", "pw.stop"]
