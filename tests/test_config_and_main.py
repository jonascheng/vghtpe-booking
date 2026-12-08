import subprocess
import sys

import pytest

from vghtpe_booking.vghtpe_config import VghtpeConfig, VghtpeSelectors


def test_vghtpe_config_defaults_and_url_builders() -> None:
    cfg = VghtpeConfig()
    assert cfg.base_url == "https://www6.vghtpe.gov.tw/reg"
    assert cfg.reg_result_return_path == "/regResultRuturn.do"
    assert cfg.min_request_interval_seconds >= 1.2
    assert cfg.browser_channel == "chrome"
    assert cfg.headless is False
    assert isinstance(cfg.selectors, VghtpeSelectors)
    assert cfg.selectors.oreg_form == 'form[name="oregForm"]'

    assert cfg.home_url() == "https://www6.vghtpe.gov.tw/reg/home.do"
    assert cfg.sect_list_url() == "https://www6.vghtpe.gov.tw/reg/sectList.do?type=return"
    assert (
        cfg.opd_timetable_url(sec="046-146", page=2)
        == "https://www6.vghtpe.gov.tw/reg/opdTimetable.do?page=2&type=return&sec=046-146"
    )
    assert cfg.qry_res_url() == "https://www6.vghtpe.gov.tw/reg/qryRes.do"
    assert cfg.reg_result_url() == "https://www6.vghtpe.gov.tw/reg/regResultRuturn.do"
    assert cfg.validate_captcha_url() == "https://www6.vghtpe.gov.tw/reg/validateCaptcha.do"
    assert (
        cfg.captcha_img_url(timestamp_ms=12345, reg_type="reg")
        == "https://www6.vghtpe.gov.tw/reg/captcha.jpg?time=12345&type=reg"
    )


def test_vghtpe_config_override_base_url_and_reject_unsafe_throttle() -> None:
    local_cfg = VghtpeConfig(base_url="http://127.0.0.1:8080/reg/", headless=True)
    assert local_cfg.home_url() == "http://127.0.0.1:8080/reg/home.do"
    assert not local_cfg.is_live_hospital_url()
    assert VghtpeConfig().is_live_hospital_url()

    with pytest.raises(ValueError, match=r"1\.2"):
        VghtpeConfig(min_request_interval_seconds=0.5)
    with pytest.raises(ValueError, match="navigation_timeout_ms"):
        VghtpeConfig(navigation_timeout_ms=0)
    with pytest.raises(ValueError, match="navigation_timeout_ms"):
        VghtpeConfig(navigation_timeout_ms=float("nan"))

    assert VghtpeConfig(base_url="https://www6.vghtpe.gov.tw./reg").is_live_hospital_url()
    for bad_url in (
        "",
        " https://127.0.0.1/reg",
        "www6.vghtpe.gov.tw/reg",
        "ftp://127.0.0.1/reg",
        "file:///etc/passwd",
    ):
        with pytest.raises(ValueError, match="base_url"):
            VghtpeConfig(base_url=bad_url)


def test_python_module_entrypoint_help_succeeds() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "vghtpe_booking", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "vghtpe-booking" in proc.stdout
