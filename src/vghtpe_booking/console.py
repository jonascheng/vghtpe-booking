"""Console formatting, notification, and cancellation confirmation helpers."""

from __future__ import annotations

import contextlib
import os
import re
import sys
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from vghtpe_booking.models import BookingRequest, BookingResult, CancelResult
from vghtpe_booking.scheduler import SchedulePlan, ScheduleStatus

InputFn = Callable[[str], str]
SecretInputFn = Callable[[str], str]
OutputFn = Callable[[str], None]

_CANCEL_KEYWORDS = frozenset({"取消", "cancel", "y", "yes"})
_CANCEL_RETRY_KEYWORDS = frozenset({"重試", "retry", "取消", "cancel", "y", "yes"})
_KITTY_CSI_U_RE = re.compile(rb"\x1b\[(\d+)(?::\d*)?(?::(\d+))?;(\d+)(?::\d+)?u")
_INTERRUPT_KEY_CODES = frozenset({67, 99, 12559})
_INTERRUPT_BASE_KEYS = frozenset({67, 99})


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


def format_booking_result(result: BookingResult) -> str:
    """Render BookingResult as human-readable console notification text."""
    if result.success:
        parts = ["=== 掛號成功 ==="]
        if result.visit_date is not None:
            session_label = f"（{result.session.label_zh}）" if result.session is not None else ""
            parts.append(f"看診日期：{result.visit_date.isoformat()}{session_label}")
        if result.department:
            parts.append(f"科別：{result.department}")
        if result.doctor_name:
            parts.append(f"醫師：{result.doctor_name}")
        if result.room_number:
            parts.append(f"診間：{result.room_number}")
        if result.queue_number:
            parts.append(f"看診號：{result.queue_number}")
        if result.detail:
            parts.append(f"訊息：{result.detail}")
        return "\n".join(parts)

    reason_code = result.failure_reason.value if result.failure_reason is not None else "UNKNOWN"
    parts = ["=== 掛號失敗 ===", f"原因分類：{reason_code}"]
    if result.detail:
        parts.append(f"詳細說明：{result.detail}")
    return "\n".join(parts)


def notify_booking_result(result: BookingResult, output_fn: OutputFn = print) -> None:
    """Emit formatted booking result to console."""
    output_fn(format_booking_result(result))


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


def format_cancel_result(result: CancelResult) -> str:
    """Render CancelResult for console notification."""
    if result.success:
        detail = result.detail or "預約已取消。"
        return f"=== 取消成功 ===\n詳細說明：{detail}"

    reason_code = result.failure_reason.value if result.failure_reason is not None else "UNKNOWN"
    detail = result.detail or "取消未完成。"
    return f"=== 取消失敗 ===\n原因分類：{reason_code}\n詳細說明：{detail}"


def notify_cancel_result(result: CancelResult, output_fn: OutputFn = print) -> None:
    """Emit formatted cancellation result to console."""
    output_fn(format_cancel_result(result))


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
