status: draft

# 證據表

| # | 結論 | 證據 | provenance | 信心（高／中／低） |
| --- | --- | --- | --- | --- |
| 1 | `models.py` 已新增 frozen dataclass `ResultRecord`，並於 `BookingResult`、`CancelResult` 補齊預設值相容欄位 | `ResultRecord`（9 欄含 `weekday`/`location`/`status`）、`BookingResult`（新增 `location`/`status_code`/`records`）、`CancelResult`（新增預約明細、`location`、`status_code`、`records`），`tests/test_models.py` 5/5 通過 | `src/vghtpe_booking/models.py:232-280`、`tests/test_models.py:92-160` | 高 |
| 2 | `parser.py` 支援實站 10 欄結果表全列解析、`status_code` 遮罩與無提示取消列安全回退 | `_RESULT_HEADER_ALIASES` 補齊 `星期`/`位置`/`看診位置`/`診間位置`；`_extract_live_result_rows()` 保留所有狀態列至 `records`；`status_code` 經 `_mask_optional(..., secret_list)` 遮罩；`_select_live_result_record()` 同名醫師偏好最新列且 `require_hint_match=True` 無提示時僅單列回退；`tests/test_parser.py` 34/34 通過 | `src/vghtpe_booking/parser.py:48-71`、`src/vghtpe_booking/parser.py:574-958`、`tests/test_parser.py:624-880` | 高 |
| 3 | `browser.py` 已於就地取消與 `qryRes.do` 取消路徑透過共用 helper 傳遞目標預約提示至 `parse_cancel_result()` | `_click_matched_cancel_and_parse()` 統一組裝並轉傳 `target_visit_date`、`target_doctor_name`、`target_session`、`target_queue_number` 至 `_click_cancel_and_parse()`；`tests/test_browser.py` 17/17 通過 | `src/vghtpe_booking/browser.py:589-644`、`src/vghtpe_booking/browser.py:800-865`、`tests/test_browser.py:1211-1307` | 高 |
| 4 | `console.py` 實作終端控制字元消毒、組合字元零寬對齊、缺欄防誤匹配、色碼自動偵測與結構化排版 | `_sanitize_terminal_text()` 與 `_clean_console_text()` 剝除 ANSI CSI/OSC 與 `\x00-\x08\x0b-\x1f\x7f-\x9f`；`_display_width()` 對 `Mn`/`Me`/`Cf` 計寬度 `0`；`_find_matching_record_index()` 缺欄不放行誤匹配；`_render_failure_result()` 抽取共用失敗渲染並修正無摘要卡空行；`tests/test_console.py` 33/33 通過 | `src/vghtpe_booking/console.py:29-260`、`src/vghtpe_booking/console.py:310-437`、`src/vghtpe_booking/console.py:510-585`、`tests/test_console.py:249-571` | 高 |
| 5 | 第 1 輪審查 6 項意見（3 major + 3 minor）全數採納修正並完成靜態檢查與全套 479 項測試 | `review.md` 6 列 `處理` 欄全部填齊；`pyproject.toml` 與正式文件（`README.md`/`AGENTS.md`/`CLAUDE.md`）未變更且未執行 commit/push/PR；`ruff`、`mypy --strict` 與全套 `pytest -v`（479 passed，含 `test_qa_m3_acceptance.py`）全綠 | `team/cockpit/questions/20261217-result-display-format/review.md:24-29`、`team/cockpit/questions/20261217-result-display-format/work/test.log` | 高 |

## 分支與變更摘要（`feat/result-display-format`）

```text
 src/vghtpe_booking/browser.py |  58 +++++-
 src/vghtpe_booking/console.py | 475 ++++++++++++++++++++++++++++++++++++++----
 src/vghtpe_booking/models.py  |  27 +++
 src/vghtpe_booking/parser.py  | 185 +++++++++++-----
 tests/test_browser.py         | 101 +++++++++
 tests/test_console.py         | 340 +++++++++++++++++++++++++++++-
 tests/test_models.py          |  62 ++++++
 tests/test_parser.py          | 262 ++++++++++++++++++++++-
 8 files changed, 1422 insertions(+), 88 deletions(-)
```

### 關鍵改動清單
- `src/vghtpe_booking/models.py:232-280`：新增 `ResultRecord`；擴充 `BookingResult` 與 `CancelResult` 選填欄位。
- `src/vghtpe_booking/parser.py:48-71`、`560-958`：擴充表頭別名、狀態碼抽取與秘密遮罩（`_mask_optional(_extract_status_code(text), secret_list)`）、全狀態結果列抽取（`_extract_live_result_rows`）、`_select_live_result_record()` 同名醫師最新優先與無提示單列回退、`parse_booking_result()` 與 `parse_cancel_result()` 目標比對。
- `src/vghtpe_booking/browser.py:31`、`589-644`、`800-865`：於 `_click_cancel_and_parse()` 接收目標提示並透過 `_click_matched_cancel_and_parse()` 共用組裝呼叫。
- `src/vghtpe_booking/console.py:29-260`、`310-437`、`510-585`：新增 `should_use_color()`、`_sanitize_terminal_text()`、`_clean_console_text()`、`_display_width()`（含組合字元零寬處理）、`_pad_right()`、`_render_header_block()`、`_render_info_card()`、`_find_matching_record_index()`（嚴格缺欄檢查）、`_render_records_table()`、`_render_failure_result()`，並修正無摘要卡時的多餘空行。

## 實際渲染預覽（實測輸出）

### 掛號成功（`color=False` 純文字；`color=True` 含綠色標頭、粗綠看診號／本次列與灰字 `已取消` 列）
```text
============================================================
[掛號成功]  代碼：OK00
============================================================
[本次掛號資訊]
  看診日期：2027-01-04（下午診）
  科別：心臟內科
  醫師：陳醫師
  診間：208
  位置：第二門診
  看診號：088

[掛號紀錄]
  日期        星期  午別    科別      醫師    診間  位置      序號  狀態
  ----------  ----  ------  --------  ------  ----  --------  ----  --------------
  2026-12-15  二    上午診  一般內科  周醫師  105   第一門診  040   已取消
  2027-01-04  一    下午診  心臟內科  陳醫師  208   第二門診  088   已掛號（本次）
```

### 取消成功（`color=False` 純文字；`color=True` 含青色標頭、黃字 `已取消（本次）` 與綠字仍有效 `已掛號` 列）
```text
============================================================
[取消成功]  代碼：OK00
============================================================
[已取消掛號資訊]
  看診日期：2027-01-04（下午診）
  科別：心臟內科
  醫師：陳醫師
  診間：208
  位置：第二門診
  看診號：088

[最新掛號紀錄]
  日期        星期  午別    科別      醫師    診間  位置      序號  狀態
  ----------  ----  ------  --------  ------  ----  --------  ----  --------------
  2027-01-04  一    下午診  心臟內科  陳醫師  208   第二門診  088   已取消（本次）
  2027-01-10  日    上午診  骨科部    林醫師  101   第一門診  012   已掛號
```

### 掛號失敗（`color=False` 純文字；`color=True` 含紅色標頭與黃字原因分類）
```text
============================================================
[掛號失敗]  代碼：E003
============================================================
  原因分類：FULL
  詳細說明：此門診名額已額滿，請改掛其他時段。
```

### 色碼檢驗註記
- `color=True` 驗證結果：`BOOKING_COLOR_HAS_GREEN: True`、`BOOKING_COLOR_HAS_GRAY: True`、`CANCEL_COLOR_HAS_CYAN: True`、`CANCEL_COLOR_HAS_YELLOW: True`、`FAIL_COLOR_HAS_RED: True`，且以正則剝除 `\x1b[...m` 後與 `color=False` 完全逐字相等（`tests/test_console.py:345-348,403-406`）。

## 重跑命令與執行環境註記

- 沙盒內通過靜態檢查與純單元測試：
  - `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests`（`All checks passed!`）
  - `UV_CACHE_DIR=/tmp/uv-cache uv run mypy`（`Success: no issues found in 13 source files`）
  - `UV_CACHE_DIR=/tmp/uv-cache uv run pytest tests/test_console.py tests/test_parser.py -v`（`67 passed in 0.16s`）
- 由於沙盒封鎖本機 `127.0.0.1` 迴環連線與系統 Chrome 啟動，全套含 `FakeVghtpeServer` 與 Playwright 整合測試於允許環境執行並完整寫入 `work/test.log`：
  - `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v`（`479 passed in 145.97s`；輸出存於 `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/work/test.log`）
