"""Independent QA acceptance tests for VGHTPE Booking Milestone 2."""

from __future__ import annotations

import io
import logging
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from tests.fake_vghtpe_server import FakeVghtpeServer
from vghtpe_booking.browser import PlaywrightHitlBookingClient
from vghtpe_booking.models import (
    BookingRequest,
    BookingResult,
    FailureReason,
    PatientCredentials,
    SessionPeriod,
)
from vghtpe_booking.parser import parse_booking_result, parse_cancel_result
from vghtpe_booking.security import SecretRegistry, SecretValue, safe_logging_scope
from vghtpe_booking.validation import parse_birth_date
from vghtpe_booking.vghtpe_config import VghtpeConfig

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src" / "vghtpe_booking"


def _make_request(
    *,
    visit_date: date,
    doctor_name: str,
    session: SessionPeriod,
    national_id: str = "A123456789",
    birth_str: str = "1990-05-20",
    web_password: str | None = "Pass1234",
) -> BookingRequest:
    creds = PatientCredentials(
        national_id=SecretValue(national_id),
        birth_date=parse_birth_date(birth_str, today=date(2026, 12, 8)),
        web_password=SecretValue(web_password) if web_password is not None else None,
    )
    return BookingRequest(
        credentials=creds,
        department="心臟內科",
        visit_date=visit_date,
        doctor_name=doctor_name,
        session=session,
    )


def test_qa_m2_python_module_entrypoint_help(tmp_path: Path) -> None:
    """Verify `python -m vghtpe_booking --help` works cleanly with zero disk writes."""
    proc = subprocess.run(
        [sys.executable, "-m", "vghtpe_booking", "--help"],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr!r}, stdout={proc.stdout!r}"
    assert "--prewarm-seconds" in proc.stdout
    assert "vghtpe-booking" in proc.stdout
    assert list(tmp_path.iterdir()) == []


def test_qa_m2_full_and_cancelled_slots_fail_fast_without_captcha_pause() -> None:
    """Full / cancelled / on-leave slots must return failure reason without CAPTCHA HITL."""
    with FakeVghtpeServer() as server:
        cfg = VghtpeConfig(
            base_url=server.base_url,
            browser_channel="chrome",
            headless=True,
            allow_live_hospital=False,
        )
        captcha_calls: list[str] = []

        def fail_if_captcha(stage: str, _url: str) -> None:
            captcha_calls.append(stage)
            raise AssertionError(f"CAPTCHA HITL should not trigger for unavailable slot ({stage})")

        cases = [
            (date(2026, 12, 20), "李大華", SessionPeriod.MORNING, FailureReason.FULL),
            (date(2026, 12, 21), "張志明", SessionPeriod.MORNING, FailureReason.CLOSED_OR_LEAVE),
            (date(2026, 12, 21), "陳美麗", SessionPeriod.MORNING, FailureReason.CLOSED_OR_LEAVE),
            (date(2026, 12, 20), "林建宏", SessionPeriod.AFTERNOON, FailureReason.CLOSED_OR_LEAVE),
            (date(2026, 12, 20), "黃雅婷", SessionPeriod.AFTERNOON, FailureReason.PAST_CUTOFF),
        ]

        with PlaywrightHitlBookingClient(
            config=cfg,
            on_captcha_required=fail_if_captcha,
            sleep_fn=lambda _: None,
        ) as client:
            for visit_date, doctor_name, session, expected_reason in cases:
                req = _make_request(
                    visit_date=visit_date,
                    doctor_name=doctor_name,
                    session=session,
                )
                with req:
                    res = client.book(req)
                assert res.success is False
                assert res.failure_reason == expected_reason

        assert captcha_calls == []


def test_qa_m2_invalid_captcha_and_duplicate_booking_classification() -> None:
    """Wrong CAPTCHA returns CAPTCHA_INVALID; repeat booking returns DUPLICATE_BOOKING."""
    with FakeVghtpeServer() as server:
        cfg = VghtpeConfig(
            base_url=server.base_url,
            browser_channel="chrome",
            headless=True,
            allow_live_hospital=False,
        )
        client_holder: list[PlaywrightHitlBookingClient] = []
        captcha_codes = iter(["9999", "1234", "1234"])

        def on_captcha(_stage: str, _url: str) -> None:
            page = client_holder[0].page
            assert page is not None
            page.locator('input[name="inputCode"]').fill(next(captcha_codes))
            page.locator('input[name="btn"]').click()

        with PlaywrightHitlBookingClient(
            config=cfg,
            on_captcha_required=on_captcha,
            sleep_fn=lambda _: None,
        ) as client:
            client_holder.append(client)

            # 1) Wrong CAPTCHA -> CAPTCHA_INVALID, nothing booked
            req_bad_captcha = _make_request(
                visit_date=date(2026, 12, 20),
                doctor_name="王小明",
                session=SessionPeriod.MORNING,
            )
            with req_bad_captcha:
                res_bad = client.book(req_bad_captcha)
            assert res_bad.success is False
            assert res_bad.failure_reason == FailureReason.CAPTCHA_INVALID
            assert "2026122004601" not in server.state.booked_keys

            # 2) Valid CAPTCHA -> success
            req_ok = _make_request(
                visit_date=date(2026, 12, 20),
                doctor_name="王小明",
                session=SessionPeriod.MORNING,
            )
            with req_ok:
                res_ok = client.book(req_ok)
            assert res_ok.success is True
            assert res_ok.queue_number == "23"
            assert "2026122004601" in server.state.booked_keys

            # 3) Duplicate booking -> DUPLICATE_BOOKING
            req_dup = _make_request(
                visit_date=date(2026, 12, 20),
                doctor_name="王小明",
                session=SessionPeriod.MORNING,
            )
            with req_dup:
                res_dup = client.book(req_dup)
            assert res_dup.success is False
            assert res_dup.failure_reason == FailureReason.DUPLICATE_BOOKING


def test_qa_m2_multi_reservation_cancel_targets_only_specified_clinic() -> None:
    """When two clinics are booked (even same doctor), cancel removes only the target slot."""
    with FakeVghtpeServer() as server:
        cfg = VghtpeConfig(
            base_url=server.base_url,
            browser_channel="chrome",
            headless=True,
            allow_live_hospital=False,
        )
        client_holder: list[PlaywrightHitlBookingClient] = []

        def on_captcha(stage: str, _url: str) -> None:
            page = client_holder[0].page
            assert page is not None
            page.locator('input[name="inputCode"]').fill(server.state.expected_captcha)
            if stage == "book":
                page.locator('input[name="btn"]').click()
            else:
                page.locator('input[type="submit"]').click()

        with PlaywrightHitlBookingClient(
            config=cfg,
            on_captcha_required=on_captcha,
            sleep_fn=lambda _: None,
        ) as client:
            client_holder.append(client)

            # Book slot 1 (page 1: 2026-12-20 MORNING)
            req1 = _make_request(
                visit_date=date(2026, 12, 20),
                doctor_name="王小明",
                session=SessionPeriod.MORNING,
            )
            with req1:
                res1 = client.book(req1)
            assert res1.success is True

            # Book slot 2 (page 2: 2027-01-03 AFTERNOON, same doctor)
            req2 = _make_request(
                visit_date=date(2027, 1, 3),
                doctor_name="王小明",
                session=SessionPeriod.AFTERNOON,
            )
            with req2:
                res2 = client.book(req2)
                assert res2.success is True
                assert res2.queue_number == "15"
                assert server.state.booked_keys == {"2026122004601", "2027010304602"}

                # Cancel ONLY slot 2
                cancel_res = client.cancel(req2, res2)

            assert cancel_res.success is True
            assert "2027010304602" not in server.state.booked_keys
            assert "2026122004601" in server.state.booked_keys


def test_qa_m2_compliance_static_checks_and_live_url_guard() -> None:
    """Verify zero bypass/OCR code, zero live hospital calls, and live guard enforcement."""
    forbidden_pattern = re.compile(
        r"(tesseract|ddddocr|easyocr|paddleocr|2captcha|anticaptcha|capsolver|"
        r"undetected_chromedriver|playwright_stealth|webdriver\s*=)",
        re.IGNORECASE,
    )
    for py_file in sorted(SRC_ROOT.glob("*.py")):
        content = py_file.read_text(encoding="utf-8")
        assert not forbidden_pattern.search(content), f"Forbidden solver/stealth in {py_file}"

    # Live VGHTPE URL must be blocked before launching browser when allow_live_hospital=False.
    launched = False

    def fail_launcher(_cfg: VghtpeConfig) -> tuple[object, object]:
        nonlocal launched
        launched = True
        raise AssertionError("Browser should never launch when live URL is blocked.")

    live_cfg = VghtpeConfig(allow_live_hospital=False)
    req = _make_request(
        visit_date=date(2026, 12, 20),
        doctor_name="王小明",
        session=SessionPeriod.MORNING,
    )
    with (
        req,
        PlaywrightHitlBookingClient(
            config=live_cfg,
            browser_launcher=fail_launcher,  # type: ignore[arg-type]
        ) as client,
    ):
        with pytest.raises(RuntimeError, match="blocked"):
            client.prewarm()
        book_res: BookingResult = client.book(req)
        assert book_res.success is False
        assert not launched


def test_qa_m2_no_plaintext_secrets_in_logs_or_error_results() -> None:
    """Verify national ID, Gregorian/ROC birth dates, and password are redacted in logs/results."""
    req = _make_request(
        visit_date=date(2026, 12, 20),
        doctor_name="王小明",
        session=SessionPeriod.MORNING,
        national_id="A123456789",
        birth_str="79/05/02",
        web_password="Secret99",
    )
    registry = SecretRegistry()
    req.register_secrets(registry)

    sensitive_literals = (
        "A123456789",
        "1990-05-02",
        "1990/05/02",
        "19900502",
        "079-05-02",
        "79-05-02",
        "79/05/02",
        "790502",
        "Secret99",
    )

    with req:
        secrets = registry.secrets()
        leak_html = (
            "<html><body><p>掛號失敗：身分證 A123456789 生日 1990-05-02 / 790502 / 79/05/02 "
            "密碼 Secret99 資料錯誤</p></body></html>"
        )
        book_err = parse_booking_result(leak_html, secrets=secrets)
        cancel_err = parse_cancel_result(leak_html, secrets=secrets)

        assert book_err.success is False
        assert cancel_err.success is False
        for item in sensitive_literals:
            assert item not in book_err.detail
            assert item not in cancel_err.detail
        assert "[REDACTED]" in book_err.detail
        assert "[REDACTED]" in cancel_err.detail

        # Also verify browser child logger redaction under safe_logging_scope
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        with safe_logging_scope(registry, handler=handler):
            browser_logger = logging.getLogger("vghtpe_booking.browser")
            browser_logger.setLevel(logging.DEBUG)
            browser_logger.error(
                "Error for %s dob=%s %s pwd=%s",
                "A123456789",
                "1990-05-02",
                "790502",
                "Secret99",
            )
        logged = stream.getvalue()
        for item in sensitive_literals:
            assert item not in logged
        assert "[REDACTED]" in logged

    registry.clear()
