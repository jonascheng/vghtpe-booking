from datetime import date
from pathlib import Path

import pytest

from vghtpe_booking.models import FailureReason, ResultRecord, SessionPeriod
from vghtpe_booking.parser import (
    ClinicSlotStatus,
    has_image_captcha,
    is_cloudflare_challenge,
    match_clinic_slot,
    match_reservation,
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


def _build_live_query_result_html(*, body_inner: str) -> str:
    return f"""
    <!DOCTYPE html>
    <html lang="zh-Hant">
    <head><meta charset="utf-8" /><title>臺北榮民總醫院網路掛號</title></head>
    <body>
      <table class="layout">
        <tr>
          <td class="left-sidebar">
            <ul>
              <li><a href="home.do">掛號首頁</a></li>
              <li><a href="leave.do">醫師請假公告</a></li>
              <li><a href="qryRes.do">查詢及取消掛號</a></li>
            </ul>
          </td>
          <td class="main-content">
            {body_inner}
            <div class="notice-block">
              <h3>一般門診預約掛號結果及注意事項</h3>
              <ol>
                <li>未依規定到診達三次者，將暫停預約掛號權限 28 天。</li>
                <li>若遇醫師請假或額滿關診，請改掛其他時段。</li>
              </ol>
            </div>
          </td>
        </tr>
      </table>
    </body>
    </html>
    """


def test_parse_booking_result_live_query_result_return_ignores_sidebar_and_cancelled_rows() -> None:
    html = _build_live_query_result_html(
        body_inner="""
        <div class="patient-banner">病歷號：****0000 姓名：王**</div>
        <div class="status-code">代碼：OK00</div>
        <h3>掛號紀錄查詢結果</h3>
        <table class="record-table">
          <thead>
            <tr>
              <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
              <th>診間</th><th>醫師</th><th>序號</th><th>位置</th>
              <th>狀態</th><th>取消/再次掛號</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>2026-12-15</td><td>二</td><td>一般內科</td><td>上午</td>
              <td>105</td><td>周醫師</td><td>040</td><td>第一門診</td>
              <td>已取消</td><td><button type="button">再次掛號</button></td>
            </tr>
            <tr>
              <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
              <td>208</td><td>陳醫師</td><td>088</td><td>第一門診</td>
              <td>已掛號</td><td><button type="button">取消掛號</button></td>
            </tr>
          </tbody>
        </table>
        """
    )

    result = parse_booking_result(html)
    assert result.success is True
    assert result.failure_reason is None
    assert result.visit_date == date(2027, 1, 4)
    assert result.department == "心臟內科"
    assert result.session == SessionPeriod.AFTERNOON
    assert result.room_number == "208"
    assert result.doctor_name == "陳醫師"
    assert result.queue_number == "088"
    assert "醫師請假公告" not in result.detail
    assert "暫停預約掛號權限" not in result.detail


def test_parse_booking_result_live_multiple_booked_rows_prefers_target_hints_or_latest() -> None:
    html = _build_live_query_result_html(
        body_inner="""
        <div class="status-code">代碼：OK00</div>
        <h3>掛號紀錄查詢結果</h3>
        <table>
          <tr>
            <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
            <th>診間</th><th>醫師</th><th>序號</th><th>位置</th>
            <th>狀態</th><th>取消/再次掛號</th>
          </tr>
          <tr>
            <td>2026-12-20</td><td>日</td><td>骨科部</td><td>上午</td>
            <td>102</td><td>林醫師</td><td>012</td><td>第一門診</td>
            <td>已掛號</td><td>取消掛號</td>
          </tr>
          <tr>
            <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
            <td>208</td><td>陳醫師</td><td>088</td><td>第一門診</td>
            <td>已掛號</td><td>取消掛號</td>
          </tr>
        </table>
        """
    )

    latest = parse_booking_result(html)
    assert latest.success is True
    assert latest.visit_date == date(2027, 1, 4)
    assert latest.doctor_name == "陳醫師"
    assert latest.queue_number == "088"

    targeted = parse_booking_result(
        html,
        target_visit_date=date(2026, 12, 20),
        target_doctor_name="林醫師",
        target_session=SessionPeriod.MORNING,
    )
    assert targeted.success is True
    assert targeted.visit_date == date(2026, 12, 20)
    assert targeted.doctor_name == "林醫師"
    assert targeted.room_number == "102"
    assert targeted.queue_number == "012"

    fallback = parse_booking_result(
        html,
        target_visit_date=date(2027, 1, 15),
        target_doctor_name="不存在醫師",
        target_session=SessionPeriod.EVENING,
    )
    assert fallback.success is True
    assert fallback.visit_date == date(2027, 1, 4)
    assert fallback.doctor_name == "陳醫師"
    assert fallback.queue_number == "088"


def test_parse_booking_result_live_failure_ignores_sidebar_and_footer_keywords() -> None:
    html = _build_live_query_result_html(
        body_inner="""
        <div class="status-code">代碼：E003</div>
        <p class="msg">此門診名額已額滿，請改掛其他時段。</p>
        <h3>掛號紀錄查詢結果</h3>
        <table>
          <tr>
            <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
            <th>診間</th><th>醫師</th><th>序號</th><th>位置</th>
            <th>狀態</th><th>取消/再次掛號</th>
          </tr>
          <tr>
            <td>2026-12-20</td><td>日</td><td>骨科部</td><td>上午</td>
            <td>102</td><td>林醫師</td><td>012</td><td>第一門診</td>
            <td>已掛號</td><td>取消掛號</td>
          </tr>
        </table>
        """
    )

    result = parse_booking_result(html)
    assert result.success is False
    assert result.failure_reason == FailureReason.FULL


def test_parse_cancel_result_ignores_sidebar_and_footer_boilerplate() -> None:
    html = _build_live_query_result_html(
        body_inner="""
        <div class="status-code">代碼：OK00</div>
        <p>取消掛號成功，您所預約之門診已取消。</p>
        """
    )
    res = parse_cancel_result(html)
    assert res.success is True
    assert res.failure_reason is None


def test_parse_result_preserves_failure_inside_shared_container_with_sidebar() -> None:
    shared_ul_html = """
    <div class="container">
      <ul>
        <li><a href="home.do">掛號首頁</a></li>
        <li><a href="leave.do">醫師請假公告</a></li>
      </ul>
      <div><p>此門診名額已額滿，請選擇其他時段。</p></div>
    </div>
    """
    res_book = parse_booking_result(shared_ul_html)
    assert res_book.success is False
    assert res_book.failure_reason == FailureReason.FULL
    assert "額滿" in res_book.detail

    shared_links_html = """
    <div class="container">
      <a href="home.do">掛號首頁</a>
      <a href="leave.do">醫師請假公告</a>
      <p>驗證碼錯誤，請重新輸入。</p>
    </div>
    """
    res_cancel = parse_cancel_result(shared_links_html)
    assert res_cancel.success is False
    assert res_cancel.failure_reason == FailureReason.CAPTCHA_INVALID
    assert "驗證碼錯誤" in res_cancel.detail


def test_parse_booking_result_patient_banner_does_not_mask_unknown_error_code() -> None:
    html = _build_live_query_result_html(
        body_inner="""
        <div class="patient-banner">病歷號：****0000 姓名：王**</div>
        <div class="status-code">代碼：E999</div>
        <p>系統維護中，請稍後再試。</p>
        """
    )
    res = parse_booking_result(html)
    assert res.success is False
    assert res.failure_reason == FailureReason.UNKNOWN_ERROR

    for real_err in ("查無病歷資料。", "病歷資料錯誤，請確認後重試。"):
        err_html = f"<html><body><p>{real_err}</p></body></html>"
        err_res = parse_booking_result(err_html)
        assert err_res.success is False
        assert err_res.failure_reason == FailureReason.PATIENT_NOT_FOUND


def test_parse_cancel_result_rejects_non_ok_error_code_even_with_cancelled_history() -> None:
    html = _build_live_query_result_html(
        body_inner="""
        <div class="status-code">代碼：E005</div>
        <p>目前無法處理您的請求，請稍後再試。</p>
        <table>
          <tr><td>2026-12-15</td><td>周醫師</td><td>已取消</td></tr>
        </table>
        """
    )
    res = parse_cancel_result(html)
    assert res.success is False
    assert res.failure_reason == FailureReason.UNKNOWN_ERROR


def test_parse_reservations_supports_live_10_column_table_and_filters_cancelled() -> None:
    html = _build_live_query_result_html(
        body_inner="""
        <div class="status-code">代碼：OK00</div>
        <h3>掛號紀錄查詢結果</h3>
        <table class="record-table">
          <thead>
            <tr>
              <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
              <th>診間</th><th>醫師</th><th>序號</th><th>位置</th>
              <th>狀態</th><th>取消/再次掛號</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>2026-12-15</td><td>二</td><td>一般內科</td><td>上午</td>
              <td>105</td><td>周醫師</td><td>040</td><td>第一門診</td>
              <td>已取消</td><td><button type="button">再次掛號</button></td>
            </tr>
            <tr>
              <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
              <td>208</td><td>陳醫師</td><td>089</td><td>第一門診</td>
              <td>已掛號</td><td><button type="button">取消掛號</button></td>
            </tr>
          </tbody>
        </table>
        """
    )

    records = parse_reservations(html)
    assert len(records) == 1
    assert records[0].visit_date == date(2027, 1, 4)
    assert records[0].session == SessionPeriod.AFTERNOON
    assert records[0].department == "心臟內科"
    assert records[0].doctor_name == "陳醫師"
    assert records[0].room_number == "208"
    assert records[0].queue_number == "089"
    assert records[0].cancel_token == ""


def test_parse_reservations_preserves_headerless_6_column_fallback() -> None:
    html = """
    <html><body>
      <table>
        <tr data-reg-key="2026122004601">
          <td>2026-12-20</td><td>上午</td><td>心臟內科</td><td>王小明</td><td>105診間</td><td>23</td>
        </tr>
      </table>
    </body></html>
    """
    records = parse_reservations(html)
    assert len(records) == 1
    assert records[0].visit_date == date(2026, 12, 20)
    assert records[0].doctor_name == "王小明"
    assert records[0].queue_number == "23"
    assert records[0].cancel_token == "2026122004601"


def test_match_reservation_uses_optional_queue_number_hint() -> None:
    from vghtpe_booking.parser import ReservationRecord

    records = [
        ReservationRecord(
            visit_date=date(2027, 1, 4),
            session=SessionPeriod.AFTERNOON,
            department="心臟內科",
            doctor_name="陳醫師",
            room_number="208",
            queue_number="088",
        ),
        ReservationRecord(
            visit_date=date(2027, 1, 4),
            session=SessionPeriod.AFTERNOON,
            department="心臟內科",
            doctor_name="陳醫師",
            room_number="208",
            queue_number="089",
        ),
    ]

    without_hint = match_reservation(
        records, date(2027, 1, 4), "陳醫師", SessionPeriod.AFTERNOON
    )
    assert without_hint is not None
    assert without_hint.queue_number == "088"

    with_hint = match_reservation(
        records,
        date(2027, 1, 4),
        "陳醫師",
        SessionPeriod.AFTERNOON,
        queue_number="089",
    )
    assert with_hint is not None
    assert with_hint.queue_number == "089"

    missing_hint = match_reservation(
        records,
        date(2027, 1, 4),
        "陳醫師",
        SessionPeriod.AFTERNOON,
        queue_number="099",
    )
    assert missing_hint is None


def test_parse_booking_result_extracts_records_location_weekday_and_status_code() -> None:
    html = _build_live_query_result_html(
        body_inner="""
        <div class="patient-banner">病歷號：****0000 姓名：王**</div>
        <div class="status-code">代碼：OK00</div>
        <h3>掛號紀錄查詢結果</h3>
        <table class="record-table">
          <thead>
            <tr>
              <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
              <th>診間</th><th>醫師</th><th>序號</th><th>位置</th>
              <th>狀態</th><th>取消/再次掛號</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>2026-12-15</td><td>二</td><td>一般內科</td><td>上午</td>
              <td>105</td><td>周醫師</td><td>040</td><td>第一門診</td>
              <td>已取消</td><td><button type="button">再次掛號</button></td>
            </tr>
            <tr>
              <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
              <td>208</td><td>陳醫師</td><td>088</td><td>第二門診</td>
              <td>已掛號</td><td><button type="button">取消掛號</button></td>
            </tr>
          </tbody>
        </table>
        """
    )

    result = parse_booking_result(
        html,
        target_visit_date=date(2027, 1, 4),
        target_doctor_name="陳醫師",
        target_session=SessionPeriod.AFTERNOON,
    )
    assert result.success is True
    assert result.location == "第二門診"
    assert result.status_code == "OK00"
    assert result.records == (
        ResultRecord(
            visit_date=date(2026, 12, 15),
            weekday="二",
            department="一般內科",
            session=SessionPeriod.MORNING,
            room_number="105",
            doctor_name="周醫師",
            queue_number="040",
            location="第一門診",
            status="已取消",
        ),
        ResultRecord(
            visit_date=date(2027, 1, 4),
            weekday="一",
            department="心臟內科",
            session=SessionPeriod.AFTERNOON,
            room_number="208",
            doctor_name="陳醫師",
            queue_number="088",
            location="第二門診",
            status="已掛號",
        ),
    )


def test_parse_cancel_result_extracts_target_cancelled_row_status_code_and_records() -> None:
    html = _build_live_query_result_html(
        body_inner="""
        <div class="patient-banner">病歷號： 姓名：</div>
        <div class="status-code">代碼：OK00</div>
        <p>取消掛號成功。</p>
        <h3>掛號紀錄查詢結果</h3>
        <table class="record-table">
          <thead>
            <tr>
              <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
              <th>診間</th><th>醫師</th><th>序號</th><th>位置</th>
              <th>狀態</th><th>取消/再次掛號</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>2026-12-15</td><td>二</td><td>一般內科</td><td>上午</td>
              <td>105</td><td>周醫師</td><td>040</td><td>第一門診</td>
              <td>已取消</td><td><button type="button">再次掛號</button></td>
            </tr>
            <tr>
              <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
              <td>208</td><td>陳醫師</td><td>088</td><td>第二門診</td>
              <td>已取消</td><td><button type="button">再次掛號</button></td>
            </tr>
            <tr>
              <td>2027-01-10</td><td>日</td><td>骨科部</td><td>上午</td>
              <td>101</td><td>林醫師</td><td>012</td><td>第一門診</td>
              <td>已掛號</td><td><button type="button">取消掛號</button></td>
            </tr>
          </tbody>
        </table>
        """
    )

    res = parse_cancel_result(
        html,
        target_visit_date=date(2027, 1, 4),
        target_doctor_name="陳醫師",
        target_session=SessionPeriod.AFTERNOON,
        target_queue_number="088",
    )
    assert res.success is True
    assert res.status_code == "OK00"
    assert res.visit_date == date(2027, 1, 4)
    assert res.session == SessionPeriod.AFTERNOON
    assert res.department == "心臟內科"
    assert res.doctor_name == "陳醫師"
    assert res.room_number == "208"
    assert res.queue_number == "088"
    assert res.location == "第二門診"
    assert len(res.records) == 3
    assert [r.status for r in res.records] == ["已取消", "已取消", "已掛號"]

    # When target hints do not match any cancelled row, target fields stay None
    unmatched = parse_cancel_result(
        html,
        target_visit_date=date(2027, 1, 10),
        target_doctor_name="林醫師",
        target_session=SessionPeriod.MORNING,
        target_queue_number="012",
    )
    assert unmatched.success is True
    assert unmatched.status_code == "OK00"
    assert unmatched.visit_date is None
    assert unmatched.doctor_name is None
    assert len(unmatched.records) == 3


def test_parse_results_mask_secrets_in_status_code() -> None:
    book_html = _build_live_query_result_html(
        body_inner="""
        <div class="status-code">代碼：Pass1234</div>
        <p>驗證失敗</p>
        """
    )
    cancel_html = _build_live_query_result_html(
        body_inner="""
        <div class="status-code">代碼：Pass1234</div>
        <p>取消失敗</p>
        """
    )
    book_res = parse_booking_result(book_html, secrets=["Pass1234"])
    cancel_res = parse_cancel_result(cancel_html, secrets=["Pass1234"])
    assert book_res.status_code == "[REDACTED]"
    assert cancel_res.status_code == "[REDACTED]"
    assert "Pass1234" not in (book_res.status_code or "")
    assert "Pass1234" not in (cancel_res.status_code or "")


def test_parse_cancel_result_without_hints_only_falls_back_on_single_cancelled_row() -> None:
    multi_cancelled_html = _build_live_query_result_html(
        body_inner="""
        <div class="status-code">代碼：OK00</div>
        <p>取消掛號成功。</p>
        <table class="record-table">
          <thead>
            <tr>
              <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
              <th>診間</th><th>醫師</th><th>序號</th><th>位置</th>
              <th>狀態</th><th>取消/再次掛號</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>2026-12-15</td><td>二</td><td>一般內科</td><td>上午</td>
              <td>105</td><td>周醫師</td><td>040</td><td>第一門診</td>
              <td>已取消</td><td><button type="button">再次掛號</button></td>
            </tr>
            <tr>
              <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
              <td>208</td><td>陳醫師</td><td>088</td><td>第二門診</td>
              <td>已取消</td><td><button type="button">再次掛號</button></td>
            </tr>
          </tbody>
        </table>
        """
    )
    multi = parse_cancel_result(multi_cancelled_html)
    assert multi.success is True
    assert multi.visit_date is None
    assert multi.doctor_name is None
    assert len(multi.records) == 2

    single_cancelled_html = _build_live_query_result_html(
        body_inner="""
        <div class="status-code">代碼：OK00</div>
        <p>取消掛號成功。</p>
        <table class="record-table">
          <thead>
            <tr>
              <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
              <th>診間</th><th>醫師</th><th>序號</th><th>位置</th>
              <th>狀態</th><th>取消/再次掛號</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>下午</td>
              <td>208</td><td>陳醫師</td><td>088</td><td>第二門診</td>
              <td>已取消</td><td><button type="button">再次掛號</button></td>
            </tr>
            <tr>
              <td>2027-01-10</td><td>日</td><td>骨科部</td><td>上午</td>
              <td>101</td><td>林醫師</td><td>012</td><td>第一門診</td>
              <td>已掛號</td><td><button type="button">取消掛號</button></td>
            </tr>
          </tbody>
        </table>
        """
    )
    single = parse_cancel_result(single_cancelled_html)
    assert single.success is True
    assert single.visit_date == date(2027, 1, 4)
    assert single.doctor_name == "陳醫師"
    assert len(single.records) == 2


def test_parse_booking_result_prefers_latest_exact_doctor_match() -> None:
    html = _build_live_query_result_html(
        body_inner="""
        <div class="status-code">代碼：OK00</div>
        <table class="record-table">
          <thead>
            <tr>
              <th>日期</th><th>星期</th><th>科別</th><th>時段</th>
              <th>診間</th><th>醫師</th><th>序號</th><th>位置</th>
              <th>狀態</th><th>取消/再次掛號</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>2026-12-20</td><td>日</td><td>心臟內科</td><td>上午</td>
              <td>105</td><td>陳醫師</td><td>011</td><td>第一門診</td>
              <td>已掛號</td><td><button type="button">取消掛號</button></td>
            </tr>
            <tr>
              <td>2027-01-04</td><td>一</td><td>心臟內科</td><td>上午</td>
              <td>208</td><td>陳醫師</td><td>088</td><td>第二門診</td>
              <td>已掛號</td><td><button type="button">取消掛號</button></td>
            </tr>
          </tbody>
        </table>
        """
    )
    res = parse_booking_result(
        html,
        target_doctor_name="陳醫師",
        target_session=SessionPeriod.MORNING,
    )
    assert res.visit_date == date(2027, 1, 4)
    assert res.queue_number == "088"

