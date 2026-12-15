status: draft

# QA 驗收與回歸測試報告 — 實站 `queryResultReturn.do` 掛號結果解析修正

- **案卷**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/brief.md`
- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261211-011-qa-live-result-parser.md`
- **執行角色**：`qa`
- **執行時間**：2026-12-11
- **驗收結論**：**PASS**（包含 R1 審查修正後版本；`ruff`、`mypy` 與完整 `pytest` 套件共 `436 passed` 全數通過，測試資料全數匿名化，無任何真實個資）。

---

## 1. 獨立執行結果總覽

| 檢查項目 | 執行環境 | 命令 | 實測結果 | 證據／Log |
| --- | --- | --- | --- | --- |
| Ruff Lint | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests` | `All checks passed!`（exit 0） | 獨立實測輸出 |
| Mypy Strict | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run mypy` | `Success: no issues found in 13 source files`（exit 0） | 獨立實測輸出 |
| Parser 單元測試 | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v tests/test_parser.py` | `26 passed in 0.14s`（exit 0） | 獨立實測輸出 |
| 全套 Pytest（含迴環／Playwright E2E） | 允許迴環連線環境 | `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v` | **`436 passed in 141.90s (0:02:21)`**（exit 0） | `team/cockpit/questions/20261211-live-result-parser/work/qa-test.log` |

---

## 2. 需求規格與 R1 修正逐項驗收（對照 `brief.md` Q1–Q3 與 `review.md`）

### Q1：樣板排除（側邊導覽列與頁尾注意事項不誤判 `CLOSED_OR_LEAVE`）

| 驗收項目 | 驗證方式與覆蓋細節 | 結果 | Provenance |
| --- | --- | --- | --- |
| 排除側邊導覽列與頁尾「注意事項」條文 | `_strip_boilerplate` 與 `_extract_main_soup_and_text` 移除 `nav`/`aside`/`footer`/側欄葉節點與選單容器，並截斷「一般門診預約掛號結果及注意事項」後段條文；實站結構成功頁含「醫師請假公告」「暫停預約掛號權限」時回傳 `success=True`、`failure_reason=None`，且 `detail` 不含側欄與注意事項字樣 | PASS | `src/vghtpe_booking/parser.py:490-538`、`tests/test_parser.py:286-359` |
| R1 Major #1：共用外層容器內失敗訊息不被誤刪 | `_strip_boilerplate` 先移除獨立 `<a>`/`<li>` 導覽葉節點，再對 `.sidebar` 等與 `["ul", "ol", "div", "td", "section"]` 以 `reversed(...)` 由內而外拆解；當 `<div class="container">` 同包選單與失敗訊息（如「此門診名額已額滿」「驗證碼錯誤」）時，仍準確回傳 `FailureReason.FULL`／`CAPTCHA_INVALID` 並保留 `detail` | PASS | `src/vghtpe_booking/parser.py:498-523`、`tests/test_parser.py:454-479` |
| R1 Major #2：頁首 `病歷號：` 不誤判為 `PATIENT_NOT_FOUND` | `_FAILURE_RULES` 改以明確錯誤片語（`"查無"`、`"資料錯誤"`、`"病歷錯誤"` 等）取代裸字 `"病歷"`/`"身分證"`/`"生日"`；含 `病歷號：****0000`＋`代碼：E999`＋一般維護訊息回傳 `FailureReason.UNKNOWN_ERROR`，而實質 `查無病歷資料`／`病歷資料錯誤` 仍回傳 `FailureReason.PATIENT_NOT_FOUND` | PASS | `src/vghtpe_booking/parser.py:76-92`、`tests/test_parser.py:482-498` |

### Q2：成功欄位抽出、歷史已取消隔離與多筆目標比對

| 驗收項目 | 驗證方式與覆蓋細節 | 結果 | Provenance |
| --- | --- | --- | --- |
| `代碼：OK00`＋多欄表格區分 `已取消` 與 `已掛號` | 實站結構同列 `2026-12-15` 周醫師 `已取消`（`040`）與 `2027-01-04` 陳醫師 `已掛號`（`088`）時，正確回傳 `success=True`，抽出 `visit_date=2027-01-04`、`department="心臟內科"`、`session=SessionPeriod.AFTERNOON`、`room_number="208"`、`doctor_name="陳醫師"`、`queue_number="088"` | PASS | `src/vghtpe_booking/parser.py:540-607,663-699`、`tests/test_parser.py:318-359` |
| 多筆 `已掛號` 目標提示比對與回退最新列 | `_select_live_result_record` 依 `target_visit_date`、`target_doctor_name`、`target_session` 優先匹配（無提示或未命中時回退最新日期列）；`PlaywrightHitlBookingClient.book()` 已將 `request` 目標欄位傳入 `parse_booking_result` 并通過 `_FakePage` 整合測試 | PASS | `src/vghtpe_booking/parser.py:610-648`、`src/vghtpe_booking/browser.py:607-613`、`tests/test_parser.py:361-413`、`tests/test_browser.py:832-899` |
| 失敗代碼覆蓋與 `parse_cancel_result` R1 #4b 修正 | 頁面含 `代碼：E003`＋「額滿」即使帶歷史 `已掛號` 列仍判 `FULL`；`parse_cancel_result` 亦共用 `_extract_main_soup_and_text` 與 `_has_non_ok_code`，含 `代碼：E005`＋歷史 `已取消` 列時正確回傳 `success=False`（`UNKNOWN_ERROR`） | PASS | `src/vghtpe_booking/parser.py:525-527,664-680,810-833`、`tests/test_parser.py:416-451,501-513` |

### Q3：既有測試向後相容與測試資料匿名化

| 驗收項目 | 驗證方式與覆蓋細節 | 結果 | Provenance |
| --- | --- | --- | --- |
| 既有成功與所有失敗分類向後相容 | 既有 `test_parser.py` 19 項與全專案其餘既有測試（含 `.env` 設定、M1–M3 驗收、FakeServer、Playwright E2E、合規檢查）共 428 項全數通過，無退化失敗 | PASS | `work/qa-test.log`、`tests/test_parser.py:1-284` |
| 測試資料匿名化稽核 | 逐行檢視 `tests/test_parser.py:286-514` 與 `tests/test_browser.py:832-899` 全部新增測試案例，僅使用匿名化假資料（`****0000`、`王**`、`周醫師`、`陳醫師`、`林醫師`、`王小明`），無任何真實病歷號、身分證字號、生日或姓名 | PASS | `tests/test_parser.py:321-510`、`tests/test_browser.py:839-881` |

---

## 3. 回歸測試分類明細（436 項全數通過）

- **單元與模組測試（216 項）**：
  - `tests/test_parser.py`：26 passed（既有 19 項＋實站解析／R1 邊界修正 7 項）
  - `tests/test_browser.py`：12 passed（既有 11 項＋`_FakePage` 傳遞目標提示 1 項）
  - `tests/test_env_config.py`：28 passed
  - `tests/test_cli.py`：21 passed
  - `tests/test_config_and_main.py`：3 passed
  - `tests/test_console.py`：6 passed
  - `tests/test_e2e_cli.py`：3 passed
  - `tests/test_models.py`：4 passed
  - `tests/test_orchestrator.py`：12 passed
  - `tests/test_scheduler.py`：19 passed
  - `tests/test_security.py`：7 passed
  - `tests/test_validation.py`：74 passed
  - `tests/test_fake_server.py`：1 passed
- **Captcha-Assist 整合與瀏覽器測試（173 項）**：
  - `tests/test_captcha_assist.py`：107 passed
  - `tests/test_captcha_assist_browser.py`：66 passed
- **M1–M3 驗收與合規測試（47 項）**：
  - `tests/test_qa_m1_acceptance.py`：32 passed
  - `tests/test_qa_m2_acceptance.py`：6 passed
  - `tests/test_qa_m3_acceptance.py`：9 passed（含打包入口、`--headless`/retry 防護、E2E 與 `src/` 合規檢查 `len(py_files) == 13`）

---

## 4. 重跑命令

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
# 註：含 FakeVghtpeServer / FakeGeminiServer (127.0.0.1) 與 Playwright 測試須於允許迴環連線環境執行
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v
```
