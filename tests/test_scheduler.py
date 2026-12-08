import threading
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from vghtpe_booking.models import SessionPeriod
from vghtpe_booking.scheduler import (
    BookingScheduler,
    ScheduleError,
    SchedulePlan,
    ScheduleStatus,
    WaitOutcome,
    compute_schedule,
)

TAIPEI_TZ = ZoneInfo("Asia/Taipei")


def test_compute_schedule_27_days_rule_examples_and_calendar_edges() -> None:
    # Official example: 8/1 can book up to 8/28 inclusive -> 8/28 opens at 8/1 00:00:00
    now = datetime(2026, 7, 31, 23, 55, 0, tzinfo=TAIPEI_TZ)
    plan = compute_schedule(
        visit_date=date(2026, 8, 28),
        session=SessionPeriod.MORNING,
        now=now,
        prewarm_seconds=180,
    )
    assert plan.status == ScheduleStatus.WAITING_OPEN
    assert plan.open_at == datetime(2026, 8, 1, 0, 0, 0, tzinfo=TAIPEI_TZ)
    assert plan.prewarm_at == datetime(2026, 7, 31, 23, 57, 0, tzinfo=TAIPEI_TZ)
    assert plan.cutoff_at == datetime(2026, 8, 28, 10, 0, 0, tzinfo=TAIPEI_TZ)
    assert plan.error_message is None

    # Exact 00:00:00 on day-27 -> already open
    exact_open = compute_schedule(
        visit_date=date(2026, 8, 28),
        session=SessionPeriod.MORNING,
        now=datetime(2026, 8, 1, 0, 0, 0, tzinfo=TAIPEI_TZ),
    )
    assert exact_open.status == ScheduleStatus.OPEN_NOW

    # Leap year (2024-03-20 - 27 days = 2024-02-22)
    leap_plan = compute_schedule(
        visit_date=date(2024, 3, 20),
        session=SessionPeriod.AFTERNOON,
        now=datetime(2024, 2, 21, 12, 0, 0, tzinfo=TAIPEI_TZ),
    )
    assert leap_plan.open_at == datetime(2024, 2, 22, 0, 0, 0, tzinfo=TAIPEI_TZ)
    assert leap_plan.cutoff_at == datetime(2024, 3, 20, 15, 0, 0, tzinfo=TAIPEI_TZ)

    # Non-leap year (2025-03-20 - 27 days = 2025-02-21)
    non_leap_plan = compute_schedule(
        visit_date=date(2025, 3, 20),
        session=SessionPeriod.EVENING,
        now=datetime(2025, 2, 20, 12, 0, 0, tzinfo=TAIPEI_TZ),
    )
    assert non_leap_plan.open_at == datetime(2025, 2, 21, 0, 0, 0, tzinfo=TAIPEI_TZ)
    assert non_leap_plan.cutoff_at == datetime(2025, 3, 20, 19, 0, 0, tzinfo=TAIPEI_TZ)

    # Cross-year (2027-01-10 - 27 days = 2026-12-14)
    cross_year = compute_schedule(
        visit_date=date(2027, 1, 10),
        session=SessionPeriod.ANY,
        now=datetime(2026, 12, 8, 9, 0, 0, tzinfo=TAIPEI_TZ),
    )
    assert cross_year.open_at == datetime(2026, 12, 14, 0, 0, 0, tzinfo=TAIPEI_TZ)
    assert cross_year.cutoff_at == datetime(2027, 1, 10, 19, 0, 0, tzinfo=TAIPEI_TZ)


@pytest.mark.parametrize(
    ("session", "now_dt", "expected_status"),
    [
        (
            SessionPeriod.MORNING,
            datetime(2026, 12, 8, 9, 59, 59, tzinfo=TAIPEI_TZ),
            ScheduleStatus.OPEN_NOW,
        ),
        (
            SessionPeriod.MORNING,
            datetime(2026, 12, 8, 10, 0, 0, tzinfo=TAIPEI_TZ),
            ScheduleStatus.PAST_CUTOFF,
        ),
        (
            SessionPeriod.AFTERNOON,
            datetime(2026, 12, 8, 14, 59, 59, tzinfo=TAIPEI_TZ),
            ScheduleStatus.OPEN_NOW,
        ),
        (
            SessionPeriod.AFTERNOON,
            datetime(2026, 12, 8, 15, 0, 0, tzinfo=TAIPEI_TZ),
            ScheduleStatus.PAST_CUTOFF,
        ),
        (
            SessionPeriod.EVENING,
            datetime(2026, 12, 8, 18, 59, 59, tzinfo=TAIPEI_TZ),
            ScheduleStatus.OPEN_NOW,
        ),
        (
            SessionPeriod.EVENING,
            datetime(2026, 12, 8, 19, 0, 0, tzinfo=TAIPEI_TZ),
            ScheduleStatus.PAST_CUTOFF,
        ),
        (
            SessionPeriod.ANY,
            datetime(2026, 12, 8, 18, 59, 59, tzinfo=TAIPEI_TZ),
            ScheduleStatus.OPEN_NOW,
        ),
        (
            SessionPeriod.ANY,
            datetime(2026, 12, 8, 19, 0, 0, tzinfo=TAIPEI_TZ),
            ScheduleStatus.PAST_CUTOFF,
        ),
    ],
)
def test_compute_schedule_same_day_cutoff_rules(
    session: SessionPeriod,
    now_dt: datetime,
    expected_status: ScheduleStatus,
) -> None:
    plan = compute_schedule(visit_date=date(2026, 12, 8), session=session, now=now_dt)
    assert plan.status == expected_status
    if expected_status == ScheduleStatus.PAST_CUTOFF:
        assert plan.error_message is not None


def test_compute_schedule_rejects_past_date_and_converts_utc() -> None:
    past = compute_schedule(
        visit_date=date(2026, 12, 7),
        session=SessionPeriod.ANY,
        now=datetime(2026, 12, 8, 0, 1, 0, tzinfo=TAIPEI_TZ),
    )
    assert past.status == ScheduleStatus.PAST_DATE
    assert past.error_message is not None

    # UTC 2026-07-31T16:00:00Z == Asia/Taipei 2026-08-01T00:00:00+08:00
    utc_open = compute_schedule(
        visit_date=date(2026, 8, 28),
        session=SessionPeriod.MORNING,
        now=datetime(2026, 7, 31, 16, 0, 0, tzinfo=UTC),
    )
    assert utc_open.status == ScheduleStatus.OPEN_NOW


class FakeClock:
    def __init__(self, start: datetime) -> None:
        self.now = start
        self.sleep_calls: list[float] = []

    def __call__(self) -> datetime:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleep_calls.append(seconds)
        self.now += timedelta(seconds=seconds)


def test_booking_scheduler_waits_for_prewarm_then_open_using_injected_clock() -> None:
    clock = FakeClock(datetime(2026, 7, 31, 23, 50, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(
        clock=clock,
        sleep_fn=clock.sleep,
        poll_interval_seconds=60.0,
    )
    plan = scheduler.plan(
        visit_date=date(2026, 8, 28),
        session=SessionPeriod.MORNING,
        prewarm_seconds=180.0,
    )
    assert plan.status == ScheduleStatus.WAITING_OPEN

    prewarm_at_calls: list[datetime] = []

    def on_prewarm(p: SchedulePlan) -> None:
        assert p == plan
        prewarm_at_calls.append(clock())

    outcome = scheduler.wait_for_window(plan, on_prewarm=on_prewarm)

    assert outcome == WaitOutcome.OPENED
    assert prewarm_at_calls == [datetime(2026, 7, 31, 23, 57, 0, tzinfo=TAIPEI_TZ)]
    assert clock() == datetime(2026, 8, 1, 0, 0, 0, tzinfo=TAIPEI_TZ)


def test_booking_scheduler_raises_on_past_or_cutoff() -> None:
    clock = FakeClock(datetime(2026, 12, 8, 10, 0, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(clock=clock, sleep_fn=clock.sleep)
    plan = scheduler.plan(visit_date=date(2026, 12, 8), session=SessionPeriod.MORNING)

    with pytest.raises(ScheduleError) as exc_info:
        scheduler.wait_for_window(plan)
    assert exc_info.value.status == ScheduleStatus.PAST_CUTOFF


def test_booking_scheduler_returns_already_open_and_triggers_prewarm() -> None:
    clock = FakeClock(datetime(2026, 8, 1, 0, 5, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(clock=clock, sleep_fn=clock.sleep)
    plan = scheduler.plan(visit_date=date(2026, 8, 28), session=SessionPeriod.MORNING)

    called = False

    def on_prewarm(_: SchedulePlan) -> None:
        nonlocal called
        called = True

    outcome = scheduler.wait_for_window(plan, on_prewarm=on_prewarm)
    assert outcome == WaitOutcome.ALREADY_OPEN
    assert called
    assert clock.sleep_calls == []


def test_booking_scheduler_graceful_stop_event_and_keyboard_interrupt() -> None:
    stop_event = threading.Event()
    clock = FakeClock(datetime(2026, 7, 31, 23, 50, 0, tzinfo=TAIPEI_TZ))

    def sleep_and_cancel(seconds: float) -> None:
        clock.sleep(seconds)
        stop_event.set()

    scheduler = BookingScheduler(
        clock=clock,
        sleep_fn=sleep_and_cancel,
        stop_event=stop_event,
        poll_interval_seconds=10.0,
    )
    plan = scheduler.plan(visit_date=date(2026, 8, 28), session=SessionPeriod.MORNING)
    assert scheduler.wait_for_window(plan) == WaitOutcome.CANCELLED

    # KeyboardInterrupt during sleep should also cancel gracefully
    def sleep_raise_interrupt(_seconds: float) -> None:
        raise KeyboardInterrupt()

    scheduler2 = BookingScheduler(clock=clock, sleep_fn=sleep_raise_interrupt)
    assert scheduler2.wait_for_window(plan) == WaitOutcome.CANCELLED


def test_booking_scheduler_default_sleep_wakes_immediately_on_stop_event() -> None:
    stop_event = threading.Event()
    now = datetime(2026, 7, 31, 23, 50, 0, tzinfo=TAIPEI_TZ)
    scheduler = BookingScheduler(
        clock=lambda: now,
        stop_event=stop_event,
        poll_interval_seconds=60.0,
    )
    plan = scheduler.plan(visit_date=date(2026, 8, 28), session=SessionPeriod.MORNING)

    timer = threading.Timer(0.02, stop_event.set)
    timer.start()
    try:
        outcome = scheduler.wait_for_window(plan)
    finally:
        timer.cancel()

    assert outcome == WaitOutcome.CANCELLED


def test_wait_for_window_raises_past_cutoff_if_clock_jumps_past_cutoff() -> None:
    clock = FakeClock(datetime(2026, 8, 1, 0, 0, 0, tzinfo=TAIPEI_TZ))
    # Plan for 2026-08-28 MORNING: open_at=2026-08-01 00:00, cutoff_at=2026-08-28 10:00
    pre_open_clock = FakeClock(datetime(2026, 7, 31, 23, 59, 0, tzinfo=TAIPEI_TZ))

    def sleep_jump_past_cutoff(_seconds: float) -> None:
        # Simulate machine sleep past the visit date cutoff (2026-08-28 10:05).
        pre_open_clock.now = datetime(2026, 8, 28, 10, 5, 0, tzinfo=TAIPEI_TZ)

    scheduler = BookingScheduler(clock=pre_open_clock, sleep_fn=sleep_jump_past_cutoff)
    plan = scheduler.plan(visit_date=date(2026, 8, 28), session=SessionPeriod.MORNING)
    assert plan.status == ScheduleStatus.WAITING_OPEN

    with pytest.raises(ScheduleError) as exc_info:
        scheduler.wait_for_window(plan)
    assert exc_info.value.status == ScheduleStatus.PAST_CUTOFF

    # Also if OPEN_NOW plan is passed after clock moved past cutoff_at
    late_scheduler = BookingScheduler(
        clock=lambda: datetime(2026, 8, 28, 10, 0, 0, tzinfo=TAIPEI_TZ)
    )
    open_plan = compute_schedule(
        visit_date=date(2026, 8, 28),
        session=SessionPeriod.MORNING,
        now=clock(),
    )
    with pytest.raises(ScheduleError) as exc_info2:
        late_scheduler.wait_for_window(open_plan)
    assert exc_info2.value.status == ScheduleStatus.PAST_CUTOFF


def test_wait_for_window_open_now_handles_keyboard_interrupt_in_prewarm() -> None:
    clock = FakeClock(datetime(2026, 8, 1, 0, 5, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(clock=clock, sleep_fn=clock.sleep)
    plan = scheduler.plan(visit_date=date(2026, 8, 28), session=SessionPeriod.MORNING)

    def interrupt_prewarm(_: SchedulePlan) -> None:
        raise KeyboardInterrupt()

    assert scheduler.wait_for_window(plan, on_prewarm=interrupt_prewarm) == WaitOutcome.CANCELLED


def test_scheduler_parameter_guards() -> None:
    naive_dt = datetime(2026, 8, 1, 0, 0, 0)
    with pytest.raises(ValueError, match="prewarm_seconds"):
        compute_schedule(
            date(2026, 8, 28),
            now=datetime(2026, 8, 1, 0, 0, tzinfo=TAIPEI_TZ),
            prewarm_seconds=-1,
        )
    with pytest.raises(ValueError, match="timezone-aware"):
        compute_schedule(date(2026, 8, 28), now=naive_dt)
    with pytest.raises(ValueError, match="poll_interval_seconds"):
        BookingScheduler(poll_interval_seconds=0)

    bad_scheduler = BookingScheduler(clock=lambda: naive_dt)
    with pytest.raises(ValueError, match="timezone-aware"):
        bad_scheduler.plan(date(2026, 8, 28))


def test_wait_for_window_emits_throttled_wait_ticks() -> None:
    clock = FakeClock(datetime(2026, 7, 31, 23, 55, 0, tzinfo=TAIPEI_TZ))
    scheduler = BookingScheduler(
        clock=clock,
        sleep_fn=clock.sleep,
        poll_interval_seconds=30.0,
    )
    plan = scheduler.plan(
        visit_date=date(2026, 8, 28),
        session=SessionPeriod.MORNING,
        prewarm_seconds=180.0,
    )
    ticks: list[float] = []
    outcome = scheduler.wait_for_window(
        plan,
        on_wait_tick=lambda remaining, _p: ticks.append(remaining),
        wait_tick_interval_seconds=120.0,
    )
    assert outcome == WaitOutcome.OPENED
    # At 23:55:00 remaining=300s, at 23:57:00 remaining=180s, at 23:59:00 remaining=60s
    assert len(ticks) == 3
    assert ticks[0] == 300.0
    assert ticks[-1] == 60.0

    with pytest.raises(ValueError, match="poll_interval_seconds"):
        BookingScheduler(poll_interval_seconds=float("nan"))
    with pytest.raises(ValueError, match="wait_tick_interval_seconds"):
        scheduler.wait_for_window(plan, wait_tick_interval_seconds=float("nan"))


