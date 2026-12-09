"""Centralized VGHTPE endpoint URLs, DOM selectors, throttling, and browser configuration."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from urllib.parse import urlencode, urlparse

MIN_SAFE_REQUEST_INTERVAL_SECONDS = 1.2
DEFAULT_VGHTPE_BASE_URL = "https://www6.vghtpe.gov.tw/reg"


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
