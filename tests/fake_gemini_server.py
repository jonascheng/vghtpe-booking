"""Local fake of the Gemini generateContent endpoint for captcha-assist tests.

Binds 127.0.0.1 only. Records every request so tests can assert exactly what was sent.
Never talks to the real service; all keys used with it are obvious fake values.
"""

from __future__ import annotations

import json
import shutil
import ssl
import subprocess
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import TracebackType
from typing import Any


def make_test_certificate(directory: str) -> tuple[str, str]:
    """TEST-ONLY self-signed certificate for CN/SAN ``localhost`` (needs the openssl CLI)."""
    openssl = shutil.which("openssl")
    if openssl is None:
        raise FileNotFoundError("openssl command line tool not found")
    cert, key = f"{directory}/test-only-cert.pem", f"{directory}/test-only-key.pem"
    subprocess.run(
        [openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
         "-keyout", key, "-out", cert, "-subj", "/CN=localhost",
         "-addext", "subjectAltName=DNS:localhost"],
        check=True, capture_output=True,
    )
    return cert, key


FAKE_KEY = "FAKE-TEST-KEY-not-a-real-secret-0000"


def ok_body(text: str) -> bytes:
    return json.dumps(
        {
            "candidates": [
                {"content": {"parts": [{"text": text}], "role": "model"}, "finishReason": "STOP"}
            ],
            "modelVersion": "fake",
        }
    ).encode()


@dataclass
class RecordedRequest:
    method: str
    path: str
    headers: dict[str, str]
    body: bytes


@dataclass
class Behavior:
    status: int = 200
    body: bytes = field(default_factory=lambda: ok_body("1234"))
    content_type: str = "application/json"
    delay: float = 0.0
    headers: dict[str, str] = field(default_factory=dict)
    drip: float = 0.0  # seconds between single body bytes (0 = send at once)


class FakeGeminiServer:
    def __init__(
        self,
        behavior: Behavior | None = None,
        tls: tuple[str, str] | None = None,
    ) -> None:
        self._tls = tls
        self.behavior = behavior or Behavior()
        self.requests: list[RecordedRequest] = []
        self._lock = threading.Lock()
        self.release = threading.Event()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:
                return

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length)
                with outer._lock:
                    outer.requests.append(
                        RecordedRequest(
                            "POST", self.path, {k.lower(): v for k, v in self.headers.items()}, body
                        )
                    )
                    beh = outer.behavior
                if beh.delay:
                    outer.release.wait(beh.delay)
                try:
                    self.send_response(beh.status)
                    self.send_header("Content-Type", beh.content_type)
                    self.send_header("Content-Length", str(len(beh.body)))
                    for k, v in beh.headers.items():
                        self.send_header(k, v)
                    self.end_headers()
                    if beh.drip:
                        for i in range(len(beh.body)):
                            self.wfile.write(beh.body[i : i + 1])
                            self.wfile.flush()
                            if outer.release.wait(beh.drip):
                                break
                    else:
                        self.wfile.write(beh.body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def do_GET(self) -> None:
                with outer._lock:
                    headers = {k.lower(): v for k, v in self.headers.items()}
                    outer.requests.append(RecordedRequest("GET", self.path, headers, b""))
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._httpd.daemon_threads = True
        if tls is not None:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(tls[0], tls[1])
            self._httpd.socket = context.wrap_socket(
                self._httpd.socket, server_side=True, do_handshake_on_connect=False
            )
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        port = self._httpd.server_address[1]
        if self._tls is not None:
            return f"https://localhost:{port}"
        return f"http://127.0.0.1:{port}"

    def set(self, **kwargs: Any) -> None:
        with self._lock:
            self.behavior = Behavior(**kwargs)

    def count(self) -> int:
        with self._lock:
            return len(self.requests)

    def __enter__(self) -> FakeGeminiServer:
        self._thread.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.release.set()
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)
        time.sleep(0)
