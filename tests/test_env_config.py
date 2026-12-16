"""Tests for .env parsing, env precedence, partial/full prefill, and security boundaries."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from vghtpe_booking.cli import (
    EnvScheduleError,
    EnvValidationError,
    main,
    prompt_booking_request,
)
from vghtpe_booking.models import BookingRequest, BookingResult, CancelResult, SessionPeriod
from vghtpe_booking.vghtpe_config import (
    EnvConfigError,
    VghtpeConfig,
    load_dotenv_file,
    parse_dotenv,
)

TAIPEI_TZ = ZoneInfo("Asia/Taipei")


class _NoopClient:
    def __init__(self, capture: dict[str, object] | None = None, **kwargs: object) -> None:
        if capture is not None:
            capture.update(kwargs)

    def prewarm(self) -> None:
        return

    def book(self, _req: BookingRequest) -> BookingResult:
        return BookingResult(success=True, queue_number="01", detail="OK")

    def cancel(
        self,
        _req: BookingRequest,
        _res: BookingResult | None = None,
    ) -> CancelResult:
        return CancelResult(success=True)

    def close(self) -> None:
        return


def test_parse_dotenv_supports_comments_export_quotes_inline_comments_and_empty_values() -> None:
    content = (
        "\ufeff# Full-line comment\n"
        "\n"
        "   # Indented comment\n"
        "export VGHTPE_NATIONAL_ID=A123456789 # trailing comment\n"
        "VGHTPE_DEPARTMENT='心臟內科' # single quoted\n"
        'VGHTPE_DOCTOR_NAME="王小明" # double quoted\n'
        'VGHTPE_BASE_URL="https://example.test/reg#keep" # hash inside quotes\n'
        "VGHTPE_WEB_PASSWORD=\n"
        "VGHTPE_PREWARM_SECONDS=90\n"
        "QUOTED_ESCAPES=\"line1\\n\\\"quoted\\\"\\\\slash\"\n"
    )
    parsed = parse_dotenv(content)
    assert parsed == {
        "VGHTPE_NATIONAL_ID": "A123456789",
        "VGHTPE_DEPARTMENT": "心臟內科",
        "VGHTPE_DOCTOR_NAME": "王小明",
        "VGHTPE_BASE_URL": "https://example.test/reg#keep",
        "VGHTPE_WEB_PASSWORD": "",
        "VGHTPE_PREWARM_SECONDS": "90",
        "QUOTED_ESCAPES": 'line1\n"quoted"\\slash',
    }


def test_parse_dotenv_errors_never_leak_raw_values() -> None:
    secret = "SecretValue123"
    with pytest.raises(EnvConfigError) as exc_info:
        parse_dotenv(f"VGHTPE_WEB_PASSWORD='{secret}")
    assert secret not in str(exc_info.value)

    with pytest.raises(EnvConfigError) as exc_info2:
        parse_dotenv(f"NO_EQUALS_{secret}")
    assert secret not in str(exc_info2.value)


def test_load_dotenv_file_warns_on_open_permissions_and_silent_on_0600(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("VGHTPE_DEPARTMENT=心臟內科\n", encoding="utf-8")

    env_file.chmod(0o644)
    values, warning = load_dotenv_file(env_file)
    assert values == {"VGHTPE_DEPARTMENT": "心臟內科"}
    assert warning is not None
    assert "chmod 600" in warning
    assert str(env_file) in warning

    env_file.chmod(0o600)
    values2, warning2 = load_dotenv_file(env_file)
    assert values2 == {"VGHTPE_DEPARTMENT": "心臟內科"}
    assert warning2 is None


def test_prompt_booking_request_full_prefill_with_empty_password_skips_all_prompts() -> None:
    def fail_prompt(_prompt: str) -> str:
        raise AssertionError("Should not prompt when all 7 fields are set in env.")

    env = {
        "VGHTPE_NATIONAL_ID": "a123456789",
        "VGHTPE_BIRTH_DATE": "079-05-20",
        "VGHTPE_DEPARTMENT": "心臟內科",
        "VGHTPE_VISIT_DATE": "2026-12-20",
        "VGHTPE_DOCTOR_NAME": "王小明",
        "VGHTPE_SESSION": "上午",
        "VGHTPE_WEB_PASSWORD": "",
    }

    req = prompt_booking_request(
        input_fn=fail_prompt,
        secret_input_fn=fail_prompt,
        output_fn=lambda _: None,
        now=datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
        check_schedule=True,
        env=env,
    )
    with req:
        assert req.credentials.national_id.reveal() == "A123456789"
        assert req.credentials.birth_date.to_gregorian_str() == "1990-05-20"
        assert req.credentials.web_password is None
        assert req.department == "心臟內科"
        assert req.visit_date == date(2026, 12, 20)
        assert req.doctor_name == "王小明"
        assert req.session == SessionPeriod.MORNING


def test_prompt_booking_request_partial_prefill_prompts_only_missing_fields() -> None:
    prompted_messages: list[str] = []
    inputs = iter(["2026-12-20", "王小明"])
    secrets = iter(["Pass1234"])

    def fake_input(prompt: str) -> str:
        prompted_messages.append(prompt)
        return next(inputs)

    def fake_secret(prompt: str) -> str:
        prompted_messages.append(prompt)
        return next(secrets)

    env = {
        "VGHTPE_NATIONAL_ID": "A123456789",
        "VGHTPE_BIRTH_DATE": "1990-05-20",
        "VGHTPE_DEPARTMENT": "心臟內科",
        "VGHTPE_SESSION": "下午",
        # VGHTPE_VISIT_DATE, VGHTPE_DOCTOR_NAME, VGHTPE_WEB_PASSWORD omitted
    }

    req = prompt_booking_request(
        input_fn=fake_input,
        secret_input_fn=fake_secret,
        output_fn=lambda _: None,
        now=datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
        check_schedule=True,
        env=env,
    )
    with req:
        assert req.visit_date == date(2026, 12, 20)
        assert req.doctor_name == "王小明"
        assert req.session == SessionPeriod.AFTERNOON
        assert req.credentials.web_password is not None
        assert req.credentials.web_password.reveal() == "Pass1234"
    assert len(prompted_messages) == 3


@pytest.mark.parametrize(
    ("bad_key", "bad_val"),
    [
        ("VGHTPE_NATIONAL_ID", "X999999999"),
        ("VGHTPE_BIRTH_DATE", "1999-02-29"),
        ("VGHTPE_VISIT_DATE", "2026-13-01"),
        ("VGHTPE_SESSION", "noon"),
        ("VGHTPE_WEB_PASSWORD", "123"),
    ],
)
def test_prompt_booking_request_fail_fast_on_invalid_env_without_prompt_or_leak(
    bad_key: str,
    bad_val: str,
) -> None:
    def fail_prompt(_prompt: str) -> str:
        raise AssertionError("Should fail-fast without prompting on invalid env field.")

    env = {
        "VGHTPE_NATIONAL_ID": "A123456789",
        "VGHTPE_BIRTH_DATE": "1990-05-20",
        "VGHTPE_DEPARTMENT": "心臟內科",
        "VGHTPE_VISIT_DATE": "2026-12-20",
        "VGHTPE_DOCTOR_NAME": "王小明",
        "VGHTPE_SESSION": "上午",
        bad_key: bad_val,
    }
    with pytest.raises(EnvValidationError) as exc_info:
        prompt_booking_request(
            input_fn=fail_prompt,
            secret_input_fn=fail_prompt,
            output_fn=lambda _: None,
            now=datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
            check_schedule=True,
            env=env,
        )
    msg = str(exc_info.value)
    assert bad_key in msg
    assert bad_val not in msg


def test_prompt_booking_request_fail_fast_when_env_visit_date_unschedulable() -> None:
    def fail_prompt(_prompt: str) -> str:
        raise AssertionError("Should fail-fast without prompting when env visit_date fails.")

    env = {
        "VGHTPE_NATIONAL_ID": "A123456789",
        "VGHTPE_BIRTH_DATE": "1990-05-20",
        "VGHTPE_DEPARTMENT": "心臟內科",
        "VGHTPE_VISIT_DATE": "2026-12-08",
        "VGHTPE_DOCTOR_NAME": "王小明",
        "VGHTPE_SESSION": "上午",
    }
    with pytest.raises(EnvScheduleError):
        prompt_booking_request(
            input_fn=fail_prompt,
            secret_input_fn=fail_prompt,
            output_fn=lambda _: None,
            now=datetime(2026, 12, 8, 10, 30, 0, tzinfo=TAIPEI_TZ),
            check_schedule=True,
            env=env,
        )


def test_main_autoloads_cwd_dotenv_prints_masked_summary_and_warns_open_perms(
    tmp_path: Path,
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "VGHTPE_NATIONAL_ID=A123456789",
                "VGHTPE_BIRTH_DATE=1990-05-20",
                "VGHTPE_DEPARTMENT=心臟內科",
                "VGHTPE_VISIT_DATE=2027-01-10",
                "VGHTPE_DOCTOR_NAME=王小明",
                "VGHTPE_SESSION=上午",
                "VGHTPE_WEB_PASSWORD=Pass1234",
            ]
        ),
        encoding="utf-8",
    )
    env_file.chmod(0o644)

    def fail_prompt(_prompt: str) -> str:
        raise AssertionError("Should not pause or prompt when all fields are in .env.")

    outputs: list[str] = []
    exit_code = main(
        argv=["--dry-run"],
        input_fn=fail_prompt,
        secret_input_fn=fail_prompt,
        output_fn=outputs.append,
        clock=lambda: datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
        env={},
        cwd=tmp_path,
    )

    assert exit_code == 0
    rendered = "\n".join(outputs)
    assert "chmod 600" in rendered
    assert ".env" in rendered
    assert "記憶體敏感資料結束即清除" in rendered
    assert "心臟內科" in rendered
    assert "2027-01-10" in rendered
    assert "王小明" in rendered
    assert "上午診" in rendered
    for secret in ("A123456789", "1990-05-20", "Pass1234"):
        assert secret not in rendered


def test_main_precedence_cli_over_os_environ_over_dotenv_over_default(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(
        "\n".join(
            [
                "VGHTPE_NATIONAL_ID=A123456789",
                "VGHTPE_BIRTH_DATE=1990-05-20",
                "VGHTPE_DEPARTMENT=心臟內科",
                "VGHTPE_VISIT_DATE=2026-12-20",
                "VGHTPE_DOCTOR_NAME=王小明",
                "VGHTPE_SESSION=上午",
                "VGHTPE_WEB_PASSWORD=",
                "VGHTPE_BASE_URL=http://127.0.0.1:9000/reg",
                "VGHTPE_BROWSER_CHANNEL=chromium",
                "VGHTPE_PREWARM_SECONDS=60",
                "VGHTPE_OPEN_RETRY_ATTEMPTS=5",
                "VGHTPE_OPEN_RETRY_INTERVAL=2.5",
                "GEMINI_MODEL=gemini-from-dotenv",
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / ".env").chmod(0o600)

    seen_configs: list[VghtpeConfig] = []

    def client_factory(cfg: VghtpeConfig) -> _NoopClient:
        seen_configs.append(cfg)
        return _NoopClient()

    os_env = {
        "VGHTPE_DOCTOR_NAME": "陳美麗",  # overrides .env
        "VGHTPE_BASE_URL": "http://127.0.0.1:9001/reg",  # overrides .env, overridden by CLI
        "GEMINI_MODEL": "gemini-from-os-env",  # overrides .env
    }
    outputs: list[str] = []
    inputs = iter(["n"])  # cancel confirmation after booking succeeds

    exit_code = main(
        argv=[
            "--base-url",
            "http://127.0.0.1:9002/reg",
            "--browser-channel",
            "chrome",
        ],
        input_fn=lambda _: next(inputs),
        secret_input_fn=lambda _: "",
        output_fn=outputs.append,
        clock=lambda: datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
        client_factory=client_factory,
        env=os_env,
        cwd=tmp_path,
    )

    assert exit_code == 0
    assert len(seen_configs) == 1
    cfg = seen_configs[0]
    assert cfg.base_url == "http://127.0.0.1:9002/reg"
    assert cfg.browser_channel == "chrome"
    assert cfg.gemini_model == "gemini-from-os-env"
    rendered = "\n".join(outputs)
    assert "陳美麗" in rendered
    assert "王小明" not in rendered


def test_main_env_file_and_no_env_flags_and_mutual_exclusion(tmp_path: Path) -> None:
    # Default .env should be ignored when --no-env is passed
    (tmp_path / ".env").write_text("VGHTPE_DEPARTMENT=錯誤科別被忽略\n", encoding="utf-8")
    (tmp_path / ".env").chmod(0o600)

    inputs = iter(
        ["A123456789", "1990-05-20", "心臟內科", "2027-01-10", "王小明", "上午"]
    )
    outputs_no_env: list[str] = []
    rc_no_env = main(
        argv=["--no-env", "--dry-run"],
        input_fn=lambda _: next(inputs),
        secret_input_fn=lambda _: "",
        output_fn=outputs_no_env.append,
        clock=lambda: datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
        env={},
        cwd=tmp_path,
    )
    assert rc_no_env == 0
    assert "錯誤科別被忽略" not in "\n".join(outputs_no_env)

    # Explicit --env-file missing -> fail-fast exit 2
    missing_outputs: list[str] = []
    rc_missing = main(
        argv=["--env-file", str(tmp_path / "missing.env"), "--dry-run"],
        input_fn=lambda _: "",
        secret_input_fn=lambda _: "",
        output_fn=missing_outputs.append,
        env={},
        cwd=tmp_path,
    )
    assert rc_missing == 2
    assert any("missing.env" in line for line in missing_outputs)

    # Explicit --env-file custom path (both absolute and relative) -> loaded
    custom_env = tmp_path / "custom.env"
    custom_env.write_text(
        "\n".join(
            [
                "VGHTPE_NATIONAL_ID=A123456789",
                "VGHTPE_BIRTH_DATE=1990-05-20",
                "VGHTPE_DEPARTMENT=神經內科",
                "VGHTPE_VISIT_DATE=2027-01-10",
                "VGHTPE_DOCTOR_NAME=林大華",
                "VGHTPE_SESSION=夜診",
                "VGHTPE_WEB_PASSWORD=",
            ]
        ),
        encoding="utf-8",
    )
    custom_env.chmod(0o600)
    custom_outputs: list[str] = []
    rc_custom = main(
        argv=["--env-file", str(custom_env), "--dry-run"],
        input_fn=lambda _: "",
        secret_input_fn=lambda _: "",
        output_fn=custom_outputs.append,
        clock=lambda: datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
        env={},
        cwd=tmp_path,
    )
    assert rc_custom == 0
    assert "神經內科" in "\n".join(custom_outputs)

    rel_dir = tmp_path / "sub"
    rel_dir.mkdir()
    rel_env = rel_dir / "rel.env"
    rel_env.write_text(custom_env.read_text(encoding="utf-8"), encoding="utf-8")
    rel_env.chmod(0o600)
    rel_outputs: list[str] = []
    rc_rel = main(
        argv=["--env-file", "sub/rel.env", "--dry-run"],
        input_fn=lambda _: "",
        secret_input_fn=lambda _: "",
        output_fn=rel_outputs.append,
        clock=lambda: datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
        env={},
        cwd=tmp_path,
    )
    assert rc_rel == 0
    assert "林大華" in "\n".join(rel_outputs)

    # Mutual exclusion: --env-file + --no-env -> SystemExit(2)
    with pytest.raises(SystemExit) as exc_info:
        main(argv=["--env-file", str(custom_env), "--no-env"], env={}, cwd=tmp_path)
    assert exc_info.value.code == 2


def test_main_cli_default_like_flag_overrides_dotenv(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(
        "\n".join(
            [
                "VGHTPE_NATIONAL_ID=A123456789",
                "VGHTPE_BIRTH_DATE=1990-05-20",
                "VGHTPE_DEPARTMENT=心臟內科",
                "VGHTPE_VISIT_DATE=2027-01-10",
                "VGHTPE_DOCTOR_NAME=王小明",
                "VGHTPE_SESSION=上午",
                "VGHTPE_WEB_PASSWORD=",
                "VGHTPE_BASE_URL=http://127.0.0.1:9000/reg",
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / ".env").chmod(0o600)

    # Explicitly passing --base-url equal to default + --headless must hit live-hospital guard
    # (exit 2), proving CLI flag overrode .env's localhost URL.
    outputs: list[str] = []
    rc = main(
        argv=["--base-url", "https://www6.vghtpe.gov.tw/reg", "--headless"],
        input_fn=lambda _: "",
        secret_input_fn=lambda _: "",
        output_fn=outputs.append,
        env={},
        cwd=tmp_path,
    )
    assert rc == 2
    assert any("安全錯誤" in line for line in outputs)


@pytest.mark.parametrize(
    ("env_line", "expected_exit", "expected_var"),
    [
        ("VGHTPE_PREWARM_SECONDS=abc", 2, "VGHTPE_PREWARM_SECONDS"),
        ("VGHTPE_PREWARM_SECONDS=-1", 2, "VGHTPE_PREWARM_SECONDS"),
        ("VGHTPE_BROWSER_CHANNEL=firefox", 2, "VGHTPE_BROWSER_CHANNEL"),
        ("VGHTPE_BASE_URL=ftp://127.0.0.1/reg", 2, "base_url"),
        ("VGHTPE_OPEN_RETRY_ATTEMPTS=abc", 2, "VGHTPE_OPEN_RETRY_ATTEMPTS"),
        ("VGHTPE_OPEN_RETRY_ATTEMPTS=0", 2, "VGHTPE_OPEN_RETRY_ATTEMPTS"),
        ("VGHTPE_OPEN_RETRY_INTERVAL=1.0", 2, "VGHTPE_OPEN_RETRY_INTERVAL"),
        ("VGHTPE_OPEN_RETRY_INTERVAL=nan", 2, "VGHTPE_OPEN_RETRY_INTERVAL"),
        ("GEMINI_MODEL=bad model!", 2, "gemini_model"),
        ("VGHTPE_NATIONAL_ID=BAD_ID_XYZ", 2, "VGHTPE_NATIONAL_ID"),
        ("VGHTPE_VISIT_DATE=2026-12-01", 1, "排程檢查未通過"),
    ],
)
def test_main_fail_fast_on_invalid_dotenv_settings(
    tmp_path: Path,
    env_line: str,
    expected_exit: int,
    expected_var: str,
) -> None:
    (tmp_path / ".env").write_text(
        "\n".join(
            [
                "VGHTPE_NATIONAL_ID=A123456789",
                "VGHTPE_BIRTH_DATE=1990-05-20",
                "VGHTPE_DEPARTMENT=心臟內科",
                "VGHTPE_VISIT_DATE=2027-01-10",
                "VGHTPE_DOCTOR_NAME=王小明",
                "VGHTPE_SESSION=上午",
                "VGHTPE_WEB_PASSWORD=",
                env_line,
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / ".env").chmod(0o600)

    def fail_prompt(_prompt: str) -> str:
        raise AssertionError("Should fail fast without prompting.")

    outputs: list[str] = []
    rc = main(
        argv=["--dry-run"],
        input_fn=fail_prompt,
        secret_input_fn=fail_prompt,
        output_fn=outputs.append,
        clock=lambda: datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
        env={},
        cwd=tmp_path,
    )
    assert rc == expected_exit
    rendered = "\n".join(outputs)
    assert expected_var in rendered
    assert "BAD_ID_XYZ" not in rendered


def test_env_validation_error_clears_previously_created_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from vghtpe_booking.security import SecretValue as RealSecretValue

    created: list[RealSecretValue] = []

    def tracking_secret(value: str) -> RealSecretValue:
        inst = RealSecretValue(value)
        created.append(inst)
        return inst

    monkeypatch.setattr("vghtpe_booking.cli.SecretValue", tracking_secret)

    with pytest.raises(EnvValidationError):
        prompt_booking_request(
            input_fn=lambda _: "",
            secret_input_fn=lambda _: "",
            output_fn=lambda _: None,
            now=datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
            check_schedule=True,
            env={
                "VGHTPE_NATIONAL_ID": "A123456789",
                "VGHTPE_BIRTH_DATE": "invalid-date",
            },
        )
    assert len(created) == 1
    assert created[0].is_cleared is True


def test_main_forwards_gemini_api_key_and_model_from_dotenv_to_recognizer(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / ".env").write_text(
        "\n".join(
            [
                "VGHTPE_NATIONAL_ID=A123456789",
                "VGHTPE_BIRTH_DATE=1990-05-20",
                "VGHTPE_DEPARTMENT=心臟內科",
                "VGHTPE_VISIT_DATE=2026-12-20",
                "VGHTPE_DOCTOR_NAME=王小明",
                "VGHTPE_SESSION=上午",
                "VGHTPE_WEB_PASSWORD=",
                "VGHTPE_BASE_URL=http://127.0.0.1:8080/reg",
                "GEMINI_MODEL=gemini-dotenv-model",
                "GEMINI_API_KEY=AIzaDotenvFakeKey999",
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / ".env").chmod(0o600)

    captured: dict[str, object] = {}

    def make_captured_client(**kwargs: object) -> _NoopClient:
        return _NoopClient(capture=captured, **kwargs)

    monkeypatch.setattr("vghtpe_booking.cli.PlaywrightHitlBookingClient", make_captured_client)

    outputs: list[str] = []
    inputs = iter(["n"])
    rc = main(
        argv=[],
        input_fn=lambda _: next(inputs),
        secret_input_fn=lambda _: "",
        output_fn=outputs.append,
        clock=lambda: datetime(2026, 12, 8, 12, 0, 0, tzinfo=TAIPEI_TZ),
        env={},
        cwd=tmp_path,
    )

    assert rc == 0
    recognizer = captured["captcha_recognizer"]
    assert "gemini-dotenv-model" in repr(recognizer)
    assert "api_key='set'" in repr(recognizer) or "api_key=set" in repr(recognizer)
    assert "AIzaDotenvFakeKey999" not in "\n".join(outputs)
