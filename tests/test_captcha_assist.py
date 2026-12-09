"""Recognizer tests against a fake ACP stdio server (never the real `agy`)."""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest

from vghtpe_booking.captcha_assist import (
    CAPTCHA_PROMPT,
    REASON_BAD_FORMAT,
    REASON_NOT_FOUND,
    REASON_NOT_LOGGED_IN,
    REASON_STOPPED,
    REASON_TIMEOUT,
    AcpCaptchaRecognizer,
    CaptchaAssistError,
    normalize_captcha_text,
)

FAKE_AGENT = str(Path(__file__).parent / "fake_acp_agent.py")
PNG = b"\x89PNG\r\n\x1a\nfake-image-bytes"


def _make(tmp_path: Path, *extra: str) -> tuple[AcpCaptchaRecognizer, Path]:
    log = tmp_path / "agent.jsonl"
    rec = AcpCaptchaRecognizer((sys.executable, FAKE_AGENT, "--log", str(log), *extra))
    return rec, log


def _entries(log: Path) -> list[dict[str, Any]]:
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def _prompts(log: Path) -> list[dict[str, Any]]:
    return [e["msg"] for e in _entries(log) if e["kind"] == "in"
            and e["msg"].get("method") == "session/prompt"]


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def test_recognize_returns_reply_text(tmp_path: Path) -> None:
    rec, _log = _make(tmp_path, "--reply", "7K4P9")
    try:
        assert rec.recognize(PNG, 10.0) == "7K4P9"
    finally:
        rec.close()


def test_ac13_client_declares_no_fs_or_terminal_and_refuses_agent_requests(
    tmp_path: Path,
) -> None:
    rec, log = _make(tmp_path, "--probe-requests", "--reply", "AB12")
    try:
        assert rec.recognize(PNG, 10.0) == "AB12"
    finally:
        rec.close()
    entries = _entries(log)
    init = next(e["msg"] for e in entries if e["kind"] == "in"
                and e["msg"].get("method") == "initialize")
    caps = init["params"]["clientCapabilities"]
    assert caps["fs"] == {"readTextFile": False, "writeTextFile": False}
    assert caps["terminal"] is False
    replies = [e["msg"] for e in entries if e["kind"] == "client_reply"]
    by_id = {r["id"]: r for r in replies}
    assert by_id[900]["result"]["outcome"]["outcome"] == "cancelled"
    assert "error" in by_id[901] and "result" not in by_id[901]
    new = next(e["msg"] for e in entries if e["kind"] == "in"
               and e["msg"].get("method") == "session/new")
    assert new["params"]["mcpServers"] == []
    assert len(_prompts(log)) == 1


def test_ac14_prompt_has_one_text_and_one_image_block_only(tmp_path: Path) -> None:
    rec, log = _make(tmp_path)
    try:
        rec.recognize(PNG, 10.0)
    finally:
        rec.close()
    prompts = _prompts(log)
    assert len(prompts) == 1
    blocks = prompts[0]["params"]["prompt"]
    assert [b["type"] for b in blocks] == ["text", "image"]
    assert blocks[0]["text"] == CAPTCHA_PROMPT
    assert blocks[1]["mimeType"] == "image/png"
    serialized = json.dumps([e["msg"] for e in _entries(log) if e["kind"] == "in"])
    for needle in ("A123456789", "1990-05-20", "19900520", "Pass1234", "JSESSIONID",
                   "127.0.0.1", "http://", "https://"):
        assert needle not in serialized


def test_ac15_argv_and_cwd_are_safe_and_cwd_is_empty_temp_dir(tmp_path: Path) -> None:
    rec, log = _make(tmp_path)
    try:
        rec.recognize(PNG, 10.0)
        start = next(e for e in _entries(log) if e["kind"] == "start")
        assert "--dangerously-skip-permissions" not in start["argv"]
        assert "--add-dir" not in start["argv"]
        assert start["listing"] == []
        cwd = Path(start["cwd"]).resolve()
        assert cwd.name.startswith("vghtpe-captcha-")
        assert cwd != Path.cwd().resolve()
        assert cwd.exists()
    finally:
        rec.close()
    assert not cwd.exists()


def test_ac17_close_kills_child_removes_workdir_and_is_idempotent(tmp_path: Path) -> None:
    rec, log = _make(tmp_path)
    rec.recognize(PNG, 10.0)
    proc = rec._proc
    assert proc is not None
    cwd = Path(next(e for e in _entries(log) if e["kind"] == "start")["cwd"])
    rec.close()
    rec.close()
    assert proc.poll() is not None
    assert not _pid_alive(proc.pid)
    assert not cwd.exists()


def test_closed_recognizer_falls_back_without_error(tmp_path: Path) -> None:
    rec, _log = _make(tmp_path)
    rec.close()
    with pytest.raises(CaptchaAssistError) as err:
        rec.recognize(PNG, 1.0)
    assert err.value.reason == REASON_STOPPED
    assert rec._proc is None


def test_ac6a_missing_executable(tmp_path: Path) -> None:
    rec = AcpCaptchaRecognizer(("definitely-not-agy-xyz", "acp"))
    try:
        with pytest.raises(CaptchaAssistError) as err:
            rec.recognize(PNG, 5.0)
        assert err.value.reason == REASON_NOT_FOUND
    finally:
        rec.close()


def test_ac6b_not_logged_in_session_error(tmp_path: Path) -> None:
    rec, _log = _make(tmp_path, "--session-error", "Please login first")
    try:
        with pytest.raises(CaptchaAssistError) as err:
            rec.recognize(PNG, 5.0)
        assert err.value.reason == REASON_NOT_LOGGED_IN
    finally:
        rec.close()


def test_other_session_error_maps_to_stopped(tmp_path: Path) -> None:
    rec, _log = _make(tmp_path, "--session-error", "language server failed to start")
    try:
        with pytest.raises(CaptchaAssistError) as err:
            rec.recognize(PNG, 5.0)
        assert err.value.reason == REASON_STOPPED
    finally:
        rec.close()


def test_ac6c_prompt_timeout_then_session_not_reused(tmp_path: Path) -> None:
    rec, log = _make(tmp_path, "--prompt-delay", "3")
    try:
        started = time.monotonic()
        with pytest.raises(CaptchaAssistError) as err:
            rec.recognize(PNG, 0.5)
        assert err.value.reason == REASON_TIMEOUT
        assert time.monotonic() - started < 2.5
        with pytest.raises(CaptchaAssistError):
            rec.recognize(PNG, 0.5)
        assert len(_prompts(log)) == 1
    finally:
        rec.close()


def test_ac6d_child_dies_mid_run_and_stays_dead(tmp_path: Path) -> None:
    rec, log = _make(tmp_path, "--die-on-prompt")
    try:
        with pytest.raises(CaptchaAssistError) as err:
            rec.recognize(PNG, 5.0)
        assert err.value.reason == REASON_STOPPED
        with pytest.raises(CaptchaAssistError) as err2:
            rec.recognize(PNG, 5.0)
        assert err2.value.reason == REASON_STOPPED
        assert len([e for e in _entries(log) if e["kind"] == "start"]) == 1
    finally:
        rec.close()


def test_ac18_start_does_not_wait_for_slow_initialize(tmp_path: Path) -> None:
    rec, _log = _make(tmp_path, "--init-delay", "5")
    try:
        started = time.monotonic()
        rec.start()
        assert time.monotonic() - started < 1.0
    finally:
        rec.close()


def test_ac19_waiting_for_slow_start_counts_against_same_budget(tmp_path: Path) -> None:
    rec, log = _make(tmp_path, "--init-delay", "5")
    try:
        started = time.monotonic()
        with pytest.raises(CaptchaAssistError) as err:
            rec.recognize(PNG, 1.0)
        assert err.value.reason == REASON_TIMEOUT
        assert time.monotonic() - started < 2.0
        assert _prompts(log) == []
    finally:
        rec.close()


def test_stop_event_aborts_within_one_second_and_close_reaps_child(tmp_path: Path) -> None:
    rec, _log = _make(tmp_path, "--prompt-delay", "5")
    stop = threading.Event()
    threading.Timer(0.5, stop.set).start()
    started = time.monotonic()
    try:
        with pytest.raises(InterruptedError):
            rec.recognize(PNG, 10.0, stop)
        assert time.monotonic() - started < 1.5
        proc = rec._proc
    finally:
        rec.close()
    assert proc is not None and proc.poll() is not None


@pytest.mark.parametrize("raw", ["1234", "  1234\n", "\tAbC12\r\n", "abc", "ABCDEFGH", "aB3"])
def test_normalize_accepts_3_to_8_ascii_alnum_and_preserves_case(raw: str) -> None:
    assert normalize_captcha_text(raw) == raw.strip()


@pytest.mark.parametrize(
    "raw",
    ["", "   ", "12", "123456789", "12 34", "12-34", "The text is 1234", "１２３４", "ab😀cd"],
)
def test_normalize_rejects_bad_shapes(raw: str) -> None:
    with pytest.raises(CaptchaAssistError) as err:
        normalize_captcha_text(raw)
    assert err.value.reason == REASON_BAD_FORMAT
