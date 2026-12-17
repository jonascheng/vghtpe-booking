from __future__ import annotations

import io
import logging
import threading
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from bs4 import BeautifulSoup, Tag

from tests.fake_vghtpe_server import FakeVghtpeServer
from vghtpe_booking.browser import BookingClient, PlaywrightHitlBookingClient
from vghtpe_booking.models import (
    BookingRequest,
    BookingResult,
    FailureReason,
    PatientCredentials,
    SessionPeriod,
)
from vghtpe_booking.parser import ReservationRecord
from vghtpe_booking.security import SecretRegistry, SecretValue, safe_logging_scope
from vghtpe_booking.validation import parse_birth_date
from vghtpe_booking.vghtpe_config import VghtpeConfig, VghtpeSelectors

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
    def __init__(
        self,
        page: _FakePage,
        selector: str,
        nodes: list[Tag] | None = None,
        click_label: str | None = None,
    ) -> None:
        self._page = page
        self._selector = selector
        self._nodes = nodes
        self._click_label = click_label

    def count(self) -> int:
        if self._nodes is not None:
            return len(self._nodes)
        return self._page.selector_counts.get(self._selector, 0)

    def is_visible(self) -> bool:
        return self.count() > 0

    @property
    def first(self) -> _FakeLocator:
        if self._nodes is not None and self._nodes:
            first_node = self._nodes[0]
            label = self._click_label or f"row_btn:{first_node.get_text(' ', strip=True)}"
            return _FakeLocator(self._page, self._selector, [first_node], click_label=label)
        return self

    def nth(self, index: int) -> _FakeLocator:
        assert self._nodes is not None
        return _FakeLocator(self._page, f"{self._selector}[{index}]", [self._nodes[index]])

    def inner_text(self) -> str:
        if self._nodes:
            return self._nodes[0].get_text(" ", strip=True)
        return ""

    def locator(self, sub_selector: str) -> _FakeLocator:
        if not self._nodes:
            return _FakeLocator(self._page, sub_selector, [])
        root = self._nodes[0]
        if sub_selector == "tr":
            return _FakeLocator(self._page, sub_selector, list(root.find_all("tr")))
        matched: list[Tag] = []
        if "取消" in sub_selector:
            for el in root.find_all(["button", "input", "a"]):
                text = el.get_text(" ", strip=True)
                val = str(el.get("value", ""))
                if (
                    el.has_attr("data-cancel-token")
                    or (el.name in {"button", "a"} and "取消" in text)
                    or (el.name == "input" and "取消" in val)
                ):
                    matched.append(el)
        row_summary = root.get_text(" ", strip=True)
        return _FakeLocator(
            self._page,
            sub_selector,
            matched,
            click_label=f"row_cancel:{row_summary}",
        )

    def fill(self, value: str) -> None:
        self._page.filled[self._selector] = value

    def check(self) -> None:
        self._page.checked.append(self._selector)

    def click(self) -> None:
        target = self._click_label or self._selector
        self._page.clicked.append(target)
        if self._page.on_click is not None:
            self._page.on_click(target)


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
        soup = BeautifulSoup(self._content, "html.parser")
        cancel_count = sum(
            1
            for el in soup.find_all(["button", "input", "a"])
            if (
                el.has_attr("data-cancel-token")
                or (el.name in {"button", "a"} and "取消" in el.get_text(" ", strip=True))
                or (el.name == "input" and "取消" in str(el.get("value", "")))
            )
        )
        if cancel_count > 0:
            self.selector_counts[VghtpeSelectors().cancel_action] = cancel_count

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
        if selector == "tr":
            soup = BeautifulSoup(self._content, "html.parser")
            return _FakeLocator(self, selector, list(soup.find_all("tr")))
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


def test_fake_page_book_passes_target_hints_for_live_query_result_table() -> None:
    sect_html = (FIXTURES_DIR / "sect_list_return.html").read_text(encoding="utf-8")
    p1_html = (FIXTURES_DIR / "opd_timetable_page1.html").read_text(encoding="utf-8")
    p2_html = (FIXTURES_DIR / "opd_timetable_page2.html").read_text(encoding="utf-8")
    live_result_html = """
    <html><body>
      <nav><a href="home.do">掛號首頁</a><a href="leave.do">醫師請假公告</a></nav>
      <div>病歷號：****0000 姓名：王**</div>
      <div>代碼：OK00</div>
      <h3>掛號紀錄查詢結果</h3>
      <table>
        <tr>
          <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
          <th>診間</th><th>醫師</th><th>序號</th><th>位置</th><th>狀態</th><th>操作</th>
        </tr>
        <tr>
          <td>2027-01-03</td><td>日</td><td>心臟內科</td><td>下午</td>
          <td>208</td><td>王小明</td><td>088</td><td>第二門診</td><td>已掛號</td><td>取消</td>
        </tr>
        <tr>
          <td>2027-01-10</td><td>日</td><td>骨科部</td><td>上午</td>
          <td>101</td><td>陳醫師</td><td>099</td><td>第一門診</td><td>已掛號</td><td>取消</td>
        </tr>
      </table>
      <div>一般門診預約掛號結果及注意事項：未到診三次將暫停預約掛號權限。</div>
    </body></html>
    """
    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    routes = {
        cfg.home_url(): [(200, "Home", "<html><body>OK</body></html>")],
        cfg.sect_list_url(): [(200, "Sect", sect_html)],
        cfg.opd_timetable_url("046-146-246", page=1): [(200, "P1", p1_html)],
        cfg.opd_timetable_url("046-146-246", page=2): [(200, "P2", p2_html)],
    }
    page = _FakePage(routes)

    def on_captcha(_stage: str, _url: str) -> None:
        page.set_page_state(
            f"{cfg.normalized_base_url}/queryResultReturn.do",
            "結果",
            live_result_html,
        )

    req = _make_request(
        visit_date=date(2027, 1, 3),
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
        result = client.book(req)

    assert result.success is True
    assert result.visit_date == date(2027, 1, 3)
    assert result.doctor_name == "王小明"
    assert result.queue_number == "088"
    assert result.room_number == "208"


def test_fake_page_cancel_in_place_on_live_query_result_without_qry_res() -> None:
    live_result_html = """
    <html><body>
      <div>病歷號：****0000 姓名：王**</div>
      <div>代碼：OK00</div>
      <h3>掛號紀錄查詢結果</h3>
      <table class="record-table">
        <tr>
          <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
          <th>診間</th><th>醫師</th><th>序號</th><th>位置</th><th>狀態</th><th>取消/再次掛號</th>
        </tr>
        <tr>
          <td>2026-12-15</td><td>二</td><td>一般內科</td><td>上午</td>
          <td>105</td><td>周醫師</td><td>040</td><td>第一門診</td>
          <td>已取消</td><td><button type="button">再次掛號</button></td>
        </tr>
        <tr>
          <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
          <td>208</td><td>陳醫師</td><td>089</td><td>第一門診</td>
          <td>已掛號</td><td><button type="button">取消掛號</button></td>
        </tr>
      </table>
    </body></html>
    """
    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    page = _FakePage({})
    page.set_page_state(f"{cfg.normalized_base_url}/queryResultReturn.do", "結果", live_result_html)

    visited_urls: list[str] = []
    page.on_goto = lambda url, _p: visited_urls.append(url)

    def on_click(target: str) -> None:
        assert "089" in target
        assert "陳醫師" in target
        assert "已取消" not in target
        page.set_page_state(
            f"{cfg.normalized_base_url}/queryResultReturn.do",
            "取消成功",
            "<html><body><div>代碼：OK00</div><p>取消掛號成功。</p></body></html>",
        )

    page.on_click = on_click
    req = _make_request(
        visit_date=date(2027, 1, 4),
        doctor_name="陳醫師",
        session=SessionPeriod.AFTERNOON,
    )
    booking_res = BookingResult(
        success=True,
        queue_number="089",
        room_number="208",
        visit_date=date(2027, 1, 4),
        session=SessionPeriod.AFTERNOON,
        doctor_name="陳醫師",
        department="心臟內科",
    )

    with (
        req,
        PlaywrightHitlBookingClient(
            config=cfg,
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, page),
        ) as client,
    ):
        cancel_res = client.cancel(req, booking_res)

    assert cancel_res.success is True
    assert visited_urls == []
    assert 'input[name="pid"]' not in page.filled
    assert len(page.clicked) == 1


def test_fake_page_cancel_falls_back_to_qry_res_when_current_page_not_result_table() -> None:
    success_html = (FIXTURES_DIR / "booking_success.html").read_text(encoding="utf-8")
    qry_login = (FIXTURES_DIR / "qry_res_login.html").read_text(encoding="utf-8")
    qry_list = (FIXTURES_DIR / "qry_res_list.html").read_text(encoding="utf-8")
    cancel_ok = (FIXTURES_DIR / "cancel_success.html").read_text(encoding="utf-8")
    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    routes = {
        cfg.qry_res_url(): [(200, "查詢", qry_login)],
    }
    page = _FakePage(routes)
    page.set_page_state(cfg.reg_result_url(), "掛號成功", success_html)

    visited_urls: list[str] = []
    page.on_goto = lambda url, _p: visited_urls.append(url)
    page.on_click = lambda _sel: page.set_page_state(cfg.qry_res_url(), "取消成功", cancel_ok)

    req = _make_request(
        visit_date=date(2026, 12, 20),
        doctor_name="王小明",
        session=SessionPeriod.MORNING,
    )
    with (
        req,
        PlaywrightHitlBookingClient(
            config=cfg,
            on_captcha_required=lambda _s, _u: page.set_page_state(
                cfg.qry_res_url(), "預約紀錄", qry_list
            ),
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, page),
        ) as client,
    ):
        cancel_res = client.cancel(req)

    assert cancel_res.success is True
    assert visited_urls == [cfg.qry_res_url()]
    assert page.filled['input[name="pid"]'] == "A123456789"


def test_fake_page_find_cancel_locator_returns_none_when_active_rows_ambiguous() -> None:
    ambiguous_html = """
    <html><body>
      <table>
        <tr>
          <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
          <th>診間</th><th>醫師</th><th>序號</th><th>位置</th><th>狀態</th><th>取消/再次掛號</th>
        </tr>
        <tr>
          <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
          <td>208</td><td>陳醫師</td><td>089</td><td>第一門診</td>
          <td>已掛號</td><td><button type="button">取消掛號</button></td>
        </tr>
        <tr>
          <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
          <td>208</td><td>陳醫師</td><td>089</td><td>第一門診</td>
          <td>已掛號</td><td><button type="button">取消掛號</button></td>
        </tr>
      </table>
    </body></html>
    """
    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    page = _FakePage({})
    page.set_page_state(f"{cfg.normalized_base_url}/queryResultReturn.do", "結果", ambiguous_html)
    matched = ReservationRecord(
        visit_date=date(2027, 1, 4),
        session=SessionPeriod.AFTERNOON,
        department="心臟內科",
        doctor_name="陳醫師",
        room_number="208",
        queue_number="089",
    )
    client = PlaywrightHitlBookingClient(config=cfg, sleep_fn=lambda _: None)
    assert client._find_cancel_locator(page, matched, total_reservations=2) is None
    # Even if a global cancel_action exists and total_reservations == 1, ambiguous rows must
    # return None rather than guessing the first button.
    page.selector_counts[cfg.selectors.cancel_action] = 2
    assert client._find_cancel_locator(page, matched, total_reservations=1) is None


def test_find_cancel_locator_ignores_sidebar_cancel_link_when_single_row_has_no_button() -> None:
    html = """
    <html><body>
      <nav>
        <a href="home.do">掛號首頁</a>
        <a href="qryRes.do">查詢及取消掛號</a>
      </nav>
      <table>
        <tr>
          <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
          <th>診間</th><th>醫師</th><th>序號</th><th>位置</th><th>狀態</th><th>取消/再次掛號</th>
        </tr>
        <tr>
          <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
          <td>208</td><td>陳醫師</td><td>089</td><td>第一門診</td>
          <td>已掛號</td><td>已逾取消期限</td>
        </tr>
      </table>
    </body></html>
    """
    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    page = _FakePage({})
    page.set_page_state(f"{cfg.normalized_base_url}/queryResultReturn.do", "結果", html)
    matched = ReservationRecord(
        visit_date=date(2027, 1, 4),
        session=SessionPeriod.AFTERNOON,
        department="心臟內科",
        doctor_name="陳醫師",
        room_number="208",
        queue_number="089",
    )
    client = PlaywrightHitlBookingClient(config=cfg, sleep_fn=lambda _: None)
    assert client._find_cancel_locator(page, matched, total_reservations=1) is None

    # Verify cancel() falls back to qryRes.do rather than clicking the sidebar link
    qry_login = (FIXTURES_DIR / "qry_res_login.html").read_text(encoding="utf-8")
    qry_list = (FIXTURES_DIR / "qry_res_list.html").read_text(encoding="utf-8")
    cancel_ok = (FIXTURES_DIR / "cancel_success.html").read_text(encoding="utf-8")
    page2 = _FakePage({cfg.qry_res_url(): [(200, "查詢", qry_login)]})
    page2.set_page_state(f"{cfg.normalized_base_url}/queryResultReturn.do", "結果", html)
    visited_urls: list[str] = []
    page2.on_goto = lambda url, _p: visited_urls.append(url)
    page2.on_click = lambda _sel: page2.set_page_state(cfg.qry_res_url(), "取消成功", cancel_ok)

    req = _make_request(
        visit_date=date(2026, 12, 20),
        doctor_name="王小明",
        session=SessionPeriod.MORNING,
    )
    with (
        req,
        PlaywrightHitlBookingClient(
            config=cfg,
            on_captcha_required=lambda _s, _u: page2.set_page_state(
                cfg.qry_res_url(), "預約紀錄", qry_list
            ),
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, page2),
        ) as client2,
    ):
        res = client2.cancel(
            req,
            BookingResult(
                success=True,
                visit_date=date(2027, 1, 4),
                doctor_name="陳醫師",
                session=SessionPeriod.AFTERNOON,
                queue_number="089",
            ),
        )
    assert visited_urls == [cfg.qry_res_url()]
    assert res.success is False
    assert "查無符合" in res.detail


def test_fake_page_cancel_passes_target_hints_and_populates_cancel_result() -> None:
    before_cancel_html = """
    <html><body>
      <div>代碼：OK00</div>
      <h3>掛號紀錄查詢結果</h3>
      <table class="record-table">
        <tr>
          <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
          <th>診間</th><th>醫師</th><th>序號</th><th>位置</th><th>狀態</th><th>取消/再次掛號</th>
        </tr>
        <tr>
          <td>2026-12-15</td><td>二</td><td>一般內科</td><td>上午</td>
          <td>105</td><td>周醫師</td><td>040</td><td>第一門診</td>
          <td>已掛號</td><td><button type="button">取消掛號</button></td>
        </tr>
        <tr>
          <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
          <td>208</td><td>陳醫師</td><td>089</td><td>第二門診</td>
          <td>已取消</td><td><button type="button">再次掛號</button></td>
        </tr>
      </table>
    </body></html>
    """
    after_cancel_html = """
    <html><body>
      <div>病歷號： 姓名：</div>
      <div>代碼：OK00</div>
      <p>取消掛號成功。</p>
      <h3>掛號紀錄查詢結果</h3>
      <table class="record-table">
        <tr>
          <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
          <th>診間</th><th>醫師</th><th>序號</th><th>位置</th><th>狀態</th><th>取消/再次掛號</th>
        </tr>
        <tr>
          <td>2026-12-15</td><td>二</td><td>一般內科</td><td>上午</td>
          <td>105</td><td>周醫師</td><td>040</td><td>第一門診</td>
          <td>已取消</td><td><button type="button">再次掛號</button></td>
        </tr>
        <tr>
          <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
          <td>208</td><td>陳醫師</td><td>089</td><td>第二門診</td>
          <td>已取消</td><td><button type="button">再次掛號</button></td>
        </tr>
      </table>
    </body></html>
    """
    cfg = VghtpeConfig(
        base_url="http://127.0.0.1:9999/reg",
        headless=True,
        allow_live_hospital=False,
    )
    page = _FakePage({})
    page.set_page_state(
        f"{cfg.normalized_base_url}/queryResultReturn.do",
        "結果",
        before_cancel_html,
    )
    page.on_click = lambda _target: page.set_page_state(
        f"{cfg.normalized_base_url}/queryResultReturn.do",
        "取消結果",
        after_cancel_html,
    )

    req = _make_request(
        visit_date=date(2026, 12, 15),
        doctor_name="周醫師",
        session=SessionPeriod.MORNING,
    )
    booking_res = BookingResult(
        success=True,
        queue_number="040",
        room_number="105",
        visit_date=date(2026, 12, 15),
        session=SessionPeriod.MORNING,
        doctor_name="周醫師",
        department="一般內科",
        location="第一門診",
    )
    with (
        req,
        PlaywrightHitlBookingClient(
            config=cfg,
            sleep_fn=lambda _: None,
            browser_launcher=lambda _c: (lambda: None, page),
        ) as client,
    ):
        cancel_res = client.cancel(req, booking_res)

    assert cancel_res.success is True
    assert cancel_res.status_code == "OK00"
    assert cancel_res.visit_date == date(2026, 12, 15)
    assert cancel_res.session == SessionPeriod.MORNING
    assert cancel_res.department == "一般內科"
    assert cancel_res.doctor_name == "周醫師"
    assert cancel_res.room_number == "105"
    assert cancel_res.queue_number == "040"
    assert cancel_res.location == "第一門診"
    assert len(cancel_res.records) == 2
