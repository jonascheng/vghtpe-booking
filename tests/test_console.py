import io
import os
import threading
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from vghtpe_booking.console import (
    format_duration_zh,
    is_interrupt_key_sequence,
    notify_booking_result,
    notify_cancel_result,
    notify_schedule_plan,
    notify_wait_tick,
    prompt_cancel_confirmation,
    prompt_cancel_retry,
    tty_interrupt_watcher,
)
from vghtpe_booking.models import BookingResult, CancelResult, FailureReason, SessionPeriod
from vghtpe_booking.scheduler import compute_schedule

TAIPEI_TZ = ZoneInfo("Asia/Taipei")


def test_notify_booking_result_success_and_failure() -> None:
    lines: list[str] = []
    ok = BookingResult(
        success=True,
        queue_number="18",
        room_number="203",
        visit_date=date(2026, 12, 20),
        session=SessionPeriod.MORNING,
        doctor_name="王小明",
        department="心臟內科",
        detail="完成預約",
    )
    notify_booking_result(ok, output_fn=lines.append)
    rendered_ok = "\n".join(lines)
    assert "掛號成功" in rendered_ok
    assert "18" in rendered_ok
    assert "203" in rendered_ok
    assert "2026-12-20" in rendered_ok
    assert "上午診" in rendered_ok
    assert "王小明" in rendered_ok
    assert "心臟內科" in rendered_ok

    fail_lines: list[str] = []
    fail = BookingResult(
        success=False,
        failure_reason=FailureReason.FULL,
        detail="該診已額滿，建議改掛其他時段。",
    )
    notify_booking_result(fail, output_fn=fail_lines.append)
    rendered_fail = "\n".join(fail_lines)
    assert "掛號失敗" in rendered_fail
    assert "FULL" in rendered_fail
    assert "額滿" in rendered_fail


def test_prompt_cancel_confirmation_accepts_cancel_keywords_and_rejects_others() -> None:
    for word in ("取消", "cancel", "CANCEL", "y", "yes", " YES "):
        outputs: list[str] = []
        assert (
            prompt_cancel_confirmation(
                input_fn=lambda _, val=word: val,
                output_fn=outputs.append,
            )
            is True
        )

    for word in ("", "n", "no", "保留", "keep"):
        outputs = []
        assert (
            prompt_cancel_confirmation(
                input_fn=lambda _, val=word: val,
                output_fn=outputs.append,
            )
            is False
        )
        assert any("保留" in line for line in outputs)


def test_notify_cancel_result_renders_status() -> None:
    lines: list[str] = []
    notify_cancel_result(CancelResult(success=True, detail="已取消預約"), output_fn=lines.append)
    assert "取消成功" in "\n".join(lines)

    fail_lines: list[str] = []
    notify_cancel_result(
        CancelResult(
            success=False,
            failure_reason=FailureReason.CAPTCHA_ERROR,
            detail="驗證碼輸入錯誤",
        ),
        output_fn=fail_lines.append,
    )
    rendered = "\n".join(fail_lines)
    assert "取消失敗" in rendered
    assert "CAPTCHA_ERROR" in rendered


def test_notify_schedule_plan_renders_all_statuses() -> None:
    waiting = compute_schedule(
        date(2026, 8, 28),
        SessionPeriod.MORNING,
        now=datetime(2026, 7, 31, 23, 50, 0, tzinfo=TAIPEI_TZ),
    )
    open_now = compute_schedule(
        date(2026, 8, 28),
        SessionPeriod.MORNING,
        now=datetime(2026, 8, 1, 0, 0, 0, tzinfo=TAIPEI_TZ),
    )
    past = compute_schedule(
        date(2026, 12, 8),
        SessionPeriod.MORNING,
        now=datetime(2026, 12, 8, 10, 0, 0, tzinfo=TAIPEI_TZ),
    )

    lines: list[str] = []
    notify_schedule_plan(waiting, output_fn=lines.append)
    notify_schedule_plan(open_now, output_fn=lines.append)
    notify_schedule_plan(past, output_fn=lines.append)

    assert "已排程等待開放" in lines[0]
    assert "目前已開放掛號" in lines[1]
    assert "無法排程" in lines[2]


def test_prompt_cancel_confirmation_handles_eof_and_keyboard_interrupt() -> None:
    for exc in (EOFError(), KeyboardInterrupt()):
        outputs: list[str] = []

        def raise_exc(_prompt: str, err: BaseException = exc) -> str:
            raise err

        assert prompt_cancel_confirmation(input_fn=raise_exc, output_fn=outputs.append) is False
        assert any("保留" in line for line in outputs)


def test_prompt_cancel_retry_accepts_retry_keywords() -> None:
    for word in ("重試", "retry", "y", "yes", "取消", "cancel"):
        assert (
            prompt_cancel_retry(input_fn=lambda _, val=word: val, output_fn=lambda _: None) is True
        )
    for word in ("", "n", "no"):
        assert (
            prompt_cancel_retry(input_fn=lambda _, val=word: val, output_fn=lambda _: None) is False
        )

    def raise_interrupt(_prompt: str) -> str:
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        prompt_cancel_retry(input_fn=raise_interrupt, output_fn=lambda _: None)


@pytest.mark.parametrize(
    ("remaining_seconds", "expected"),
    [
        (-5, "0 秒"),
        (0, "0 秒"),
        (45, "45 秒"),
        (60, "1 分 0 秒"),
        (5297, "1 小時 28 分 17 秒"),
        (5267, "1 小時 27 分 47 秒"),
        (90061, "1 天 1 小時 1 分 1 秒"),
        (5297.9, "1 小時 28 分 17 秒"),
    ],
)
def test_format_duration_zh_and_notify_wait_tick(
    remaining_seconds: float,
    expected: str,
) -> None:
    assert format_duration_zh(remaining_seconds) == expected

    lines: list[str] = []
    notify_wait_tick(remaining_seconds, output_fn=lines.append)
    assert lines == [f"[排程倒數] 距離開放掛號尚餘 {expected}..."]


@pytest.mark.parametrize(
    ("seq", "expected"),
    [
        (b"\x03", True),
        (b"\x1b[12559;5u", True),
        (b"\x1b[12559::99;5u", True),
        (b"\x1b[99;5u", True),
        (b"\x1b[67;6u", True),
        (b"abc\x1b[12559;5u", True),
        (b"c", False),
        (b"\x1b[99;3u", False),
        (b"\x1b[97;5u", False),
        (b"\x1b[12559;1u", False),
    ],
)
def test_is_interrupt_key_sequence_positive_and_negative(seq: bytes, expected: bool) -> None:
    assert is_interrupt_key_sequence(seq) is expected


def test_tty_interrupt_watcher_noop_when_non_tty_or_disabled() -> None:
    stop_event = threading.Event()
    fake_stream = io.StringIO("\x03")
    with tty_interrupt_watcher(stop_event, enabled=True, stream=fake_stream):
        assert not stop_event.is_set()
    with tty_interrupt_watcher(stop_event, enabled=False, stream=fake_stream):
        assert not stop_event.is_set()


@pytest.mark.skipif(os.name != "posix", reason="POSIX PTY required")
def test_tty_interrupt_watcher_pty_wakes_on_kitty_bopomofo_ctrl_c_and_restores_termios() -> None:
    import pty
    import termios

    master_fd, slave_fd = pty.openpty()
    try:
        before_attrs = termios.tcgetattr(slave_fd)
        stop_event = threading.Event()
        with os.fdopen(slave_fd, "rb", buffering=0) as slave_stream:
            with tty_interrupt_watcher(
                stop_event, enabled=True, stream=slave_stream, poll_interval=0.01
            ):
                during_attrs = termios.tcgetattr(slave_fd)
                assert (during_attrs[3] & (termios.ICANON | termios.ECHO)) == 0
                os.write(master_fd, b"\x1b[12559;5u")
                assert stop_event.wait(timeout=0.5) is True
            after_attrs = termios.tcgetattr(slave_fd)
        lflag_mask = termios.ICANON | termios.ECHO | termios.ISIG
        assert after_attrs[0:3] == before_attrs[0:3]
        assert (after_attrs[3] & lflag_mask) == (before_attrs[3] & lflag_mask)
        assert after_attrs[4:] == before_attrs[4:]
    finally:
        os.close(master_fd)


