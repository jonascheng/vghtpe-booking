import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

from tests.fake_vghtpe_server import FakeVghtpeServer
from vghtpe_booking.models import FailureReason
from vghtpe_booking.parser import (
    is_cloudflare_challenge,
    parse_booking_result,
    parse_cancel_result,
    parse_department_list,
    parse_reservations,
    parse_timetable,
)


def test_fake_vghtpe_server_end_to_end_http_contracts() -> None:
    with FakeVghtpeServer() as server:
        assert server.base_url.startswith("http://127.0.0.1:")
        cj = CookieJar()
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(cj),
        )

        # Cloudflare toggle on home.do
        server.state.cloudflare_active = True
        cf_html = opener.open(f"{server.base_url}/home.do").read().decode("utf-8")
        assert is_cloudflare_challenge(cf_html) is True

        server.state.cloudflare_active = False
        home_html = opener.open(f"{server.base_url}/home.do").read().decode("utf-8")
        assert is_cloudflare_challenge(home_html) is False

        # sectList.do and opdTimetable.do
        sect_html = opener.open(f"{server.base_url}/sectList.do?type=return").read().decode("utf-8")
        assert len(parse_department_list(sect_html)) == 4

        tt_html = opener.open(
            f"{server.base_url}/opdTimetable.do?page=1&type=return&sec=046-146-246"
        ).read().decode("utf-8")
        assert len(parse_timetable(tt_html)) >= 7

        # Captcha image
        captcha_resp = opener.open(f"{server.base_url}/captcha.jpg?time=123&type=reg")
        assert captcha_resp.status == 200

        # Bad captcha -> CAPTCHA_INVALID
        bad_data = urllib.parse.urlencode(
            {
                "regKey": "2026122004601",
                "pid": "A123456789",
                "pbirth_mm": "05",
                "pbirth_dd": "20",
                "inputCode": "0000",
            }
        ).encode("utf-8")
        bad_html = (
            opener.open(f"{server.base_url}/regResultRuturn.do", data=bad_data)
            .read()
            .decode("utf-8")
        )
        assert parse_booking_result(bad_html).failure_reason == FailureReason.CAPTCHA_INVALID

        # Valid captcha -> success
        ok_data = urllib.parse.urlencode(
            {
                "regKey": "2026122004601",
                "pid": "A123456789",
                "pbirth_mm": "05",
                "pbirth_dd": "20",
                "inputCode": server.state.expected_captcha,
            }
        ).encode("utf-8")
        ok_html = (
            opener.open(f"{server.base_url}/regResultRuturn.do", data=ok_data)
            .read()
            .decode("utf-8")
        )
        ok_res = parse_booking_result(ok_html)
        assert ok_res.success is True
        assert ok_res.queue_number == "23"

        # Query and cancel via qryRes.do
        qry_data = urllib.parse.urlencode(
            {
                "pid": "A123456789",
                "pbirth_mm": "05",
                "pbirth_dd": "20",
                "inputCode": server.state.expected_captcha,
            }
        ).encode("utf-8")
        list_html = (
            opener.open(f"{server.base_url}/qryRes.do", data=qry_data).read().decode("utf-8")
        )
        reservations = parse_reservations(list_html)
        assert len(reservations) == 1
        assert reservations[0].cancel_token == "2026122004601"

        cancel_data = urllib.parse.urlencode(
            {"action": "cancel", "regKey": "2026122004601"}
        ).encode("utf-8")
        cancel_html = (
            opener.open(f"{server.base_url}/qryRes.do", data=cancel_data).read().decode("utf-8")
        )
        assert parse_cancel_result(cancel_html).success is True
