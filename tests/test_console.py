import io
import os
import re
import threading
import unicodedata
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from vghtpe_booking.console import (
    format_booking_result,
    format_cancel_result,
    format_duration_zh,
    is_interrupt_key_sequence,
    notify_booking_result,
    notify_cancel_result,
    notify_schedule_plan,
    notify_wait_tick,
    prompt_cancel_confirmation,
    prompt_cancel_retry,
    should_use_color,
    tty_interrupt_watcher,
)
from vghtpe_booking.models import (
    BookingResult,
    CancelResult,
    FailureReason,
    ResultRecord,
    SessionPeriod,
)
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


_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*m")


def _display_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def test_should_use_color_respects_env_and_tty(monkeypatch: pytest.MonkeyPatch) -> None:
    class _TtyStream:
        def __init__(self, tty: bool) -> None:
            self._tty = tty

        def isatty(self) -> bool:
            return self._tty

    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    monkeypatch.setenv("TERM", "xterm-256color")
    assert should_use_color(_TtyStream(True)) is True
    assert should_use_color(_TtyStream(False)) is False

    monkeypatch.setenv("TERM", "dumb")
    assert should_use_color(_TtyStream(True)) is False

    monkeypatch.setenv("FORCE_COLOR", "1")
    assert should_use_color(_TtyStream(False)) is True

    monkeypatch.setenv("NO_COLOR", "1")
    assert should_use_color(_TtyStream(True)) is False


def test_format_booking_result_structured_blocks_records_cjk_alignment_and_color() -> None:
    records = (
        ResultRecord(
            visit_date=date(2026, 12, 15),
            weekday="二",
            department="一般內科",
            session=SessionPeriod.MORNING,
            room_number="105",
            doctor_name="周醫師",
            queue_number="040",
            location="第一門診",
            status="已取消",
        ),
        ResultRecord(
            visit_date=date(2027, 1, 4),
            weekday="一",
            department="心臟內科",
            session=SessionPeriod.AFTERNOON,
            room_number="208",
            doctor_name="陳醫師",
            queue_number="088",
            location="第二門診",
            status="已掛號",
        ),
    )
    res = BookingResult(
        success=True,
        queue_number="088",
        room_number="208",
        visit_date=date(2027, 1, 4),
        session=SessionPeriod.AFTERNOON,
        doctor_name="陳醫師",
        department="心臟內科",
        location="第二門診",
        status_code="OK00",
        records=records,
        detail="跳到主要內容 臺北榮民總醫院複診預約掛號查詢及取消服務 整頁原始文字不應傾印",
    )

    plain = format_booking_result(res)
    assert "\x1b[" not in plain
    assert "掛號成功" in plain
    assert "代碼：OK00" in plain
    assert "本次掛號資訊" in plain
    assert "看診日期：2027-01-04（下午診）" in plain
    assert "科別：心臟內科" in plain
    assert "醫師：陳醫師" in plain
    assert "診間：208" in plain
    assert "位置：第二門診" in plain
    assert "看診號：088" in plain
    assert "掛號紀錄" in plain
    assert "已取消" in plain
    assert "已掛號" in plain
    assert "跳到主要內容" not in plain
    assert "訊息：" not in plain

    # Verify CJK/ASCII table rows share uniform display column offsets
    table_rows = [
        line
        for line in plain.splitlines()
        if line.lstrip().startswith(("2026-12-15", "2027-01-04"))
    ]
    assert len(table_rows) == 2
    row_a_prefix = table_rows[0].split("已取消")[0]
    row_b_prefix = table_rows[1].split("已掛號")[0]
    assert _display_width(row_a_prefix) == _display_width(row_b_prefix)

    colored = format_booking_result(res, color=True)
    assert "\x1b[" in colored
    assert "32m" in colored or "42;" in colored
    assert "\x1b[90m" in colored
    assert _ANSI_ESCAPE_RE.sub("", colored) == plain


def test_format_cancel_result_structured_blocks_records_and_color() -> None:
    records = (
        ResultRecord(
            visit_date=date(2027, 1, 4),
            weekday="一",
            department="心臟內科",
            session=SessionPeriod.AFTERNOON,
            room_number="208",
            doctor_name="陳醫師",
            queue_number="088",
            location="第二門診",
            status="已取消",
        ),
        ResultRecord(
            visit_date=date(2027, 1, 10),
            weekday="日",
            department="骨科部",
            session=SessionPeriod.MORNING,
            room_number="101",
            doctor_name="林醫師",
            queue_number="012",
            location="第一門診",
            status="已掛號",
        ),
    )
    res = CancelResult(
        success=True,
        visit_date=date(2027, 1, 4),
        session=SessionPeriod.AFTERNOON,
        department="心臟內科",
        doctor_name="陳醫師",
        room_number="208",
        queue_number="088",
        location="第二門診",
        status_code="OK00",
        records=records,
        detail="跳到主要內容 臺北榮民總醫院複診預約掛號查詢及取消服務 整頁原始文字不應傾印",
    )

    plain = format_cancel_result(res)
    assert "\x1b[" not in plain
    assert "取消成功" in plain
    assert "代碼：OK00" in plain
    assert "已取消掛號資訊" in plain
    assert "看診日期：2027-01-04（下午診）" in plain
    assert "科別：心臟內科" in plain
    assert "醫師：陳醫師" in plain
    assert "診間：208" in plain
    assert "位置：第二門診" in plain
    assert "看診號：088" in plain
    assert "最新掛號紀錄" in plain
    assert "已取消" in plain
    assert "已掛號" in plain
    assert "跳到主要內容" not in plain
    assert "詳細說明：" not in plain

    colored = format_cancel_result(res, color=True)
    assert "\x1b[" in colored
    assert "36m" in colored or "46;" in colored or "33m" in colored
    assert _ANSI_ESCAPE_RE.sub("", colored) == plain


def test_format_failures_with_color_and_notify_auto_color(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    book_fail = BookingResult(
        success=False,
        failure_reason=FailureReason.FULL,
        status_code="E003",
        detail="身分證 A123456789 額滿",
    )
    cancel_fail = CancelResult(
        success=False,
        failure_reason=FailureReason.CAPTCHA_INVALID,
        status_code="E002",
        detail="驗證碼錯誤",
    )

    book_fail_colored = format_booking_result(book_fail, color=True)
    cancel_fail_colored = format_cancel_result(cancel_fail, color=True)
    assert "31m" in book_fail_colored or "41;" in book_fail_colored
    assert "31m" in cancel_fail_colored or "41;" in cancel_fail_colored
    assert "A123456789" not in book_fail_colored
    assert "代碼：E003" in _ANSI_ESCAPE_RE.sub("", book_fail_colored)

    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("FORCE_COLOR", "1")
    captured_lines: list[str] = []
    notify_booking_result(
        BookingResult(success=True, queue_number="01"),
        output_fn=captured_lines.append,
    )
    assert "\x1b[" not in "\n".join(captured_lines)

    notify_booking_result(BookingResult(success=True, queue_number="01"))
    stdout_colored = capsys.readouterr().out
    assert "\x1b[" in stdout_colored

    monkeypatch.setenv("NO_COLOR", "1")
    notify_cancel_result(CancelResult(success=True, detail="已取消"))
    stdout_plain = capsys.readouterr().out
    assert "\x1b[" not in stdout_plain


def test_format_result_strips_ansi_and_control_chars_from_external_fields() -> None:
    malicious_rec = ResultRecord(
        visit_date=date(2027, 1, 4),
        weekday="一\x07",
        department="心臟\x1b[31m內科\x1b[0m",
        session=SessionPeriod.AFTERNOON,
        room_number="208\x08",
        doctor_name="陳醫師\x1b]0;pwn\x07",
        queue_number="088\x7f",
        location="第二\x9b門診",
        status="已掛號\x1b[2J",
    )
    res = BookingResult(
        success=True,
        queue_number="088\x07",
        room_number="208\x1b[31m",
        visit_date=date(2027, 1, 4),
        session=SessionPeriod.AFTERNOON,
        doctor_name="陳醫師\x1b[0m",
        department="心臟內科\x00",
        location="第二門診\x1f",
        status_code="OK00\x1b[31m",
        records=(malicious_rec,),
    )
    rendered = format_booking_result(res, color=False)
    assert "\x1b" not in rendered
    assert "[31m" not in rendered
    assert "[2J" not in rendered
    assert "\x00" not in rendered
    assert "\x07" not in rendered
    assert "\x08" not in rendered
    assert "\x1f" not in rendered
    assert "\x7f" not in rendered
    assert "\x9b" not in rendered
    assert "代碼：OK00" in rendered
    assert "心臟內科" in rendered

    fail_cancel = CancelResult(
        success=False,
        failure_reason=FailureReason.UNKNOWN_ERROR,
        status_code="E001\x1b[31m",
        detail="\x1b[31mFAKE\x1b[0m\x07內容",
    )
    rendered_fail = format_cancel_result(fail_cancel, color=False)
    assert "\x1b" not in rendered_fail
    assert "\x07" not in rendered_fail
    assert "[31m" not in rendered_fail
    assert "FAKE內容" in rendered_fail


def test_matching_record_index_does_not_match_missing_fields() -> None:
    incomplete_row = ResultRecord(
        visit_date=date(2027, 1, 4),
        department="心臟內科",
        session=SessionPeriod.AFTERNOON,
        room_number=None,
        doctor_name=None,
        queue_number=None,
        status="已掛號",
    )
    exact_row = ResultRecord(
        visit_date=date(2027, 1, 4),
        department="心臟內科",
        session=SessionPeriod.AFTERNOON,
        room_number="208",
        doctor_name="陳醫師",
        queue_number="088",
        status="已掛號",
    )
    res = BookingResult(
        success=True,
        visit_date=date(2027, 1, 4),
        session=SessionPeriod.AFTERNOON,
        department="心臟內科",
        doctor_name="陳醫師",
        room_number="208",
        queue_number="088",
        records=(incomplete_row, exact_row),
    )
    rendered = format_booking_result(res)
    data_lines = [line for line in rendered.splitlines() if line.lstrip().startswith("2027-01-04")]
    assert len(data_lines) == 2
    assert "（本次）" not in data_lines[0]
    assert "（本次）" in data_lines[1]


def test_display_width_treats_combining_marks_as_zero_width_and_no_extra_blank_line() -> None:
    rec_combining = ResultRecord(
        visit_date=date(2027, 1, 4),
        department="Cafe\u0301",
        session=SessionPeriod.AFTERNOON,
        room_number="208",
        doctor_name="陳醫師",
        queue_number="088",
        status="已掛號",
    )
    rec_plain = ResultRecord(
        visit_date=date(2027, 1, 5),
        department="Cafe",
        session=SessionPeriod.AFTERNOON,
        room_number="208",
        doctor_name="陳醫師",
        queue_number="089",
        status="已掛號",
    )
    res = BookingResult(success=True, records=(rec_combining, rec_plain))
    rendered = format_booking_result(res)
    lines = rendered.splitlines()
    # No extra blank line between header rule and [掛號紀錄] when card_rows is empty
    assert lines[2] == "=" * 60
    assert lines[3] == "[掛號紀錄]"

    row_a_prefix = next(line for line in lines if "2027-01-04" in line).split("已掛號")[0]
    row_b_prefix = next(line for line in lines if "2027-01-05" in line).split("已掛號")[0]
    assert _display_width(row_a_prefix.replace("\u0301", "")) == _display_width(row_b_prefix)


