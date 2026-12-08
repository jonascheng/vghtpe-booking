"""Input parsing and validation for VGHTPE booking domain fields."""

from __future__ import annotations

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

from vghtpe_booking.models import BirthDate, SessionPeriod, ValidationError

TAIPEI_TZ = ZoneInfo("Asia/Taipei")

_ID_LETTER_CODES: dict[str, int] = {
    "A": 10,
    "B": 11,
    "C": 12,
    "D": 13,
    "E": 14,
    "F": 15,
    "G": 16,
    "H": 17,
    "I": 34,
    "J": 18,
    "K": 19,
    "L": 20,
    "M": 21,
    "N": 22,
    "O": 35,
    "P": 23,
    "Q": 24,
    "R": 25,
    "S": 26,
    "T": 27,
    "U": 28,
    "V": 29,
    "W": 32,
    "X": 30,
    "Y": 31,
    "Z": 33,
}
_TAIWAN_ID_RE = re.compile(r"^[A-Z][1289]\d{8}$")
_ID_WEIGHTS = (1, 9, 8, 7, 6, 5, 4, 3, 2, 1, 1)
_DATE_SEP_RE = re.compile(r"^(\d{1,4})([-/])(\d{1,2})\2(\d{1,2})$")
_WEB_PASSWORD_RE = re.compile(r"^[A-Za-z0-9]{5,10}$")
_MIN_GREGORIAN_YEAR = 1900

_SESSION_ALIASES: dict[str, SessionPeriod] = {
    "上午": SessionPeriod.MORNING,
    "上午診": SessionPeriod.MORNING,
    "早上": SessionPeriod.MORNING,
    "早診": SessionPeriod.MORNING,
    "morning": SessionPeriod.MORNING,
    "am": SessionPeriod.MORNING,
    "1": SessionPeriod.MORNING,
    "下午": SessionPeriod.AFTERNOON,
    "下午診": SessionPeriod.AFTERNOON,
    "午診": SessionPeriod.AFTERNOON,
    "afternoon": SessionPeriod.AFTERNOON,
    "pm": SessionPeriod.AFTERNOON,
    "2": SessionPeriod.AFTERNOON,
    "夜": SessionPeriod.EVENING,
    "夜診": SessionPeriod.EVENING,
    "晚上": SessionPeriod.EVENING,
    "夜間": SessionPeriod.EVENING,
    "夜間診": SessionPeriod.EVENING,
    "evening": SessionPeriod.EVENING,
    "night": SessionPeriod.EVENING,
    "3": SessionPeriod.EVENING,
    "": SessionPeriod.ANY,
    "不限": SessionPeriod.ANY,
    "全部": SessionPeriod.ANY,
    "any": SessionPeriod.ANY,
    "4": SessionPeriod.ANY,
}


def validate_taiwan_id(raw: str) -> str:
    """Validate and normalize a Taiwan National ID or New ARC number ([A-Z][1289]\\d{8})."""
    normalized = raw.strip().upper()
    if not _TAIWAN_ID_RE.match(normalized):
        raise ValidationError(
            "身分證字號或新式居留證號格式錯誤（須為 1 碼英文字母接 1/2/8/9 與 8 碼數字）。"
        )

    letter_code = _ID_LETTER_CODES[normalized[0]]
    digits = [letter_code // 10, letter_code % 10, *(int(ch) for ch in normalized[1:])]
    checksum = sum(d * w for d, w in zip(digits, _ID_WEIGHTS, strict=True))
    if checksum % 10 != 0:
        raise ValidationError("身分證字號或新式居留證號檢核碼錯誤。")

    return normalized


def _roc_to_gregorian_year(roc_year_str: str, field_label: str) -> int:
    roc_year = int(roc_year_str)
    if roc_year < 1:
        raise ValidationError(f"{field_label}民國年份須大於 0。")
    return roc_year + 1911


def _parse_gregorian_or_roc_date(raw: str, field_label: str) -> date:
    """Parse a Gregorian or ROC date string without echoing raw input in errors."""
    text = raw.strip()
    if not text:
        raise ValidationError(f"{field_label}不可為空。")

    year: int
    month: int
    day: int

    sep_match = _DATE_SEP_RE.match(text)
    if sep_match:
        year_str, _sep, month_str, day_str = sep_match.groups()
        month = int(month_str)
        day = int(day_str)
        year = (
            int(year_str)
            if len(year_str) == 4
            else _roc_to_gregorian_year(year_str, field_label)
        )
    elif text.isdigit() and len(text) == 8:
        year = int(text[:4])
        month = int(text[4:6])
        day = int(text[6:8])
    elif text.isdigit() and len(text) in (6, 7):
        split_idx = len(text) - 4
        year = _roc_to_gregorian_year(text[:split_idx], field_label)
        month = int(text[split_idx : split_idx + 2])
        day = int(text[split_idx + 2 :])
    else:
        raise ValidationError(
            f"{field_label}格式錯誤（請輸入西元 YYYY-MM-DD / YYYYMMDD"
            " 或民國 YYY-MM-DD / YYYMMDD）。"
        )

    if year < _MIN_GREGORIAN_YEAR:
        raise ValidationError(f"{field_label}年份不合理。")

    try:
        return date(year, month, day)
    except ValueError as exc:
        raise ValidationError(f"{field_label}不是合法的日曆日期。") from exc


def parse_birth_date(raw: str, today: date | None = None) -> BirthDate:
    """Parse Gregorian or ROC birth date and validate it is not in the future."""
    parsed = _parse_gregorian_or_roc_date(raw, "出生年月日")
    ref_today = today if today is not None else datetime.now(TAIPEI_TZ).date()
    if parsed > ref_today:
        raise ValidationError("出生年月日不可晚於今日。")
    return BirthDate(parsed)


def parse_visit_date(raw: str) -> date:
    """Parse Gregorian or ROC target outpatient visit date."""
    return _parse_gregorian_or_roc_date(raw, "複診日期")


def validate_department(raw: str) -> str:
    """Validate and normalize a clinic department name or code."""
    cleaned = raw.strip()
    if not cleaned:
        raise ValidationError("科別不可為空。")
    return cleaned


def validate_doctor_name(raw: str) -> str:
    """Validate and normalize a physician name."""
    cleaned = raw.strip()
    if not cleaned:
        raise ValidationError("看診醫師姓名不可為空。")
    return cleaned


def parse_session(raw: str) -> SessionPeriod:
    """Parse clinic session period from Chinese label, English name, or menu code."""
    key = raw.strip().lower()
    if key in _SESSION_ALIASES:
        return _SESSION_ALIASES[key]
    raise ValidationError(
        "無效的看診午別（請輸入：上午 / 下午 / 夜診 / 不限，或 1 / 2 / 3 / 4）。"
    )


def validate_web_password(raw: str | None) -> str | None:
    """Validate optional VGHTPE web registration password (5-10 alphanumeric chars)."""
    if raw is None or raw == "":
        return None
    if not _WEB_PASSWORD_RE.match(raw):
        raise ValidationError("網路掛號密碼須為 5 至 10 碼英數字（不可含空白或符號）。")
    return raw
