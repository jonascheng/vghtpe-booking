"""Console formatting, notification, and cancellation confirmation helpers."""

from __future__ import annotations

import contextlib
import os
import re
import sys
import threading
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from vghtpe_booking.models import BookingRequest, BookingResult, CancelResult, ResultRecord
from vghtpe_booking.scheduler import SchedulePlan, ScheduleStatus
from vghtpe_booking.security import mask_sensitive_text

InputFn = Callable[[str], str]
SecretInputFn = Callable[[str], str]
OutputFn = Callable[[str], None]

_CANCEL_KEYWORDS = frozenset({"取消", "cancel", "y", "yes"})
_CANCEL_RETRY_KEYWORDS = frozenset({"重試", "retry", "取消", "cancel", "y", "yes"})
_KITTY_CSI_U_RE = re.compile(rb"\x1b\[(\d+)(?::\d*)?(?::(\d+))?;(\d+)(?::\d+)?u")
_INTERRUPT_KEY_CODES = frozenset({67, 99, 12559})
_INTERRUPT_BASE_KEYS = frozenset({67, 99})

_ANSI_ESCAPE_SEQ_RE = re.compile(
    r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?"
    r"|(?:\x1b\[|\x9b)[0-?]*[ -/]*[@-~]"
    r"|\x1b[@-Z\\-_]"
)
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")

_ANSI_RESET = "\x1b[0m"
_ANSI_GREEN = "\x1b[32m"
_ANSI_BOLD_GREEN = "\x1b[1;32m"
_ANSI_BG_GREEN = "\x1b[1;42;30m"
_ANSI_CYAN = "\x1b[36m"
_ANSI_BOLD_CYAN = "\x1b[1;36m"
_ANSI_BG_CYAN = "\x1b[1;46;30m"
_ANSI_BOLD_YELLOW = "\x1b[1;33m"
_ANSI_BOLD_RED = "\x1b[1;31m"
_ANSI_BG_RED = "\x1b[1;41;97m"
_ANSI_GRAY = "\x1b[90m"
_HEADER_RULE = "=" * 60


def should_use_color(stream: Any = None) -> bool:
    """Return True when ANSI color output is appropriate for environment and stream."""
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    if os.environ.get("TERM") == "dumb":
        return False
    target = sys.stdout if stream is None else stream
    isatty = getattr(target, "isatty", None)
    if callable(isatty):
        try:
            return bool(isatty())
        except Exception:
            return False
    return False


def _sanitize_terminal_text(text: str, *, single_line: bool = True) -> str:
    """Strip ANSI CSI/OSC escape sequences and C0/C1 control characters."""
    cleaned = _ANSI_ESCAPE_SEQ_RE.sub("", text)
    cleaned = _CONTROL_CHAR_RE.sub("", cleaned)
    if single_line:
        cleaned = cleaned.replace("\n", " ")
    return cleaned


def _clean_console_text(text: str, *, single_line: bool = True) -> str:
    """Sanitize terminal control sequences and redact sensitive tokens."""
    return mask_sensitive_text(_sanitize_terminal_text(text, single_line=single_line))


def _style(text: str, ansi_code: str, *, color: bool) -> str:
    if not color or not ansi_code:
        return text
    return f"{ansi_code}{text}{_ANSI_RESET}"


def _display_width(text: str) -> int:
    width = 0
    for ch in text:
        if unicodedata.category(ch) in ("Mn", "Me", "Cf"):
            continue
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def _pad_right(text: str, target_width: int) -> str:
    pad = max(0, target_width - _display_width(text))
    return f"{text}{' ' * pad}"


def _render_header_block(
    title: str,
    status_code: str | None,
    *,
    border_ansi: str,
    badge_ansi: str,
    color: bool,
) -> list[str]:
    badge = _style(f"[{title}]", badge_ansi, color=color)
    safe_code = _clean_console_text(status_code) if status_code else ""
    if safe_code:
        code_tag = _style(f"代碼：{safe_code}", border_ansi, color=color)
        headline = f"{badge}  {code_tag}"
    else:
        headline = badge
    rule = _style(_HEADER_RULE, border_ansi, color=color)
    return [rule, headline, rule]


def _render_info_card(
    section_title: str,
    rows: list[tuple[str, str, str | None]],
    *,
    title_ansi: str,
    color: bool,
) -> list[str]:
    if not rows:
        return []
    lines = [_style(f"[{section_title}]", title_ansi, color=color)]
    for label, value, value_ansi in rows:
        line_text = f"{label}：{_clean_console_text(value)}"
        if value_ansi:
            line_text = _style(line_text, value_ansi, color=color)
        lines.append(f"  {line_text}")
    return lines


def _find_matching_record_index(
    records: tuple[ResultRecord, ...],
    *,
    visit_date: Any,
    session: Any,
    department: str | None,
    doctor_name: str | None,
    room_number: str | None,
    queue_number: str | None,
    expect_cancelled: bool,
) -> int | None:
    if not records:
        return None
    has_target = any(
        val is not None and val != ""
        for val in (visit_date, session, department, doctor_name, room_number, queue_number)
    )
    if not has_target:
        return None

    for idx, rec in enumerate(records):
        status = rec.status or ""
        is_cancelled = "取消" in status
        if expect_cancelled and not is_cancelled:
            continue
        if not expect_cancelled and is_cancelled:
            continue
        if visit_date is not None and rec.visit_date != visit_date:
            continue
        if session is not None and rec.session != session:
            continue
        if department and (not rec.department or rec.department != department):
            continue
        if doctor_name and (not rec.doctor_name or rec.doctor_name != doctor_name):
            continue
        if room_number and (not rec.room_number or rec.room_number != room_number):
            continue
        if queue_number and (
            not rec.queue_number or rec.queue_number.strip() != queue_number.strip()
        ):
            continue
        return idx
    return None


def _render_records_table(
    section_title: str,
    records: tuple[ResultRecord, ...],
    *,
    title_ansi: str,
    matched_idx: int | None,
    matched_ansi: str,
    color: bool,
) -> list[str]:
    if not records:
        return []

    include_weekday = any(bool(rec.weekday) for rec in records)
    include_location = any(bool(rec.location) for rec in records)

    headers: list[str] = ["日期"]
    if include_weekday:
        headers.append("星期")
    headers.extend(["午別", "科別", "醫師", "診間"])
    if include_location:
        headers.append("位置")
    headers.extend(["序號", "狀態"])

    matrix: list[list[str]] = []
    row_styles: list[str] = []
    for idx, rec in enumerate(records):
        raw_status = _clean_console_text(rec.status) if rec.status else "-"
        is_match = idx == matched_idx
        status_cell = f"{raw_status}（本次）" if is_match and raw_status != "-" else raw_status

        row: list[str] = [rec.visit_date.isoformat() if rec.visit_date is not None else "-"]
        if include_weekday:
            row.append(_clean_console_text(rec.weekday) if rec.weekday else "-")
        row.extend(
            [
                rec.session.label_zh if rec.session is not None else "-",
                _clean_console_text(rec.department) if rec.department else "-",
                _clean_console_text(rec.doctor_name) if rec.doctor_name else "-",
                _clean_console_text(rec.room_number) if rec.room_number else "-",
            ]
        )
        if include_location:
            row.append(_clean_console_text(rec.location) if rec.location else "-")
        row.extend(
            [
                _clean_console_text(rec.queue_number) if rec.queue_number else "-",
                status_cell,
            ]
        )
        matrix.append(row)

        if is_match:
            row_styles.append(matched_ansi)
        elif "取消" in raw_status:
            row_styles.append(_ANSI_GRAY)
        elif "已掛號" in raw_status:
            row_styles.append(_ANSI_GREEN)
        else:
            row_styles.append("")

    widths = [_display_width(h) for h in headers]
    for row in matrix:
        for col_idx, cell in enumerate(row):
            widths[col_idx] = max(widths[col_idx], _display_width(cell))

    def _format_row(cells: list[str]) -> str:
        padded = [_pad_right(cell, widths[i]) for i, cell in enumerate(cells[:-1])]
        padded.append(cells[-1])
        return "  " + "  ".join(padded)

    lines = [_style(f"[{section_title}]", title_ansi, color=color)]
    lines.append(_format_row(headers))
    lines.append("  " + "  ".join("-" * w for w in widths))
    for row, row_ansi in zip(matrix, row_styles, strict=True):
        rendered_row = _format_row(row)
        lines.append(_style(rendered_row, row_ansi, color=color) if row_ansi else rendered_row)
    return lines


def format_schedule_plan(plan: SchedulePlan) -> str:
    """Format a computed VGHTPE booking schedule plan for console display."""
    if not plan.is_schedulable:
        return f"[無法排程] {plan.error_message or plan.status.value}"

    if plan.status == ScheduleStatus.OPEN_NOW:
        return (
            f"[目前已開放掛號] 日期：{plan.visit_date.isoformat()}（{plan.session.label_zh}）"
            f" | 當日截止：{plan.cutoff_at.strftime('%Y-%m-%d %H:%M:%S %Z')}"
        )

    return (
        f"[已排程等待開放] 日期：{plan.visit_date.isoformat()}（{plan.session.label_zh}）"
        f" | 預熱喚醒：{plan.prewarm_at.strftime('%Y-%m-%d %H:%M:%S %Z')}"
        f" | 開放時刻：{plan.open_at.strftime('%Y-%m-%d %H:%M:%S %Z')}"
    )


def notify_schedule_plan(plan: SchedulePlan, output_fn: OutputFn = print) -> None:
    """Print schedule plan summary to console."""
    output_fn(format_schedule_plan(plan))


def format_booking_summary(request: BookingRequest) -> str:
    """Format a masked booking configuration summary without revealing sensitive fields."""
    pwd_status = (
        "已設定（***）" if request.credentials.web_password is not None else "未設定（無密碼）"
    )
    lines = [
        "=== 掛號設定摘要 ===",
        "身分證／居留證號：***",
        "出生年月日：***",
        f"網路掛號密碼：{pwd_status}",
        f"掛號科別：{request.department}",
        f"複診日期：{request.visit_date.isoformat()}",
        f"看診醫師：{request.doctor_name}",
        f"看診午別：{request.session.label_zh}",
    ]
    return "\n".join(lines)


def notify_booking_summary(request: BookingRequest, output_fn: OutputFn = print) -> None:
    """Emit masked booking summary to console without pausing."""
    output_fn(format_booking_summary(request))


def _build_appointment_card_rows(
    *,
    visit_date: Any,
    session: Any,
    department: str | None,
    doctor_name: str | None,
    room_number: str | None,
    location: str | None,
    queue_number: str | None,
    queue_ansi: str | None,
) -> list[tuple[str, str, str | None]]:
    rows: list[tuple[str, str, str | None]] = []
    if visit_date is not None:
        session_label = f"（{session.label_zh}）" if session is not None else ""
        rows.append(("看診日期", f"{visit_date.isoformat()}{session_label}", None))
    elif session is not None:
        rows.append(("看診午別", session.label_zh, None))
    if department:
        rows.append(("科別", department, None))
    if doctor_name:
        rows.append(("醫師", doctor_name, None))
    if room_number:
        rows.append(("診間", room_number, None))
    if location:
        rows.append(("位置", location, None))
    if queue_number:
        rows.append(("看診號", queue_number, queue_ansi))
    return rows


def _render_failure_result(
    title: str,
    status_code: str | None,
    failure_reason: Any,
    detail: str,
    *,
    default_detail: str = "",
    color: bool = False,
) -> str:
    reason_code = failure_reason.value if failure_reason is not None else "UNKNOWN"
    lines = _render_header_block(
        title,
        status_code,
        border_ansi=_ANSI_BOLD_RED,
        badge_ansi=_ANSI_BG_RED,
        color=color,
    )
    reason_line = _style(
        f"原因分類：{_clean_console_text(reason_code)}",
        _ANSI_BOLD_YELLOW,
        color=color,
    )
    lines.append(f"  {reason_line}")
    effective_detail = detail or default_detail
    if effective_detail:
        lines.append(f"  詳細說明：{_clean_console_text(effective_detail, single_line=False)}")
    return "\n".join(lines)


def format_booking_result(result: BookingResult, *, color: bool = False) -> str:
    """Render BookingResult as human-readable console notification text."""
    if result.success:
        lines = _render_header_block(
            "掛號成功",
            result.status_code,
            border_ansi=_ANSI_BOLD_GREEN,
            badge_ansi=_ANSI_BG_GREEN,
            color=color,
        )
        card_rows = _build_appointment_card_rows(
            visit_date=result.visit_date,
            session=result.session,
            department=result.department,
            doctor_name=result.doctor_name,
            room_number=result.room_number,
            location=result.location,
            queue_number=result.queue_number,
            queue_ansi=_ANSI_BOLD_GREEN,
        )
        lines.extend(
            _render_info_card(
                "本次掛號資訊",
                card_rows,
                title_ansi=_ANSI_BOLD_GREEN,
                color=color,
            )
        )
        if result.records:
            matched_idx = _find_matching_record_index(
                result.records,
                visit_date=result.visit_date,
                session=result.session,
                department=result.department,
                doctor_name=result.doctor_name,
                room_number=result.room_number,
                queue_number=result.queue_number,
                expect_cancelled=False,
            )
            if card_rows:
                lines.append("")
            lines.extend(
                _render_records_table(
                    "掛號紀錄",
                    result.records,
                    title_ansi=_ANSI_BOLD_GREEN,
                    matched_idx=matched_idx,
                    matched_ansi=_ANSI_BOLD_GREEN,
                    color=color,
                )
            )
        elif result.detail:
            lines.append(f"  訊息：{_clean_console_text(result.detail, single_line=False)}")
        return "\n".join(lines)

    return _render_failure_result(
        "掛號失敗",
        result.status_code,
        result.failure_reason,
        result.detail,
        color=color,
    )


def notify_booking_result(
    result: BookingResult,
    output_fn: OutputFn = print,
    *,
    color: bool | None = None,
) -> None:
    """Emit formatted booking result to console."""
    use_color = (output_fn is print and should_use_color()) if color is None else color
    output_fn(format_booking_result(result, color=use_color))


def prompt_cancel_confirmation(
    input_fn: InputFn = input,
    output_fn: OutputFn = print,
) -> bool:
    """Ask user whether to cancel a newly booked appointment."""
    try:
        answer = input_fn("若要取消此筆掛號請輸入「取消」或 yes（其餘輸入將保留掛號並退出）：")
    except (EOFError, KeyboardInterrupt):
        output_fn("已保留掛號，結束程式。")
        return False

    normalized = answer.strip().lower()
    if normalized in _CANCEL_KEYWORDS:
        return True

    output_fn("已保留掛號，結束程式。")
    return False


def prompt_cancel_retry(
    input_fn: InputFn = input,
    output_fn: OutputFn = print,
) -> bool:
    """Ask user whether to retry cancellation once after a transient error or bad CAPTCHA."""
    answer = input_fn("取消尚未完成，是否重試取消一次？請輸入「重試」或 yes（其餘輸入退出）：")
    if answer.strip().lower() in _CANCEL_RETRY_KEYWORDS:
        return True

    output_fn("已結束取消重試。")
    return False


def format_duration_zh(remaining_seconds: float) -> str:
    """Format remaining seconds into human-readable Chinese duration text."""
    total = max(0, int(remaining_seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    if days > 0:
        return f"{days} 天 {hours} 小時 {minutes} 分 {seconds} 秒"
    if hours > 0:
        return f"{hours} 小時 {minutes} 分 {seconds} 秒"
    if minutes > 0:
        return f"{minutes} 分 {seconds} 秒"
    return f"{seconds} 秒"


def notify_wait_tick(remaining_seconds: float, output_fn: OutputFn = print) -> None:
    """Emit countdown notice during waiting window."""
    output_fn(f"[排程倒數] 距離開放掛號尚餘 {format_duration_zh(remaining_seconds)}...")


def notify_open_retry(
    attempt: int,
    max_attempts: int,
    interval_seconds: float,
    output_fn: OutputFn = print,
) -> None:
    """Emit retry notice when target slot is not yet refreshed at open time."""
    output_fn(
        f"[開搶重試 {attempt}/{max_attempts}] "
        f"尚未查得目標門診時段，{interval_seconds:.1f} 秒後重試..."
    )


def notify_prewarm_failure(detail: str, output_fn: OutputFn = print) -> None:
    """Emit browser prewarm failure message."""
    output_fn(f"[預熱失敗] {detail}")


def format_cancel_result(result: CancelResult, *, color: bool = False) -> str:
    """Render CancelResult for console notification."""
    if result.success:
        lines = _render_header_block(
            "取消成功",
            result.status_code,
            border_ansi=_ANSI_BOLD_CYAN,
            badge_ansi=_ANSI_BG_CYAN,
            color=color,
        )
        card_rows = _build_appointment_card_rows(
            visit_date=result.visit_date,
            session=result.session,
            department=result.department,
            doctor_name=result.doctor_name,
            room_number=result.room_number,
            location=result.location,
            queue_number=result.queue_number,
            queue_ansi=_ANSI_BOLD_CYAN,
        )
        lines.extend(
            _render_info_card(
                "已取消掛號資訊",
                card_rows,
                title_ansi=_ANSI_BOLD_CYAN,
                color=color,
            )
        )
        if result.records:
            matched_idx = _find_matching_record_index(
                result.records,
                visit_date=result.visit_date,
                session=result.session,
                department=result.department,
                doctor_name=result.doctor_name,
                room_number=result.room_number,
                queue_number=result.queue_number,
                expect_cancelled=True,
            )
            if card_rows:
                lines.append("")
            lines.extend(
                _render_records_table(
                    "最新掛號紀錄",
                    result.records,
                    title_ansi=_ANSI_BOLD_CYAN,
                    matched_idx=matched_idx,
                    matched_ansi=_ANSI_BOLD_YELLOW,
                    color=color,
                )
            )
        elif not card_rows:
            detail = (
                _clean_console_text(result.detail, single_line=False)
                if result.detail
                else "預約已取消。"
            )
            lines.append(f"  詳細說明：{detail}")
        return "\n".join(lines)

    return _render_failure_result(
        "取消失敗",
        result.status_code,
        result.failure_reason,
        result.detail,
        default_detail="取消未完成。",
        color=color,
    )


def notify_cancel_result(
    result: CancelResult,
    output_fn: OutputFn = print,
    *,
    color: bool | None = None,
) -> None:
    """Emit formatted cancellation result to console."""
    use_color = (output_fn is print and should_use_color()) if color is None else color
    output_fn(format_cancel_result(result, color=use_color))


def is_interrupt_key_sequence(data: bytes) -> bool:
    """Detect ASCII ETX (0x03) or Kitty CSI-u Ctrl+C (including Bopomofo ㄏ=12559)."""
    if b"\x03" in data:
        return True
    for match in _KITTY_CSI_U_RE.finditer(data):
        mod = int(match.group(3))
        if mod < 1 or ((mod - 1) & 4) == 0 or ((mod - 1) & ~5) != 0:
            continue
        key_code = int(match.group(1))
        base_key = int(match.group(2)) if match.group(2) is not None else None
        if key_code in _INTERRUPT_KEY_CODES or (
            base_key is not None and base_key in _INTERRUPT_BASE_KEYS
        ):
            return True
    return False


@contextmanager
def tty_interrupt_watcher(
    stop_event: threading.Event,
    *,
    enabled: bool = True,
    stream: Any = None,
    poll_interval: float = 0.05,
) -> Iterator[None]:
    """Watch POSIX TTY for raw Ctrl+C / Kitty CSI-u interrupt sequences while waiting."""
    if not enabled or os.name != "posix" or stop_event.is_set():
        yield
        return

    try:
        import select
        import termios
        import tty
    except ImportError:
        yield
        return

    target = sys.stdin if stream is None else stream
    if target is None or not hasattr(target, "isatty") or not hasattr(target, "fileno"):
        yield
        return

    try:
        if not target.isatty():
            yield
            return
        fd = int(target.fileno())
        old_attrs = termios.tcgetattr(fd)
        tty.setcbreak(fd)
    except (OSError, ValueError, termios.error):
        yield
        return

    local_done = threading.Event()

    def _watch() -> None:
        buf = b""
        while not local_done.is_set() and not stop_event.is_set():
            try:
                readable, _, _ = select.select([fd], [], [], poll_interval)
            except (OSError, ValueError):
                break
            if not readable:
                continue
            try:
                chunk = os.read(fd, 64)
            except OSError:
                break
            if not chunk:
                break
            buf = (buf + chunk)[-64:]
            if is_interrupt_key_sequence(buf):
                stop_event.set()
                break

    watcher = threading.Thread(target=_watch, name="tty-interrupt-watcher", daemon=True)
    watcher.start()
    try:
        yield
    finally:
        local_done.set()
        watcher.join(timeout=0.3)
        with contextlib.suppress(OSError, ValueError, termios.error):
            termios.tcsetattr(fd, termios.TCSADRAIN, old_attrs)
