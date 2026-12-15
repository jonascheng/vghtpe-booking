from __future__ import annotations

import threading
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from vghtpe_booking.models import (
    BookingRequest,
    BookingResult,
    CancelResult,
    FailureReason,
    PatientCredentials,
    SessionPeriod,
)
from vghtpe_booking.orchestrator import BookingOrchestrator, OrchestratorStatus
from vghtpe_booking.scheduler import BookingScheduler
from vghtpe_booking.security import SecretValue
from vghtpe_booking.validation import parse_birth_date

TAIPEI_TZ = ZoneInfo("Asia/Taipei")


class _FakeClock:
    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


class _FakeClient:
    def __init__(
        self,
        *,
        prewarm_exc: BaseException | None = None,
        book_results: list[BookingResult] | None = None,
        cancel_results: list[CancelResult] | None = None,
        close_exc: BaseException | None = None,
    ) -> None:
        self.prewarm_exc = prewarm_exc
        self.book_results = list(book_results or [])
        self.cancel_results = list(cancel_results or [])
        self.close_exc = close_exc
        self.prewarm_calls = 0
        self.book_calls = 0
        self.cancel_calls = 0
        self.close_calls = 0

    def prewarm(self) -> None:
        self.prewarm_calls += 1
        if self.prewarm_exc is not None:
            raise self.prewarm_exc

    def book(self, _request: BookingRequest) -> BookingResult:
        self.book_calls += 1
        if len(self.book_results) > 1:
            return self.book_results.pop(0)
        return self.book_results[0]

    def cancel(
        self,
        _request: BookingRequest,
        _booking_result: BookingResult | None = None,
    ) -> CancelResult:
        self.cancel_calls += 1
        if len(self.cancel_results) > 1:
            return self.cancel_results.pop(0)
        return self.cancel_results[0]

    def close(self) -> None:
        self.close_calls += 1
        if self.close_exc is not None:
            raise self.close_exc


def _make_request(visit_date: date = date(2026, 8, 28)) -> BookingRequest:
    return BookingRequest(
        credentials=PatientCredentials(
            national_id=SecretValue("A123456789"),
            birth_date=parse_birth_date("1990-05-20", today=date(2026, 12, 8)),
            web_password=SecretValue("Pass1234"),
        ),
        department="心臟內科",
        visit_date=visit_date,
        doctor_name="王小明",
        session=SessionPeriod.MORNING,
    )


def test_orchestrator_full_journey_wait_prewarm_book_and_cancel() -> None:
    clock = _FakeClock(datetime(2026, 7, 31, 23, 55, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(clock=clock, sleep_fn=clock.sleep, poll_interval_seconds=60.0)
    book_ok = BookingResult(
        success=True,
        queue_number="23",
        room_number="105診間",
        visit_date=date(2026, 8, 28),
        session=SessionPeriod.MORNING,
        doctor_name="王小明",
        department="心臟內科",
        detail="掛號成功",
    )
    client = _FakeClient(
        book_results=[book_ok],
        cancel_results=[CancelResult(success=True, detail="已取消預約")],
    )
    outputs: list[str] = []
    req = _make_request()

    orchestrator = BookingOrchestrator(
        scheduler=scheduler,
        client=client,
        input_fn=lambda _: "取消",
        output_fn=outputs.append,
        prewarm_seconds=180.0,
        sleep_fn=clock.sleep,
    )
    outcome = orchestrator.run(req)

    assert outcome.status == OrchestratorStatus.BOOKED_AND_CANCELLED
    assert outcome.exit_code == 0
    assert outcome.booking_result == book_ok
    assert outcome.cancel_result is not None and outcome.cancel_result.success is True
    assert client.prewarm_calls == 1
    assert client.book_calls == 1
    assert client.cancel_calls == 1
    assert client.close_calls == 1
    assert req.credentials.is_cleared

    rendered = "\n".join(outputs)
    assert "排程倒數" in rendered
    assert "掛號成功" in rendered
    assert "取消成功" in rendered
    for secret in ("A123456789", "1990-05-20", "Pass1234"):
        assert secret not in rendered


def test_orchestrator_book_and_keep_with_close_error_still_clears_secrets() -> None:
    clock = _FakeClock(datetime(2026, 8, 1, 0, 5, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(clock=clock, sleep_fn=clock.sleep)
    client = _FakeClient(
        book_results=[BookingResult(success=True, queue_number="08", detail="掛號成功")],
        close_exc=RuntimeError("close failed"),
    )
    req = _make_request()
    outputs: list[str] = []
    orchestrator = BookingOrchestrator(
        scheduler=scheduler,
        client=client,
        input_fn=lambda _: "",
        output_fn=outputs.append,
    )
    outcome = orchestrator.run(req)

    assert outcome.status == OrchestratorStatus.BOOKED_KEPT
    assert outcome.exit_code == 0
    assert client.cancel_calls == 0
    assert client.close_calls == 1
    assert req.credentials.is_cleared


def test_orchestrator_not_schedulable_does_not_open_browser() -> None:
    clock = _FakeClock(datetime(2026, 8, 28, 10, 0, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(clock=clock, sleep_fn=clock.sleep)
    client = _FakeClient()
    req = _make_request()
    orchestrator = BookingOrchestrator(
        scheduler=scheduler,
        client=client,
        output_fn=lambda _: None,
    )
    outcome = orchestrator.run(req)

    assert outcome.status == OrchestratorStatus.NOT_SCHEDULABLE
    assert outcome.exit_code == 1
    assert client.prewarm_calls == 0
    assert client.book_calls == 0
    assert req.credentials.is_cleared


@pytest.mark.parametrize(
    ("exc", "expected_status", "expected_code"),
    [
        (TimeoutError("CF timeout"), OrchestratorStatus.PREWARM_FAILED, 1),
        (RuntimeError("HTTP 429"), OrchestratorStatus.PREWARM_FAILED, 1),
        (InterruptedError("aborted"), OrchestratorStatus.ABORTED, 130),
        (KeyboardInterrupt(), OrchestratorStatus.ABORTED, 130),
    ],
)
def test_orchestrator_handles_prewarm_failures_and_aborts(
    exc: BaseException,
    expected_status: OrchestratorStatus,
    expected_code: int,
) -> None:
    clock = _FakeClock(datetime(2026, 8, 1, 0, 1, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(clock=clock, sleep_fn=clock.sleep)
    client = _FakeClient(prewarm_exc=exc)
    req = _make_request()
    orchestrator = BookingOrchestrator(
        scheduler=scheduler,
        client=client,
        output_fn=lambda _: None,
    )
    outcome = orchestrator.run(req)

    assert outcome.status == expected_status
    assert outcome.exit_code == expected_code
    assert client.book_calls == 0
    assert client.close_calls == 1
    assert req.credentials.is_cleared


def test_orchestrator_h3_retries_slot_not_found_and_stops_on_non_retryable() -> None:
    clock = _FakeClock(datetime(2026, 8, 1, 0, 0, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(clock=clock, sleep_fn=clock.sleep)
    sleeps: list[float] = []

    def retry_sleep(dt: float) -> None:
        sleeps.append(dt)
        clock.sleep(dt)

    client = _FakeClient(
        book_results=[
            BookingResult(
                success=False,
                failure_reason=FailureReason.SLOT_NOT_FOUND,
                detail="尚未刷新",
            ),
            BookingResult(
                success=False,
                failure_reason=FailureReason.SLOT_NOT_FOUND,
                detail="尚未刷新",
            ),
            BookingResult(success=True, queue_number="01", detail="掛號成功"),
        ]
    )
    req = _make_request()
    orchestrator = BookingOrchestrator(
        scheduler=scheduler,
        client=client,
        input_fn=lambda _: "keep",
        output_fn=lambda _: None,
        open_retry_attempts=3,
        open_retry_interval_seconds=1.5,
        sleep_fn=retry_sleep,
    )
    outcome = orchestrator.run(req)
    assert outcome.status == OrchestratorStatus.BOOKED_KEPT
    assert client.book_calls == 3
    assert sleeps == [1.5, 1.5]

    for reason in (
        FailureReason.FULL,
        FailureReason.CLOSED_OR_LEAVE,
        FailureReason.PAST_CUTOFF,
        FailureReason.DUPLICATE_BOOKING,
        FailureReason.CAPTCHA_INVALID,
        FailureReason.PATIENT_NOT_FOUND,
        FailureReason.SUSPENDED,
    ):
        c2 = _FakeClient(
            book_results=[BookingResult(success=False, failure_reason=reason, detail=reason.value)]
        )
        req2 = _make_request()
        o2 = BookingOrchestrator(
            scheduler=scheduler,
            client=c2,
            output_fn=lambda _: None,
            open_retry_attempts=3,
        )
        res2 = o2.run(req2)
        assert res2.status == OrchestratorStatus.BOOKING_FAILED
        assert res2.exit_code == 1
        assert c2.book_calls == 1


def test_orchestrator_cancel_retry_once_and_abort_paths() -> None:
    clock = _FakeClock(datetime(2026, 8, 1, 0, 5, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(clock=clock, sleep_fn=clock.sleep)

    # Cancel fails once with CAPTCHA_INVALID -> user chooses retry -> succeeds
    inputs = iter(["y", "重試"])
    client = _FakeClient(
        book_results=[BookingResult(success=True, queue_number="10", detail="掛號成功")],
        cancel_results=[
            CancelResult(
                success=False,
                failure_reason=FailureReason.CAPTCHA_INVALID,
                detail="驗證碼錯",
            ),
            CancelResult(success=True, detail="取消成功"),
        ],
    )
    req = _make_request()
    orchestrator = BookingOrchestrator(
        scheduler=scheduler,
        client=client,
        input_fn=lambda _: next(inputs),
        output_fn=lambda _: None,
    )
    outcome = orchestrator.run(req)
    assert outcome.status == OrchestratorStatus.BOOKED_AND_CANCELLED
    assert outcome.exit_code == 0
    assert client.cancel_calls == 2

    # Cancel fails and user declines retry -> CANCEL_FAILED
    inputs2 = iter(["y", "n"])
    client2 = _FakeClient(
        book_results=[BookingResult(success=True, queue_number="10", detail="掛號成功")],
        cancel_results=[
            CancelResult(
                success=False,
                failure_reason=FailureReason.CAPTCHA_INVALID,
                detail="驗證碼錯",
            ),
        ],
    )
    req2 = _make_request()
    outcome2 = BookingOrchestrator(
        scheduler=scheduler,
        client=client2,
        input_fn=lambda _: next(inputs2),
        output_fn=lambda _: None,
    ).run(req2)
    assert outcome2.status == OrchestratorStatus.CANCEL_FAILED
    assert outcome2.exit_code == 1

    # Stop event during wait -> ABORTED
    stop_event = threading.Event()
    stop_event.set()
    sched_aborted = BookingScheduler(clock=clock, stop_event=stop_event)
    req3 = _make_request()
    outcome3 = BookingOrchestrator(
        scheduler=sched_aborted,
        client=_FakeClient(),
        output_fn=lambda _: None,
        stop_event=stop_event,
    ).run(req3)
    assert outcome3.status == OrchestratorStatus.ABORTED
    assert outcome3.exit_code == 130
    assert req3.credentials.is_cleared


def test_orchestrator_parameter_guards_and_cutoff_during_wait() -> None:
    clock = _FakeClock(datetime(2026, 7, 31, 23, 55, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(clock=clock, sleep_fn=clock.sleep)
    with pytest.raises(ValueError, match="open_retry_attempts"):
        BookingOrchestrator(scheduler=scheduler, client=_FakeClient(), open_retry_attempts=0)
    with pytest.raises(ValueError, match="open_retry_interval_seconds"):
        BookingOrchestrator(
            scheduler=scheduler,
            client=_FakeClient(),
            open_retry_interval_seconds=1.0,
        )

    # Sleep jumps past cutoff during wait -> BOOKING_FAILED with PAST_CUTOFF
    def sleep_past_cutoff(_seconds: float) -> None:
        clock.now = datetime(2026, 8, 28, 10, 5, 0, tzinfo=TAIPEI_TZ)

    sched_jump = BookingScheduler(clock=clock, sleep_fn=sleep_past_cutoff)
    c_jump = _FakeClient()
    req = _make_request()
    outcome = BookingOrchestrator(
        scheduler=sched_jump,
        client=c_jump,
        output_fn=lambda _: None,
    ).run(req)
    assert outcome.status == OrchestratorStatus.BOOKING_FAILED
    assert outcome.exit_code == 1
    assert outcome.booking_result is not None
    assert outcome.booking_result.failure_reason == FailureReason.PAST_CUTOFF
    assert c_jump.book_calls == 0


def test_orchestrator_stops_retry_on_cross_midnight_past_date_and_exhausted_slots() -> None:
    # 1. Cross-midnight during retry sleep -> PAST_DATE -> stops before 2nd book()
    clock = _FakeClock(datetime(2026, 8, 28, 9, 58, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(clock=clock, sleep_fn=clock.sleep)

    def jump_to_next_day(_dt: float) -> None:
        clock.now = datetime(2026, 8, 29, 0, 1, 0, tzinfo=TAIPEI_TZ)

    client_cross = _FakeClient(
        book_results=[
            BookingResult(
                success=False,
                failure_reason=FailureReason.SLOT_NOT_FOUND,
                detail="無時段",
            ),
            BookingResult(success=True, queue_number="99", detail="不應執行"),
        ]
    )
    req = _make_request(visit_date=date(2026, 8, 28))
    outcome_cross = BookingOrchestrator(
        scheduler=scheduler,
        client=client_cross,
        output_fn=lambda _: None,
        open_retry_attempts=3,
        sleep_fn=jump_to_next_day,
    ).run(req)
    assert outcome_cross.status == OrchestratorStatus.BOOKING_FAILED
    assert outcome_cross.exit_code == 1
    assert client_cross.book_calls == 1

    # 2. SLOT_NOT_FOUND exhausts all retries -> BOOKING_FAILED (exit 1)
    clock2 = _FakeClock(datetime(2026, 8, 1, 0, 0, 0, tzinfo=TAIPEI_TZ))
    sched2 = BookingScheduler(clock=clock2, sleep_fn=clock2.sleep)
    client_exhaust = _FakeClient(
        book_results=[
            BookingResult(
                success=False,
                failure_reason=FailureReason.SLOT_NOT_FOUND,
                detail="無時段",
            ),
        ]
        * 3
    )
    req2 = _make_request(visit_date=date(2026, 8, 28))
    outcome_exhaust = BookingOrchestrator(
        scheduler=sched2,
        client=client_exhaust,
        output_fn=lambda _: None,
        open_retry_attempts=3,
        sleep_fn=clock2.sleep,
    ).run(req2)
    assert outcome_exhaust.status == OrchestratorStatus.BOOKING_FAILED
    assert outcome_exhaust.exit_code == 1
    assert client_exhaust.book_calls == 3


def test_orchestrator_cancel_user_aborted_retry_interrupt_and_close_base_exception() -> None:
    clock = _FakeClock(datetime(2026, 8, 1, 0, 5, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(clock=clock, sleep_fn=clock.sleep)

    # 1. cancel() returns USER_ABORTED -> exit 130 ABORTED
    client_abort_cancel = _FakeClient(
        book_results=[BookingResult(success=True, queue_number="10", detail="掛號成功")],
        cancel_results=[
            CancelResult(
                success=False,
                failure_reason=FailureReason.USER_ABORTED,
                detail="視窗關閉",
            )
        ],
    )
    req1 = _make_request()
    res1 = BookingOrchestrator(
        scheduler=scheduler,
        client=client_abort_cancel,
        input_fn=lambda _: "取消",
        output_fn=lambda _: None,
    ).run(req1)
    assert res1.status == OrchestratorStatus.ABORTED
    assert res1.exit_code == 130
    assert req1.credentials.is_cleared

    # 2. KeyboardInterrupt during prompt_cancel_retry -> ABORTED (130)
    inputs_iter = iter(["取消"])

    def interrupt_on_retry(_prompt: str) -> str:
        try:
            return next(inputs_iter)
        except StopIteration as exc:
            raise KeyboardInterrupt() from exc

    client_retry_int = _FakeClient(
        book_results=[BookingResult(success=True, queue_number="10", detail="掛號成功")],
        cancel_results=[
            CancelResult(
                success=False,
                failure_reason=FailureReason.CAPTCHA_INVALID,
                detail="驗證碼錯",
            )
        ],
    )
    req2 = _make_request()
    res2 = BookingOrchestrator(
        scheduler=scheduler,
        client=client_retry_int,
        input_fn=interrupt_on_retry,
        output_fn=lambda _: None,
    ).run(req2)
    assert res2.status == OrchestratorStatus.ABORTED
    assert res2.exit_code == 130
    assert req2.credentials.is_cleared

    # 3. client.close() raising BaseException (KeyboardInterrupt) still clears request secrets
    client_close_int = _FakeClient(
        book_results=[BookingResult(success=True, queue_number="10", detail="掛號成功")],
        close_exc=KeyboardInterrupt(),
    )
    req3 = _make_request()
    with pytest.raises(KeyboardInterrupt):
        BookingOrchestrator(
            scheduler=scheduler,
            client=client_close_int,
            input_fn=lambda _: "n",
            output_fn=lambda _: None,
        ).run(req3)
    assert req3.credentials.is_cleared


def test_orchestrator_pty_bopomofo_kitty_ctrl_c_aborts_wait_quickly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import os
    import time

    if os.name != "posix":
        pytest.skip("POSIX PTY required")

    import pty
    import termios

    master_fd, slave_fd = pty.openpty()
    try:
        before_attrs = termios.tcgetattr(slave_fd)
        stop_event = threading.Event()
        start_now = datetime(2026, 7, 31, 20, 0, 0, tzinfo=TAIPEI_TZ)
        scheduler = BookingScheduler(
            clock=lambda: start_now,
            stop_event=stop_event,
            poll_interval_seconds=1.0,
        )
        client = _FakeClient()
        req = _make_request()
        outputs: list[str] = []

        def trigger_kitty_ctrl_c() -> None:
            time.sleep(0.05)
            os.write(master_fd, b"\x1b[12559;5u")

        with os.fdopen(slave_fd, "rb", buffering=0) as slave_stream:
            monkeypatch.setattr("sys.stdin", slave_stream)
            sender = threading.Thread(target=trigger_kitty_ctrl_c, daemon=True)
            sender.start()
            t0 = time.monotonic()
            outcome = BookingOrchestrator(
                scheduler=scheduler,
                client=client,
                input_fn=input,
                output_fn=outputs.append,
                prewarm_seconds=180.0,
                stop_event=stop_event,
            ).run(req)
            elapsed = time.monotonic() - t0
            sender.join(timeout=1.0)
            after_attrs = termios.tcgetattr(slave_fd)

        lflag_mask = termios.ICANON | termios.ECHO | termios.ISIG
        assert outcome.status == OrchestratorStatus.ABORTED
        assert outcome.exit_code == 130
        assert elapsed < 0.8
        assert stop_event.is_set()
        assert after_attrs[0:3] == before_attrs[0:3]
        assert (after_attrs[3] & lflag_mask) == (before_attrs[3] & lflag_mask)
        assert after_attrs[4:] == before_attrs[4:]
        assert req.credentials.is_cleared
        assert any("已中斷" in line for line in outputs)
    finally:
        os.close(master_fd)
