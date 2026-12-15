"""End-to-end orchestration for VGHTPE scheduled booking and post-booking cancellation."""

from __future__ import annotations

import contextlib
import math
import threading
import time
from dataclasses import dataclass
from enum import StrEnum

from vghtpe_booking.browser import BookingClient
from vghtpe_booking.console import (
    InputFn,
    OutputFn,
    notify_booking_result,
    notify_cancel_result,
    notify_open_retry,
    notify_prewarm_failure,
    notify_schedule_plan,
    notify_wait_tick,
    prompt_cancel_confirmation,
    prompt_cancel_retry,
    tty_interrupt_watcher,
)
from vghtpe_booking.models import (
    BookingRequest,
    BookingResult,
    CancelResult,
    FailureReason,
)
from vghtpe_booking.scheduler import (
    DEFAULT_PREWARM_SECONDS,
    BookingScheduler,
    ScheduleError,
    SchedulePlan,
    SleepFn,
    WaitOutcome,
)
from vghtpe_booking.security import mask_sensitive_text
from vghtpe_booking.vghtpe_config import MIN_SAFE_REQUEST_INTERVAL_SECONDS

_CANCEL_RETRYABLE_REASONS = frozenset(
    {
        FailureReason.CAPTCHA_INVALID,
        FailureReason.CAPTCHA_ERROR,
        FailureReason.TIMEOUT,
    }
)


class OrchestratorStatus(StrEnum):
    """Terminal status of a full CLI booking orchestration run."""

    BOOKED_KEPT = "BOOKED_KEPT"
    BOOKED_AND_CANCELLED = "BOOKED_AND_CANCELLED"
    BOOKING_FAILED = "BOOKING_FAILED"
    CANCEL_FAILED = "CANCEL_FAILED"
    NOT_SCHEDULABLE = "NOT_SCHEDULABLE"
    PREWARM_FAILED = "PREWARM_FAILED"
    ABORTED = "ABORTED"


@dataclass(frozen=True)
class OrchestratorOutcome:
    """Structured result emitted by BookingOrchestrator.run()."""

    status: OrchestratorStatus
    exit_code: int
    booking_result: BookingResult | None = None
    cancel_result: CancelResult | None = None
    detail: str = ""


class _PrewarmHaltedError(RuntimeError):
    """Internal control-flow signal when prewarm aborts or fails before open_at."""

    def __init__(self, outcome: OrchestratorOutcome) -> None:
        super().__init__(outcome.detail)
        self.outcome = outcome


class BookingOrchestrator:
    """Coordinates scheduling, HITL browser prewarm/booking, notification, and cancel loop."""

    def __init__(
        self,
        *,
        scheduler: BookingScheduler,
        client: BookingClient,
        input_fn: InputFn = input,
        output_fn: OutputFn = print,
        prewarm_seconds: float = DEFAULT_PREWARM_SECONDS,
        open_retry_attempts: int = 3,
        open_retry_interval_seconds: float = 1.5,
        sleep_fn: SleepFn | None = None,
        stop_event: threading.Event | None = None,
        wait_tick_interval_seconds: float = 30.0,
    ) -> None:
        if not math.isfinite(prewarm_seconds) or prewarm_seconds < 0:
            raise ValueError("prewarm_seconds must be a finite non-negative number.")
        if open_retry_attempts < 1:
            raise ValueError("open_retry_attempts must be at least 1.")
        if (
            not math.isfinite(open_retry_interval_seconds)
            or open_retry_interval_seconds < MIN_SAFE_REQUEST_INTERVAL_SECONDS
        ):
            raise ValueError(
                "open_retry_interval_seconds must be finite and >= "
                f"{MIN_SAFE_REQUEST_INTERVAL_SECONDS}."
            )
        if not math.isfinite(wait_tick_interval_seconds) or wait_tick_interval_seconds <= 0:
            raise ValueError("wait_tick_interval_seconds must be a finite positive number.")

        self._scheduler = scheduler
        self._client = client
        self._input_fn = input_fn
        self._output_fn = output_fn
        self._prewarm_seconds = prewarm_seconds
        self._open_retry_attempts = open_retry_attempts
        self._open_retry_interval = open_retry_interval_seconds
        self._stop_event = stop_event
        self._sleep_fn: SleepFn = sleep_fn if sleep_fn is not None else self._default_sleep
        self._wait_tick_interval = wait_tick_interval_seconds

    def _default_sleep(self, seconds: float) -> None:
        if seconds <= 0:
            return
        if self._stop_event is not None:
            self._stop_event.wait(timeout=seconds)
        else:
            time.sleep(seconds)

    def _is_aborted(self) -> bool:
        return self._stop_event is not None and self._stop_event.is_set()

    def _wait_and_prewarm(
        self,
        plan: SchedulePlan,
        secrets: list[str],
    ) -> WaitOutcome:
        def _on_prewarm(_plan: SchedulePlan) -> None:
            try:
                self._client.prewarm()
            except (InterruptedError, KeyboardInterrupt) as exc:
                msg = mask_sensitive_text(str(exc) or "預熱階段已由使用者中斷。", secrets)
                raise _PrewarmHaltedError(
                    OrchestratorOutcome(
                        status=OrchestratorStatus.ABORTED,
                        exit_code=130,
                        detail=msg,
                    )
                ) from exc
            except Exception as exc:
                msg = mask_sensitive_text(str(exc) or "瀏覽器預熱失敗。", secrets)
                raise _PrewarmHaltedError(
                    OrchestratorOutcome(
                        status=OrchestratorStatus.PREWARM_FAILED,
                        exit_code=1,
                        detail=msg,
                    )
                ) from exc

        def _on_tick(remaining_seconds: float, _plan: SchedulePlan) -> None:
            notify_wait_tick(remaining_seconds, output_fn=self._output_fn)

        return self._scheduler.wait_for_window(
            plan,
            on_prewarm=_on_prewarm,
            on_wait_tick=_on_tick,
            wait_tick_interval_seconds=self._wait_tick_interval,
        )

    def _book_with_retry(self, request: BookingRequest) -> BookingResult | None:
        """Execute booking at open window, retrying SLOT_NOT_FOUND up to configured limit."""
        result: BookingResult | None = None
        for attempt in range(1, self._open_retry_attempts + 1):
            if self._is_aborted():
                return None

            current_plan = self._scheduler.plan(
                visit_date=request.visit_date,
                session=request.session,
                prewarm_seconds=self._prewarm_seconds,
            )
            if not current_plan.is_schedulable:
                return BookingResult(
                    success=False,
                    failure_reason=FailureReason.PAST_CUTOFF,
                    detail=current_plan.error_message or "已超過當日掛號截止時間或日期已過。",
                )

            result = self._client.book(request)
            if result.success:
                return result
            if result.failure_reason != FailureReason.SLOT_NOT_FOUND:
                return result
            if attempt >= self._open_retry_attempts:
                return result

            notify_open_retry(
                attempt,
                self._open_retry_attempts,
                self._open_retry_interval,
                output_fn=self._output_fn,
            )
            self._sleep_fn(self._open_retry_interval)
            if self._is_aborted():
                return None
        return result

    def _handle_post_booking_cancel(
        self,
        request: BookingRequest,
        booking_result: BookingResult,
    ) -> OrchestratorOutcome:
        wants_cancel = prompt_cancel_confirmation(
            input_fn=self._input_fn,
            output_fn=self._output_fn,
        )
        if not wants_cancel:
            return OrchestratorOutcome(
                status=OrchestratorStatus.BOOKED_KEPT,
                exit_code=0,
                booking_result=booking_result,
                detail="已保留掛號。",
            )

        cancel_result = self._client.cancel(request, booking_result)
        notify_cancel_result(cancel_result, output_fn=self._output_fn)

        if (
            not cancel_result.success
            and cancel_result.failure_reason in _CANCEL_RETRYABLE_REASONS
            and prompt_cancel_retry(input_fn=self._input_fn, output_fn=self._output_fn)
        ):
            cancel_result = self._client.cancel(request, booking_result)
            notify_cancel_result(cancel_result, output_fn=self._output_fn)

        if cancel_result.success:
            return OrchestratorOutcome(
                status=OrchestratorStatus.BOOKED_AND_CANCELLED,
                exit_code=0,
                booking_result=booking_result,
                cancel_result=cancel_result,
                detail=cancel_result.detail,
            )

        if cancel_result.failure_reason == FailureReason.USER_ABORTED:
            return OrchestratorOutcome(
                status=OrchestratorStatus.ABORTED,
                exit_code=130,
                booking_result=booking_result,
                cancel_result=cancel_result,
                detail=cancel_result.detail,
            )

        return OrchestratorOutcome(
            status=OrchestratorStatus.CANCEL_FAILED,
            exit_code=1,
            booking_result=booking_result,
            cancel_result=cancel_result,
            detail=cancel_result.detail,
        )

    def run(self, request: BookingRequest) -> OrchestratorOutcome:
        """Execute full scheduled booking and optional cancellation lifecycle."""
        secrets = request.collect_secrets()
        try:
            plan = self._scheduler.plan(
                visit_date=request.visit_date,
                session=request.session,
                prewarm_seconds=self._prewarm_seconds,
            )
            notify_schedule_plan(plan, output_fn=self._output_fn)
            if not plan.is_schedulable:
                return OrchestratorOutcome(
                    status=OrchestratorStatus.NOT_SCHEDULABLE,
                    exit_code=1,
                    detail=plan.error_message or plan.status.value,
                )

            watcher_stop = self._stop_event if self._stop_event is not None else threading.Event()
            with tty_interrupt_watcher(
                watcher_stop,
                enabled=self._input_fn is input and self._stop_event is not None,
            ):
                try:
                    wait_outcome = self._wait_and_prewarm(plan, secrets)
                except _PrewarmHaltedError as halted:
                    if halted.outcome.status == OrchestratorStatus.PREWARM_FAILED:
                        notify_prewarm_failure(halted.outcome.detail, output_fn=self._output_fn)
                    else:
                        self._output_fn(f"[已中斷] {halted.outcome.detail}")
                    return halted.outcome
                except ScheduleError as exc:
                    msg = mask_sensitive_text(str(exc), secrets)
                    err_res = BookingResult(
                        success=False,
                        failure_reason=FailureReason.PAST_CUTOFF,
                        detail=msg,
                    )
                    notify_booking_result(err_res, output_fn=self._output_fn)
                    return OrchestratorOutcome(
                        status=OrchestratorStatus.BOOKING_FAILED,
                        exit_code=1,
                        booking_result=err_res,
                        detail=msg,
                    )

                if wait_outcome == WaitOutcome.CANCELLED:
                    self._output_fn("已中斷排程等待。")
                    return OrchestratorOutcome(
                        status=OrchestratorStatus.ABORTED,
                        exit_code=130,
                        detail="已中斷排程等待。",
                    )

                booking_result = self._book_with_retry(request)
                if booking_result is None:
                    self._output_fn("已中斷掛號流程。")
                    return OrchestratorOutcome(
                        status=OrchestratorStatus.ABORTED,
                        exit_code=130,
                        detail="已中斷掛號流程。",
                    )

            notify_booking_result(booking_result, output_fn=self._output_fn)
            if not booking_result.success:
                if booking_result.failure_reason == FailureReason.USER_ABORTED:
                    return OrchestratorOutcome(
                        status=OrchestratorStatus.ABORTED,
                        exit_code=130,
                        booking_result=booking_result,
                        detail=booking_result.detail,
                    )
                return OrchestratorOutcome(
                    status=OrchestratorStatus.BOOKING_FAILED,
                    exit_code=1,
                    booking_result=booking_result,
                    detail=booking_result.detail,
                )

            return self._handle_post_booking_cancel(request, booking_result)
        except (KeyboardInterrupt, InterruptedError, EOFError):
            self._output_fn("\n已中斷並清除記憶體敏感資料。")
            return OrchestratorOutcome(
                status=OrchestratorStatus.ABORTED,
                exit_code=130,
                detail="已中斷並清除記憶體敏感資料。",
            )
        finally:
            try:
                with contextlib.suppress(Exception):
                    self._client.close()
            finally:
                request.clear()
