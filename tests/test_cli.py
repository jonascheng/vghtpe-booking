from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from vghtpe_booking.cli import main, prompt_booking_request
from vghtpe_booking.models import SessionPeriod

TAIPEI_TZ = ZoneInfo("Asia/Taipei")

_APP_ENV_VARS = (
    "VGHTPE_NATIONAL_ID",
    "VGHTPE_BIRTH_DATE",
    "VGHTPE_DEPARTMENT",
    "VGHTPE_VISIT_DATE",
    "VGHTPE_DOCTOR_NAME",
    "VGHTPE_SESSION",
    "VGHTPE_WEB_PASSWORD",
    "VGHTPE_PREWARM_SECONDS",
    "VGHTPE_BROWSER_CHANNEL",
    "VGHTPE_BASE_URL",
    "VGHTPE_OPEN_RETRY_ATTEMPTS",
    "VGHTPE_OPEN_RETRY_INTERVAL",
    "GEMINI_MODEL",
    "GEMINI_API_KEY",
)


@pytest.fixture(autouse=True)
def _isolate_cli_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    for var in _APP_ENV_VARS:
        monkeypatch.delenv(var, raising=False)


def test_prompt_booking_request_retries_invalid_inputs_and_never_echoes_secrets() -> None:
    inputs = iter(
        [
            "bad-id",        # invalid ID -> retry
            "a123456789",    # valid ID (auto upper)
            "1999-02-29",    # invalid non-leap birth date -> retry
            "079/05/20",     # valid ROC birth date
            "   ",           # empty department -> retry
            "心臟內科",       # valid department
            "2026-13-01",    # invalid visit date -> retry
            "2026-12-20",    # valid visit date
            "",              # empty doctor -> retry
            "王小明",         # valid doctor
            "noon",          # invalid session -> retry
            "上午",           # valid session
        ]
    )
    secrets = iter(
        [
            "123",           # invalid < 5 chars password -> retry
            "Pass1234",      # valid password
        ]
    )
    outputs: list[str] = []

    req = prompt_booking_request(
        input_fn=lambda _: next(inputs),
        secret_input_fn=lambda _: next(secrets),
        output_fn=outputs.append,
        today=date(2026, 12, 8),
    )

    with req:
        assert req.credentials.national_id.reveal() == "A123456789"
        assert req.credentials.birth_date.pbirth_mm == "05"
        assert req.credentials.birth_date.pbirth_dd == "20"
        assert req.credentials.birth_date.to_gregorian_str() == "1990-05-20"
        assert req.credentials.web_password is not None
        assert req.credentials.web_password.reveal() == "Pass1234"
        assert req.department == "心臟內科"
        assert req.visit_date == date(2026, 12, 20)
        assert req.doctor_name == "王小明"
        assert req.session == SessionPeriod.MORNING

    rendered = "\n".join(outputs)
    sensitive_samples = (
        "bad-id",
        "A123456789",
        "a123456789",
        "1999-02-29",
        "079/05/20",
        "123",
        "Pass1234",
    )
    for sensitive in sensitive_samples:
        assert sensitive not in rendered
    assert "錯誤" in rendered or "不可為空" in rendered


def test_prompt_booking_request_reprompts_past_date_when_check_schedule_enabled() -> None:
    inputs = iter(
        [
            "A123456789",
            "1990-05-20",
            "心臟內科",
            "2026-12-08",  # today, morning cutoff 10:00 already passed at 10:30
            "王小明",
            "上午",
            "2026-12-09",  # valid future date
            "下午",
        ]
    )
    outputs: list[str] = []

    req = prompt_booking_request(
        input_fn=lambda _: next(inputs),
        secret_input_fn=lambda _: "",
        output_fn=outputs.append,
        now=datetime(2026, 12, 8, 10, 30, 0, tzinfo=TAIPEI_TZ),
        check_schedule=True,
    )

    with req:
        assert req.visit_date == date(2026, 12, 9)
        assert req.session == SessionPeriod.AFTERNOON
        assert req.credentials.web_password is None

    assert any("截止" in line for line in outputs)


def test_main_m1_flow_outputs_schedule_and_writes_zero_files_to_disk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    inputs = iter(
        [
            "A123456789",
            "1990-05-20",
            "心臟內科",
            "2027-01-10",
            "王小明",
            "上午",
        ]
    )
    outputs: list[str] = []

    exit_code = main(
        argv=["--prewarm-seconds", "180", "--dry-run"],
        input_fn=lambda _: next(inputs),
        secret_input_fn=lambda _: "secret99",
        output_fn=outputs.append,
        clock=lambda: datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
    )

    assert exit_code == 0
    rendered = "\n".join(outputs)
    assert "2027-01-10" in rendered
    assert "2026-12-14 00:00:00" in rendered
    for sensitive in ("A123456789", "1990-05-20", "secret99"):
        assert sensitive not in rendered
    assert list(tmp_path.iterdir()) == []


def test_main_handles_keyboard_interrupt_mid_input_gracefully() -> None:
    calls = 0

    def interrupted_input(_prompt: str) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            return "A123456789"
        raise KeyboardInterrupt()

    outputs: list[str] = []
    exit_code = main(
        argv=[],
        input_fn=interrupted_input,
        secret_input_fn=lambda _: "",
        output_fn=outputs.append,
        clock=lambda: datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
    )

    assert exit_code == 130
    rendered = "\n".join(outputs)
    assert "已中斷" in rendered
    assert "A123456789" not in rendered


@pytest.mark.parametrize(
    "argv",
    [
        ["--prewarm-seconds", "-1"],
        ["--prewarm-seconds", "nan"],
        ["--prewarm-seconds", "inf"],
        ["--prewarm-seconds=-inf"],
    ],
)
def test_main_rejects_negative_or_nonfinite_prewarm_seconds_before_prompts(
    argv: list[str],
) -> None:
    prompted = False

    def fail_if_called(_prompt: str) -> str:
        nonlocal prompted
        prompted = True
        raise AssertionError("Should not prompt when --prewarm-seconds is invalid.")

    outputs: list[str] = []
    exit_code = main(
        argv=argv,
        input_fn=fail_if_called,
        secret_input_fn=fail_if_called,
        output_fn=outputs.append,
    )

    assert exit_code != 0
    assert not prompted
    assert any("prewarm" in line or "非負" in line for line in outputs)


def test_main_returns_nonzero_if_clock_crosses_cutoff_during_input() -> None:
    clock_calls = 0

    def advancing_clock() -> datetime:
        nonlocal clock_calls
        clock_calls += 1
        if clock_calls == 1:
            return datetime(2026, 12, 8, 9, 59, 0, tzinfo=TAIPEI_TZ)
        return datetime(2026, 12, 8, 10, 1, 0, tzinfo=TAIPEI_TZ)

    inputs = iter(
        [
            "A123456789",
            "1990-05-20",
            "心臟內科",
            "2026-12-08",
            "王小明",
            "上午",
        ]
    )
    outputs: list[str] = []
    exit_code = main(
        argv=["--dry-run"],
        input_fn=lambda _: next(inputs),
        secret_input_fn=lambda _: "",
        output_fn=outputs.append,
        clock=advancing_clock,
    )

    assert exit_code != 0
    assert any("無法排程" in line for line in outputs)


def test_prompt_booking_request_rejects_naive_now_datetime() -> None:
    def fail_if_called(_prompt: str) -> str:
        raise AssertionError("Should not prompt when now is naive.")

    with pytest.raises(ValueError, match="timezone-aware"):
        prompt_booking_request(
            input_fn=fail_if_called,
            secret_input_fn=fail_if_called,
            output_fn=lambda _: None,
            now=datetime(2026, 12, 8, 9, 0, 0),
            check_schedule=False,
        )


def test_main_handles_eof_error_gracefully() -> None:
    def raise_eof(_prompt: str) -> str:
        raise EOFError()

    outputs: list[str] = []
    exit_code = main(
        argv=[],
        input_fn=raise_eof,
        secret_input_fn=lambda _: "",
        output_fn=outputs.append,
        clock=lambda: datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
    )
    assert exit_code == 130
    assert any("已中斷" in line for line in outputs)


@pytest.mark.parametrize(
    "argv",
    [
        ["--headless"],
        ["--base-url", "https://www6.vghtpe.gov.tw./reg", "--headless"],
        ["--base-url", "www6.vghtpe.gov.tw/reg", "--headless"],
        ["--base-url", "ftp://127.0.0.1/reg"],
        ["--base-url", " https://127.0.0.1/reg "],
        ["--open-retry-attempts", "0"],
        ["--open-retry-interval", "1.0"],
        ["--open-retry-interval", "nan"],
        ["--open-retry-interval", "inf"],
    ],
)
def test_main_rejects_live_headless_and_invalid_retry_args_before_prompts(
    argv: list[str],
) -> None:
    def fail_if_called(_prompt: str) -> str:
        raise AssertionError("Should not prompt when CLI args are invalid.")

    outputs: list[str] = []
    exit_code = main(
        argv=argv,
        input_fn=fail_if_called,
        secret_input_fn=fail_if_called,
        output_fn=outputs.append,
    )
    assert exit_code == 2
    assert len(outputs) >= 1


def test_main_wires_orchestrator_with_injected_client_factory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from vghtpe_booking.models import BookingRequest, BookingResult, CancelResult
    from vghtpe_booking.vghtpe_config import VghtpeConfig

    monkeypatch.chdir(tmp_path)
    seen_configs: list[VghtpeConfig] = []

    class _StubClient:
        def prewarm(self) -> None:
            return

        def book(self, _request: BookingRequest) -> BookingResult:
            return BookingResult(
                success=True,
                queue_number="19",
                room_number="102",
                detail="掛號成功",
            )

        def cancel(
            self,
            _request: BookingRequest,
            _booking_result: BookingResult | None = None,
        ) -> CancelResult:
            return CancelResult(success=True, detail="取消成功")

        def close(self) -> None:
            return

    def client_factory(cfg: VghtpeConfig) -> _StubClient:
        seen_configs.append(cfg)
        return _StubClient()

    inputs = iter(
        [
            "A123456789",
            "1990-05-20",
            "心臟內科",
            "2026-12-20",
            "王小明",
            "上午",
            "取消",
        ]
    )
    outputs: list[str] = []
    exit_code = main(
        argv=[
            "--base-url",
            "http://127.0.0.1:8080/reg",
            "--browser-channel",
            "chromium",
            "--headless",
            "--open-retry-attempts",
            "2",
            "--open-retry-interval",
            "1.5",
        ],
        input_fn=lambda _: next(inputs),
        secret_input_fn=lambda _: "",
        output_fn=outputs.append,
        clock=lambda: datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
        client_factory=client_factory,
    )
    assert exit_code == 0
    assert len(seen_configs) == 1
    assert seen_configs[0].base_url == "http://127.0.0.1:8080/reg"
    assert seen_configs[0].browser_channel is None
    assert seen_configs[0].headless is True
    assert list(tmp_path.iterdir()) == []


def test_main_wires_shared_stop_event_and_restores_signal_handlers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import signal

    prev_sigint = signal.getsignal(signal.SIGINT)
    prev_sigterm = signal.getsignal(signal.SIGTERM)
    captured_stop_events: list[object] = []

    class _CapturingOrchestrator:
        def __init__(self, **kwargs: object) -> None:
            captured_stop_events.append(kwargs.get("stop_event"))
            # Verify SIGINT/SIGTERM handlers installed while inside main()
            assert signal.getsignal(signal.SIGINT) is not prev_sigint
            assert signal.getsignal(signal.SIGTERM) is not prev_sigterm
            # Simulate SIGTERM arriving during orchestrator run
            handler = signal.getsignal(signal.SIGTERM)
            assert callable(handler)
            handler(signal.SIGTERM, None)

        def run(self, _req: object) -> object:
            from vghtpe_booking.orchestrator import OrchestratorOutcome, OrchestratorStatus

            ev = captured_stop_events[-1]
            assert hasattr(ev, "is_set") and ev.is_set()
            return OrchestratorOutcome(status=OrchestratorStatus.ABORTED, exit_code=130)

    class _StubClient:
        def prewarm(self) -> None:
            return

        def book(self, _req: object) -> object:
            raise AssertionError("not called")

        def cancel(self, _req: object, _res: object = None) -> object:
            raise AssertionError("not called")

        def close(self) -> None:
            return

    monkeypatch.setattr("vghtpe_booking.cli.BookingOrchestrator", _CapturingOrchestrator)

    inputs = iter(["A123456789", "1990-05-20", "心臟內科", "2026-12-20", "王小明", "上午"])
    rc = main(
        argv=["--base-url", "http://127.0.0.1:8080/reg"],
        input_fn=lambda _: next(inputs),
        secret_input_fn=lambda _: "",
        output_fn=lambda _: None,
        clock=lambda: datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
        client_factory=lambda _c: _StubClient(),  # type: ignore[arg-type,return-value]
    )

    assert rc == 130
    assert len(captured_stop_events) == 1
    assert captured_stop_events[0] is not None
    assert signal.getsignal(signal.SIGINT) is prev_sigint
    assert signal.getsignal(signal.SIGTERM) is prev_sigterm



