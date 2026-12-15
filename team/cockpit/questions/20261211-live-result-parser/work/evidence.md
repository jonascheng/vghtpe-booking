status: draft

# 證據表

| # | 結論 | 證據 | provenance | 信心（高／中／低） |
| --- | --- | --- | --- | --- |
| 1 | 實站側邊導覽列（含「醫師請假公告」「掛號首頁」「查詢及取消掛號」）與頁尾「一般門診預約掛號結果及注意事項」已由內而外（`reversed(...)`＋先移除獨立 `<a>`/`<li>` 葉節點）排除，不誤刪共用外層容器內的真實失敗訊息 | `_strip_boilerplate` 先移除葉節點導覽連結，再由內而外移除無主內容標記之側欄與注意事項區塊；共用外層 `<div>` 同時包住導覽清單／連結與「額滿」「驗證碼錯誤」之測試全數保留失敗原因 | `src/vghtpe_booking/parser.py:486-538`、`tests/test_parser.py:286-360,442-480` | 高 |
| 2 | 頁首 `病歷號：****0000` 等中性個資欄位標籤不再觸發 `PATIENT_NOT_FOUND`；`代碼：E999` 搭配一般訊息正確回傳 `UNKNOWN_ERROR`，而實質錯誤片語（`查無病歷`、`病歷資料錯誤`）仍歸類為 `PATIENT_NOT_FOUND` | `_FAILURE_RULES` 改以明確錯誤片語（`查無`、`資料錯誤`、`資料不符`、`密碼錯誤`、`病歷錯誤`、`病歷不符` 等）取代易撞詞裸字，並移除多餘的 `patient_banner_only` 補丁與 `_ = best_idx` | `src/vghtpe_booking/parser.py:31-94,644-678`、`tests/test_parser.py:482-500` | 高 |
| 3 | `parse_booking_result` 支援 `代碼：OK00` 與 `掛號紀錄查詢結果` 多欄表格解析，能跳過 `已取消` 列並依目標提示（`target_*`）或回退最新 `已掛號` 列抽出全部欄位；`parse_cancel_result` 亦補齊 `_has_non_ok_code` 檢查 | `_extract_live_result_records`、`_select_live_result_record` 與 `PlaywrightHitlBookingClient.book()` 傳入目標提示；`parse_cancel_result` 檢查非 `OK00` 錯誤代碼，避免帶歷史 `已取消` 列時誤判成功 | `src/vghtpe_booking/parser.py:540-736,810-833`、`src/vghtpe_booking/browser.py:607-613`、`tests/test_parser.py:318-441,501-514`、`tests/test_browser.py:832-896` | 高 |
| 4 | 已逐條回覆 `review.md` 5 項審查意見（採納並修正 #1、#2、#4b、#5，#3 與 #4a 依規格及內聚原則註明理由並補測試） | `review.md` 表格 5 列均已填寫處理結果；測試資料全數匿名化（`****0000`、`王**`、`周醫師`、`陳醫師`、`林醫師`、`王小明`） | `team/cockpit/questions/20261211-live-result-parser/work/review.md:53-59` | 高 |
| 5 | 審查修正後全套單元／整合／E2E 測試、`ruff` 與 `mypy` 全數通過 | `ruff check src tests`：`All checks passed!`；`mypy`：`Success: no issues found in 13 source files`；`pytest -v`（於允許 `127.0.0.1` 迴環連線環境重跑）：`436 passed in 144.98s`（含審查修正後新增 3 項與原 433 項） | `team/cockpit/questions/20261211-live-result-parser/work/test.log` | 高 |

## 變更檔案摘要（本次任務卡範圍 `git diff --stat`）

- `src/vghtpe_booking/browser.py` | 8 +-
- `src/vghtpe_booking/parser.py` | 300 +++++++++++++++++++++++++++++++++++++++---
- `tests/test_browser.py` | 70 ++++++++++
- `tests/test_parser.py` | 230 ++++++++++++++++++++++++++++++++
- （4 files changed, 587 insertions(+), 21 deletions(-)）

## 沙盒與允許環境註記

- 審查修正後已先於標準沙盒通過 `ruff check src tests`、`mypy` 及非網路測試（`tests/test_parser.py` 共 26 項）。
- 沙盒內執行 `pytest -x -q` 於首個 `127.0.0.1` 迴環測試（`test_real_playwright_chrome_hitl_against_fake_vghtpe_server`）回報 `net::ERR_ACCESS_DENIED`，故依作業規範於允許迴環連線環境重跑完整 `uv run pytest -v`，結果 `436 passed in 144.98s`，完整輸出紀錄於 `work/test.log`。

## 重跑命令

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v
```
