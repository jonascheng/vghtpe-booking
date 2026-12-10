"""Captcha-assist recognizer: reads an image CAPTCHA via the Gemini API (never submits anything).

The recognizer only turns an in-memory PNG into a short string. It never logs, persists, or
echoes the image, the recognized text, the API key, or the service's response body.
"""

from __future__ import annotations

import base64
import contextlib
import http.client
import json
import os
import re
import socket
import ssl
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any, Protocol, runtime_checkable
from urllib.parse import urlsplit

from vghtpe_booking.vghtpe_config import (
    DEFAULT_GEMINI_API_BASE_URL,
    DEFAULT_GEMINI_MODEL,
    validate_gemini_api_base_url,
    validate_gemini_model,
)

REASON_NO_KEY = "未設定 Gemini 金鑰"
REASON_TIMEOUT = "辨識逾時"
REASON_SERVICE_ERROR = "辨識服務錯誤"
REASON_BAD_FORMAT = "辨識結果格式不符"
REASON_NO_IMAGE = "無法擷取驗證碼圖"
REASON_FIELD_NOT_EMPTY = "驗證碼欄已有內容"

ASSISTED_FORMAT = "[人機協作] 已代填圖形驗證碼，請核對後按 Enter 送出（{stage}）：{url}"
ASSIST_FAILED_FORMAT = "[驗證碼代填] 無法自動辨識（{reason}），請手動輸入。"
NOTICE_NO_KEY = "[驗證碼代填] 未設定 Gemini 金鑰，驗證碼將手動輸入。"

CAPTCHA_PROMPT = (
    "Read the characters shown in the attached image. Reply with only those characters, "
    "nothing else."
)

API_KEY_ENV = "GEMINI_API_KEY"
MAX_RESPONSE_BYTES = 256 * 1024

_CODE_PATTERN = re.compile(r"[A-Za-z0-9]{3,8}")
_KEY_PATTERN = re.compile(r"[\x21-\x7e]+")
_POLL_SECONDS = 0.05
_READ_CHUNK = 16 * 1024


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
        """Prepare during prewarm; must not block."""
        ...

    def recognize(
        self,
        png: bytes,
        timeout_seconds: float,
        stop_event: threading.Event | None = None,
    ) -> str:
        """Return the raw reply text or raise ``CaptchaAssistError``/``InterruptedError``.

        ``stop_event.is_set()`` (and ``wait()``) must only be called on the thread that called
        ``recognize``: the browser side may touch the page from there, never from another thread.
        """
        ...

    def close(self) -> None:
        """Release resources; safe to call repeatedly."""
        ...


class _Outcome:
    """Result slot plus the handles the calling thread needs to cut a request short."""

    def __init__(self) -> None:
        self.text: str | None = None
        self.error: CaptchaAssistError | None = None
        self.cancelled = threading.Event()
        self.sock: socket.socket | None = None

    def release_socket(self) -> None:
        sock, self.sock = self.sock, None
        if sock is not None:
            with contextlib.suppress(OSError):
                sock.close()

    def abort(self) -> None:
        """Called from the waiting thread: wake the worker's blocked recv so it exits."""
        self.cancelled.set()
        sock = self.sock
        if sock is not None:
            with contextlib.suppress(OSError):
                sock.shutdown(socket.SHUT_RDWR)
            with contextlib.suppress(OSError):
                sock.close()


class GeminiCaptchaRecognizer:
    """One ``generateContent`` request per image; no retries, redirects, or fallbacks."""

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_GEMINI_API_BASE_URL,
        model: str = DEFAULT_GEMINI_MODEL,
        env: Mapping[str, str] | None = None,
        notice: Callable[[str], None] | None = None,
        ssl_context: ssl.SSLContext | None = None,
    ) -> None:
        # ``ssl_context`` lets tests trust a throwaway certificate; None means the system
        # default context with full verification. Never read from env or config.
        self._ssl_context = ssl_context
        self._base_url = validate_gemini_api_base_url(base_url)
        self._model = validate_gemini_model(model)
        source = os.environ if env is None else env
        raw_key = (source.get(API_KEY_ENV) or "").strip()
        # Anything but visible ASCII (control chars, spaces, non-ASCII) counts as "not set".
        self._api_key = raw_key if _KEY_PATTERN.fullmatch(raw_key) else ""
        self._notice = notice
        self._notified = False
        self._lock = threading.Lock()

    def __repr__(self) -> str:
        key_state = "set" if self._api_key else "unset"
        return f"GeminiCaptchaRecognizer(model={self._model!r}, api_key={key_state})"

    def start(self) -> None:
        """No network. Warn once, during prewarm, if the key is missing."""
        if self._api_key or self._notice is None:
            return
        with self._lock:
            if self._notified:
                return
            self._notified = True
        self._notice(NOTICE_NO_KEY)

    def close(self) -> None:
        return None

    def recognize(
        self,
        png: bytes,
        timeout_seconds: float,
        stop_event: threading.Event | None = None,
    ) -> str:
        if not self._api_key:
            raise CaptchaAssistError(REASON_NO_KEY)
        if stop_event is not None and stop_event.is_set():
            raise InterruptedError("操作已由使用者中斷。")
        deadline = time.monotonic() + max(timeout_seconds, 0.0)
        outcome = _Outcome()
        done = threading.Event()

        def work() -> None:
            try:
                outcome.text = self._request(png, deadline, outcome)
            except CaptchaAssistError as exc:
                outcome.error = exc
            except Exception:
                outcome.error = CaptchaAssistError(REASON_SERVICE_ERROR)
            finally:
                done.set()

        threading.Thread(target=work, name="captcha-gemini-request", daemon=True).start()
        while not done.wait(timeout=_POLL_SECONDS):
            if stop_event is not None and stop_event.is_set():
                outcome.abort()
                raise InterruptedError("操作已由使用者中斷。")
            if time.monotonic() >= deadline:
                outcome.abort()
                raise CaptchaAssistError(REASON_TIMEOUT)
        if outcome.error is not None:
            # A fresh error object: the worker's one would drag its traceback (and the
            # request frame's locals, which include the key header) along.
            raise CaptchaAssistError(outcome.error.reason)
        return outcome.text or ""

    # -- HTTP ---------------------------------------------------------------------------

    def _request(self, png: bytes, deadline: float, outcome: _Outcome) -> str:
        parts = urlsplit(self._base_url)
        host = parts.hostname or ""
        path = f"{parts.path.rstrip('/')}/models/{self._model}:generateContent"
        body = json.dumps(
            {
                "contents": [
                    {
                        "parts": [
                            {
                                "inline_data": {
                                    "mime_type": "image/png",
                                    "data": base64.b64encode(png).decode("ascii"),
                                }
                            },
                            {"text": CAPTCHA_PROMPT},
                        ]
                    }
                ]
            }
        ).encode("utf-8")
        headers = {"Content-Type": "application/json", "x-goog-api-key": self._api_key}
        failure: str | None = None
        status = 0
        raw = b""
        # Failures are re-raised outside the except blocks so no chained exception (which could
        # carry request details) is attached to the error that leaves this module.
        try:
            remaining = self._remaining(deadline, outcome)
            connection: http.client.HTTPConnection
            if parts.scheme.lower() == "https":
                connection = http.client.HTTPSConnection(
                    host, parts.port, timeout=remaining, context=self._ssl_context
                )
            else:
                connection = http.client.HTTPConnection(host, parts.port, timeout=remaining)
            try:
                connection.connect()
                live = connection.sock
                if live is not None:
                    # A separate handle on the same TCP connection: http.client may close its own
                    # socket object once the response is headed for close, but the waiting thread
                    # still needs something to shut down. ``dup()`` is not implemented for
                    # ssl.SSLSocket, so duplicate the file descriptor instead (works for both).
                    outcome.sock = socket.fromfd(live.fileno(), live.family, live.type)
                if outcome.cancelled.is_set():
                    raise CaptchaAssistError(REASON_TIMEOUT)
                connection.request("POST", path, body=body, headers=headers)
                response = connection.getresponse()
                status = response.status
                raw = self._read_limited(outcome, response, deadline)
            finally:
                connection.close()
                outcome.release_socket()
        except CaptchaAssistError as exc:
            failure = exc.reason
        except TimeoutError:
            failure = REASON_TIMEOUT
        except Exception:
            failure = REASON_SERVICE_ERROR
        if outcome.cancelled.is_set():
            failure = failure or REASON_TIMEOUT
        if failure is not None:
            raise CaptchaAssistError(failure)
        if status != 200:
            raise CaptchaAssistError(REASON_SERVICE_ERROR)
        payload: Any = None
        with contextlib.suppress(ValueError):
            payload = json.loads(raw.decode("utf-8"))
        if not isinstance(payload, dict):
            raise CaptchaAssistError(REASON_SERVICE_ERROR)
        return _extract_text(payload)

    @staticmethod
    def _remaining(deadline: float, outcome: _Outcome) -> float:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or outcome.cancelled.is_set():
            raise CaptchaAssistError(REASON_TIMEOUT)
        return remaining

    def _read_limited(
        self,
        outcome: _Outcome,
        response: http.client.HTTPResponse,
        deadline: float,
    ) -> bytes:
        chunks: list[bytes] = []
        total = 0
        while True:
            self._remaining(deadline, outcome)
            chunk = response.read(_READ_CHUNK)
            if not chunk:
                return b"".join(chunks)
            total += len(chunk)
            if total > MAX_RESPONSE_BYTES:
                raise CaptchaAssistError(REASON_SERVICE_ERROR)
            chunks.append(chunk)


def _extract_text(payload: dict[str, Any]) -> str:
    """Concatenate the non-thought text parts of the first candidate; '' if none."""
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        return ""
    first = candidates[0]
    content = first.get("content") if isinstance(first, dict) else None
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list):
        return ""
    texts: list[str] = []
    for part in parts:
        if not isinstance(part, dict) or part.get("thought"):
            continue
        text = part.get("text")
        if isinstance(text, str):
            texts.append(text)
    return "".join(texts)
