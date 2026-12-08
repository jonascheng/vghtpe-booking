"""VGHTPE 27-day / 00:00 (Asia/Taipei) booking schedule calculator and waiter."""

from __future__ import annotations

import math
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

from vghtpe_booking.models import SessionPeriod

Clock = Callable[[], datetime]
SleepFn = Callable[[float], None]
PrewarmCallback = Callable[["SchedulePlan"], None]
WaitTickCallback = Callable[[float, "SchedulePlan"], None]

TAIPEI_TZ = ZoneInfo("Asia/Taipei")
BOOKING_HORIZON_DAYS = 27
DEFAULT_PREWARM_SECONDS = 180.0

_SESSION_CUTOFF_TIMES: dict[SessionPeriod, time] = {
    SessionPeriod.MORNING: time(10, 0, 0),
    SessionPeriod.AFTERNOON: time(15, 0, 0),
    SessionPeriod.EVENING: time(19, 0, 0),
    SessionPeriod.ANY: time(19, 0, 0),
}


class ScheduleStatus(StrEnum):
    """Availability status of a target outpatient visit date and session."""

    OPEN_NOW = "OPEN_NOW"
    WAITING_OPEN = "WAITING_OPEN"
    PAST_DATE = "PAST_DATE"
    PAST_CUTOFF = "PAST_CUTOFF"


class WaitOutcome(StrEnum):
    """Result of waiting for a VGHTPE booking window to open."""

    OPENED = "OPENED"
    ALREADY_OPEN = "ALREADY_OPEN"
    CANCELLED = "CANCELLED"


class ScheduleError(ValueError):
    """Raised when a booking date/session cannot be scheduled (past date or cutoff)."""

    def __init__(self, status: ScheduleStatus, message: str) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class SchedulePlan:
    """Computed VGHTPE booking window timings in Asia/Taipei."""

    visit_date: date
    session: SessionPeriod
    status: ScheduleStatus
    open_at: datetime
    prewarm_at: datetime
    cutoff_at: datetime
    error_message: str | None = None

    @property
    def is_schedulable(self) -> bool:
        return self.status in (ScheduleStatus.OPEN_NOW, ScheduleStatus.WAITING_OPEN)


def taipei_now() -> datetime:
    """Return current timezone-aware datetime in Asia/Taipei."""
    return datetime.now(TAIPEI_TZ)


def compute_schedule(
    visit_date: date,
    session: SessionPeriod = SessionPeriod.ANY,
    now: datetime | None = None,
    prewarm_seconds: float = DEFAULT_PREWARM_SECONDS,
) -> SchedulePlan:
    """Compute VGHTPE 27-day opening moment, prewarm moment, and same-day cutoff."""
    if not math.isfinite(prewarm_seconds) or prewarm_seconds < 0:
        raise ValueError("prewarm_seconds must be a finite non-negative number.")

    if now is None:
        current = taipei_now()
    else:
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("now must be timezone-aware.")
        current = now.astimezone(TAIPEI_TZ)

    open_date = visit_date - timedelta(days=BOOKING_HORIZON_DAYS)
    open_at = datetime.combine(open_date, time(0, 0, 0), tzinfo=TAIPEI_TZ)
    prewarm_at = open_at - timedelta(seconds=prewarm_seconds)
    cutoff_at = datetime.combine(visit_date, _SESSION_CUTOFF_TIMES[session], tzinfo=TAIPEI_TZ)

    if visit_date < current.date():
        return SchedulePlan(
            visit_date=visit_date,
            session=session,
            status=ScheduleStatus.PAST_DATE,
            open_at=open_at,
            prewarm_at=prewarm_at,
            cutoff_at=cutoff_at,
            error_message=f"複診日期 {visit_date.isoformat()} 已是過去日期，無法排程掛號。",
        )

    if current >= cutoff_at:
        cutoff_str = cutoff_at.strftime("%H:%M")
        return SchedulePlan(
            visit_date=visit_date,
            session=session,
            status=ScheduleStatus.PAST_CUTOFF,
            open_at=open_at,
            prewarm_at=prewarm_at,
            cutoff_at=cutoff_at,
            error_message=(
                f"已超過當日{session.label_zh}網路掛號截止時間（{cutoff_str}），無法排程掛號。"
            ),
        )

    status = ScheduleStatus.OPEN_NOW if current >= open_at else ScheduleStatus.WAITING_OPEN
    return SchedulePlan(
        visit_date=visit_date,
        session=session,
        status=status,
        open_at=open_at,
        prewarm_at=prewarm_at,
        cutoff_at=cutoff_at,
        error_message=None,
    )


class BookingScheduler:
    """Interruptible scheduler that wakes for prewarm and exact booking open time."""

    def __init__(
        self,
        clock: Clock = taipei_now,
        sleep_fn: SleepFn | None = None,
        stop_event: threading.Event | None = None,
        poll_interval_seconds: float = 1.0,
    ) -> None:
        if not math.isfinite(poll_interval_seconds) or poll_interval_seconds <= 0:
            raise ValueError("poll_interval_seconds must be a finite positive number.")
        self._clock = clock
        self._stop_event = stop_event if stop_event is not None else threading.Event()
        self._sleep_fn: SleepFn = (
            sleep_fn if sleep_fn is not None else self._default_interruptible_sleep
        )
        self._poll_interval = poll_interval_seconds

    def _default_interruptible_sleep(self, seconds: float) -> None:
        # Event.wait returns immediately when stop_event is set, avoiding polling lag.
        self._stop_event.wait(timeout=seconds)

    def _ensure_not_past_cutoff(self, now: datetime, plan: SchedulePlan) -> None:
        if now >= plan.cutoff_at:
            cutoff_str = plan.cutoff_at.strftime("%H:%M")
            raise ScheduleError(
                ScheduleStatus.PAST_CUTOFF,
                f"已超過當日{plan.session.label_zh}網路掛號截止時間（{cutoff_str}），無法排程掛號。",
            )

    def _now_taipei(self) -> datetime:
        current = self._clock()
        if current.tzinfo is None or current.utcoffset() is None:
            raise ValueError("clock() must return a timezone-aware datetime.")
        return current.astimezone(TAIPEI_TZ)

    def plan(
        self,
        visit_date: date,
        session: SessionPeriod = SessionPeriod.ANY,
        prewarm_seconds: float = DEFAULT_PREWARM_SECONDS,
    ) -> SchedulePlan:
        """Build a SchedulePlan relative to the injected clock."""
        return compute_schedule(
            visit_date=visit_date,
            session=session,
            now=self._now_taipei(),
            prewarm_seconds=prewarm_seconds,
        )

    def wait_for_window(
        self,
        plan: SchedulePlan,
        on_prewarm: PrewarmCallback | None = None,
        on_wait_tick: WaitTickCallback | None = None,
        wait_tick_interval_seconds: float = 30.0,
    ) -> WaitOutcome:
        """Wait until prewarm_at (invoking on_prewarm) and then open_at, or cancel gracefully."""
        if not plan.is_schedulable:
            raise ScheduleError(
                plan.status,
                plan.error_message or f"無法排程：{plan.status.value}",
            )
        if not math.isfinite(wait_tick_interval_seconds) or wait_tick_interval_seconds <= 0:
            raise ValueError("wait_tick_interval_seconds must be a finite positive number.")

        if self._stop_event.is_set():
            return WaitOutcome.CANCELLED

        try:
            if plan.status == ScheduleStatus.OPEN_NOW:
                self._ensure_not_past_cutoff(self._now_taipei(), plan)
                if on_prewarm is not None:
                    on_prewarm(plan)
                if self._stop_event.is_set():
                    return WaitOutcome.CANCELLED
                self._ensure_not_past_cutoff(self._now_taipei(), plan)
                return WaitOutcome.ALREADY_OPEN

            prewarm_done = False
            last_tick_at: datetime | None = None
            while True:
                if self._stop_event.is_set():
                    return WaitOutcome.CANCELLED

                now = self._now_taipei()
                self._ensure_not_past_cutoff(now, plan)

                if now >= plan.open_at:
                    if not prewarm_done and on_prewarm is not None:
                        on_prewarm(plan)
                    if self._stop_event.is_set():
                        return WaitOutcome.CANCELLED
                    self._ensure_not_past_cutoff(self._now_taipei(), plan)
                    return WaitOutcome.OPENED

                if not prewarm_done and now >= plan.prewarm_at:
                    prewarm_done = True
                    if on_prewarm is not None:
                        on_prewarm(plan)
                    if self._stop_event.is_set():
                        return WaitOutcome.CANCELLED
                    continue

                if on_wait_tick is not None and (
                    last_tick_at is None
                    or (now - last_tick_at).total_seconds() >= wait_tick_interval_seconds
                ):
                    on_wait_tick(max(0.0, (plan.open_at - now).total_seconds()), plan)
                    last_tick_at = now

                target = plan.prewarm_at if not prewarm_done else plan.open_at
                remaining = (target - now).total_seconds()
                if remaining > 0:
                    self._sleep_fn(min(remaining, self._poll_interval))
        except KeyboardInterrupt:
            return WaitOutcome.CANCELLED

