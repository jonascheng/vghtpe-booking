"""Captcha-assist recognizer: reads an image CAPTCHA via ``agy acp`` (never submits anything).

The recognizer only turns an in-memory PNG into a short string. It never logs, persists, or
echoes the image or the recognized text, and it refuses every request the agent sends back.
"""

from __future__ import annotations

import base64
import contextlib
import json
import re
import shutil
import subprocess
import tempfile
import threading
import time
from collections.abc import Callable, Sequence
from typing import IO, Any, Protocol, runtime_checkable

REASON_NOT_FOUND = "找不到 agy"
REASON_NOT_LOGGED_IN = "agy 尚未登入，請先執行 agy acp --login"
REASON_TIMEOUT = "辨識逾時"
REASON_STOPPED = "agy 已停止"
REASON_BAD_FORMAT = "辨識結果格式不符"
REASON_NO_IMAGE = "無法擷取驗證碼圖"
REASON_FIELD_NOT_EMPTY = "驗證碼欄已有內容"

CAPTCHA_PROMPT = (
    "Read the characters shown in the attached image. Reply with only those characters, "
    "nothing else. Do not use any tools."
)

_CODE_PATTERN = re.compile(r"[A-Za-z0-9]{3,8}")
_LOGIN_MARKERS = ("login", "log in", "sign in", "auth", "credential")
_ACP_AUTH_REQUIRED_CODE = -32000
_POLL_SECONDS = 0.05


class CaptchaAssistError(Exception):
    """Recognition failed; ``reason`` is one of the fixed user-facing reason strings."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def normalize_captcha_text(raw: str) -> str:
    """Strip whitespace and enforce 3-8 ASCII alphanumerics; case is preserved."""
    text = raw.strip()
    if not _CODE_PATTERN.fullmatch(text):
        raise CaptchaAssistError(REASON_BAD_FORMAT)
    return text


@runtime_checkable
class CaptchaRecognizer(Protocol):
    """Injectable CAPTCHA reader used by the Playwright client."""

    def start(self) -> None:
        """Begin warming up in the background; must not block."""
        ...

    def recognize(
        self,
        png: bytes,
        timeout_seconds: float,
        stop_event: threading.Event | None = None,
    ) -> str:
        """Return the raw reply text or raise ``CaptchaAssistError``/``InterruptedError``."""
        ...

    def close(self) -> None:
        """Release subprocess and temp resources; safe to call repeatedly."""
        ...


class AcpCaptchaRecognizer:
    """Minimal ACP (JSON-RPC over stdio) client driving ``agy acp`` for one shared session."""

    def __init__(
        self,
        command: Sequence[str] = ("agy", "acp"),
        *,
        prompt: str = CAPTCHA_PROMPT,
        monotonic_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._command = tuple(command)
        self._prompt = prompt
        self._monotonic = monotonic_fn
        self._cond = threading.Condition()
        self._write_lock = threading.Lock()
        self._started = False
        self._closed = False
        self._ready = False
        self._failure: str | None = None
        self._proc: subprocess.Popen[str] | None = None
        self._workdir: str | None = None
        self._session_id: str | None = None
        self._responses: dict[int, dict[str, Any]] = {}
        self._chunks: list[str] = []
        self._next_id = 0
        self._threads: list[threading.Thread] = []

    # -- lifecycle ---------------------------------------------------------------------

    def start(self) -> None:
        with self._cond:
            if self._started or self._closed:
                return
            self._started = True
            self._workdir = tempfile.mkdtemp(prefix="vghtpe-captcha-")
        thread = threading.Thread(target=self._boot, name="captcha-acp-boot", daemon=True)
        self._threads.append(thread)
        thread.start()

    def close(self) -> None:
        with self._cond:
            if self._closed:
                return
            self._closed = True
            proc = self._proc
            workdir = self._workdir
            self._workdir = None
            self._cond.notify_all()
        if proc is not None:
            self._terminate(proc)
        for thread in self._threads:
            if thread is not threading.current_thread():
                thread.join(timeout=2.0)
        if workdir is not None:
            shutil.rmtree(workdir, ignore_errors=True)

    @staticmethod
    def _terminate(proc: subprocess.Popen[str]) -> None:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2.0)
        except OSError:
            pass
        for stream in (proc.stdin, proc.stdout):
            if stream is not None:
                with contextlib.suppress(OSError):
                    stream.close()

    # -- transport ---------------------------------------------------------------------

    def _send(self, message: dict[str, Any]) -> None:
        proc = self._proc
        if proc is None or proc.stdin is None:
            raise CaptchaAssistError(REASON_STOPPED)
        data = json.dumps(message, ensure_ascii=True) + "\n"
        try:
            with self._write_lock:
                proc.stdin.write(data)
                proc.stdin.flush()
        except (OSError, ValueError) as exc:
            raise CaptchaAssistError(REASON_STOPPED) from exc

    def _request(self, method: str, params: dict[str, Any]) -> int:
        with self._cond:
            self._next_id += 1
            request_id = self._next_id
        self._send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
        return request_id

    def _fail(self, reason: str) -> None:
        with self._cond:
            if self._failure is None:
                self._failure = reason
            self._cond.notify_all()

    def _read_loop(self, stream: IO[str]) -> None:
        try:
            for line in stream:
                line = line.strip()
                if not line.startswith("{"):
                    continue
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if isinstance(message, dict):
                    self._dispatch(message)
        except (OSError, ValueError):
            pass
        self._fail(REASON_STOPPED)

    def _dispatch(self, message: dict[str, Any]) -> None:
        method = message.get("method")
        if method is not None and "id" in message:
            self._refuse(message)
            return
        if method is not None:
            if method == "session/update":
                params = message.get("params") or {}
                update = params.get("update") or {}
                if update.get("sessionUpdate") == "agent_message_chunk":
                    content = update.get("content") or {}
                    if content.get("type") == "text":
                        with self._cond:
                            self._chunks.append(str(content.get("text", "")))
            return
        response_id = message.get("id")
        if isinstance(response_id, int):
            with self._cond:
                self._responses[response_id] = message
                self._cond.notify_all()

    def _refuse(self, message: dict[str, Any]) -> None:
        if message.get("method") == "session/request_permission":
            reply: dict[str, Any] = {
                "jsonrpc": "2.0",
                "id": message["id"],
                "result": {"outcome": {"outcome": "cancelled"}},
            }
        else:
            reply = {
                "jsonrpc": "2.0",
                "id": message["id"],
                "error": {"code": -32601, "message": "not supported"},
            }
        with contextlib.suppress(CaptchaAssistError):
            self._send(reply)

    def _await_response(
        self,
        request_id: int,
        deadline: float,
        stop_event: threading.Event | None,
    ) -> dict[str, Any]:
        with self._cond:
            while True:
                if stop_event is not None and stop_event.is_set():
                    raise InterruptedError("操作已由使用者中斷。")
                response = self._responses.pop(request_id, None)
                if response is not None:
                    return response
                if self._closed or self._failure is not None:
                    raise CaptchaAssistError(self._failure or REASON_STOPPED)
                remaining = deadline - self._monotonic()
                if remaining <= 0:
                    raise CaptchaAssistError(REASON_TIMEOUT)
                self._cond.wait(timeout=min(remaining, _POLL_SECONDS))

    @staticmethod
    def _error_reason(response: dict[str, Any]) -> str:
        error = response.get("error") or {}
        text = str(error.get("message", "")).lower()
        if error.get("code") == _ACP_AUTH_REQUIRED_CODE or any(m in text for m in _LOGIN_MARKERS):
            return REASON_NOT_LOGGED_IN
        return REASON_STOPPED

    # -- boot --------------------------------------------------------------------------

    def _boot(self) -> None:
        try:
            self._boot_session()
        except CaptchaAssistError as exc:
            self._fail(exc.reason)
        except Exception:
            self._fail(REASON_STOPPED)

    def _boot_session(self) -> None:
        with self._cond:
            if self._closed or self._workdir is None:
                return
            workdir = self._workdir
            try:
                proc = subprocess.Popen(
                    self._command,
                    cwd=workdir,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    encoding="utf-8",
                )
            except FileNotFoundError as exc:
                raise CaptchaAssistError(REASON_NOT_FOUND) from exc
            except OSError as exc:
                raise CaptchaAssistError(REASON_STOPPED) from exc
            self._proc = proc
        assert proc.stdout is not None
        reader = threading.Thread(
            target=self._read_loop, args=(proc.stdout,), name="captcha-acp-read", daemon=True
        )
        self._threads.append(reader)
        reader.start()

        deadline = self._monotonic() + 120.0
        init_id = self._request(
            "initialize",
            {
                "protocolVersion": 1,
                "clientCapabilities": {
                    "fs": {"readTextFile": False, "writeTextFile": False},
                    "terminal": False,
                },
            },
        )
        init = self._await_response(init_id, deadline, None)
        if "error" in init:
            raise CaptchaAssistError(self._error_reason(init))
        session_id = self._request("session/new", {"cwd": workdir, "mcpServers": []})
        created = self._await_response(session_id, deadline, None)
        result = created.get("result")
        if "error" in created or not isinstance(result, dict) or not result.get("sessionId"):
            raise CaptchaAssistError(self._error_reason(created))
        with self._cond:
            self._session_id = str(result["sessionId"])
            self._ready = True
            self._cond.notify_all()

    # -- recognition -------------------------------------------------------------------

    def recognize(
        self,
        png: bytes,
        timeout_seconds: float,
        stop_event: threading.Event | None = None,
    ) -> str:
        self.start()
        deadline = self._monotonic() + timeout_seconds
        with self._cond:
            while not self._ready:
                if stop_event is not None and stop_event.is_set():
                    raise InterruptedError("操作已由使用者中斷。")
                if self._closed:
                    raise CaptchaAssistError(REASON_STOPPED)
                if self._failure is not None:
                    raise CaptchaAssistError(self._failure)
                remaining = deadline - self._monotonic()
                if remaining <= 0:
                    raise CaptchaAssistError(REASON_TIMEOUT)
                self._cond.wait(timeout=min(remaining, _POLL_SECONDS))
            if self._failure is not None:
                raise CaptchaAssistError(self._failure)
            session_id = self._session_id
            self._chunks.clear()
        request_id = self._request(
            "session/prompt",
            {
                "sessionId": session_id,
                "prompt": [
                    {"type": "text", "text": self._prompt},
                    {
                        "type": "image",
                        "mimeType": "image/png",
                        "data": base64.b64encode(png).decode("ascii"),
                    },
                ],
            },
        )
        try:
            response = self._await_response(request_id, deadline, stop_event)
        except CaptchaAssistError as exc:
            if exc.reason == REASON_TIMEOUT:
                self._cancel(session_id)
                # A late reply must not leak into a later prompt; stop using this session.
                self._fail(REASON_TIMEOUT)
            raise
        if "error" in response:
            raise CaptchaAssistError(self._error_reason(response))
        with self._cond:
            text = "".join(self._chunks)
            self._chunks.clear()
        return text

    def _cancel(self, session_id: str | None) -> None:
        with contextlib.suppress(CaptchaAssistError):
            self._send(
                {
                    "jsonrpc": "2.0",
                    "method": "session/cancel",
                    "params": {"sessionId": session_id},
                }
            )
