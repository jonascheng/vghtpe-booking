"""BookingClient Protocol and Playwright visible-browser HITL implementation."""

from __future__ import annotations

import contextlib
import logging
import math
import re
import threading
import time
from collections.abc import Callable
from datetime import date
from types import TracebackType
from typing import Any, Protocol, runtime_checkable

from vghtpe_booking.captcha_assist import (
    ASSIST_FAILED_FORMAT,
    ASSISTED_FORMAT,
    REASON_FIELD_NOT_EMPTY,
    REASON_NO_IMAGE,
    REASON_SERVICE_ERROR,
    CaptchaAssistError,
    CaptchaRecognizer,
    normalize_captcha_text,
)
from vghtpe_booking.models import (
    BookingRequest,
    BookingResult,
    CancelResult,
    FailureReason,
    SessionPeriod,
)
from vghtpe_booking.parser import (
    ClinicSlotStatus,
    ReservationRecord,
    has_image_captcha,
    is_cloudflare_challenge,
    match_clinic_slot,
    match_reservation,
    parse_booking_result,
    parse_cancel_result,
    parse_department_list,
    parse_reservations,
    parse_timetable,
    resolve_department,
)
from vghtpe_booking.security import mask_sensitive_text
from vghtpe_booking.vghtpe_config import VghtpeConfig

HitlCallback = Callable[[str, str], None]
StatusCallback = Callable[[str], None]
AssistFailedCallback = Callable[[str], None]
BrowserLauncher = Callable[[VghtpeConfig], tuple[Callable[[], None], Any]]

_MAX_RATE_LIMIT_RETRIES = 2

_SLOT_STATUS_TO_FAILURE: dict[ClinicSlotStatus, FailureReason] = {
    ClinicSlotStatus.FULL: FailureReason.FULL,
    ClinicSlotStatus.FULL_CLOSED: FailureReason.CLOSED_OR_LEAVE,
    ClinicSlotStatus.CANCELLED: FailureReason.CLOSED_OR_LEAVE,
    ClinicSlotStatus.ON_LEAVE: FailureReason.CLOSED_OR_LEAVE,
    ClinicSlotStatus.PAST_CUTOFF: FailureReason.PAST_CUTOFF,
}


_FILL_FORM_JS = """
({url, src, code, inputSel, imgSel}) => {
  const input = document.querySelector(inputSel);
  const img = document.querySelector(imgSel);
  if (location.href !== url || !input || !img || img.getAttribute('src') !== src) {
    return 'discard';
  }
  if (input.value !== '') {
    return 'not-empty';
  }
  input.value = code;
  input.dispatchEvent(new Event('input', {bubbles: true}));
  input.focus();
  input.select();
  return 'filled';
}
"""

_ASSIST_FILLED = object()
_ASSIST_DISCARDED = object()


class _AbortEvent(threading.Event):
    """Event handed to the recognizer; ``is_set`` also notices a closed page.

    The recognizer polls it from the thread that called ``recognize`` (the Playwright thread),
    so touching the page here is safe. A short ``wait_for_timeout`` lets Playwright deliver the
    page-closed event; a closed page counts as "abort now" within the recognizer's poll tick.
    """

    def __init__(self, stop_event: threading.Event, page: Any) -> None:
        super().__init__()
        self._stop = stop_event
        self._page = page

    def is_set(self) -> bool:
        if self._stop.is_set() or super().is_set():
            return True
        try:
            self._page.wait_for_timeout(1)
            closed = bool(self._page.is_closed())
        except Exception as exc:
            closed = _is_target_closed_error(exc) or self._page_is_closed()
        if closed:
            self.set()
        return super().is_set()

    def _page_is_closed(self) -> bool:
        try:
            return bool(self._page.is_closed())
        except Exception:
            return False

    def wait(self, timeout: float | None = None) -> bool:
        """Poll ``is_set`` so a waiting caller also notices a stop or a closed page."""
        deadline = None if timeout is None else time.monotonic() + timeout
        while not self.is_set():
            if deadline is not None and time.monotonic() >= deadline:
                return False
            time.sleep(0.02)
        return True


class _RateLimitedError(RuntimeError):
    """Raised when HTTP 429 persists beyond configured retries."""


class _BrowserClosedError(RuntimeError):
    """Raised when the visible browser window is closed mid-operation."""


@runtime_checkable
class BookingClient(Protocol):
    """Protocol abstracting VGHTPE booking and cancellation operations."""

    def prewarm(self) -> None:
        """Open browser and complete any initial Cloudflare challenge prior to rush hour."""
        ...

    def book(self, request: BookingRequest) -> BookingResult:
        """Execute outpatient return-visit booking flow for the requested slot."""
        ...

    def cancel(
        self,
        request: BookingRequest,
        booking_result: BookingResult | None = None,
    ) -> CancelResult:
        """Query and cancel an existing booking via qryRes.do."""
        ...

    def close(self) -> None:
        """Release browser and Playwright resources."""
        ...


def _is_playwright_timeout(exc: BaseException) -> bool:
    if isinstance(exc, TimeoutError):
        return True
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

        if isinstance(exc, PlaywrightTimeoutError):
            return True
    except ImportError:
        pass
    return type(exc).__name__ == "TimeoutError"


def _is_target_closed_error(exc: BaseException) -> bool:
    if isinstance(exc, _BrowserClosedError):
        return True
    name = type(exc).__name__
    msg = str(exc).lower()
    return name == "TargetClosedError" or "target page, context or browser has been closed" in msg


def _is_transient_nav_error(exc: BaseException) -> bool:
    msg = str(exc).lower()
    return any(
        marker in msg
        for marker in (
            "navigating",
            "execution context was destroyed",
            "cannot find context",
        )
    )


def _classify_exception(exc: BaseException) -> FailureReason:
    if isinstance(exc, _RateLimitedError):
        return FailureReason.RATE_LIMITED
    if _is_playwright_timeout(exc):
        return FailureReason.TIMEOUT
    if isinstance(exc, (InterruptedError, KeyboardInterrupt)) or _is_target_closed_error(exc):
        return FailureReason.USER_ABORTED
    return FailureReason.UNKNOWN_ERROR


def _default_cloudflare_prompt(stage: str, url: str) -> None:
    print(f"[人機協作] 偵測到 Cloudflare 驗證（{stage}），請於開啟的瀏覽器手動完成驗證：{url}")


def _default_captcha_prompt(stage: str, url: str) -> None:
    print(f"[人機協作] 請於開啟的瀏覽器手動輸入圖形驗證碼並送出（{stage}）：{url}")


def _default_captcha_assisted_prompt(stage: str, url: str) -> None:
    print(ASSISTED_FORMAT.format(stage=stage, url=url))


def _default_captcha_assist_failed(reason: str) -> None:
    print(ASSIST_FAILED_FORMAT.format(reason=reason))


def _default_browser_launcher(config: VghtpeConfig) -> tuple[Callable[[], None], Any]:
    """Launch a normal visible (or configured) Playwright browser without stealth hacks."""
    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    browser: Any = None
    context: Any = None
    try:
        launch_kwargs: dict[str, Any] = {"headless": config.headless}
        if config.browser_channel:
            launch_kwargs["channel"] = config.browser_channel
        browser = pw.chromium.launch(**launch_kwargs)
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(config.navigation_timeout_ms)
    except Exception:
        for res in (context, browser):
            if res is not None:
                with contextlib.suppress(Exception):
                    res.close()
        with contextlib.suppress(Exception):
            pw.stop()
        raise

    def _cleanup() -> None:
        for closer in (context.close, browser.close, pw.stop):
            with contextlib.suppress(Exception):
                closer()

    return _cleanup, page


def _format_date_variants(visit_date: date) -> tuple[str, ...]:
    variants = [
        f"{visit_date.year:04d}-{visit_date.month:02d}-{visit_date.day:02d}",
        f"{visit_date.year:04d}/{visit_date.month:02d}/{visit_date.day:02d}",
        f"{visit_date.year:04d}{visit_date.month:02d}{visit_date.day:02d}",
        f"{visit_date.year:04d}-{visit_date.month}-{visit_date.day}",
        f"{visit_date.year:04d}/{visit_date.month}/{visit_date.day}",
    ]
    roc_year = visit_date.year - 1911
    if roc_year >= 1:
        variants.extend(
            [
                f"{roc_year:03d}-{visit_date.month:02d}-{visit_date.day:02d}",
                f"{roc_year:03d}/{visit_date.month:02d}/{visit_date.day:02d}",
                f"{roc_year}-{visit_date.month:02d}-{visit_date.day:02d}",
                f"{roc_year}/{visit_date.month:02d}/{visit_date.day:02d}",
                f"{roc_year}-{visit_date.month}-{visit_date.day}",
                f"{roc_year}/{visit_date.month}/{visit_date.day}",
            ]
        )
    return tuple(dict.fromkeys(variants))


class PlaywrightHitlBookingClient:
    """Playwright-backed VGHTPE HITL booking engine (never solves/bypasses challenges)."""

    def __init__(
        self,
        config: VghtpeConfig | None = None,
        *,
        on_cloudflare_challenge: HitlCallback | None = None,
        on_captcha_required: HitlCallback | None = None,
        on_status: StatusCallback | None = None,
        captcha_recognizer: CaptchaRecognizer | None = None,
        on_captcha_assisted: HitlCallback | None = None,
        on_captcha_assist_failed: AssistFailedCallback | None = None,
        stop_event: threading.Event | None = None,
        sleep_fn: Callable[[float], None] | None = None,
        monotonic_fn: Callable[[], float] = time.monotonic,
        poll_interval_seconds: float = 0.25,
        browser_launcher: BrowserLauncher | None = None,
    ) -> None:
        if not math.isfinite(poll_interval_seconds) or poll_interval_seconds <= 0:
            raise ValueError("poll_interval_seconds must be a finite positive number.")
        self._config = config if config is not None else VghtpeConfig()
        self._on_cf = on_cloudflare_challenge or _default_cloudflare_prompt
        self._on_captcha = on_captcha_required or _default_captcha_prompt
        self._on_status = on_status
        self._recognizer = captcha_recognizer
        self._on_assisted = on_captcha_assisted or _default_captcha_assisted_prompt
        self._on_assist_failed = on_captcha_assist_failed or _default_captcha_assist_failed
        self._stop_event = stop_event if stop_event is not None else threading.Event()
        self._sleep_fn = sleep_fn if sleep_fn is not None else self._default_sleep
        self._monotonic = monotonic_fn
        self._poll_interval = poll_interval_seconds
        self._launcher = browser_launcher or _default_browser_launcher

        self._logger = logging.getLogger("vghtpe_booking.browser")
        self._cleanup: Callable[[], None] | None = None
        self._page: Any | None = None
        self._last_request_at: float | None = None

    @property
    def page(self) -> Any | None:
        return self._page

    def _default_sleep(self, seconds: float) -> None:
        if seconds > 0:
            self._stop_event.wait(timeout=seconds)

    def _check_aborted(self) -> None:
        if self._stop_event.is_set():
            raise InterruptedError("操作已由使用者中斷。")
        if self._page is not None and self._page.is_closed():
            raise _BrowserClosedError("瀏覽器視窗已被手動關閉。")

    def _assert_url_allowed(self) -> None:
        if not self._config.allow_live_hospital and self._config.is_live_hospital_url():
            raise RuntimeError("Live VGHTPE hospital URL blocked when allow_live_hospital=False.")

    def _ensure_page(self) -> Any:
        self._assert_url_allowed()
        if self._stop_event.is_set():
            raise InterruptedError("操作已由使用者中斷。")
        if self._page is not None and self._page.is_closed():
            self._close_browser()
        if self._page is None:
            self._cleanup, self._page = self._launcher(self._config)
        return self._page

    def _throttle(self) -> None:
        if self._last_request_at is not None:
            elapsed = self._monotonic() - self._last_request_at
            remaining = self._config.min_request_interval_seconds - elapsed
            if remaining > 0:
                self._sleep_fn(remaining)
        self._last_request_at = self._monotonic()

    def _goto(self, url: str) -> Any:
        page = self._ensure_page()
        for attempt in range(_MAX_RATE_LIMIT_RETRIES + 1):
            self._check_aborted()
            self._throttle()
            self._check_aborted()
            response = page.goto(url, wait_until="domcontentloaded")
            status = getattr(response, "status", 200) if response is not None else 200
            if status != 429:
                return response
            self._logger.warning("HTTP 429 received during navigation (attempt=%d)", attempt + 1)
            if attempt >= _MAX_RATE_LIMIT_RETRIES:
                raise _RateLimitedError("網站暫時限制請求頻率（HTTP 429），請稍後再試。")
            self._sleep_fn(max(self._config.min_request_interval_seconds * 2.0, 2.5))
        return None

    def _poll_until(
        self,
        condition: Callable[[], bool],
        timeout_message: str,
    ) -> None:
        deadline = self._monotonic() + self._config.hitl_timeout_seconds
        while True:
            self._check_aborted()
            try:
                if condition():
                    return
            except Exception as exc:
                if not _is_transient_nav_error(exc):
                    raise
            if self._monotonic() >= deadline:
                raise TimeoutError(timeout_message)
            self._sleep_fn(self._poll_interval)

    def _read_page_content(self, page: Any) -> str:
        return self._call_resilient_nav(page.content)

    def _read_page_title(self, page: Any) -> str:
        return self._call_resilient_nav(page.title)

    def _call_resilient_nav(self, fn: Callable[[], str], max_attempts: int = 5) -> str:
        for attempt in range(max_attempts):
            self._check_aborted()
            try:
                return fn()
            except Exception as exc:
                if not _is_transient_nav_error(exc) or attempt >= max_attempts - 1:
                    raise
                self._sleep_fn(self._poll_interval)
        return fn()

    def _wait_through_cloudflare(self, stage: str, page: Any) -> None:
        if not is_cloudflare_challenge(self._read_page_content(page), self._read_page_title(page)):
            return
        self._logger.info("Cloudflare challenge detected at stage=%s", stage)
        self._on_cf(stage, page.url)
        self._poll_until(
            lambda: not is_cloudflare_challenge(
                self._read_page_content(page),
                self._read_page_title(page),
            ),
            "等待使用者完成 Cloudflare 驗證逾時。",
        )

    def _fill_patient_fields(self, page: Any, request: BookingRequest) -> None:
        sel = self._config.selectors
        page.locator(sel.pid_input).fill(request.credentials.national_id.reveal())
        page.locator(sel.pbirth_mm_input).fill(request.credentials.birth_date.pbirth_mm)
        page.locator(sel.pbirth_dd_input).fill(request.credentials.birth_date.pbirth_dd)

        year_loc = page.locator(sel.birth_year_input)
        if year_loc.count() > 0 and year_loc.first.is_visible():
            year_loc.first.fill(str(request.credentials.birth_date.as_date().year))

        if request.credentials.web_password is not None:
            pwd_loc = page.locator(sel.web_password_input)
            if pwd_loc.count() > 0 and pwd_loc.first.is_visible():
                pwd_loc.first.fill(request.credentials.web_password.reveal())

        self._logger.info("Filled non-captcha patient form fields")

    def _wait_for_captcha_submission(
        self,
        stage: str,
        page: Any,
        done_predicate: Callable[[str, str], bool],
    ) -> None:
        html = self._read_page_content(page)
        if not has_image_captcha(html, self._config.selectors):
            self._throttle()
            self._check_aborted()
            page.locator(self._config.selectors.submit_button).click()
            page.wait_for_load_state("domcontentloaded")
            return

        self._logger.info("Image CAPTCHA detected at stage=%s; waiting for manual submit", stage)
        self._announce_captcha(stage, page)
        self._poll_until(
            lambda: done_predicate(page.url, self._read_page_content(page)),
            "等待使用者輸入圖形驗證碼並送出逾時。",
        )
        page.wait_for_load_state("domcontentloaded")

    def _announce_captcha(self, stage: str, page: Any) -> None:
        """Try one fill-only captcha assist, then tell the user what to do next."""
        if self._recognizer is None:
            self._on_captcha(stage, page.url)
            return
        outcome = self._assist_captcha(page)
        if outcome is _ASSIST_FILLED:
            self._on_assisted(stage, page.url)
        elif outcome is _ASSIST_DISCARDED:
            return
        else:
            self._on_assist_failed(str(outcome))
            self._on_captcha(stage, page.url)

    def _assist_captcha(self, page: Any) -> object:
        """Return _ASSIST_FILLED, _ASSIST_DISCARDED, or a fixed failure reason string.

        Fill-only: this never clicks, presses Enter, or submits.
        """
        recognizer = self._recognizer
        assert recognizer is not None
        sel = self._config.selectors
        budget = self._config.captcha_assist_timeout_seconds
        deadline = self._monotonic() + budget
        self._check_aborted()
        try:
            image = page.locator(sel.captcha_img).first
            shot_url = page.url
            shot_src = image.get_attribute("src", timeout=1000.0)
            png = image.screenshot(type="png", timeout=min(budget, 1.0) * 1000.0)
        except Exception as exc:
            if _is_target_closed_error(exc):
                raise
            return REASON_NO_IMAGE
        if not isinstance(png, bytes) or not png:
            return REASON_NO_IMAGE
        abort = _AbortEvent(self._stop_event, page)
        try:
            raw = recognizer.recognize(png, max(deadline - self._monotonic(), 0.0), abort)
            code = normalize_captcha_text(raw)
        except InterruptedError:
            recognizer.close()
            self._check_aborted()  # a closed page is classified like base does
            raise
        except CaptchaAssistError as exc:
            return exc.reason
        except Exception:
            return REASON_SERVICE_ERROR
        self._check_aborted()
        try:
            # One in-page step: compare, check empty, fill, focus, select. Nothing is submitted.
            verdict = page.evaluate(
                _FILL_FORM_JS,
                {
                    "url": shot_url,
                    "src": shot_src,
                    "code": code,
                    "inputSel": sel.input_code,
                    "imgSel": sel.captcha_img,
                },
            )
        except Exception as exc:
            if _is_target_closed_error(exc):
                raise
            return _ASSIST_DISCARDED
        if verdict == "not-empty":
            return REASON_FIELD_NOT_EMPTY
        if verdict != "filled":
            return _ASSIST_DISCARDED
        return _ASSIST_FILLED

    def _find_cancel_locator(
        self,
        page: Any,
        matched: ReservationRecord,
        total_reservations: int,
    ) -> Any | None:
        token = matched.cancel_token
        if token:
            candidate_selectors = (
                f'button[data-cancel-token="{token}"]',
                f'input[data-cancel-token="{token}"]',
                f'tr[data-reg-key="{token}"] button',
                f'tr[data-reg-key="{token}"] input[type="submit"]',
                f'tr:has(input[name="regKey"][value="{token}"]) button',
                f'tr:has(input[name="regKey"][value="{token}"]) input[type="submit"]',
            )
            for selector in candidate_selectors:
                loc = page.locator(selector)
                if loc.count() > 0:
                    return loc.first
        rows = page.locator("tr")
        row_count = rows.count()
        if not token and row_count > 0:
            date_variants = _format_date_variants(matched.visit_date)
            doctor = matched.doctor_name.strip()
            queue_num = matched.queue_number.strip()
            queue_re = (
                re.compile(rf"(?<![0-9A-Za-z/-]){re.escape(queue_num)}(?![0-9A-Za-z/-])")
                if queue_num
                else None
            )
            matching_buttons: list[Any] = []
            for idx in range(row_count):
                row_loc = rows.nth(idx)
                if row_loc.locator("tr").count() > 0:
                    continue
                raw_text = row_loc.inner_text() if hasattr(row_loc, "inner_text") else ""
                row_text = re.sub(r"\s+", " ", raw_text).strip()
                if "已取消" in row_text:
                    continue
                if not any(dv in row_text for dv in date_variants):
                    continue
                if doctor and doctor not in row_text:
                    continue
                if queue_re is not None and not queue_re.search(row_text):
                    continue
                btn = row_loc.locator(self._config.selectors.cancel_action)
                btn_count = btn.count()
                if btn_count > 1:
                    return None
                if btn_count == 1:
                    matching_buttons.append(btn.first)
            if len(matching_buttons) == 1:
                return matching_buttons[0]
            return None

        # Only fall back to page-wide cancel_action when no <tr> table rows exist (unit doubles),
        # preventing accidental clicks on sidebar navigation links like "查詢及取消掛號".
        if row_count == 0 and total_reservations == 1:
            loc = page.locator(self._config.selectors.cancel_action)
            if loc.count() == 1:
                return loc.first
        return None

    def _click_cancel_and_parse(
        self,
        page: Any,
        cancel_loc: Any,
        secrets: list[str],
        *,
        target_visit_date: date | None = None,
        target_doctor_name: str | None = None,
        target_session: SessionPeriod | None = None,
        target_queue_number: str | None = None,
    ) -> CancelResult:
        def _accept_dialog(dialog: Any) -> None:
            dialog.accept()

        self._throttle()
        self._check_aborted()
        page.once("dialog", _accept_dialog)
        try:
            cancel_loc.click()
            page.wait_for_load_state("domcontentloaded")
        finally:
            if hasattr(page, "remove_listener"):
                with contextlib.suppress(Exception):
                    page.remove_listener("dialog", _accept_dialog)

        return parse_cancel_result(
            self._read_page_content(page),
            secrets=secrets,
            target_visit_date=target_visit_date,
            target_doctor_name=target_doctor_name,
            target_session=target_session,
            target_queue_number=target_queue_number,
        )

    def _click_matched_cancel_and_parse(
        self,
        page: Any,
        cancel_loc: Any,
        matched: ReservationRecord,
        secrets: list[str],
        *,
        fallback_doctor: str,
        fallback_session: SessionPeriod,
        fallback_queue: str | None,
    ) -> CancelResult:
        return self._click_cancel_and_parse(
            page,
            cancel_loc,
            secrets,
            target_visit_date=matched.visit_date,
            target_doctor_name=matched.doctor_name or fallback_doctor,
            target_session=(
                matched.session if matched.session != SessionPeriod.ANY else fallback_session
            ),
            target_queue_number=matched.queue_number or fallback_queue,
        )

    def prewarm(self) -> None:
        """Open home.do and pause for manual Cloudflare completion if challenged."""
        if self._recognizer is not None:
            self._recognizer.start()
        try:
            page = self._ensure_page()
            if self._on_status is not None:
                self._on_status("正在預熱瀏覽器並開啟臺北榮總掛號首頁...")
            self._goto(self._config.home_url())
            self._wait_through_cloudflare("prewarm", page)
        except Exception as exc:
            reason = _classify_exception(exc)
            safe_msg = mask_sensitive_text(str(exc))
            if reason == FailureReason.TIMEOUT:
                raise TimeoutError(safe_msg) from exc
            if reason == FailureReason.USER_ABORTED:
                raise InterruptedError(safe_msg) from exc
            if reason == FailureReason.RATE_LIMITED:
                raise RuntimeError(safe_msg) from exc
            raise

    def book(self, request: BookingRequest) -> BookingResult:
        """Run VGHTPE return-visit booking workflow with HITL verification pauses."""
        secrets = request.collect_secrets()
        try:
            page = self._ensure_page()
            self._goto(self._config.sect_list_url("return"))
            self._wait_through_cloudflare("sect_list", page)

            dept_options = parse_department_list(self._read_page_content(page))
            dept = resolve_department(dept_options, request.department)
            if dept is None:
                return BookingResult(
                    success=False,
                    failure_reason=FailureReason.UNKNOWN_ERROR,
                    detail=f"查無符合之看診科別：{request.department}",
                )

            slot = None
            for page_num in (1, 2):
                self._goto(self._config.opd_timetable_url(dept.code, page=page_num))
                self._wait_through_cloudflare(f"timetable_p{page_num}", page)
                slots = parse_timetable(self._read_page_content(page), self._config.selectors)
                slot = match_clinic_slot(
                    slots,
                    visit_date=request.visit_date,
                    doctor_name=request.doctor_name,
                    session=request.session,
                )
                if slot is not None:
                    break

            if slot is None:
                return BookingResult(
                    success=False,
                    failure_reason=FailureReason.SLOT_NOT_FOUND,
                    detail=(
                        f"查無 {request.visit_date.isoformat()} "
                        f"{request.doctor_name} 醫師門診時段。"
                    ),
                )

            if slot.status != ClinicSlotStatus.AVAILABLE or not slot.reg_key:
                reason = _SLOT_STATUS_TO_FAILURE.get(slot.status, FailureReason.UNKNOWN_ERROR)
                return BookingResult(
                    success=False,
                    failure_reason=reason,
                    detail=slot.raw_label or slot.status.value,
                )

            radio_selector = f'{self._config.selectors.reg_key_radio}[value="{slot.reg_key}"]'
            page.locator(radio_selector).check()
            self._fill_patient_fields(page, request)

            result_path = self._config.reg_result_return_path

            def _book_done(url: str, html: str) -> bool:
                if result_path in url:
                    return True
                return 'name="oregForm"' not in html

            self._wait_for_captcha_submission("book", page, _book_done)
            return parse_booking_result(
                self._read_page_content(page),
                secrets=secrets,
                target_visit_date=request.visit_date,
                target_doctor_name=request.doctor_name,
                target_session=request.session,
            )
        except BaseException as exc:
            if isinstance(exc, KeyboardInterrupt):
                return BookingResult(
                    success=False,
                    failure_reason=FailureReason.USER_ABORTED,
                    detail="操作已由使用者中斷。",
                )
            if not isinstance(exc, Exception):
                raise
            reason = _classify_exception(exc)
            if reason == FailureReason.UNKNOWN_ERROR:
                self._logger.exception("Unexpected error during booking")
            return BookingResult(
                success=False,
                failure_reason=reason,
                detail=mask_sensitive_text(str(exc), secrets),
            )

    def cancel(
        self,
        request: BookingRequest,
        booking_result: BookingResult | None = None,
    ) -> CancelResult:
        """Cancel matched reservation in-place if present, else fall back to qryRes.do."""
        secrets = request.collect_secrets()
        try:
            page = self._ensure_page()
            target_date = (
                booking_result.visit_date
                if booking_result is not None and booking_result.visit_date is not None
                else request.visit_date
            )
            target_doctor = (
                booking_result.doctor_name
                if booking_result is not None and booking_result.doctor_name
                else request.doctor_name
            )
            target_session = (
                booking_result.session
                if booking_result is not None and booking_result.session is not None
                else request.session
            )
            target_queue = (
                booking_result.queue_number
                if booking_result is not None and booking_result.queue_number
                else None
            )

            # Prefer in-place cancellation when the current page (e.g. queryResultReturn.do
            # right after booking) already lists the active target reservation.
            current_html = self._read_page_content(page)
            if current_html:
                in_place_reservations = parse_reservations(current_html)
                in_place_matched = match_reservation(
                    in_place_reservations,
                    target_date,
                    target_doctor,
                    target_session,
                    queue_number=target_queue,
                )
                if in_place_matched is not None:
                    in_place_loc = self._find_cancel_locator(
                        page, in_place_matched, len(in_place_reservations)
                    )
                    if in_place_loc is not None:
                        return self._click_matched_cancel_and_parse(
                            page,
                            in_place_loc,
                            in_place_matched,
                            secrets,
                            fallback_doctor=target_doctor,
                            fallback_session=target_session,
                            fallback_queue=target_queue,
                        )

            self._goto(self._config.qry_res_url())
            self._wait_through_cloudflare("qry_res", page)

            self._fill_patient_fields(page, request)

            def _query_done(_url: str, html: str) -> bool:
                return 'name="inputCode"' not in html

            self._wait_for_captcha_submission("cancel_query", page, _query_done)

            qry_html = self._read_page_content(page)
            reservations = parse_reservations(qry_html)
            if not reservations:
                parsed_err = parse_cancel_result(qry_html, secrets=secrets)
                if (
                    not parsed_err.success
                    and parsed_err.failure_reason != FailureReason.UNKNOWN_ERROR
                ):
                    return parsed_err
                return CancelResult(
                    success=False,
                    failure_reason=FailureReason.UNKNOWN_ERROR,
                    detail="查無可取消之網路掛號預約紀錄。",
                )

            matched = match_reservation(
                reservations,
                target_date,
                target_doctor,
                target_session,
                queue_number=target_queue,
            )
            if matched is None:
                return CancelResult(
                    success=False,
                    failure_reason=FailureReason.UNKNOWN_ERROR,
                    detail="預約清單中查無符合目標日期與醫師之掛號紀錄。",
                )

            cancel_loc = self._find_cancel_locator(page, matched, len(reservations))
            if cancel_loc is None:
                return CancelResult(
                    success=False,
                    failure_reason=FailureReason.UNKNOWN_ERROR,
                    detail="無法精準定位目標預約之取消按鈕，已中止操作以避免誤刪。",
                )

            return self._click_matched_cancel_and_parse(
                page,
                cancel_loc,
                matched,
                secrets,
                fallback_doctor=target_doctor,
                fallback_session=target_session,
                fallback_queue=target_queue,
            )
        except BaseException as exc:
            if isinstance(exc, KeyboardInterrupt):
                return CancelResult(
                    success=False,
                    failure_reason=FailureReason.USER_ABORTED,
                    detail="操作已由使用者中斷。",
                )
            if not isinstance(exc, Exception):
                raise
            reason = _classify_exception(exc)
            if reason == FailureReason.UNKNOWN_ERROR:
                self._logger.exception("Unexpected error during cancellation")
            return CancelResult(
                success=False,
                failure_reason=reason,
                detail=mask_sensitive_text(str(exc), secrets),
            )

    def close(self) -> None:
        try:
            self._close_browser()
        finally:
            if self._recognizer is not None:
                self._recognizer.close()

    def _close_browser(self) -> None:
        if self._cleanup is not None:
            try:
                self._cleanup()
            finally:
                self._cleanup = None
                self._page = None

    def __enter__(self) -> PlaywrightHitlBookingClient:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()
