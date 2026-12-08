"""Local Fake VGHTPE HTTP Server for zero-external-traffic integration testing."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import TracebackType
from urllib.parse import parse_qs, urlparse

from vghtpe_booking.models import FailureReason

FIXTURES_DIR = Path(__file__).parent / "fixtures"

# Minimal 1x1 JPEG bytes for captcha.jpg endpoint.
_TINY_JPEG = (
    b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00`\x00`\x00\x00"
    b"\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c"
    b"\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a\x1f\x1e\x1d\x1a\x1c\x1c"
    b" $.' \",#\x1c\x1c(7),01444\x1f'9=82<.342\xff\xc0\x00\x0b\x08\x00\x01\x00"
    b"\x01\x01\x01\x11\x00\xff\xc4\x00\x14\x00\x01\x00\x00\x00\x00\x00\x00\x00"
    b"\x00\x00\x00\x00\x00\x00\x00\x00\t\xff\xda\x00\x08\x01\x01\x00\x00?\x00"
    b"\xd2\xcf \xff\xd9"
)

_SLOT_METADATA: dict[str, tuple[str, str, str, str, str, str]] = {
    "2026122004601": ("2026-12-20", "上午診", "心臟內科", "王小明", "105診間", "23"),
    "2026122204609": ("2026-12-22", "夜診", "心臟內科", "王小明", "302診間", "07"),
    "2027010304602": ("2027-01-03", "下午診", "心臟內科", "王小明", "208診間", "15"),
}


@dataclass
class FakeVghtpeState:
    """Mutable test state driving Fake VGHTPE HTTP responses."""

    cloudflare_active: bool = False
    rate_limit_remaining: int = 0
    expected_captcha: str = "1234"
    require_session_cookie: bool = True
    require_web_password_on_book: str | None = None
    require_web_password: str | None = None
    booking_override_failure: FailureReason | None = None
    booked_keys: set[str] = field(default_factory=set)
    request_log: list[tuple[str, str]] = field(default_factory=list)
    session_id: str = "FAKEJSESSION001"


def _read_fixture(name: str) -> str:
    return (FIXTURES_DIR / name).read_text(encoding="utf-8")


def _render_failure_html(title: str, message: str) -> str:
    return (
        "<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='utf-8'/>"
        f"<title>{title}</title></head><body>"
        f"<div class='err'><h2>{title}</h2><p>{message}</p></div>"
        "</body></html>"
    )


def _render_booking_success(reg_key: str) -> str:
    visit_date, session, dept, doctor, room, queue = _SLOT_METADATA.get(
        reg_key, ("2026-12-20", "上午診", "心臟內科", "王小明", "105診間", "23")
    )
    return (
        "<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='utf-8'/>"
        "<title>臺北榮民總醫院網路掛號 - 掛號結果</title></head><body>"
        "<div class='reg-result'><h2>掛號成功</h2><table>"
        f"<tr><th>科別</th><td>{dept}</td></tr>"
        f"<tr><th>看診日期</th><td>{visit_date}</td></tr>"
        f"<tr><th>午別</th><td>{session}</td></tr>"
        f"<tr><th>看診醫師</th><td>{doctor}</td></tr>"
        f"<tr><th>診間</th><td>{room}</td></tr>"
        f"<tr><th>看診號碼</th><td>{queue}</td></tr>"
        "</table><p>您的掛號已完成預約，請準時報到。</p></div></body></html>"
    )


def _render_reservation_list(booked_keys: set[str]) -> str:
    rows: list[str] = []
    for key in sorted(booked_keys):
        visit_date, session, dept, doctor, room, queue = _SLOT_METADATA.get(
            key, ("2026-12-20", "上午", "心臟內科", "王小明", "105診間", "23")
        )
        rows.append(
            f"<tr data-reg-key='{key}'>"
            f"<td>{visit_date}</td><td>{session}</td><td>{dept}</td>"
            f"<td>{doctor}</td><td>{room}</td><td>{queue}</td>"
            "<td><form action='qryRes.do' method='post' "
            "onsubmit=\"return confirm('確定取消掛號？');\">"
            "<input type='hidden' name='action' value='cancel' />"
            f"<input type='hidden' name='regKey' value='{key}' />"
            f"<button type='submit' data-cancel-token='{key}'>取消掛號</button>"
            "</form></td></tr>"
        )
    tbody = "".join(rows)
    return (
        "<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='utf-8'/>"
        "<title>預約紀錄清單</title></head><body>"
        "<h2>您的網路掛號預約紀錄</h2>"
        "<table class='reservation-table'><thead><tr>"
        "<th>看診日期</th><th>午別</th><th>科別</th><th>醫師</th><th>診間</th>"
        "<th>看診號</th><th>操作</th></tr></thead>"
        f"<tbody>{tbody}</tbody></table></body></html>"
    )


class FakeVghtpeServer:
    """In-process HTTP server bound to 127.0.0.1:0 emulating VGHTPE endpoints."""

    def __init__(self, state: FakeVghtpeState | None = None) -> None:
        self.state = state if state is not None else FakeVghtpeState()
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        if self._httpd is None:
            raise RuntimeError("FakeVghtpeServer is not started.")
        host, port = self._httpd.server_address[:2]
        return f"http://{host!s}:{port}/reg"

    def start(self) -> FakeVghtpeServer:
        state = self.state

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def _has_valid_session(self) -> bool:
                if not state.require_session_cookie:
                    return True
                cookie_header = self.headers.get("Cookie", "")
                cookie = SimpleCookie()
                cookie.load(cookie_header)
                morsel = cookie.get("JSESSIONID")
                return morsel is not None and morsel.value == state.session_id

            def _send_html(
                self,
                body: str,
                status: int = 200,
                set_session: bool = False,
            ) -> None:
                payload = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                if set_session:
                    self.send_header(
                        "Set-Cookie",
                        f"JSESSIONID={state.session_id}; Path=/",
                    )
                self.end_headers()
                self.wfile.write(payload)

            def _send_bytes(
                self,
                data: bytes,
                content_type: str,
                status: int = 200,
                set_session: bool = False,
            ) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                if set_session:
                    self.send_header(
                        "Set-Cookie",
                        f"JSESSIONID={state.session_id}; Path=/",
                    )
                self.end_headers()
                self.wfile.write(data)

            def _maybe_rate_limit(self) -> bool:
                if state.rate_limit_remaining > 0:
                    state.rate_limit_remaining -= 1
                    self._send_html(
                        _render_failure_html("請求過於頻繁", "HTTP 429 Too Many Requests"),
                        status=429,
                    )
                    return True
                return False

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                state.request_log.append(("GET", self.path))
                if self._maybe_rate_limit():
                    return

                if parsed.path == "/reg/home.do":
                    if state.cloudflare_active:
                        self._send_html(_read_fixture("cloudflare_challenge.html"))
                        return
                    self._send_html(
                        "<!DOCTYPE html><html><head><title>臺北榮民總醫院網路掛號</title></head>"
                        "<body><h1>臺北榮民總醫院網路掛號</h1>"
                        "<a href='sectList.do?type=return'>複診掛號</a>"
                        "<a href='qryRes.do'>複診掛號查詢及取消</a>"
                        "</body></html>",
                        set_session=True,
                    )
                    return

                if parsed.path == "/reg/sectList.do":
                    self._send_html(_read_fixture("sect_list_return.html"))
                    return

                if parsed.path == "/reg/opdTimetable.do":
                    page = parse_qs(parsed.query).get("page", ["1"])[0]
                    fixture = (
                        "opd_timetable_page2.html" if page == "2" else "opd_timetable_page1.html"
                    )
                    self._send_html(_read_fixture(fixture), set_session=True)
                    return

                if parsed.path == "/reg/captcha.jpg":
                    self._send_bytes(_TINY_JPEG, "image/jpeg", set_session=True)
                    return

                if parsed.path == "/reg/qryRes.do":
                    if state.cloudflare_active:
                        self._send_html(_read_fixture("cloudflare_challenge.html"))
                        return
                    self._send_html(_read_fixture("qry_res_login.html"), set_session=True)
                    return

                self._send_html(_render_failure_html("Not Found", "404"), status=404)

            def do_POST(self) -> None:
                parsed = urlparse(self.path)
                state.request_log.append(("POST", self.path))
                if self._maybe_rate_limit():
                    return

                length = int(self.headers.get("Content-Length", "0"))
                raw_body = self.rfile.read(length).decode("utf-8")
                parsed_qs = parse_qs(raw_body, keep_blank_values=True)
                form = {k: v[0] if v else "" for k, v in parsed_qs.items()}

                if parsed.path == "/reg/validateCaptcha.do":
                    valid = (
                        self._has_valid_session()
                        and form.get("inputCode") == state.expected_captcha
                    )
                    body = json.dumps({"valid": valid}).encode("utf-8")
                    self._send_bytes(body, "application/json; charset=utf-8")
                    return

                if parsed.path == "/reg/regResultRuturn.do":
                    if not self._has_valid_session():
                        self._send_html(
                            _render_failure_html("掛號失敗", "Session 已逾時，請重新整理。")
                        )
                        return
                    if form.get("inputCode") != state.expected_captcha:
                        self._send_html(
                            _render_failure_html("掛號失敗", "圖形驗證碼輸入錯誤，請重新輸入。")
                        )
                        return
                    if (
                        state.require_web_password_on_book is not None
                        and form.get("ppwd") != state.require_web_password_on_book
                    ):
                        self._send_html(
                            _render_failure_html("掛號失敗", "查無病人基本資料或密碼錯誤。")
                        )
                        return
                    if state.booking_override_failure is not None:
                        failure_msg = {
                            FailureReason.FULL: "該診目前名額已額滿。",
                            FailureReason.CLOSED_OR_LEAVE: "醫師請假休診，無法預約。",
                            FailureReason.PAST_CUTOFF: "已逾當日網路掛號截止時間。",
                            FailureReason.SUSPENDED: "因爽約停權中，無法網路預約。",
                        }.get(state.booking_override_failure, "系統忙碌中，請稍後再試。")
                        self._send_html(_render_failure_html("掛號失敗", failure_msg))
                        return
                    reg_key = form.get("regKey", "")
                    if not reg_key:
                        self._send_html(_render_failure_html("掛號失敗", "未選取看診時段。"))
                        return
                    if reg_key in state.booked_keys:
                        self._send_html(
                            _render_failure_html("掛號失敗", "同一時段重複掛號，請先取消原預約。")
                        )
                        return
                    state.booked_keys.add(reg_key)
                    self._send_html(_render_booking_success(reg_key))
                    return

                if parsed.path == "/reg/qryRes.do":
                    if not self._has_valid_session():
                        self._send_html(_render_failure_html("查詢失敗", "Session 已逾時。"))
                        return
                    if form.get("action") == "cancel":
                        reg_key = form.get("regKey", "")
                        if reg_key in state.booked_keys:
                            state.booked_keys.remove(reg_key)
                            self._send_html(_read_fixture("cancel_success.html"))
                        else:
                            self._send_html(
                                _render_failure_html("取消失敗", "查無可取消之預約紀錄。")
                            )
                        return
                    if form.get("inputCode") != state.expected_captcha:
                        self._send_html(_render_failure_html("查詢失敗", "圖形驗證碼輸入錯誤。"))
                        return
                    if (
                        state.require_web_password is not None
                        and form.get("ppwd") != state.require_web_password
                    ):
                        self._send_html(
                            _render_failure_html("查詢失敗", "查無病人資料或密碼錯誤。")
                        )
                        return
                    self._send_html(_render_reservation_list(state.booked_keys))
                    return

                self._send_html(_render_failure_html("Not Found", "404"), status=404)

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def __enter__(self) -> FakeVghtpeServer:
        return self.start()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.stop()
