"""Centralized VGHTPE endpoint URLs, DOM selectors, throttling, and browser configuration."""

from __future__ import annotations

import math
import os
import re
import stat
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlencode, urlparse

MIN_SAFE_REQUEST_INTERVAL_SECONDS = 1.2
DEFAULT_VGHTPE_BASE_URL = "https://www6.vghtpe.gov.tw/reg"
DEFAULT_GEMINI_API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"
_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost"})
_GEMINI_MODEL_PATTERN = re.compile(r"[A-Za-z0-9._-]+")
_ENV_KEY_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_DOUBLE_QUOTE_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\"}


class EnvConfigError(ValueError):
    """Raised when .env parsing or environment configuration fails without leaking secrets."""


def _parse_quoted_env_value(raw: str, quote_char: str, line_no: int, key: str) -> str:
    chars: list[str] = []
    idx = 1
    length = len(raw)
    while idx < length:
        ch = raw[idx]
        if quote_char == '"' and ch == "\\" and idx + 1 < length:
            nxt = raw[idx + 1]
            chars.append(_DOUBLE_QUOTE_ESCAPES.get(nxt, f"\\{nxt}"))
            idx += 2
            continue
        if ch == quote_char:
            trailing = raw[idx + 1 :].strip()
            if trailing and not trailing.startswith("#"):
                raise EnvConfigError(f".env 第 {line_no} 行（{key}）引號後有多餘字元。")
            return "".join(chars)
        chars.append(ch)
        idx += 1
    raise EnvConfigError(f".env 第 {line_no} 行（{key}）引號未閉合。")


def _parse_unquoted_env_value(raw: str) -> str:
    # Strip inline `# comment` only when preceded by whitespace (standard dotenv rule).
    for idx, ch in enumerate(raw):
        if ch == "#" and (idx == 0 or raw[idx - 1].isspace()):
            return raw[:idx].strip()
    return raw.strip()


def parse_dotenv(text: str) -> dict[str, str]:
    """Parse lightweight single-line .env syntax without external runtime dependencies."""
    values: dict[str, str] = {}
    cleaned_text = text.lstrip("\ufeff")
    for line_no, raw_line in enumerate(cleaned_text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("export") and (len(stripped) == 6 or stripped[6].isspace()):
            stripped = stripped[6:].lstrip()
        if "=" not in stripped:
            raise EnvConfigError(f".env 第 {line_no} 行格式錯誤（缺少 '='）。")
        key_part, val_part = stripped.split("=", 1)
        key = key_part.strip()
        if not _ENV_KEY_PATTERN.fullmatch(key):
            raise EnvConfigError(f".env 第 {line_no} 行變數名稱不合法。")

        val_stripped = val_part.lstrip()
        if val_stripped.startswith(("'", '"')):
            values[key] = _parse_quoted_env_value(val_stripped, val_stripped[0], line_no, key)
        else:
            values[key] = _parse_unquoted_env_value(val_stripped)
    return values


def load_dotenv_file(path: Path) -> tuple[dict[str, str], str | None]:
    """Read a .env file and return (parsed_values, optional_permission_warning)."""
    try:
        file_stat = path.stat()
    except OSError as exc:
        raise EnvConfigError(f"無法讀取設定檔 {path}：{exc}") from exc

    warning: str | None = None
    if os.name == "posix" and (stat.S_IMODE(file_stat.st_mode) & 0o077) != 0:
        warning = (
            f"[安全警告] 設定檔 {path} 權限過寬（同群組或其他使用者可讀取），"
            f"建議執行：chmod 600 {path}"
        )

    try:
        content = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise EnvConfigError(f"無法讀取設定檔 {path}（請確認檔案可讀且為 UTF-8 編碼）。") from exc

    return parse_dotenv(content), warning


def validate_gemini_api_base_url(url: str) -> str:
    """HTTPS only; plain http is allowed solely for 127.0.0.1/localhost (local test fakes)."""
    problem = ValueError(
        "gemini_api_base_url 必須是 https:// URL（僅 127.0.0.1／localhost 可用 http://）。"
    )
    if not isinstance(url, str) or not url or re.search(r"[\x00-\x20\x7f]", url):
        raise problem
    parsed = urlparse(url)
    try:
        host = (parsed.hostname or "").lower()
        _ = parsed.port
    except ValueError:
        raise problem from None
    if not host or "@" in parsed.netloc or parsed.query or parsed.fragment:
        raise problem
    scheme = parsed.scheme.lower()
    if scheme == "https" or (scheme == "http" and host in _LOCAL_HOSTS):
        return url
    raise problem


def validate_gemini_model(model: str) -> str:
    if not isinstance(model, str) or not _GEMINI_MODEL_PATTERN.fullmatch(model):
        raise ValueError("gemini_model 只允許英數字與 . _ -，且不可為空。")
    return model


@dataclass(frozen=True)
class VghtpeSelectors:
    """DOM selectors and form field names for VGHTPE outpatient pages."""

    oreg_form: str = 'form[name="oregForm"]'
    timetable_table: str = "table.tt-schedule-table"
    reg_key_radio: str = 'input[name="regKey"]'
    reg_doc_name: str = 'input[name="regDocName"]'
    reg_date: str = 'input[name="regDate"]'
    reg_room_no: str = 'input[name="regRoomNo"]'
    pid_input: str = 'input[name="pid"]'
    pbirth_mm_input: str = 'input[name="pbirth_mm"]'
    pbirth_dd_input: str = 'input[name="pbirth_dd"]'
    birth_year_input: str = 'input[name="pbirth_yy"], input[name="pbirth_yyyy"]'
    web_password_input: str = (
        'input[name="ppwd"], input[name="pwd"], input[name="password"], input[type="password"]'
    )
    input_code: str = 'input[name="inputCode"]'
    captcha_img: str = 'img[src*="captcha.jpg"]'
    submit_button: str = 'input[name="btn"], button[type="submit"], input[type="submit"]'
    cancel_action: str = (
        'button[data-cancel-token], input[data-cancel-token], '
        'button:has-text("取消"), input[value*="取消"], a:has-text("取消")'
    )


@dataclass(frozen=True)
class VghtpeConfig:
    """Configuration for VGHTPE URLs, request throttling, and Playwright HITL browser."""

    base_url: str = DEFAULT_VGHTPE_BASE_URL
    home_path: str = "/home.do"
    sect_list_path: str = "/sectList.do"
    opd_timetable_path: str = "/opdTimetable.do"
    qry_res_path: str = "/qryRes.do"
    # Note: VGHTPE's production endpoint intentionally uses the spelling "Ruturn".
    reg_result_return_path: str = "/regResultRuturn.do"
    validate_captcha_path: str = "/validateCaptcha.do"
    captcha_img_path: str = "/captcha.jpg"

    min_request_interval_seconds: float = MIN_SAFE_REQUEST_INTERVAL_SECONDS
    browser_channel: str | None = "chrome"
    headless: bool = False
    navigation_timeout_ms: float = 30_000.0
    hitl_timeout_seconds: float = 300.0
    captcha_assist_timeout_seconds: float = 10.0
    gemini_api_base_url: str = DEFAULT_GEMINI_API_BASE_URL
    gemini_model: str = DEFAULT_GEMINI_MODEL
    allow_live_hospital: bool = True
    selectors: VghtpeSelectors = field(default_factory=VghtpeSelectors)

    def __post_init__(self) -> None:
        if not self.base_url or self.base_url != self.base_url.strip():
            raise ValueError("base_url 不可為空或包含前後空白。")
        parsed = urlparse(self.base_url)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            raise ValueError("base_url 必須為包含有效主機名稱之 http:// 或 https:// URL。")
        if (
            not math.isfinite(self.min_request_interval_seconds)
            or self.min_request_interval_seconds < MIN_SAFE_REQUEST_INTERVAL_SECONDS
        ):
            raise ValueError(
                "min_request_interval_seconds 必須為有限數且大於或等於 "
                f"{MIN_SAFE_REQUEST_INTERVAL_SECONDS} 秒。"
            )
        if (
            not math.isfinite(self.navigation_timeout_ms)
            or self.navigation_timeout_ms <= 0
        ):
            raise ValueError("navigation_timeout_ms must be a finite positive number.")
        if not math.isfinite(self.hitl_timeout_seconds) or self.hitl_timeout_seconds <= 0:
            raise ValueError("hitl_timeout_seconds must be positive.")
        if (
            not math.isfinite(self.captcha_assist_timeout_seconds)
            or self.captcha_assist_timeout_seconds <= 0
        ):
            raise ValueError("captcha_assist_timeout_seconds must be a finite positive number.")
        validate_gemini_api_base_url(self.gemini_api_base_url)
        validate_gemini_model(self.gemini_model)

    @property
    def normalized_base_url(self) -> str:
        return self.base_url.rstrip("/")

    def is_live_hospital_url(self) -> bool:
        hostname = (urlparse(self.normalized_base_url).hostname or "").lower().rstrip(".")
        return hostname == "vghtpe.gov.tw" or hostname.endswith(".vghtpe.gov.tw")

    def url(self, path: str) -> str:
        clean_path = path if path.startswith("/") else f"/{path}"
        return f"{self.normalized_base_url}{clean_path}"

    def home_url(self) -> str:
        return self.url(self.home_path)

    def sect_list_url(self, reg_type: str = "return") -> str:
        return f"{self.url(self.sect_list_path)}?{urlencode({'type': reg_type})}"

    def opd_timetable_url(self, sec: str, page: int = 1, reg_type: str = "return") -> str:
        query = urlencode({"page": page, "type": reg_type, "sec": sec})
        return f"{self.url(self.opd_timetable_path)}?{query}"

    def qry_res_url(self) -> str:
        return self.url(self.qry_res_path)

    def reg_result_url(self) -> str:
        return self.url(self.reg_result_return_path)

    def validate_captcha_url(self) -> str:
        return self.url(self.validate_captcha_path)

    def captcha_img_url(self, timestamp_ms: int | None = None, reg_type: str = "reg") -> str:
        if timestamp_ms is None:
            return f"{self.url(self.captcha_img_path)}?{urlencode({'type': reg_type})}"
        query = urlencode({"time": timestamp_ms, "type": reg_type})
        return f"{self.url(self.captcha_img_path)}?{query}"
