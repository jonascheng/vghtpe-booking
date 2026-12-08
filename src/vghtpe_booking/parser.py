"""Pure HTML parsers for VGHTPE outpatient booking and query/cancel pages."""

from __future__ import annotations

import html as html_lib
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup, Tag

from vghtpe_booking.models import (
    BookingResult,
    CancelResult,
    FailureReason,
    SessionPeriod,
    ValidationError,
)
from vghtpe_booking.security import mask_sensitive_text
from vghtpe_booking.validation import parse_session, parse_visit_date
from vghtpe_booking.vghtpe_config import VghtpeSelectors

_BR_TAG_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_DATE_IN_TEXT_RE = re.compile(r"(\d{3,4}[-/]\d{1,2}[-/]\d{1,2})")
_SESSION_IN_TEXT_RE = re.compile(r"(上午診|下午診|夜間診|夜診|上午|早上|下午|夜間|晚上)")

_FAILURE_RULES: tuple[tuple[tuple[str, ...], FailureReason], ...] = (
    (("額滿關診", "停診", "請假", "休診"), FailureReason.CLOSED_OR_LEAVE),
    (("額滿",), FailureReason.FULL),
    (("已逾", "逾時", "截止", "非掛號時間", "已超過"), FailureReason.PAST_CUTOFF),
    (("驗證碼",), FailureReason.CAPTCHA_INVALID),
    (("重複掛號", "已掛過", "同時段", "不可重複"), FailureReason.DUPLICATE_BOOKING),
    (("爽約", "停權", "暫停網路"), FailureReason.SUSPENDED),
    (("查無", "資料錯誤", "密碼錯誤", "身分證", "病歷", "生日"), FailureReason.PATIENT_NOT_FOUND),
)


class ClinicSlotStatus(StrEnum):
    """Availability status of a clinic slot cell in opdTimetable.do."""

    AVAILABLE = "AVAILABLE"
    FULL = "FULL"
    FULL_CLOSED = "FULL_CLOSED"
    CANCELLED = "CANCELLED"
    ON_LEAVE = "ON_LEAVE"
    PAST_CUTOFF = "PAST_CUTOFF"


@dataclass(frozen=True)
class DepartmentOption:
    """Parsed department entry from sectList.do."""

    code: str
    name: str
    href: str = ""


@dataclass(frozen=True)
class ClinicSlot:
    """Parsed clinic slot from opdTimetable.do."""

    visit_date: date
    session: SessionPeriod
    doctor_name: str
    room_number: str
    status: ClinicSlotStatus
    reg_key: str | None = None
    raw_label: str = ""


@dataclass(frozen=True)
class ReservationRecord:
    """Parsed existing booking row from qryRes.do."""

    visit_date: date
    session: SessionPeriod
    department: str
    doctor_name: str
    room_number: str
    queue_number: str
    cancel_token: str = ""


def _clean_fragment(raw: str) -> str:
    """Decode HTML entities, strip <br/> tags, and normalize whitespace."""
    unescaped = html_lib.unescape(raw)
    no_br = _BR_TAG_RE.sub(" ", unescaped)
    return re.sub(r"\s+", " ", no_br).strip()


def _extract_date_from_text(text: str) -> date | None:
    match = _DATE_IN_TEXT_RE.search(text)
    if match:
        try:
            return parse_visit_date(match.group(1))
        except ValidationError:
            return None
    compact_match = re.search(r"\b(\d{8})\b", text)
    if compact_match:
        try:
            return parse_visit_date(compact_match.group(1))
        except ValidationError:
            return None
    return None


def _extract_session_from_text(
    text: str,
    default: SessionPeriod = SessionPeriod.ANY,
) -> SessionPeriod:
    match = _SESSION_IN_TEXT_RE.search(text)
    if match:
        return parse_session(match.group(1))
    if "早" in text:
        return SessionPeriod.MORNING
    if "午" in text:
        return SessionPeriod.AFTERNOON
    if "夜" in text or "晚" in text:
        return SessionPeriod.EVENING
    return default


def is_cloudflare_challenge(html: str, title: str = "") -> bool:
    """Return True when HTML or page title indicates a Cloudflare Managed Challenge."""
    lower_title = title.lower()
    if "just a moment" in lower_title or "請稍候" in title:
        return True

    lower_html = html.lower()
    if any(
        marker in lower_html
        for marker in ("_cf_chl_opt", "challenges.cloudflare.com", "cf-turnstile", "cf-challenge")
    ):
        return True

    soup = BeautifulSoup(html, "html.parser")
    if soup.title and soup.title.string:
        doc_title = soup.title.string.strip()
        if "just a moment" in doc_title.lower() or "請稍候" in doc_title:
            return True
    return False


def has_image_captcha(html: str, selectors: VghtpeSelectors | None = None) -> bool:
    """Return True when HTML contains VGHTPE captcha.jpg or inputCode field."""
    sel = selectors if selectors is not None else VghtpeSelectors()
    soup = BeautifulSoup(html, "html.parser")
    if soup.select_one(sel.captcha_img) is not None:
        return True
    return soup.select_one(sel.input_code) is not None


def parse_department_list(html: str) -> list[DepartmentOption]:
    """Parse department codes and names from sectList.do HTML."""
    soup = BeautifulSoup(html, "html.parser")
    options: list[DepartmentOption] = []
    seen: set[tuple[str, str]] = set()

    for link in soup.find_all("a", href=True):
        href = str(link["href"])
        if "sec=" not in href:
            continue
        parsed_url = urlparse(href)
        sec_values = parse_qs(parsed_url.query).get("sec")
        if not sec_values or not sec_values[0].strip():
            continue
        code = sec_values[0].strip()
        name = _clean_fragment(link.get_text(" ", strip=True))
        if not name:
            continue
        key = (code, name)
        if key not in seen:
            seen.add(key)
            options.append(DepartmentOption(code=code, name=name, href=href))

    for opt in soup.select("select option[value]"):
        code = str(opt["value"]).strip()
        name = _clean_fragment(opt.get_text(" ", strip=True))
        if not code or not name:
            continue
        key = (code, name)
        if key not in seen:
            seen.add(key)
            options.append(DepartmentOption(code=code, name=name))

    return options


def resolve_department(
    options: Sequence[DepartmentOption],
    query: str,
) -> DepartmentOption | None:
    """Match a department option by exact code, code segment, exact name, or substring."""
    cleaned = query.strip()
    if not cleaned:
        return None
    lowered = cleaned.lower()

    for opt in options:
        if opt.code.lower() == lowered:
            return opt
    for opt in options:
        if lowered in [part.lower() for part in opt.code.split("-")]:
            return opt
    for opt in options:
        if opt.name.lower() == lowered:
            return opt
    for opt in options:
        if lowered in opt.name.lower() or opt.name.lower() in lowered:
            return opt
    return None


def _table_session(table: Tag) -> SessionPeriod:
    caption = table.find("caption")
    if caption is not None:
        session = _extract_session_from_text(caption.get_text(" ", strip=True))
        if session != SessionPeriod.ANY:
            return session
    for sibling in table.find_all_previous(["h1", "h2", "h3", "h4", "h5", "h6", "caption"]):
        session = _extract_session_from_text(sibling.get_text(" ", strip=True))
        if session != SessionPeriod.ANY:
            return session
    return SessionPeriod.ANY


def _classify_cell_status(cell_text: str) -> ClinicSlotStatus | None:
    if "額滿關診" in cell_text:
        return ClinicSlotStatus.FULL_CLOSED
    if "停診" in cell_text:
        return ClinicSlotStatus.CANCELLED
    if "請假" in cell_text or "休診" in cell_text:
        return ClinicSlotStatus.ON_LEAVE
    if "已逾" in cell_text or "掛號時間" in cell_text:
        return ClinicSlotStatus.PAST_CUTOFF
    if "額滿" in cell_text:
        return ClinicSlotStatus.FULL
    return None


def _extract_doctor_from_cell(cell_text: str) -> str:
    cleaned = re.sub(r"\([^)]*\)|（[^）]*）", "", cell_text)
    for token in (
        "額滿關診",
        "請假休診",
        "已逾掛號時間",
        "掛號時間已過",
        "可掛",
        "額滿",
        "停診",
        "請假",
        "已逾",
    ):
        cleaned = cleaned.replace(token, "")
    return _clean_fragment(cleaned)


def _try_parse_reg_key_date(reg_key: str) -> date | None:
    if len(reg_key) < 8 or not reg_key[:8].isdigit():
        return None
    try:
        return parse_visit_date(reg_key[:8])
    except ValidationError:
        return None


def parse_timetable(html: str, selectors: VghtpeSelectors | None = None) -> list[ClinicSlot]:
    """Parse clinic slots (available and unavailable) from opdTimetable.do HTML."""
    sel = selectors if selectors is not None else VghtpeSelectors()
    soup = BeautifulSoup(html, "html.parser")
    form = soup.select_one(sel.oreg_form) or soup
    tables = form.select(sel.timetable_table) or form.select("table")

    # Fallback parallel arrays when hidden fields live at form level instead of inside <td>.
    all_radios = form.select(sel.reg_key_radio)
    all_docs = form.select(sel.reg_doc_name)
    all_dates = form.select(sel.reg_date)
    all_rooms = form.select(sel.reg_room_no)
    radio_index_by_val: dict[str, int] = {
        str(r.get("value", "")).strip(): idx for idx, r in enumerate(all_radios)
    }

    slots: list[ClinicSlot] = []
    for table in tables:
        table_session = _table_session(table)
        for row in table.select("tr"):
            cells = row.find_all(["td", "th"], recursive=False)
            if not cells:
                continue
            row_date = _extract_date_from_text(_clean_fragment(cells[0].get_text(" ", strip=True)))
            for cell in cells[1:]:
                radio = cell.select_one(sel.reg_key_radio)
                cell_text = _clean_fragment(cell.get_text(" ", strip=True))
                if radio is not None:
                    reg_key = str(radio.get("value", "")).strip()
                    idx = radio_index_by_val.get(reg_key, -1)

                    doc_el = cell.select_one(sel.reg_doc_name) or (
                        all_docs[idx] if 0 <= idx < len(all_docs) else None
                    )
                    date_el = cell.select_one(sel.reg_date) or (
                        all_dates[idx] if 0 <= idx < len(all_dates) else None
                    )
                    room_el = cell.select_one(sel.reg_room_no) or (
                        all_rooms[idx] if 0 <= idx < len(all_rooms) else None
                    )

                    raw_doc = str(doc_el.get("value", "")) if doc_el is not None else ""
                    raw_date = str(date_el.get("value", "")) if date_el is not None else ""
                    raw_room = str(room_el.get("value", "")) if room_el is not None else ""

                    clean_doc = _clean_fragment(raw_doc) or _extract_doctor_from_cell(cell_text)
                    clean_date = _clean_fragment(raw_date)
                    clean_room = _clean_fragment(raw_room)

                    slot_date = (
                        _extract_date_from_text(clean_date)
                        or row_date
                        or _try_parse_reg_key_date(reg_key)
                    )
                    if slot_date is None:
                        continue
                    slot_session = _extract_session_from_text(clean_date, default=table_session)
                    slots.append(
                        ClinicSlot(
                            visit_date=slot_date,
                            session=slot_session,
                            doctor_name=clean_doc,
                            room_number=clean_room,
                            status=ClinicSlotStatus.AVAILABLE,
                            reg_key=reg_key,
                            raw_label=cell_text,
                        )
                    )
                    continue

                if row_date is None or not cell_text:
                    continue
                status = _classify_cell_status(cell_text)
                if status is None:
                    continue
                doctor_name = _extract_doctor_from_cell(cell_text)
                if not doctor_name:
                    continue
                slots.append(
                    ClinicSlot(
                        visit_date=row_date,
                        session=table_session,
                        doctor_name=doctor_name,
                        room_number="",
                        status=status,
                        reg_key=None,
                        raw_label=cell_text,
                    )
                )

    return slots


def _doctor_matches(candidate: str, target: str) -> bool:
    c = candidate.strip()
    t = target.strip()
    if not c or not t:
        return False
    return c == t or t in c or c in t


def match_clinic_slot(
    slots: Sequence[ClinicSlot],
    visit_date: date,
    doctor_name: str,
    session: SessionPeriod = SessionPeriod.ANY,
) -> ClinicSlot | None:
    """Find matching ClinicSlot for target date, doctor, and session."""
    candidates = [
        slot
        for slot in slots
        if slot.visit_date == visit_date
        and _doctor_matches(slot.doctor_name, doctor_name)
        and (session == SessionPeriod.ANY or slot.session == session)
    ]
    if not candidates:
        return None
    for slot in candidates:
        if (
            slot.doctor_name.strip() == doctor_name.strip()
            and slot.status == ClinicSlotStatus.AVAILABLE
        ):
            return slot
    for slot in candidates:
        if slot.status == ClinicSlotStatus.AVAILABLE:
            return slot
    return candidates[0]


def _classify_failure_reason(text: str) -> FailureReason:
    for keywords, reason in _FAILURE_RULES:
        if any(kw in text for kw in keywords):
            return reason
    return FailureReason.UNKNOWN_ERROR


def _extract_labeled_fields(soup: BeautifulSoup) -> dict[str, str]:
    fields: dict[str, str] = {}
    for row in soup.select("tr"):
        th = row.find("th")
        td = row.find("td")
        if th is not None and td is not None:
            key = _clean_fragment(th.get_text(" ", strip=True)).rstrip(":：")
            val = _clean_fragment(td.get_text(" ", strip=True))
            if key and val:
                fields[key] = val
    return fields


def parse_booking_result(
    html: str,
    *,
    secrets: Iterable[str] = (),
) -> BookingResult:
    """Parse regResultRuturn.do response page into structured BookingResult."""
    soup = BeautifulSoup(html, "html.parser")
    text = _clean_fragment(soup.get_text(" ", strip=True))
    safe_detail = mask_sensitive_text(text, secrets)

    explicit_reason = _classify_failure_reason(text)
    is_failure = explicit_reason != FailureReason.UNKNOWN_ERROR or any(
        kw in text for kw in ("掛號失敗", "預約失敗", "無法掛號", "失敗", "錯誤")
    )
    is_success = not is_failure and any(
        kw in text for kw in ("掛號成功", "您的掛號", "預約成功", "完成掛號")
    )

    if is_success:
        fields = _extract_labeled_fields(soup)
        queue_num = fields.get("看診號碼") or fields.get("看診號")
        if queue_num is None:
            m_q = re.search(r"看診號[碼]?[：:\s]*(\d+)", text)
            queue_num = m_q.group(1) if m_q else None

        room_num = fields.get("診間") or fields.get("診間號碼")
        if room_num is None:
            m_r = re.search(r"診間[：:\s]*([^\s，,。]+)", text)
            room_num = m_r.group(1) if m_r else None

        visit_date_val: date | None = None
        raw_date = fields.get("看診日期") or fields.get("日期") or text
        visit_date_val = _extract_date_from_text(raw_date)

        session_raw = fields.get("午別") or text
        session_val = _extract_session_from_text(session_raw, default=SessionPeriod.ANY)
        doctor_val = fields.get("看診醫師") or fields.get("醫師")
        dept_val = fields.get("科別")

        return BookingResult(
            success=True,
            queue_number=queue_num,
            room_number=room_num,
            visit_date=visit_date_val,
            session=session_val if session_val != SessionPeriod.ANY else None,
            doctor_name=doctor_val,
            department=dept_val,
            failure_reason=None,
            detail=safe_detail,
        )

    reason = _classify_failure_reason(text)
    return BookingResult(
        success=False,
        failure_reason=reason,
        detail=safe_detail,
    )


def parse_reservations(html: str) -> list[ReservationRecord]:
    """Parse booked appointment rows from qryRes.do reservation listing HTML."""
    soup = BeautifulSoup(html, "html.parser")
    records: list[ReservationRecord] = []

    tables = soup.select("table.reservation-table") or soup.select("table")
    for table in tables:
        tbody = table.find("tbody")
        container = tbody if isinstance(tbody, Tag) else table
        rows = container.find_all("tr", recursive=False)
        for row in rows:
            cells = row.find_all("td", recursive=False)
            if len(cells) < 5:
                continue
            texts = [_clean_fragment(c.get_text(" ", strip=True)) for c in cells]
            visit_date_val = _extract_date_from_text(texts[0])
            if visit_date_val is None:
                continue
            session_val = _extract_session_from_text(texts[1])
            department = texts[2]
            doctor_name = texts[3]
            room_number = texts[4]
            queue_number = texts[5] if len(texts) >= 6 else ""

            token_el = row.select_one("[data-cancel-token]") or row.select_one(
                'input[name="regKey"]'
            )
            cancel_token = ""
            if token_el is not None:
                cancel_token = str(
                    token_el.get("data-cancel-token") or token_el.get("value") or ""
                ).strip()
            if not cancel_token:
                cancel_token = str(row.get("data-reg-key", "")).strip()

            records.append(
                ReservationRecord(
                    visit_date=visit_date_val,
                    session=session_val,
                    department=department,
                    doctor_name=doctor_name,
                    room_number=room_number,
                    queue_number=queue_number,
                    cancel_token=cancel_token,
                )
            )
    return records


def match_reservation(
    records: Sequence[ReservationRecord],
    visit_date: date,
    doctor_name: str,
    session: SessionPeriod = SessionPeriod.ANY,
) -> ReservationRecord | None:
    """Match an existing reservation record, prioritizing exact doctor name."""
    candidates = [
        rec
        for rec in records
        if rec.visit_date == visit_date
        and _doctor_matches(rec.doctor_name, doctor_name)
        and (session == SessionPeriod.ANY or rec.session == session)
    ]
    if not candidates:
        return None
    for rec in candidates:
        if rec.doctor_name.strip() == doctor_name.strip():
            return rec
    return candidates[0]


def parse_cancel_result(
    html: str,
    *,
    secrets: Iterable[str] = (),
) -> CancelResult:
    """Parse cancellation response HTML into CancelResult without leaking secrets."""
    soup = BeautifulSoup(html, "html.parser")
    text = _clean_fragment(soup.get_text(" ", strip=True))
    safe_detail = mask_sensitive_text(text, secrets)

    explicit_reason = _classify_failure_reason(text)
    is_failure = explicit_reason != FailureReason.UNKNOWN_ERROR or any(
        kw in text for kw in ("取消失敗", "失敗", "錯誤", "無法取消")
    )
    is_success = not is_failure and any(
        kw in text for kw in ("取消成功", "取消掛號成功", "已取消", "異動完成")
    )
    if is_success:
        return CancelResult(success=True, detail=safe_detail, failure_reason=None)

    return CancelResult(
        success=False,
        detail=safe_detail,
        failure_reason=explicit_reason,
    )
