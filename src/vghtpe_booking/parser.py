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
    ResultRecord,
    SessionPeriod,
    ValidationError,
)
from vghtpe_booking.security import mask_sensitive_text
from vghtpe_booking.validation import parse_session, parse_visit_date
from vghtpe_booking.vghtpe_config import VghtpeSelectors

_BR_TAG_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_DATE_IN_TEXT_RE = re.compile(r"(\d{3,4}[-/]\d{1,2}[-/]\d{1,2})")
_SESSION_IN_TEXT_RE = re.compile(r"(上午診|下午診|夜間診|夜診|上午|早上|下午|夜間|晚上)")
_OK00_CODE_RE = re.compile(r"代碼[：:\s]*OK00\b", re.IGNORECASE)
_STATUS_CODE_RE = re.compile(r"代碼[：:\s]*([A-Za-z0-9_-]+)")
_NOTICE_CUTOFF_MARKERS: tuple[str, ...] = ("一般門診預約掛號結果及注意事項",)
_SIDEBAR_MARKERS: tuple[str, ...] = ("醫師請假公告", "掛號首頁", "查詢及取消掛號")
_BOOKING_HARD_FAILURE_KEYWORDS: tuple[str, ...] = ("掛號失敗", "預約失敗", "無法掛號")
_BOOKING_FAILURE_KEYWORDS: tuple[str, ...] = (*_BOOKING_HARD_FAILURE_KEYWORDS, "失敗", "錯誤")
_BOOKING_SUCCESS_KEYWORDS: tuple[str, ...] = ("掛號成功", "您的掛號", "預約成功", "完成掛號")
_CANCEL_FAILURE_KEYWORDS: tuple[str, ...] = ("取消失敗", "失敗", "錯誤", "無法取消")
_CANCEL_SUCCESS_KEYWORDS: tuple[str, ...] = ("取消成功", "取消掛號成功", "已取消", "異動完成")
_MAIN_CONTENT_MARKERS: tuple[str, ...] = (
    "掛號紀錄查詢結果",
    "代碼：",
    "代碼:",
    *_BOOKING_SUCCESS_KEYWORDS,
    *_BOOKING_HARD_FAILURE_KEYWORDS,
    "取消失敗",
    "取消成功",
    "取消掛號成功",
)
_RESULT_HEADER_ALIASES: dict[str, str] = {
    "日期": "visit_date",
    "看診日期": "visit_date",
    "星期": "weekday",
    "科別": "department",
    "看診科別": "department",
    "時段": "session",
    "午別": "session",
    "看診時段": "session",
    "看診午別": "session",
    "診間": "room_number",
    "診間號碼": "room_number",
    "醫師": "doctor_name",
    "看診醫師": "doctor_name",
    "序號": "queue_number",
    "看診序號": "queue_number",
    "看診號": "queue_number",
    "看診號碼": "queue_number",
    "位置": "location",
    "看診位置": "location",
    "診間位置": "location",
    "狀態": "status",
    "掛號狀態": "status",
}

_FAILURE_RULES: tuple[tuple[tuple[str, ...], FailureReason], ...] = (
    (("額滿關診", "停診", "請假", "休診"), FailureReason.CLOSED_OR_LEAVE),
    (("額滿",), FailureReason.FULL),
    (("已逾", "逾時", "截止", "非掛號時間", "已超過"), FailureReason.PAST_CUTOFF),
    (("驗證碼",), FailureReason.CAPTCHA_INVALID),
    (("重複掛號", "已掛過", "同時段", "不可重複"), FailureReason.DUPLICATE_BOOKING),
    (("爽約", "停權", "暫停網路"), FailureReason.SUSPENDED),
    (
        (
            "查無",
            "資料錯誤",
            "資料不符",
            "密碼錯誤",
            "基本資料錯誤",
            "基本資料不符",
            "病歷錯誤",
            "病歷不符",
            "身分證錯誤",
            "身分證不符",
            "生日錯誤",
            "生日不符",
        ),
        FailureReason.PATIENT_NOT_FOUND,
    ),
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


def _mask_optional(value: str | None, secrets: Iterable[str]) -> str | None:
    if value is None:
        return None
    return mask_sensitive_text(value, secrets)


def _extract_status_code(text: str) -> str | None:
    match = _STATUS_CODE_RE.search(text)
    return match.group(1).strip() if match else None


def _contains_main_marker(text: str) -> bool:
    return any(marker in text for marker in _MAIN_CONTENT_MARKERS)


def _strip_boilerplate(soup: BeautifulSoup) -> None:
    """Remove navigation sidebars and footer notice blocks inner-to-outer."""
    for el in list(soup.select("script, style, noscript, nav, aside, footer, [role='navigation']")):
        if el.parent is not None:
            el.decompose()

    # Remove standalone sidebar link/item leaves first so flat siblings in a shared wrapper
    # do not cause the wrapper to look like a sidebar container.
    for el in list(soup.find_all(["a", "li"])):
        if el.parent is None:
            continue
        if _clean_fragment(el.get_text(" ", strip=True)) in _SIDEBAR_MARKERS:
            el.decompose()

    for selector in (".sidebar", "#sidebar", ".left-sidebar", ".sidenav", ".nav-menu", ".menu"):
        for el in reversed(soup.select(selector)):
            if el.parent is None:
                continue
            if not _contains_main_marker(el.get_text(" ", strip=True)):
                el.decompose()

    # Walk inner-to-outer so nested nav lists are removed without stripping outer result wrappers.
    for el in reversed(soup.find_all(["ul", "ol", "div", "td", "section"])):
        if el.parent is None:
            continue
        el_text = _clean_fragment(el.get_text(" ", strip=True))
        if _contains_main_marker(el_text):
            continue
        if any(marker in el_text for marker in _SIDEBAR_MARKERS):
            el.decompose()
            continue
        if any(el_text.startswith(marker) for marker in _NOTICE_CUTOFF_MARKERS):
            el.decompose()


def _has_non_ok_code(text: str) -> bool:
    code_match = _STATUS_CODE_RE.search(text)
    return code_match is not None and code_match.group(1).upper() != "OK00"


def _extract_main_soup_and_text(html: str) -> tuple[BeautifulSoup, str]:
    soup = BeautifulSoup(html, "html.parser")
    _strip_boilerplate(soup)
    text = _clean_fragment(soup.get_text(" ", strip=True))
    for marker in _NOTICE_CUTOFF_MARKERS:
        if marker in text:
            text = text.split(marker, 1)[0].strip()
    return soup, text


def _find_result_table_header(rows: Sequence[Tag]) -> tuple[int, dict[str, int]]:
    for idx, row in enumerate(rows):
        header_cells = row.find_all(["th", "td"], recursive=False)
        if not header_cells:
            continue
        candidate_map: dict[str, int] = {}
        for col_idx, cell in enumerate(header_cells):
            label = _clean_fragment(cell.get_text(" ", strip=True)).rstrip(":：")
            field = _RESULT_HEADER_ALIASES.get(label)
            if field is not None and field not in candidate_map:
                candidate_map[field] = col_idx
        has_subject = "doctor_name" in candidate_map or "department" in candidate_map
        has_outcome = "status" in candidate_map or "queue_number" in candidate_map
        if "visit_date" in candidate_map and has_subject and has_outcome:
            return idx, candidate_map
    return -1, {}


def _extract_cancel_token(row: Tag) -> str:
    token_el = row.select_one("[data-cancel-token]") or row.select_one('input[name="regKey"]')
    cancel_token = ""
    if token_el is not None:
        cancel_token = str(
            token_el.get("data-cancel-token") or token_el.get("value") or ""
        ).strip()
    if not cancel_token:
        cancel_token = str(row.get("data-reg-key", "")).strip()
    return cancel_token


def _parse_header_mapped_rows(
    rows: Sequence[Tag],
    header_idx: int,
    col_map: dict[str, int],
    *,
    secrets: Iterable[str] = (),
) -> list[tuple[ResultRecord, Tag, bool]]:
    parsed: list[tuple[ResultRecord, Tag, bool]] = []
    secret_list = tuple(secrets)
    for row in rows[header_idx + 1 :]:
        cells = row.find_all("td", recursive=False)
        if not cells:
            continue

        def _cell(
            name: str,
            row_cells: list[Tag] = cells,
            mapping: dict[str, int] = col_map,
        ) -> str:
            col_pos = mapping.get(name)
            if col_pos is None or col_pos >= len(row_cells):
                return ""
            return _clean_fragment(row_cells[col_pos].get_text(" ", strip=True))

        status_text = _cell("status")
        is_active = "status" not in col_map or (
            "取消" not in status_text and "已掛號" in status_text
        )

        visit_date_val = _extract_date_from_text(_cell("visit_date"))
        session_parsed = _extract_session_from_text(_cell("session"), default=SessionPeriod.ANY)
        session_val = session_parsed if session_parsed != SessionPeriod.ANY else None
        weekday_val = _mask_optional(_cell("weekday") or None, secret_list)
        dept_val = _mask_optional(_cell("department") or None, secret_list)
        doctor_val = _mask_optional(_cell("doctor_name") or None, secret_list)
        room_val = _mask_optional(_cell("room_number") or None, secret_list)
        queue_val = _mask_optional(_cell("queue_number") or None, secret_list)
        location_val = _mask_optional(_cell("location") or None, secret_list)
        status_val = _mask_optional(status_text or None, secret_list)

        if visit_date_val is None and doctor_val is None and queue_val is None:
            continue

        parsed.append(
            (
                ResultRecord(
                    visit_date=visit_date_val,
                    weekday=weekday_val,
                    department=dept_val,
                    session=session_val,
                    room_number=room_val,
                    doctor_name=doctor_val,
                    queue_number=queue_val,
                    location=location_val,
                    status=status_val,
                ),
                row,
                is_active,
            )
        )
    return parsed


def _extract_live_result_rows(
    soup: BeautifulSoup,
    *,
    secrets: Iterable[str] = (),
) -> list[tuple[ResultRecord, Tag, bool]]:
    """Extract all rows (active and cancelled) from VGHTPE queryResultReturn.do tables."""
    rows_out: list[tuple[ResultRecord, Tag, bool]] = []
    secret_list = tuple(secrets)
    for table in soup.select("table"):
        rows = [r for r in table.find_all("tr") if r.find_parent("table") is table]
        header_idx, col_map = _find_result_table_header(rows)
        if header_idx < 0:
            continue
        rows_out.extend(_parse_header_mapped_rows(rows, header_idx, col_map, secrets=secret_list))
    return rows_out


def _select_live_result_record(
    records: Sequence[ResultRecord],
    target_visit_date: date | None,
    target_doctor_name: str | None,
    target_session: SessionPeriod | None,
    target_queue_number: str | None = None,
    *,
    require_hint_match: bool = False,
) -> ResultRecord | None:
    """Select the record matching target hints, or fall back to latest unless strict."""
    target_queue = target_queue_number.strip() if target_queue_number else ""
    has_hints = (
        target_visit_date is not None
        or target_doctor_name is not None
        or (target_session is not None and target_session != SessionPeriod.ANY)
        or bool(target_queue)
    )
    if has_hints:
        matched: list[ResultRecord] = []
        for rec in records:
            if target_visit_date is not None and rec.visit_date != target_visit_date:
                continue
            if target_doctor_name is not None and (
                rec.doctor_name is None or not _doctor_matches(rec.doctor_name, target_doctor_name)
            ):
                continue
            if (
                target_session is not None
                and target_session != SessionPeriod.ANY
                and rec.session != target_session
            ):
                continue
            if target_queue and (rec.queue_number or "").strip() != target_queue:
                continue
            matched.append(rec)
        if matched:
            if target_doctor_name is not None:
                for rec in reversed(matched):
                    if rec.doctor_name and rec.doctor_name.strip() == target_doctor_name.strip():
                        return rec
            return matched[-1]
        if require_hint_match:
            return None

    if require_hint_match:
        return records[0] if len(records) == 1 else None
    if not records:
        return None
    _, best_rec = max(
        enumerate(records),
        key=lambda item: (item[1].visit_date or date.min, item[0]),
    )
    return best_rec


def parse_booking_result(
    html: str,
    *,
    secrets: Iterable[str] = (),
    target_visit_date: date | None = None,
    target_doctor_name: str | None = None,
    target_session: SessionPeriod | None = None,
) -> BookingResult:
    """Parse regResultRuturn.do or live queryResultReturn.do response into BookingResult."""
    secret_list = tuple(secrets)
    soup, text = _extract_main_soup_and_text(html)
    safe_detail = mask_sensitive_text(text, secret_list)
    status_code = _mask_optional(_extract_status_code(text), secret_list)

    has_ok00 = bool(_OK00_CODE_RE.search(text))
    has_error_code = _has_non_ok_code(text)
    explicit_reason = _classify_failure_reason(text)
    has_explicit_failure = any(kw in text for kw in _BOOKING_FAILURE_KEYWORDS)
    has_hard_failure = any(kw in text for kw in _BOOKING_HARD_FAILURE_KEYWORDS)
    extracted_rows = _extract_live_result_rows(soup, secrets=secret_list)
    all_records = tuple(rec for rec, _row, _active in extracted_rows)
    booked_records = [rec for rec, _row, is_active in extracted_rows if is_active]

    if has_ok00 and not has_hard_failure:
        is_success = True
    else:
        is_failure = (
            has_error_code
            or has_explicit_failure
            or explicit_reason != FailureReason.UNKNOWN_ERROR
        )
        legacy_success = any(kw in text for kw in _BOOKING_SUCCESS_KEYWORDS)
        is_success = not is_failure and (legacy_success or bool(booked_records))

    if is_success:
        if booked_records:
            chosen = _select_live_result_record(
                booked_records,
                target_visit_date=target_visit_date,
                target_doctor_name=target_doctor_name,
                target_session=target_session,
            )
            assert chosen is not None
            return BookingResult(
                success=True,
                queue_number=chosen.queue_number,
                room_number=chosen.room_number,
                visit_date=chosen.visit_date,
                session=chosen.session,
                doctor_name=chosen.doctor_name,
                department=chosen.department,
                failure_reason=None,
                detail=safe_detail,
                location=chosen.location,
                status_code=status_code,
                records=all_records,
            )

        fields = _extract_labeled_fields(soup)
        queue_num = fields.get("看診號碼") or fields.get("看診號")
        if queue_num is None:
            m_q = re.search(r"看診號[碼]?[：:\s]*(\d+)", text)
            queue_num = m_q.group(1) if m_q else None

        room_num = fields.get("診間") or fields.get("診間號碼")
        if room_num is None:
            m_r = re.search(r"診間[：:\s]*([^\s，,。]+)", text)
            room_num = m_r.group(1) if m_r else None

        raw_date = fields.get("看診日期") or fields.get("日期") or text
        visit_date_val = _extract_date_from_text(raw_date)

        session_raw = fields.get("午別") or text
        session_val = _extract_session_from_text(session_raw, default=SessionPeriod.ANY)
        doctor_val = fields.get("看診醫師") or fields.get("醫師")
        dept_val = fields.get("科別")
        location_val = fields.get("位置") or fields.get("看診位置") or fields.get("診間位置")

        return BookingResult(
            success=True,
            queue_number=_mask_optional(queue_num, secret_list),
            room_number=_mask_optional(room_num, secret_list),
            visit_date=visit_date_val,
            session=session_val if session_val != SessionPeriod.ANY else None,
            doctor_name=_mask_optional(doctor_val, secret_list),
            department=_mask_optional(dept_val, secret_list),
            failure_reason=None,
            detail=safe_detail,
            location=_mask_optional(location_val, secret_list),
            status_code=status_code,
            records=all_records,
        )

    return BookingResult(
        success=False,
        failure_reason=explicit_reason,
        detail=safe_detail,
        status_code=status_code,
        records=all_records,
    )


def parse_reservations(html: str) -> list[ReservationRecord]:
    """Parse active reservation rows from qryRes.do or live queryResultReturn.do tables."""
    soup, _text = _extract_main_soup_and_text(html)
    records: list[ReservationRecord] = []

    tables = soup.select("table.reservation-table") or soup.select("table")
    for table in tables:
        if table.find("table") is not None:
            continue
        rows = [r for r in table.find_all("tr") if r.find_parent("table") is table]
        header_idx, col_map = _find_result_table_header(rows)
        if header_idx >= 0:
            for rec, row, is_active in _parse_header_mapped_rows(rows, header_idx, col_map):
                if not is_active or rec.visit_date is None:
                    continue
                records.append(
                    ReservationRecord(
                        visit_date=rec.visit_date,
                        session=rec.session if rec.session is not None else SessionPeriod.ANY,
                        department=rec.department or "",
                        doctor_name=rec.doctor_name or "",
                        room_number=rec.room_number or "",
                        queue_number=rec.queue_number or "",
                        cancel_token=_extract_cancel_token(row),
                    )
                )
            continue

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

            records.append(
                ReservationRecord(
                    visit_date=visit_date_val,
                    session=session_val,
                    department=department,
                    doctor_name=doctor_name,
                    room_number=room_number,
                    queue_number=queue_number,
                    cancel_token=_extract_cancel_token(row),
                )
            )
    return records


def match_reservation(
    records: Sequence[ReservationRecord],
    visit_date: date,
    doctor_name: str,
    session: SessionPeriod = SessionPeriod.ANY,
    queue_number: str | None = None,
) -> ReservationRecord | None:
    """Match an existing reservation record, prioritizing exact doctor name and queue number."""
    candidates = [
        rec
        for rec in records
        if rec.visit_date == visit_date
        and _doctor_matches(rec.doctor_name, doctor_name)
        and (session == SessionPeriod.ANY or rec.session == session)
    ]
    target_queue = queue_number.strip() if queue_number else ""
    if target_queue and any(rec.queue_number.strip() for rec in candidates):
        candidates = [rec for rec in candidates if rec.queue_number.strip() == target_queue]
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
    target_visit_date: date | None = None,
    target_doctor_name: str | None = None,
    target_session: SessionPeriod | None = None,
    target_queue_number: str | None = None,
) -> CancelResult:
    """Parse cancellation response HTML into CancelResult without leaking secrets."""
    secret_list = tuple(secrets)
    soup, text = _extract_main_soup_and_text(html)
    safe_detail = mask_sensitive_text(text, secret_list)
    status_code = _mask_optional(_extract_status_code(text), secret_list)
    extracted_rows = _extract_live_result_rows(soup, secrets=secret_list)
    all_records = tuple(rec for rec, _row, _active in extracted_rows)

    explicit_reason = _classify_failure_reason(text)
    is_failure = (
        _has_non_ok_code(text)
        or explicit_reason != FailureReason.UNKNOWN_ERROR
        or any(kw in text for kw in _CANCEL_FAILURE_KEYWORDS)
    )
    is_success = not is_failure and any(kw in text for kw in _CANCEL_SUCCESS_KEYWORDS)
    if is_success:
        cancelled_records = [
            rec for rec in all_records if rec.status is not None and "取消" in rec.status
        ]
        chosen = _select_live_result_record(
            cancelled_records,
            target_visit_date=target_visit_date,
            target_doctor_name=target_doctor_name,
            target_session=target_session,
            target_queue_number=target_queue_number,
            require_hint_match=True,
        )
        if chosen is not None:
            return CancelResult(
                success=True,
                detail=safe_detail,
                failure_reason=None,
                visit_date=chosen.visit_date,
                session=chosen.session,
                department=chosen.department,
                doctor_name=chosen.doctor_name,
                room_number=chosen.room_number,
                queue_number=chosen.queue_number,
                location=chosen.location,
                status_code=status_code,
                records=all_records,
            )
        return CancelResult(
            success=True,
            detail=safe_detail,
            failure_reason=None,
            status_code=status_code,
            records=all_records,
        )

    return CancelResult(
        success=False,
        detail=safe_detail,
        failure_reason=explicit_reason,
        status_code=status_code,
        records=all_records,
    )
