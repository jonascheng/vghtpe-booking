from datetime import date

import pytest

from vghtpe_booking.models import SessionPeriod
from vghtpe_booking.security import ClearedSecretError
from vghtpe_booking.validation import (
    BirthDate,
    ValidationError,
    parse_birth_date,
    parse_session,
    parse_visit_date,
    validate_department,
    validate_doctor_name,
    validate_taiwan_id,
    validate_web_password,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("A123456789", "A123456789"),
        ("  a123456789 \n", "A123456789"),
        ("B223456782", "B223456782"),
        ("a800000014", "A800000014"),
        ("F900000011", "F900000011"),
    ],
)
def test_validate_taiwan_id_accepts_valid_national_id_and_new_arc(
    raw: str, expected: str
) -> None:
    assert validate_taiwan_id(raw) == expected


@pytest.mark.parametrize(
    "invalid_raw",
    [
        "",
        "A123456780",  # bad check digit
        "A323456789",  # invalid 2nd digit
        "AA23456789",  # old ARC format not supported
        "1234567890",  # no leading letter
        "A12345678",   # too short
        "A1234567890", # too long
    ],
)
def test_validate_taiwan_id_rejects_invalid_and_never_echoes_input(invalid_raw: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        validate_taiwan_id(invalid_raw)

    if invalid_raw:
        assert invalid_raw not in str(exc_info.value)


@pytest.mark.parametrize(
    ("raw", "expected_gregorian", "expected_roc", "mm", "dd"),
    [
        ("1990-01-05", "1990-01-05", "079-01-05", "01", "05"),
        ("1990/01/05", "1990-01-05", "079-01-05", "01", "05"),
        ("19900105", "1990-01-05", "079-01-05", "01", "05"),
        ("079-01-05", "1990-01-05", "079-01-05", "01", "05"),
        ("79/01/05", "1990-01-05", "079-01-05", "01", "05"),
        ("0790105", "1990-01-05", "079-01-05", "01", "05"),
        ("790520", "1990-05-20", "079-05-20", "05", "20"),
        ("112-03-15", "2023-03-15", "112-03-15", "03", "15"),
        ("112/03/15", "2023-03-15", "112-03-15", "03", "15"),
        ("1120315", "2023-03-15", "112-03-15", "03", "15"),
        ("2000-02-29", "2000-02-29", "089-02-29", "02", "29"),
    ],
)
def test_parse_birth_date_formats_and_outputs(
    raw: str,
    expected_gregorian: str,
    expected_roc: str,
    mm: str,
    dd: str,
) -> None:
    bd = parse_birth_date(raw, today=date(2026, 12, 8))
    assert isinstance(bd, BirthDate)
    assert bd.pbirth_mm == mm
    assert bd.pbirth_dd == dd
    assert bd.to_gregorian_str() == expected_gregorian
    assert bd.to_roc_str() == expected_roc

    # Sensitive masking in repr/str
    assert expected_gregorian not in repr(bd)
    assert expected_gregorian not in str(bd)
    assert expected_roc not in repr(bd)
    assert expected_roc not in str(bd)

    bd.clear()
    assert bd.is_cleared
    with pytest.raises(ClearedSecretError):
        _ = bd.pbirth_mm


@pytest.mark.parametrize(
    "invalid_birth",
    [
        "",
        "2026-12-09",  # future relative to today=2026-12-08
        "1999-02-29",  # non-leap year
        "1990-13-01",  # invalid month
        "1990-04-31",  # invalid day
        "000-01-01",  # ROC year 0 invalid
        "1899-01-01",  # unreasonable year
        "1990-05/20",  # mixed separators
        "1990/05-20",  # mixed separators
        "abcd-ef-gh",
    ],
)
def test_parse_birth_date_rejects_invalid_and_never_echoes_input(invalid_birth: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        parse_birth_date(invalid_birth, today=date(2026, 12, 8))

    if invalid_birth:
        assert invalid_birth not in str(exc_info.value)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2026-12-20", date(2026, 12, 20)),
        ("2026/12/20", date(2026, 12, 20)),
        ("20261220", date(2026, 12, 20)),
        ("115-12-20", date(2026, 12, 20)),
        ("115/12/20", date(2026, 12, 20)),
        ("1151220", date(2026, 12, 20)),
    ],
)
def test_parse_visit_date_supports_gregorian_and_roc(raw: str, expected: date) -> None:
    assert parse_visit_date(raw) == expected


@pytest.mark.parametrize("invalid_date", ["", "2026-02-29", "2026-13-01", "not-a-date"])
def test_parse_visit_date_rejects_invalid(invalid_date: str) -> None:
    with pytest.raises(ValidationError):
        parse_visit_date(invalid_date)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("上午", SessionPeriod.MORNING),
        ("早上", SessionPeriod.MORNING),
        ("morning", SessionPeriod.MORNING),
        ("AM", SessionPeriod.MORNING),
        ("1", SessionPeriod.MORNING),
        ("下午", SessionPeriod.AFTERNOON),
        ("afternoon", SessionPeriod.AFTERNOON),
        ("PM", SessionPeriod.AFTERNOON),
        ("2", SessionPeriod.AFTERNOON),
        ("夜診", SessionPeriod.EVENING),
        ("晚上", SessionPeriod.EVENING),
        ("夜間", SessionPeriod.EVENING),
        ("evening", SessionPeriod.EVENING),
        ("3", SessionPeriod.EVENING),
        ("不限", SessionPeriod.ANY),
        ("any", SessionPeriod.ANY),
        ("", SessionPeriod.ANY),
        ("4", SessionPeriod.ANY),
    ],
)
def test_parse_session_accepts_labels_and_codes(raw: str, expected: SessionPeriod) -> None:
    assert parse_session(raw) == expected


def test_parse_session_rejects_unknown() -> None:
    with pytest.raises(ValidationError):
        parse_session("midnight")


def test_department_and_doctor_validation() -> None:
    assert validate_department("  心臟內科 ") == "心臟內科"
    assert validate_department(" 046-146 ") == "046-146"
    assert validate_doctor_name(" 王小明 ") == "王小明"

    with pytest.raises(ValidationError):
        validate_department("   ")
    with pytest.raises(ValidationError):
        validate_doctor_name("")


@pytest.mark.parametrize("valid_pwd", ["ab123", "Pass123456", "12345", "abcde"])
def test_validate_web_password_accepts_5_to_10_alnum(valid_pwd: str) -> None:
    assert validate_web_password(valid_pwd) == valid_pwd


def test_validate_web_password_none_when_empty() -> None:
    assert validate_web_password("") is None
    assert validate_web_password(None) is None


@pytest.mark.parametrize(
    "bad_pwd",
    ["1234", "12345678901", "pass!23", "ab 123", " ab123 ", "   "],
)
def test_validate_web_password_rejects_invalid_without_echo(bad_pwd: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        validate_web_password(bad_pwd)
    assert bad_pwd not in str(exc_info.value)


