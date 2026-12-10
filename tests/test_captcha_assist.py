"""Gemini recognizer layer: requests it sends and how it maps responses (local fake service)."""

from __future__ import annotations

import base64
import gc
import json
import os
import socket
import ssl
import threading
import time
from typing import Any
from urllib.parse import urlsplit

import pytest

from tests.fake_gemini_server import (
    FAKE_KEY,
    FakeGeminiServer,
    make_test_certificate,
    ok_body,
)
from vghtpe_booking.captcha_assist import (
    CAPTCHA_PROMPT,
    NOTICE_NO_KEY,
    REASON_BAD_FORMAT,
    REASON_NO_KEY,
    REASON_SERVICE_ERROR,
    REASON_TIMEOUT,
    CaptchaAssistError,
    CaptchaRecognizer,
    GeminiCaptchaRecognizer,
    normalize_captcha_text,
)
from vghtpe_booking.vghtpe_config import VghtpeConfig

PNG = b"\x89PNG\r\n\x1a\n" + b"fake-image-bytes"
REFUSAL = (
    "I cannot solve or read CAPTCHA images or assist with bypassing anti-bot challenges. "
    "Please complete the CAPTCHA directly yourself."
)


@pytest.fixture
def srv() -> Any:
    with FakeGeminiServer() as server:
        yield server


def _rec(srv: FakeGeminiServer, **kw: Any) -> GeminiCaptchaRecognizer:
    kw.setdefault("env", {"GEMINI_API_KEY": FAKE_KEY})
    return GeminiCaptchaRecognizer(base_url=srv.base_url, **kw)


def test_prompt_is_the_fixed_text_verbatim() -> None:
    assert CAPTCHA_PROMPT == (
        "Read the characters shown in the attached image. Reply with only those characters, "
        "nothing else."
    )


def test_recognizer_satisfies_the_protocol(srv: FakeGeminiServer) -> None:
    assert isinstance(_rec(srv), CaptchaRecognizer)


# ------------------------------------------------------------------ AC13 / AC14 / AC15


def test_ac13_request_shape_is_exactly_the_specified_one(srv: FakeGeminiServer) -> None:
    rec = _rec(srv)
    assert rec.recognize(PNG, 5.0) == "1234"
    assert srv.count() == 1
    req = srv.requests[0]
    parts = urlsplit(req.path)
    assert req.method == "POST"
    assert parts.path == "/models/gemini-4-hydrogen:generateContent"
    assert parts.query == ""
    assert req.headers["x-goog-api-key"] == FAKE_KEY
    assert req.headers["content-type"] == "application/json"
    body = json.loads(req.body)
    assert set(body) == {"contents"}
    assert len(body["contents"]) == 1
    item_parts = body["contents"][0]["parts"]
    assert len(item_parts) == 2
    inline = next(p for p in item_parts if "inline_data" in p)["inline_data"]
    text = next(p for p in item_parts if "text" in p)
    assert set(inline) == {"mime_type", "data"}
    assert inline["mime_type"] == "image/png"
    sent = base64.b64decode(inline["data"])
    assert sent.startswith(b"\x89PNG") and sent == PNG
    assert text == {"text": CAPTCHA_PROMPT}
    assert set(body["contents"][0]) <= {"parts", "role"}
    for banned in ("systemInstruction", "system_instruction", "tools", "safetySettings",
                   "generationConfig"):
        assert banned not in body


def test_ac14_request_is_structurally_only_image_and_prompt(srv: FakeGeminiServer) -> None:
    rec = _rec(srv)
    rec.recognize(PNG, 5.0)
    req = srv.requests[0]
    assert FAKE_KEY not in req.path
    assert FAKE_KEY.encode() not in req.body
    assert "cookie" not in req.headers
    assert set(req.headers) <= {"host", "content-type", "x-goog-api-key", "content-length",
                                "accept-encoding", "user-agent", "connection", "accept"}


@pytest.mark.parametrize("kind", ["timeout", "400", "429", "500", "bad-text"])
def test_ac15_at_most_one_request_per_call_no_retry(srv: FakeGeminiServer, kind: str) -> None:
    if kind == "timeout":
        srv.set(delay=3.0)
    elif kind == "bad-text":
        srv.set(body=ok_body(REFUSAL))
    else:
        srv.set(status=int(kind), body=b'{"error":{"code":1}}')
    rec = _rec(srv)
    with pytest.raises(CaptchaAssistError):
        # bad-text is a successful HTTP round trip; the format check is a separate step
        raw = rec.recognize(PNG, 0.5)
        normalize_captcha_text(raw)
    time.sleep(0.2)
    assert srv.count() == 1


# ------------------------------------------------------------------ AC6 service mapping


def test_ac6a_b_no_key_never_touches_the_network(srv: FakeGeminiServer) -> None:
    for env in ({}, {"GEMINI_API_KEY": "   \t\n"}):
        rec = _rec(srv, env=env)
        with pytest.raises(CaptchaAssistError) as err:
            rec.recognize(PNG, 5.0)
        assert err.value.reason == REASON_NO_KEY
    assert srv.count() == 0


def test_ac6c_slow_service_times_out_within_budget(srv: FakeGeminiServer) -> None:
    srv.set(delay=5.0)
    rec = _rec(srv)
    t0 = time.monotonic()
    with pytest.raises(CaptchaAssistError) as err:
        rec.recognize(PNG, 0.6)
    assert err.value.reason == REASON_TIMEOUT
    assert time.monotonic() - t0 < 1.5


@pytest.mark.parametrize(
    ("label", "behavior"),
    [
        ("d-400", dict(status=400, body=json.dumps(
            {"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "API key not valid"}}
        ).encode())),
        ("e-429", dict(status=429, body=b'{"error":{"code":429}}')),
        ("f-500", dict(status=500, body=b'{"error":{"code":500}}')),
        ("g-not-json", dict(body=b"<html>oops</html>", content_type="text/html")),
        ("h-json-array", dict(body=b'["1234"]')),
        ("p-redirect", dict(status=302, body=b"", headers={"Location": "http://127.0.0.1:1/x"})),
        ("r-oversize", dict(body=b'{"candidates":[],"pad":"' + b"x" * (256 * 1024) + b'"}')),
        ("json-string", dict(body=b'"1234"')),
        ("empty-body", dict(body=b"")),
    ],
)
def test_ac6_service_errors_map_to_service_error(
    srv: FakeGeminiServer, label: str, behavior: dict[str, Any]
) -> None:
    srv.set(**behavior)
    rec = _rec(srv)
    with pytest.raises(CaptchaAssistError) as err:
        rec.recognize(PNG, 5.0)
    assert err.value.reason == REASON_SERVICE_ERROR, label


def test_ac6p_redirect_target_is_never_requested() -> None:
    with FakeGeminiServer() as target, FakeGeminiServer() as origin:
        origin.set(status=302, body=b"", headers={"Location": f"{target.base_url}/stolen"})
        rec = _rec(origin)
        with pytest.raises(CaptchaAssistError) as err:
            rec.recognize(PNG, 5.0)
        assert err.value.reason == REASON_SERVICE_ERROR
        assert target.count() == 0


def test_ac6o_connection_refused_is_service_error() -> None:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    rec = GeminiCaptchaRecognizer(
        base_url=f"http://127.0.0.1:{port}", env={"GEMINI_API_KEY": FAKE_KEY}
    )
    with pytest.raises(CaptchaAssistError) as err:
        rec.recognize(PNG, 5.0)
    assert err.value.reason == REASON_SERVICE_ERROR


@pytest.mark.parametrize(
    "body",
    [
        json.dumps({"promptFeedback": {"blockReason": "SAFETY"}}).encode(),
        json.dumps({"candidates": [{"finishReason": "SAFETY"}]}).encode(),
        json.dumps({"candidates": [{"content": {"parts": []}}]}).encode(),
        json.dumps({"candidates": []}).encode(),
        json.dumps({"candidates": "nope"}).encode(),
        json.dumps({"candidates": [{"content": {"parts": "x"}}]}).encode(),
        json.dumps({"candidates": [{"content": {"parts": [{"inline_data": {}}]}}]}).encode(),
        json.dumps({"candidates": [{"content": {"parts": [{"text": 5}]}}]}).encode(),
        b"{}",
    ],
    ids=["blocked", "no-content", "parts-empty", "no-candidates", "candidates-type",
         "parts-type", "no-text", "text-type", "empty-object"],
)
def test_ac6ij_missing_text_returns_empty_and_is_rejected_by_format_check(
    srv: FakeGeminiServer, body: bytes
) -> None:
    srv.set(body=body)
    raw = _rec(srv).recognize(PNG, 5.0)
    assert raw == ""
    with pytest.raises(CaptchaAssistError) as err:
        normalize_captcha_text(raw)
    assert err.value.reason == REASON_BAD_FORMAT


@pytest.mark.parametrize(
    "text",
    [REFUSAL, "12 34", "12-34", "ab", "123456789", "The text is 1234", "```1234```"],
)
def test_ac6klmn_model_text_that_is_not_a_code_is_rejected_without_extraction(
    srv: FakeGeminiServer, text: str
) -> None:
    srv.set(body=ok_body(text))
    raw = _rec(srv).recognize(PNG, 5.0)
    assert raw == text
    with pytest.raises(CaptchaAssistError) as err:
        normalize_captcha_text(raw)
    assert err.value.reason == REASON_BAD_FORMAT
    assert srv.count() == 1


@pytest.mark.parametrize("text", ["abc", "ABCDEFGH", "aB3"])
def test_length_boundaries_3_and_8_pass(text: str) -> None:
    assert normalize_captcha_text(text) == text


# ------------------------------------------------------------------ AC19b parts handling


def test_ac19b_thought_parts_are_skipped_and_text_parts_concatenate(srv: FakeGeminiServer) -> None:
    srv.set(body=json.dumps({"candidates": [{"content": {"parts": [
        {"text": "thinking…", "thought": True}, {"text": "1234"}]}}]}).encode())
    assert _rec(srv).recognize(PNG, 5.0) == "1234"
    mixed = [{"text": "12"}, {"text": "34"}, {"text": "x", "thought": True}, {"inline_data": {}}]
    srv.set(body=json.dumps({"candidates": [{"content": {"parts": mixed}}]}).encode())
    assert _rec(srv).recognize(PNG, 5.0) == "1234"


def test_ac19b_surrounding_whitespace_is_stripped_by_the_format_step(srv: FakeGeminiServer) -> None:
    srv.set(body=ok_body("  \n1234\r\n "))
    assert normalize_captcha_text(_rec(srv).recognize(PNG, 5.0)) == "1234"


def test_m6_truthy_thought_values_are_skipped_not_only_boolean_true(
    srv: FakeGeminiServer,
) -> None:
    parts = [{"text": "x", "thought": "true"}, {"text": "1234", "thought": False},
             {"text": "y", "thought": 1}]
    srv.set(body=json.dumps({"candidates": [{"content": {"parts": parts}}]}).encode())
    assert _rec(srv).recognize(PNG, 5.0) == "1234"


def test_only_the_first_candidate_is_used(srv: FakeGeminiServer) -> None:
    srv.set(body=json.dumps({"candidates": [
        {"content": {"parts": [{"text": "1111"}]}}, {"content": {"parts": [{"text": "2222"}]}}
    ]}).encode())
    assert _rec(srv).recognize(PNG, 5.0) == "1111"


# ------------------------------------------------------------------ AC17 / lifecycle


def test_ac17_start_without_key_notifies_once_and_never_connects(srv: FakeGeminiServer) -> None:
    notices: list[str] = []
    rec = _rec(srv, env={}, notice=notices.append)
    rec.start()
    rec.start()
    with pytest.raises(CaptchaAssistError):
        rec.recognize(PNG, 1.0)
    assert notices == [NOTICE_NO_KEY]
    assert NOTICE_NO_KEY == "[驗證碼代填] 未設定 Gemini 金鑰，驗證碼將手動輸入。"
    assert srv.count() == 0


def test_ac17_start_with_key_is_silent_and_never_connects(srv: FakeGeminiServer) -> None:
    notices: list[str] = []
    rec = _rec(srv, notice=notices.append)
    t0 = time.monotonic()
    rec.start()
    assert time.monotonic() - t0 < 0.5
    assert notices == [] and srv.count() == 0


def test_ac16_repr_and_errors_never_contain_the_key(srv: FakeGeminiServer) -> None:
    srv.set(
        status=400,
        body=b'{"error":{"message":"echo ' + FAKE_KEY.encode() + b' UNIQUE-BODY-9"}}',
    )
    rec = _rec(srv)
    assert FAKE_KEY not in repr(rec) and FAKE_KEY not in str(rec)
    with pytest.raises(CaptchaAssistError) as err:
        rec.recognize(PNG, 5.0)
    shown = repr(err.value) + str(err.value) + str(err.value.__cause__)
    assert FAKE_KEY not in shown and "UNIQUE-BODY-9" not in shown


def test_key_is_read_from_the_environment_at_construction_and_stripped(
    srv: FakeGeminiServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", f"  {FAKE_KEY}\n")
    rec = GeminiCaptchaRecognizer(base_url=srv.base_url)
    rec.recognize(PNG, 5.0)
    assert srv.requests[0].headers["x-goog-api-key"] == FAKE_KEY


def test_stop_event_returns_within_one_second(srv: FakeGeminiServer) -> None:
    srv.set(delay=8.0)
    rec = _rec(srv)
    stop = threading.Event()
    threading.Timer(0.3, stop.set).start()
    t0 = time.monotonic()
    with pytest.raises(InterruptedError):
        rec.recognize(PNG, 10.0, stop)
    assert time.monotonic() - t0 < 1.0


def test_close_is_idempotent_and_recognize_after_close_does_not_raise_unexpectedly(
    srv: FakeGeminiServer,
) -> None:
    rec = _rec(srv)
    rec.close()
    rec.close()
    try:
        out = rec.recognize(PNG, 5.0)
        assert out == "1234"
    except CaptchaAssistError as exc:
        assert exc.reason in {REASON_SERVICE_ERROR, REASON_NO_KEY, REASON_TIMEOUT}


def test_model_in_the_path_follows_the_argument(srv: FakeGeminiServer) -> None:
    _rec(srv, model="gemini-x.1_a-b").recognize(PNG, 5.0)
    assert urlsplit(srv.requests[0].path).path == "/models/gemini-x.1_a-b:generateContent"


def test_base_url_path_prefix_is_kept(srv: FakeGeminiServer) -> None:
    rec = GeminiCaptchaRecognizer(
        base_url=srv.base_url + "/v1beta/", env={"GEMINI_API_KEY": FAKE_KEY}
    )
    rec.recognize(PNG, 5.0)
    assert urlsplit(srv.requests[0].path).path == "/v1beta/models/gemini-4-hydrogen:generateContent"


# ------------------------------------------------------------------ AC19 config


def test_ac19_config_defaults() -> None:
    cfg = VghtpeConfig()
    assert cfg.gemini_api_base_url == "https://generativelanguage.googleapis.com/v1beta"
    assert cfg.gemini_model == "gemini-4-hydrogen"


@pytest.mark.parametrize(
    "url",
    [
        "https://generativelanguage.googleapis.com/v1beta",
        "https://example.com/x",
        "http://127.0.0.1:8080/x",
        "http://localhost:9/x",
        "http://LOCALHOST:9/x",
    ],
)
def test_ac19_base_url_accepted(url: str) -> None:
    assert VghtpeConfig(gemini_api_base_url=url).gemini_api_base_url == url


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/x",
        "not a url",
        "",
        "ftp://127.0.0.1/x",
        "http://127.0.0.1.evil.com/x",
        "http://localhost.evil.com/x",
        "http://user@evil.com:80@127.0.0.1/x",
        "https://",
        " https://example.com/x",
    ],
)
def test_ac19_base_url_rejected(url: str) -> None:
    with pytest.raises(ValueError, match="gemini_api_base_url"):
        VghtpeConfig(gemini_api_base_url=url)


@pytest.mark.parametrize("model", ["", "a/b", "a?b", "a b", "a:b", "a\nb", "模型", "a#b", "a%2fb"])
def test_ac19_model_rejected(model: str) -> None:
    with pytest.raises(ValueError, match="gemini_model"):
        VghtpeConfig(gemini_model=model)


@pytest.mark.parametrize("model", ["gemini-4-hydrogen", "A.b_c-9"])
def test_ac19_model_accepted(model: str) -> None:
    assert VghtpeConfig(gemini_model=model).gemini_model == model


# ------------------------------------------------------------------ review r1 additions


def _drip_body() -> bytes:
    return ok_body("1234")


def _request_threads() -> list[threading.Thread]:
    return [t for t in threading.enumerate() if t.name == "captcha-gemini-request" and t.is_alive()]


def test_ac6s_byte_by_byte_response_times_out_within_budget_and_leaves_no_thread(
    srv: FakeGeminiServer,
) -> None:
    srv.set(body=_drip_body(), drip=0.3)
    rec = _rec(srv)
    t0 = time.monotonic()
    with pytest.raises(CaptchaAssistError) as err:
        rec.recognize(PNG, 1.5)
    elapsed = time.monotonic() - t0
    assert err.value.reason == REASON_TIMEOUT
    assert elapsed < 1.5 + 0.5
    deadline = time.monotonic() + 1.0
    while _request_threads() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert _request_threads() == []


def test_ac6s_stop_event_also_releases_the_request_thread(srv: FakeGeminiServer) -> None:
    srv.set(body=_drip_body(), drip=0.3)
    rec = _rec(srv)
    stop = threading.Event()
    threading.Timer(0.5, stop.set).start()
    with pytest.raises(InterruptedError):
        rec.recognize(PNG, 10.0, stop)
    deadline = time.monotonic() + 1.0
    while _request_threads() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert _request_threads() == []


@pytest.mark.parametrize(
    "key",
    ["abc\ndef", "abc def", "金鑰abc", "abc\x00def", "abc\x7fdef", "ab\u00e9c", "ab\tc"],
    ids=["newline", "space", "non-ascii", "nul", "del", "latin1", "tab"],
)
def test_ac6t_keys_with_control_or_non_visible_characters_are_treated_as_unset(
    srv: FakeGeminiServer, key: str
) -> None:
    notices: list[str] = []
    rec = _rec(srv, env={"GEMINI_API_KEY": key}, notice=notices.append)
    rec.start()
    with pytest.raises(CaptchaAssistError) as err:
        rec.recognize(PNG, 2.0)
    assert err.value.reason == REASON_NO_KEY
    assert srv.count() == 0
    assert notices == [NOTICE_NO_KEY]
    shown = repr(err.value) + str(err.value.__context__) + str(err.value.__cause__) + repr(rec)
    assert key not in shown


def test_service_errors_carry_no_chained_exception(srv: FakeGeminiServer) -> None:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    refused = GeminiCaptchaRecognizer(
        base_url=f"http://127.0.0.1:{port}", env={"GEMINI_API_KEY": FAKE_KEY}
    )
    srv.set(status=500, body=b"{}")
    for rec in (refused, _rec(srv)):
        with pytest.raises(CaptchaAssistError) as err:
            rec.recognize(PNG, 2.0)
        assert err.value.__context__ is None and err.value.__cause__ is None


@pytest.mark.parametrize(
    "url",
    ["http://127.0.0.1/\x00", "\x00http://localhost/", "http://localhost/\x7f",
     "http://localhost/a\x01b", "\x1fhttps://example.com/x"],
)
def test_m5_base_url_with_control_characters_is_rejected(url: str) -> None:
    with pytest.raises(ValueError, match="gemini_api_base_url"):
        VghtpeConfig(gemini_api_base_url=url)


def test_m7_user_facing_formats_are_single_sourced() -> None:
    from vghtpe_booking.captcha_assist import ASSIST_FAILED_FORMAT, ASSISTED_FORMAT

    assert ASSISTED_FORMAT.format(stage="book", url="U") == (
        "[人機協作] 已代填圖形驗證碼，請核對後按 Enter 送出（book）：U"
    )
    assert ASSIST_FAILED_FORMAT.format(reason="辨識逾時") == (
        "[驗證碼代填] 無法自動辨識（辨識逾時），請手動輸入。"
    )


# ------------------------------------------------------------------ B1: https path


@pytest.fixture(scope="module")
def tls_files(tmp_path_factory: pytest.TempPathFactory) -> tuple[str, str]:
    try:
        return make_test_certificate(str(tmp_path_factory.mktemp("tls")))
    except (FileNotFoundError, OSError) as exc:  # no openssl CLI on this machine
        pytest.skip(f"cannot create a test certificate: {exc}")


@pytest.fixture
def tls_srv(tls_files: tuple[str, str]) -> Any:
    with FakeGeminiServer(tls=tls_files) as server:
        yield server


def _tls_rec(
    srv: FakeGeminiServer, tls_files: tuple[str, str], **kw: Any
) -> GeminiCaptchaRecognizer:
    # Verification stays ON; the test only chooses which certificate it trusts.
    context = ssl.create_default_context(cafile=tls_files[0])
    kw.setdefault("env", {"GEMINI_API_KEY": FAKE_KEY})
    return GeminiCaptchaRecognizer(base_url=srv.base_url, ssl_context=context, **kw)


def test_b1_https_base_url_is_the_test_scheme_and_localhost(tls_srv: FakeGeminiServer) -> None:
    assert tls_srv.base_url.startswith("https://localhost:")
    VghtpeConfig(gemini_api_base_url=tls_srv.base_url)  # accepted without relaxing validation


def test_b1_https_normal_request_returns_text_and_shape_is_unchanged(
    tls_srv: FakeGeminiServer, tls_files: tuple[str, str]
) -> None:
    assert _tls_rec(tls_srv, tls_files).recognize(PNG, 5.0) == "1234"
    req = tls_srv.requests[0]
    assert req.method == "POST"
    assert urlsplit(req.path).path == "/models/gemini-4-hydrogen:generateContent"
    assert req.headers["x-goog-api-key"] == FAKE_KEY
    assert FAKE_KEY not in req.path and FAKE_KEY.encode() not in req.body


def test_b1_https_default_verification_is_on_and_rejects_an_untrusted_certificate(
    tls_srv: FakeGeminiServer,
) -> None:
    rec = GeminiCaptchaRecognizer(base_url=tls_srv.base_url, env={"GEMINI_API_KEY": FAKE_KEY})
    with pytest.raises(CaptchaAssistError) as err:
        rec.recognize(PNG, 5.0)
    assert err.value.reason == REASON_SERVICE_ERROR
    assert tls_srv.count() == 0  # the handshake failed, so the request (and key) never left


def test_b1_https_non_200_is_a_service_error(
    tls_srv: FakeGeminiServer, tls_files: tuple[str, str]
) -> None:
    tls_srv.set(status=400, body=b'{"error":{"code":400}}')
    with pytest.raises(CaptchaAssistError) as err:
        _tls_rec(tls_srv, tls_files).recognize(PNG, 5.0)
    assert err.value.reason == REASON_SERVICE_ERROR
    assert tls_srv.count() == 1


def test_b1_https_slow_response_times_out_and_leaves_no_thread(
    tls_srv: FakeGeminiServer, tls_files: tuple[str, str]
) -> None:
    tls_srv.set(body=_drip_body(), drip=0.3)
    t0 = time.monotonic()
    with pytest.raises(CaptchaAssistError) as err:
        _tls_rec(tls_srv, tls_files).recognize(PNG, 1.5)
    assert err.value.reason == REASON_TIMEOUT
    assert time.monotonic() - t0 < 2.0
    deadline = time.monotonic() + 1.0
    while _request_threads() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert _request_threads() == []


def test_b1_https_stop_event_aborts_within_a_second_and_leaves_no_thread(
    tls_srv: FakeGeminiServer, tls_files: tuple[str, str]
) -> None:
    tls_srv.set(body=_drip_body(), drip=0.3)
    stop = threading.Event()
    threading.Timer(0.5, stop.set).start()
    t0 = time.monotonic()
    with pytest.raises(InterruptedError):
        _tls_rec(tls_srv, tls_files).recognize(PNG, 10.0, stop)
    assert time.monotonic() - t0 < 1.0 + 0.5
    deadline = time.monotonic() + 1.0
    while _request_threads() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert _request_threads() == []


def _open_fds() -> int:
    gc.collect()  # drop unreachable SSL objects whose descriptors are still held
    return len(os.listdir("/dev/fd"))


@pytest.mark.parametrize("scheme", ["http", "https"])
def test_b1_no_file_descriptor_leak_across_ok_error_slow_and_stop(
    scheme: str, tls_files: tuple[str, str]
) -> None:
    tls = tls_files if scheme == "https" else None
    with FakeGeminiServer(tls=tls) as server:
        def rec() -> GeminiCaptchaRecognizer:
            if tls is None:
                return _rec(server)
            return _tls_rec(server, tls_files)

        def one_round() -> None:
            server.set()
            rec().recognize(PNG, 5.0)
            server.set(status=500, body=b"{}")
            with pytest.raises(CaptchaAssistError):
                rec().recognize(PNG, 5.0)
            server.set(body=_drip_body(), drip=0.3)
            with pytest.raises(CaptchaAssistError):
                rec().recognize(PNG, 0.6)
            stop = threading.Event()
            threading.Timer(0.3, stop.set).start()
            with pytest.raises(InterruptedError):
                rec().recognize(PNG, 5.0, stop)

        one_round()  # warm-up: lazily opened descriptors settle
        time.sleep(0.5)
        before = _open_fds()
        for _ in range(3):
            one_round()
        time.sleep(1.0)
        assert _open_fds() - before <= 1


# ------------------------------------------------------------------ n4: no secrets in tracebacks


def _frame_locals(tb: Any) -> list[Any]:
    values: list[Any] = []
    while tb is not None:
        values.extend(tb.tb_frame.f_locals.values())
        tb = tb.tb_next
    return values


def _leaks_key(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_leaks_key(k) or _leaks_key(v) for k, v in value.items())
    if isinstance(value, (list, tuple, set)):
        return any(_leaks_key(v) for v in value)
    if isinstance(value, bytes):
        return FAKE_KEY.encode() in value
    return FAKE_KEY in (value if isinstance(value, str) else repr(value))


@pytest.mark.parametrize("kind", ["500", "refused", "timeout", "not-json"])
def test_n4_raised_error_traceback_frames_hold_no_key(srv: FakeGeminiServer, kind: str) -> None:
    rec = _rec(srv)
    if kind == "500":
        srv.set(status=500, body=b"{}")
    elif kind == "not-json":
        srv.set(body=b"<html>")
    elif kind == "timeout":
        srv.set(delay=3.0)
    else:
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        rec = GeminiCaptchaRecognizer(
            base_url=f"http://127.0.0.1:{port}", env={"GEMINI_API_KEY": FAKE_KEY}
        )
    with pytest.raises(CaptchaAssistError) as err:
        rec.recognize(PNG, 0.5 if kind == "timeout" else 5.0)
    frames = _frame_locals(err.value.__traceback__)
    assert frames  # the check looked at something
    assert not any(_leaks_key(v) for v in frames)
