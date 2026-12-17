from datetime import date

import pytest

from vghtpe_booking.models import (
    BookingRequest,
    BookingResult,
    CancelResult,
    FailureReason,
    PatientCredentials,
    ResultRecord,
    SessionPeriod,
    ValidationError,
)
from vghtpe_booking.security import (
    ClearedSecretError,
    SecretRegistry,
    SecretValue,
    mask_sensitive_text,
)
from vghtpe_booking.validation import parse_birth_date


def test_booking_request_masks_sensitive_fields_and_clears_on_exit() -> None:
    creds = PatientCredentials(
        national_id=SecretValue("A123456789"),
        birth_date=parse_birth_date("1990-05-20", today=date(2026, 12, 8)),
        web_password=SecretValue("secret99"),
    )
    req = BookingRequest(
        credentials=creds,
        department="心臟內科",
        visit_date=date(2026, 12, 20),
        doctor_name="王小明",
        session=SessionPeriod.MORNING,
    )

    registry = SecretRegistry()
    req.register_secrets(registry)
    assert "A123456789" in registry.secrets()
    assert "1990-05-20" in registry.secrets()
    assert "079-05-20" in registry.secrets()
    assert "secret99" in registry.secrets()

    text_repr = repr(req)
    text_str = str(req)
    for sensitive in ("A123456789", "1990-05-20", "079-05-20", "secret99"):
        assert sensitive not in text_repr
        assert sensitive not in text_str
        assert sensitive not in repr(creds)
        assert sensitive not in str(creds)
    assert "心臟內科" in text_repr
    assert "王小明" in text_repr

    with req:
        assert req.credentials.national_id.reveal() == "A123456789"

    assert req.credentials.is_cleared
    with pytest.raises(ClearedSecretError):
        req.credentials.national_id.reveal()
    with pytest.raises(ClearedSecretError):
        _ = req.credentials.birth_date.pbirth_mm
    assert req.credentials.web_password is not None
    with pytest.raises(ClearedSecretError):
        req.credentials.web_password.reveal()


def test_booking_and_cancel_result_models() -> None:
    ok = BookingResult(
        success=True,
        queue_number="23",
        room_number="105診間",
        visit_date=date(2026, 12, 20),
        session=SessionPeriod.MORNING,
        doctor_name="王小明",
        department="心臟內科",
        detail="掛號成功",
    )
    assert ok.success
    assert ok.failure_reason is None

    fail = BookingResult(
        success=False,
        failure_reason=FailureReason.FULL,
        detail="該時段已額滿",
    )
    assert not fail.success
    assert fail.failure_reason == FailureReason.FULL

    cancel_ok = CancelResult(success=True, detail="已取消掛號")
    assert cancel_ok.success
    assert cancel_ok.records == ()
    assert cancel_ok.status_code is None
    assert ok.location is None
    assert ok.status_code is None
    assert ok.records == ()


def test_result_record_and_extended_booking_cancel_results() -> None:
    rec = ResultRecord(
        visit_date=date(2027, 1, 4),
        weekday="一",
        department="心臟內科",
        session=SessionPeriod.AFTERNOON,
        room_number="208",
        doctor_name="陳醫師",
        queue_number="088",
        location="第一門診",
        status="已掛號",
    )
    assert rec.weekday == "一"
    assert rec.location == "第一門診"
    assert rec.status == "已掛號"

    booked = BookingResult(
        success=True,
        queue_number="088",
        room_number="208",
        visit_date=date(2027, 1, 4),
        session=SessionPeriod.AFTERNOON,
        doctor_name="陳醫師",
        department="心臟內科",
        location="第一門診",
        status_code="OK00",
        records=(rec,),
    )
    assert booked.location == "第一門診"
    assert booked.status_code == "OK00"
    assert booked.records == (rec,)

    cancelled = CancelResult(
        success=True,
        visit_date=date(2027, 1, 4),
        session=SessionPeriod.AFTERNOON,
        department="心臟內科",
        doctor_name="陳醫師",
        room_number="208",
        queue_number="088",
        location="第一門診",
        status_code="OK00",
        records=(rec,),
        detail="取消成功",
    )
    assert cancelled.visit_date == date(2027, 1, 4)
    assert cancelled.session == SessionPeriod.AFTERNOON
    assert cancelled.department == "心臟內科"
    assert cancelled.doctor_name == "陳醫師"
    assert cancelled.room_number == "208"
    assert cancelled.queue_number == "088"
    assert cancelled.location == "第一門診"
    assert cancelled.status_code == "OK00"
    assert cancelled.records == (rec,)


def test_birth_date_sensitive_representations_cover_2digit_roc_and_unpadded_variants() -> None:
    bd = parse_birth_date("790502", today=date(2026, 12, 8))
    registry = SecretRegistry()
    for variant in bd.sensitive_representations():
        registry.register(variant)

    sample = "dob=790502 79-05-02 79/5/2 079-5-2 1990-5-2 1990/05/02"
    masked = mask_sensitive_text(sample, registry.secrets())
    for leak in ("790502", "79-05-02", "79/5/2", "079-5-2", "1990-5-2", "1990/05/02"):
        assert leak not in masked
    assert masked.count("[REDACTED]") == 6


def test_birth_date_pre_roc_year_raises_on_to_roc_str() -> None:
    bd = parse_birth_date("1910-01-01", today=date(2026, 12, 8))
    assert bd.to_gregorian_str() == "1910-01-01"
    with pytest.raises(ValidationError):
        bd.to_roc_str()
