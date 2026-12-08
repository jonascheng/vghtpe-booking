"""Independent QA acceptance tests for VGHTPE Booking Milestone 1."""

from __future__ import annotations

import os
import pty
import select
import shutil
import signal
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from vghtpe_booking.models import SessionPeriod, ValidationError
from vghtpe_booking.scheduler import (
    BookingScheduler,
    SchedulePlan,
    ScheduleStatus,
    WaitOutcome,
    compute_schedule,
)
from vghtpe_booking.security import SecretRegistry, mask_sensitive_text
from vghtpe_booking.validation import parse_birth_date, validate_taiwan_id

TAIPEI_TZ = ZoneInfo("Asia/Taipei")
REPO_ROOT = Path(__file__).resolve().parent.parent


def _cli_entrypoint_cmd() -> list[str]:
    uv_bin = shutil.which("uv")
    if uv_bin is not None:
        return [
            uv_bin,
            "run",
            "--project",
            str(REPO_ROOT),
            "--no-sync",
            "vghtpe-booking",
        ]
    script = Path(sys.executable).with_name("vghtpe-booking")
    assert script.exists(), f"CLI entrypoint not found: {script}"
    return [str(script)]


def _cli_subprocess_env() -> dict[str, str]:
    env = dict(os.environ)
    env.setdefault("UV_CACHE_DIR", "/tmp/uv-cache")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def test_qa_cli_subprocess_stdin_stdout_zero_leak_and_zero_disk_writes(tmp_path: Path) -> None:
    """Verify real CLI subprocess interaction, secret non-leakage, and zero disk writes."""
    target_date = (datetime.now(TAIPEI_TZ).date() + timedelta(days=20)).isoformat()
    stdin_payload = "\n".join(
        [
            "bad-id-999",       # invalid ID -> retry without echo
            "a123456789",       # valid ID
            "1999-02-29",       # invalid non-leap birth date -> retry without echo
            "79/05/20",         # valid ROC birth date
            "心臟內科",
            target_date,
            "王小明",
            "上午",
            "",                 # optional password skipped
        ]
    ) + "\n"

    proc = subprocess.run(
        [*_cli_entrypoint_cmd(), "--prewarm-seconds", "120", "--dry-run"],
        input=stdin_payload,
        text=True,
        capture_output=True,
        cwd=tmp_path,
        env=_cli_subprocess_env(),
        start_new_session=True,
        timeout=15,
        check=False,
    )

    assert proc.returncode == 0, f"stderr={proc.stderr!r}, stdout={proc.stdout!r}"
    assert target_date in proc.stdout
    assert "上午診" in proc.stdout
    assert "輸入錯誤" in proc.stdout

    for sensitive in (
        "bad-id-999",
        "a123456789",
        "A123456789",
        "1999-02-29",
        "79/05/20",
        "1990-05-20",
    ):
        assert sensitive not in proc.stdout
        assert sensitive not in proc.stderr

    assert list(tmp_path.iterdir()) == []


def test_qa_cli_subprocess_pty_hides_password_and_writes_zero_files(tmp_path: Path) -> None:
    """Verify interactive TTY execution masks web password echo via getpass and writes 0 files."""
    target_date = (datetime.now(TAIPEI_TZ).date() + timedelta(days=30)).isoformat()
    inputs = [
        "A123456789\n",
        "1990-05-20\n",
        "神經內科\n",
        f"{target_date}\n",
        "林醫師\n",
        "夜診\n",
        "Secret99\n",
    ]

    master, slave = pty.openpty()
    proc = subprocess.Popen(
        [*_cli_entrypoint_cmd(), "--prewarm-seconds", "180", "--dry-run"],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        cwd=tmp_path,
        env=_cli_subprocess_env(),
        start_new_session=True,
    )
    os.close(slave)

    output = bytearray()
    idx = 0
    deadline = time.monotonic() + 15.0
    try:
        while time.monotonic() < deadline:
            readable, _, _ = select.select([master], [], [], 0.2)
            if readable:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                output.extend(chunk)
                if idx < len(inputs) and chunk.endswith("：".encode()):
                    os.write(master, inputs[idx].encode("utf-8"))
                    idx += 1
            elif proc.poll() is not None:
                break
    finally:
        os.close(master)

    rc = proc.wait(timeout=5)
    rendered = output.decode("utf-8", errors="replace")

    assert rc == 0, f"PTY CLI failed with rc={rc}, output={rendered!r}"
    assert "[已排程等待開放]" in rendered
    assert target_date in rendered
    assert "Secret99" not in rendered
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "bad_arg",
    ["-1", "-0.01", "nan", "inf", "-inf", "not-a-number"],
)
def test_qa_cli_subprocess_rejects_invalid_prewarm_seconds(
    tmp_path: Path, bad_arg: str
) -> None:
    proc = subprocess.run(
        [*_cli_entrypoint_cmd(), "--prewarm-seconds", bad_arg],
        text=True,
        capture_output=True,
        cwd=tmp_path,
        env=_cli_subprocess_env(),
        start_new_session=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode != 0
    assert list(tmp_path.iterdir()) == []


def test_qa_cli_subprocess_sigint_exits_cleanly_without_leak_or_files(tmp_path: Path) -> None:
    """Verify Ctrl+C (SIGINT) during interactive input exits gracefully with 0 disk writes."""
    master, slave = pty.openpty()
    proc = subprocess.Popen(
        [*_cli_entrypoint_cmd()],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        cwd=tmp_path,
        env=_cli_subprocess_env(),
        start_new_session=True,
    )
    os.close(slave)

    output = bytearray()
    sent_id = False
    sent_sigint = False
    deadline = time.monotonic() + 15.0
    try:
        while time.monotonic() < deadline:
            readable, _, _ = select.select([master], [], [], 0.2)
            if readable:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                output.extend(chunk)
                text_so_far = output.decode("utf-8", errors="replace")
                if not sent_id and "身分證字號" in text_so_far and text_so_far.endswith("："):
                    os.write(master, b"A123456789\n")
                    sent_id = True
                elif sent_id and not sent_sigint and "出生年月日" in text_so_far:
                    os.killpg(proc.pid, signal.SIGINT)
                    sent_sigint = True
            elif proc.poll() is not None:
                break
    finally:
        os.close(master)

    rc = proc.wait(timeout=5)
    rendered = output.decode("utf-8", errors="replace")
    assert rc != 0
    assert "Traceback" not in rendered
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("visit_date", "expected_open_date", "now_dt", "expected_status"),
    [
        # Cross-month: May 1 -> opens April 4
        (
            date(2026, 5, 1),
            date(2026, 4, 4),
            datetime(2026, 4, 3, 23, 59, 59, tzinfo=TAIPEI_TZ),
            ScheduleStatus.WAITING_OPEN,
        ),
        (
            date(2026, 5, 1),
            date(2026, 4, 4),
            datetime(2026, 4, 4, 0, 0, 0, tzinfo=TAIPEI_TZ),
            ScheduleStatus.OPEN_NOW,
        ),
        # Cross-month: March 31 -> opens March 4
        (
            date(2026, 3, 31),
            date(2026, 3, 4),
            datetime(2026, 3, 4, 0, 0, 0, tzinfo=TAIPEI_TZ),
            ScheduleStatus.OPEN_NOW,
        ),
        # Cross-year: Jan 1 2027 -> opens Dec 5 2026
        (
            date(2027, 1, 1),
            date(2026, 12, 5),
            datetime(2026, 12, 4, 23, 59, 59, tzinfo=TAIPEI_TZ),
            ScheduleStatus.WAITING_OPEN,
        ),
        # Cross-year boundary: Jan 27 2027 -> opens Dec 31 2026
        (
            date(2027, 1, 27),
            date(2026, 12, 31),
            datetime(2026, 12, 31, 0, 0, 0, tzinfo=TAIPEI_TZ),
            ScheduleStatus.OPEN_NOW,
        ),
        # Leap year: visit_date ON Feb 29 2024 -> opens Feb 2 2024
        (
            date(2024, 2, 29),
            date(2024, 2, 2),
            datetime(2024, 2, 1, 23, 59, 59, tzinfo=TAIPEI_TZ),
            ScheduleStatus.WAITING_OPEN,
        ),
        # Leap year: open_date ON Feb 29 2024 -> visit_date March 27 2024
        (
            date(2024, 3, 27),
            date(2024, 2, 29),
            datetime(2024, 2, 29, 0, 0, 0, tzinfo=TAIPEI_TZ),
            ScheduleStatus.OPEN_NOW,
        ),
        # Non-leap year: March 27 2025 -> opens Feb 28 2025
        (
            date(2025, 3, 27),
            date(2025, 2, 28),
            datetime(2025, 2, 28, 0, 0, 0, tzinfo=TAIPEI_TZ),
            ScheduleStatus.OPEN_NOW,
        ),
    ],
)
def test_qa_27_day_cross_month_cross_year_and_leap_year_boundaries(
    visit_date: date,
    expected_open_date: date,
    now_dt: datetime,
    expected_status: ScheduleStatus,
) -> None:
    plan = compute_schedule(
        visit_date=visit_date,
        session=SessionPeriod.MORNING,
        now=now_dt,
        prewarm_seconds=180,
    )
    assert plan.open_at == datetime(
        expected_open_date.year,
        expected_open_date.month,
        expected_open_date.day,
        0,
        0,
        0,
        tzinfo=TAIPEI_TZ,
    )
    assert plan.status == expected_status


def test_qa_scheduler_zero_and_cross_day_prewarm_with_fake_clock() -> None:
    class _Clock:
        def __init__(self, start: datetime) -> None:
            self.now = start

        def __call__(self) -> datetime:
            return self.now

        def sleep(self, seconds: float) -> None:
            self.now += timedelta(seconds=seconds)

    # prewarm_seconds == 0: prewarm triggers right at open_at
    c0 = _Clock(datetime(2026, 12, 31, 23, 59, 50, tzinfo=TAIPEI_TZ))
    s0 = BookingScheduler(clock=c0, sleep_fn=c0.sleep, poll_interval_seconds=5.0)
    p0 = s0.plan(visit_date=date(2027, 1, 28), session=SessionPeriod.ANY, prewarm_seconds=0.0)
    assert p0.prewarm_at == p0.open_at
    prewarm_hits: list[datetime] = []
    outcome = s0.wait_for_window(p0, on_prewarm=lambda _: prewarm_hits.append(c0()))
    assert outcome == WaitOutcome.OPENED
    assert prewarm_hits == [datetime(2027, 1, 1, 0, 0, 0, tzinfo=TAIPEI_TZ)]

    # prewarm_seconds == 86400 (crosses into prior calendar day)
    c1 = _Clock(datetime(2026, 12, 30, 23, 59, 0, tzinfo=TAIPEI_TZ))
    s1 = BookingScheduler(clock=c1, sleep_fn=c1.sleep, poll_interval_seconds=60.0)
    p1 = s1.plan(visit_date=date(2027, 1, 28), session=SessionPeriod.MORNING, prewarm_seconds=86400)
    assert p1.prewarm_at == datetime(2026, 12, 31, 0, 0, 0, tzinfo=TAIPEI_TZ)
    hits1: list[datetime] = []
    def _record(_plan: SchedulePlan) -> None:
        hits1.append(c1())

    assert s1.wait_for_window(p1, on_prewarm=_record) == WaitOutcome.OPENED
    assert hits1 == [datetime(2026, 12, 31, 0, 0, 0, tzinfo=TAIPEI_TZ)]
    assert c1() == datetime(2027, 1, 1, 0, 0, 0, tzinfo=TAIPEI_TZ)


@pytest.mark.parametrize(
    ("session", "microsecond_before", "at_cutoff"),
    [
        (
            SessionPeriod.MORNING,
            datetime(2026, 12, 8, 9, 59, 59, 999999, tzinfo=TAIPEI_TZ),
            datetime(2026, 12, 8, 10, 0, 0, 0, tzinfo=TAIPEI_TZ),
        ),
        (
            SessionPeriod.AFTERNOON,
            datetime(2026, 12, 8, 14, 59, 59, 999999, tzinfo=TAIPEI_TZ),
            datetime(2026, 12, 8, 15, 0, 0, 0, tzinfo=TAIPEI_TZ),
        ),
        (
            SessionPeriod.EVENING,
            datetime(2026, 12, 8, 18, 59, 59, 999999, tzinfo=TAIPEI_TZ),
            datetime(2026, 12, 8, 19, 0, 0, 0, tzinfo=TAIPEI_TZ),
        ),
        (
            SessionPeriod.ANY,
            datetime(2026, 12, 8, 18, 59, 59, 999999, tzinfo=TAIPEI_TZ),
            datetime(2026, 12, 8, 19, 0, 0, 0, tzinfo=TAIPEI_TZ),
        ),
    ],
)
def test_qa_same_day_three_session_cutoffs_subsecond_boundary(
    session: SessionPeriod,
    microsecond_before: datetime,
    at_cutoff: datetime,
) -> None:
    open_plan = compute_schedule(date(2026, 12, 8), session=session, now=microsecond_before)
    closed_plan = compute_schedule(date(2026, 12, 8), session=session, now=at_cutoff)
    assert open_plan.status == ScheduleStatus.OPEN_NOW
    assert closed_plan.status == ScheduleStatus.PAST_CUTOFF


@pytest.mark.parametrize(
    ("valid_id", "bad_checksum_id"),
    [
        ("A123456789", "A123456780"),  # Taipei male
        ("I100000012", "I100000019"),  # Chiayi (34)
        ("O100000013", "O100000012"),  # Hsinchu (35)
        ("W100000010", "W100000013"),  # Kinmen (32)
        ("Z100000011", "Z100000016"),  # Lienchiang (33)
        ("B223456782", "B223456783"),  # National ID female
        ("A800000014", "A800000015"),  # New ARC 8
        ("F900000011", "F900000012"),  # New ARC 9
        ("  z900000017 ", "Z900000016"),  # lowercase + whitespace
    ],
)
def test_qa_taiwan_id_and_new_arc_letter_codes_and_checksums(
    valid_id: str, bad_checksum_id: str
) -> None:
    normalized = validate_taiwan_id(valid_id)
    assert normalized == valid_id.strip().upper()
    with pytest.raises(ValidationError):
        validate_taiwan_id(bad_checksum_id)


def test_qa_birth_date_gregorian_roc_leap_and_redaction_boundaries() -> None:
    ref_today = date(2026, 12, 8)

    # Minimum Gregorian year 1900 allowed, 1900-02-29 invalid (century non-leap)
    b1900 = parse_birth_date("1900-01-01", today=ref_today)
    assert b1900.to_gregorian_str() == "1900-01-01"
    with pytest.raises(ValidationError):
        parse_birth_date("1900-02-29", today=ref_today)
    with pytest.raises(ValidationError):
        parse_birth_date("1899-12-31", today=ref_today)

    # First ROC year 1912-01-01 (ROC 001-01-01 / 1-1-1 / 0010101)
    b_roc1_a = parse_birth_date("0010101", today=ref_today)
    b_roc1_b = parse_birth_date("1-1-1", today=ref_today)
    assert b_roc1_a.to_gregorian_str() == "1912-01-01"
    assert b_roc1_a.to_roc_str() == "001-01-01"
    assert b_roc1_b.to_gregorian_str() == "1912-01-01"

    # Leap year ROC 089-02-29 (2000-02-29) valid; ROC 088-02-29 (1999-02-29) invalid
    b_leap = parse_birth_date("089-02-29", today=ref_today)
    assert b_leap.to_gregorian_str() == "2000-02-29"
    with pytest.raises(ValidationError):
        parse_birth_date("088-02-29", today=ref_today)

    # Exact today allowed, tomorrow rejected
    b_today = parse_birth_date("115-12-08", today=ref_today)
    assert b_today.to_gregorian_str() == "2026-12-08"
    with pytest.raises(ValidationError):
        parse_birth_date("115-12-09", today=ref_today)

    # 2-digit ROC redaction coverage
    b_2digit = parse_birth_date("79-5-2", today=ref_today)
    reg = SecretRegistry()
    for v in b_2digit.sensitive_representations():
        reg.register(v)
    masked = mask_sensitive_text("1990-05-02 790502 079/5/2 79-5-2", reg.secrets())
    assert masked == "[REDACTED] [REDACTED] [REDACTED] [REDACTED]"
