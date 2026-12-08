from datetime import date
from pathlib import Path

import pytest

from vghtpe_booking.models import FailureReason, SessionPeriod
from vghtpe_booking.parser import (
    ClinicSlotStatus,
    has_image_captcha,
    is_cloudflare_challenge,
    match_clinic_slot,
    parse_booking_result,
    parse_cancel_result,
    parse_department_list,
    parse_reservations,
    parse_timetable,
    resolve_department,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _read_fixture(name: str) -> str:
    return (FIXTURES_DIR / name).read_text(encoding="utf-8")


def test_is_cloudflare_challenge_and_has_image_captcha() -> None:
    cf_html = _read_fixture("cloudflare_challenge.html")
    assert is_cloudflare_challenge(cf_html) is True
    assert is_cloudflare_challenge(
        "<html><body>正常頁面</body></html>",
        title="Just a moment...",
    ) is True
    assert is_cloudflare_challenge("<html><body>正常頁面</body></html>", title="請稍候...") is True

    normal_html = _read_fixture("opd_timetable_page1.html")
    assert is_cloudflare_challenge(normal_html) is False
    assert has_image_captcha(normal_html) is True
    assert has_image_captcha(_read_fixture("sect_list_return.html")) is False


def test_parse_department_list_and_resolve() -> None:
    html = _read_fixture("sect_list_return.html")
    options = parse_department_list(html)
    assert len(options) == 4
    assert options[0].code == "046-146-246"
    assert options[0].name == "心臟內科"

    # Exact name, substring name, exact code, segment code
    assert resolve_department(options, "心臟內科") == options[0]
    assert resolve_department(options, "乳房") == options[1]
    assert resolve_department(options, "046-146-246") == options[0]
    assert resolve_department(options, "146") == options[0]
    assert resolve_department(options, "不存在科別") is None


def test_parse_timetable_and_match_clinic_slot() -> None:
    html = _read_fixture("opd_timetable_page1.html")
    slots = parse_timetable(html)
    assert len(slots) >= 7

    available = match_clinic_slot(slots, date(2026, 12, 20), "王小明", SessionPeriod.MORNING)
    assert available is not None
    assert available.status == ClinicSlotStatus.AVAILABLE
    assert available.reg_key == "2026122004601"
    assert available.room_number == "105 診間" or available.room_number == "105診間"
    assert "<br" not in available.room_number

    full_slot = match_clinic_slot(slots, date(2026, 12, 20), "李大華", SessionPeriod.MORNING)
    assert full_slot is not None
    assert full_slot.status == ClinicSlotStatus.FULL

    cancelled = match_clinic_slot(slots, date(2026, 12, 21), "張志明", SessionPeriod.MORNING)
    assert cancelled is not None
    assert cancelled.status == ClinicSlotStatus.CANCELLED

    on_leave = match_clinic_slot(slots, date(2026, 12, 21), "陳美麗", SessionPeriod.MORNING)
    assert on_leave is not None
    assert on_leave.status == ClinicSlotStatus.ON_LEAVE

    full_closed = match_clinic_slot(slots, date(2026, 12, 20), "林建宏", SessionPeriod.AFTERNOON)
    assert full_closed is not None
    assert full_closed.status == ClinicSlotStatus.FULL_CLOSED

    past_cutoff = match_clinic_slot(slots, date(2026, 12, 20), "黃雅婷", SessionPeriod.AFTERNOON)
    assert past_cutoff is not None
    assert past_cutoff.status == ClinicSlotStatus.PAST_CUTOFF

    evening_any = match_clinic_slot(slots, date(2026, 12, 22), "王小明", SessionPeriod.ANY)
    assert evening_any is not None
    assert evening_any.session == SessionPeriod.EVENING
    assert evening_any.reg_key == "2026122204609"


def test_parse_booking_result_success() -> None:
    html = _read_fixture("booking_success.html")
    result = parse_booking_result(html)
    assert result.success is True
    assert result.queue_number == "23"
    assert result.room_number == "105診間"
    assert result.visit_date == date(2026, 12, 20)
    assert result.session == SessionPeriod.MORNING
    assert result.doctor_name == "王小明"
    assert result.department == "心臟內科"
    assert result.failure_reason is None


@pytest.mark.parametrize(
    ("body_text", "expected_reason"),
    [
        ("該診目前名額已額滿，請選擇其他時段。", FailureReason.FULL),
        ("該診已額滿關診，無法預約。", FailureReason.CLOSED_OR_LEAVE),
        ("醫師今日停診，請改掛其他日期。", FailureReason.CLOSED_OR_LEAVE),
        ("醫師請假休診，不開放掛號。", FailureReason.CLOSED_OR_LEAVE),
        ("已逾當日網路掛號截止時間。", FailureReason.PAST_CUTOFF),
        ("圖形驗證碼輸入錯誤，請重新輸入。", FailureReason.CAPTCHA_INVALID),
        ("同一時段重複掛號，請先取消原預約。", FailureReason.DUPLICATE_BOOKING),
        ("查無病人基本資料或密碼錯誤（證號 A123456789）。", FailureReason.PATIENT_NOT_FOUND),
        ("因 28 天內缺診達 3 次，目前爽約停權中。", FailureReason.SUSPENDED),
        ("系統忙碌中，請稍後再試。", FailureReason.UNKNOWN_ERROR),
    ],
)
def test_parse_booking_result_failures_and_redaction(
    body_text: str,
    expected_reason: FailureReason,
) -> None:
    html = f"<html><body><div class='err'><h2>掛號失敗</h2><p>{body_text}</p></div></body></html>"
    result = parse_booking_result(html)
    assert result.success is False
    assert result.failure_reason == expected_reason
    assert "A123456789" not in result.detail


def test_parse_booking_and_cancel_result_redact_explicit_secrets_and_avoid_false_success() -> None:
    secrets = ["A123456789", "1990-05-20", "790520", "Pass1234"]

    # Contains "您的掛號" AND explicit failure keyword "驗證碼輸入錯誤" without "失敗"
    tricky_html = (
        "<html><body><div>您的掛號驗證碼輸入錯誤，請重試"
        "（生日 1990-05-20 / 790520 / 密碼 Pass1234）</div></body></html>"
    )
    res = parse_booking_result(tricky_html, secrets=secrets)
    assert res.success is False
    assert res.failure_reason == FailureReason.CAPTCHA_INVALID
    for s in secrets:
        assert s not in res.detail

    cancel_tricky = "<html><body><div>您的預約取消驗證碼錯誤（790520 Pass1234）</div></body></html>"
    cres = parse_cancel_result(cancel_tricky, secrets=secrets)
    assert cres.success is False
    assert cres.failure_reason == FailureReason.CAPTCHA_INVALID
    for s in secrets:
        assert s not in cres.detail


def test_parse_reservations_ignores_outer_layout_tables_and_handles_no_tbody() -> None:
    html = """
    <html><body>
      <table><tr><td>外層版面</td><td>
        <table class="reservation-table">
          <tr><th>看診日期</th><th>午別</th><th>科別</th><th>醫師</th><th>診間</th><th>看診號</th><th>操作</th></tr>
          <tr>
            <td>2026-12-20</td><td>上午</td><td>心臟內科</td><td>王小明</td><td>105診間</td><td>23</td>
            <td>
              <input type="hidden" name="regKey" value="2026122004601" />
              <button>取消掛號</button>
            </td>
          </tr>
        </table>
      </td></tr></table>
    </body></html>
    """
    records = parse_reservations(html)
    assert len(records) == 1
    assert records[0].doctor_name == "王小明"
    assert records[0].cancel_token == "2026122004601"

    # match_reservation prioritizes exact doctor name over substring match
    from vghtpe_booking.parser import ReservationRecord, match_reservation

    r_sub = ReservationRecord(
        visit_date=date(2026, 12, 20),
        session=SessionPeriod.MORNING,
        department="心臟內科",
        doctor_name="王小明代理",
        room_number="106",
        queue_number="5",
        cancel_token="sub",
    )
    r_exact = ReservationRecord(
        visit_date=date(2026, 12, 20),
        session=SessionPeriod.MORNING,
        department="心臟內科",
        doctor_name="王小明",
        room_number="105",
        queue_number="23",
        cancel_token="exact",
    )
    matched = match_reservation(
        [r_sub, r_exact],
        date(2026, 12, 20),
        "王小明",
        SessionPeriod.MORNING,
    )
    assert matched is not None
    assert matched.cancel_token == "exact"


def test_parse_timetable_handles_inner_caption_and_malformed_reg_key() -> None:
    html = """
    <form name="oregForm">
      <table class="tt-schedule-table">
        <caption>上午門診</caption>
        <tbody>
          <tr>
            <td>2026/12/29 (二)</td>
            <td><input type="radio" name="regKey" value="2026122904601" />王醫師</td>
          </tr>
          <tr>
            <td>無日期欄位</td>
            <td><input type="radio" name="regKey" value="BADKEY1234" />王醫師</td>
          </tr>
        </tbody>
      </table>
    </form>
    """
    slots = parse_timetable(html)
    assert len(slots) == 1
    assert slots[0].visit_date == date(2026, 12, 29)
    assert slots[0].session == SessionPeriod.MORNING


def test_parse_reservations_and_cancel_result() -> None:
    list_html = _read_fixture("qry_res_list.html")
    records = parse_reservations(list_html)
    assert len(records) == 2
    assert records[0].visit_date == date(2026, 12, 20)
    assert records[0].session == SessionPeriod.MORNING
    assert records[0].department == "心臟內科"
    assert records[0].doctor_name == "王小明"
    assert records[0].room_number == "105診間"
    assert records[0].queue_number == "23"
    assert records[0].cancel_token == "2026122004601"

    ok = parse_cancel_result(_read_fixture("cancel_success.html"))
    assert ok.success is True
    assert ok.failure_reason is None

    fail = parse_cancel_result("<html><body><p>取消失敗：驗證碼錯誤 A123456789</p></body></html>")
    assert fail.success is False
    assert fail.failure_reason == FailureReason.CAPTCHA_INVALID
    assert "A123456789" not in fail.detail


def test_parse_timetable_supports_page2_and_form_level_parallel_hidden_fields() -> None:
    page2 = _read_fixture("opd_timetable_page2.html")
    slots2 = parse_timetable(page2)
    slot = match_clinic_slot(slots2, date(2027, 1, 3), "王小明", SessionPeriod.AFTERNOON)
    assert slot is not None
    assert slot.reg_key == "2027010304602"
    assert slot.room_number == "208 診間"

    parallel_html = """
    <form name="oregForm" action="regResultRuturn.do" method="post">
      <h3>上午門診</h3>
      <table class="tt-schedule-table">
        <tbody>
          <tr>
            <td>2026/12/28 (一)</td>
            <td><input type="radio" name="regKey" value="2026122804601" />王醫師</td>
          </tr>
        </tbody>
      </table>
      <input type="hidden" name="regDocName" value="王醫師" />
      <input type="hidden" name="regDate" value="2026/12/28<br/>上午" />
      <input type="hidden" name="regRoomNo" value="108<br/>診間" />
    </form>
    """
    parallel_slots = parse_timetable(parallel_html)
    assert len(parallel_slots) == 1
    assert parallel_slots[0].doctor_name == "王醫師"
    assert parallel_slots[0].room_number == "108 診間"
    assert parallel_slots[0].session == SessionPeriod.MORNING

