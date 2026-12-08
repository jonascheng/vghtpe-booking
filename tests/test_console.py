from datetime import date, datetime
from zoneinfo import ZoneInfo

from vghtpe_booking.console import (
    notify_booking_result,
    notify_cancel_result,
    notify_schedule_plan,
    prompt_cancel_confirmation,
    prompt_cancel_retry,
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

    import pytest

    def raise_interrupt(_prompt: str) -> str:
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        prompt_cancel_retry(input_fn=raise_interrupt, output_fn=lambda _: None)


