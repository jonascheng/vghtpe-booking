status: draft

# QA 驗收與回歸測試報告 — 就地取消、10 欄 `parse_reservations` 與 `Makefile`

- **案卷**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/brief.md`
- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261215-002-qa-live-cancel-in-place.md`
- **執行角色**：`qa`
- **執行時間**：2026-12-15
- **驗收結論**：**PASS**（就地取消、10 欄 `parse_reservations` 修正、R1 審查修正與 `Makefile` 驗證全數通過；完整 `pytest` 套件 `443 passed`，無任何真實個資進入程式碼與測試）。

---

## 1. 獨立執行結果總覽

| 檢查項目 | 執行環境 | 命令 | 實測結果 | 證據／Log |
| --- | --- | --- | --- | --- |
| Ruff Lint | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests` | `All checks passed!`（exit 0） | 獨立實測輸出 |
| Mypy Strict | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run mypy` | `Success: no issues found in 13 source files`（exit 0） | 獨立實測輸出 |
| Parser 單元測試 | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v tests/test_parser.py` | `29 passed in 0.14s`（exit 0） | 獨立實測輸出 |
| `make help` | 標準沙盒 | `make help` | 正常顯示 5 個目標說明與 `ENV_FILE` 範例（exit 0） | 獨立實測輸出 |
| `make -n dry-run ENV_FILE="my env/.env"` | 標準沙盒 | `make -n dry-run ENV_FILE="my env/.env"` | 展開為 `uv run vghtpe-booking --dry-run --env-file "my env/.env"`（雙引號保護含空白路徑，exit 0） | 獨立實測輸出 |
| `make -n run` | 標準沙盒 | `make -n run` | 展開為 `/usr/bin/caffeinate -i uv run vghtpe-booking`（exit 0） | 獨立實測輸出 |
| 全套 Pytest（含迴環／Playwright E2E） | 允許迴環連線環境 | `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v` | **`443 passed in 144.58s (0:02:24)`**（exit 0） | `team/cockpit/questions/20261212-live-cancel-in-place/work/qa-test.log` |

> 註：`tests/test_captcha_assist.py` 執行期間 FakeServer 印出一筆既有的斷線／錯誤測試雜訊 `Exception occurred during processing of request from ('127.0.0.1', 61987)`，該檔 107 項全數通過。

---

## 2. 需求規格與 R1 修正逐項驗收（對照 `brief.md` Q1–Q3、`review.md` 與 `Makefile`）

### Q1：就地取消不跳轉 `qryRes.do` 與防誤點側邊欄（R1 Major #1）

| 驗收項目 | 驗證方式與覆蓋細節 | 結果 | Provenance |
| --- | --- | --- | --- |
| 結果頁停留在 `queryResultReturn.do` 時就地取消 | `cancel()` 先讀取 `current_html`，以 `parse_reservations`＋`match_reservation(..., queue_number=target_queue)`＋`_find_cancel_locator` 定位目標列「取消掛號」按鈕並點擊取消；`_FakePage` 驗證 `visited_urls == []` 且未填入 `input[name="pid"]` | PASS | `src/vghtpe_booking/browser.py:749-764`、`tests/test_browser.py:968-1043` |
| R1 Major #1：單列無取消按鈕時不誤點側邊欄連結 | `_find_cancel_locator()` 於 `not token and row_count > 0` 找不到唯一按鈕時直接回傳 `None`，僅在 `row_count == 0 and total_reservations == 1` 才做整頁 fallback；含 `<nav><a href="qryRes.do">查詢及取消掛號</a></nav>`＋1 筆「已逾取消期限」列時正確回傳 `None` 並於 `cancel()` 安全回退 `qryRes.do` | PASS | `src/vghtpe_booking/browser.py:544-586`、`tests/test_browser.py:1132-1208` |

### Q2：10 欄表格解析、歷史已取消隔離與 `queue_number` 精準定位（R1 Minor #2）

| 驗收項目 | 驗證方式與覆蓋細節 | 結果 | Provenance |
| --- | --- | --- | --- |
| `parse_reservations()` 支援實站 10 欄並過濾 `已取消` | 同列 `2026-12-15` 周醫師 `已取消`（`040`）與 `2027-01-04` 陳醫師 `已掛號`（`089`）時，僅回傳 1 筆 `已掛號` 列且欄位對齊正確；點中含 `089` 與 `陳醫師` 列之「取消掛號」按鈕 | PASS | `src/vghtpe_booking/parser.py:540-618,762-788`、`tests/test_parser.py:517-554`、`tests/test_browser.py:1003-1006` |
| R1 Minor #2：`match_reservation` 選用 `queue_number` 提示 | 同日同醫師同時段有 `088` 與 `089` 兩筆時，傳入 `queue_number="089"` 精準選出 `089`；傳入不存在序號 `099` 回傳 `None` 防誤刪；未傳則保留既有 3–4 參數行為；`cancel()` 兩路徑皆傳入 `target_queue` | PASS | `src/vghtpe_booking/parser.py:818-841`、`src/vghtpe_booking/browser.py:741-758,791-797`、`tests/test_parser.py:575-620` |
| 歧義／重複活躍列安全中止 | 當出現兩列完全相同之 `已掛號`（`2027-01-04` 陳醫師 `089`）時，`_find_cancel_locator()` 回傳 `None` 不盲目點擊 | PASS | `src/vghtpe_booking/browser.py:576-578`、`tests/test_browser.py:1088-1129` |

### Q3：回退 `qryRes.do`、既有測試相容、`Makefile` 與個資匿名化稽核

| 驗收項目 | 驗證方式與覆蓋細節 | 結果 | Provenance |
| --- | --- | --- | --- |
| 非結果頁或無匹配按鈕時回退 `qryRes.do` | 頁面僅顯示舊 `booking_success.html`（無 10 欄結果表與取消鈕）時，`cancel()` 導航至 `cfg.qry_res_url()` 並正常填入 `input[name="pid"]` 完成查詢取消 | PASS | `src/vghtpe_booking/browser.py:766-813`、`tests/test_browser.py:1045-1086` |
| 保留無表頭 6 欄格式與全套回歸測試 | `test_parse_reservations_preserves_headerless_6_column_fallback` 通過，全專案 443 項單元／整合／E2E／合規測試無退化 | PASS | `src/vghtpe_booking/parser.py:790-814`、`tests/test_parser.py:557-572`、`work/qa-test.log` |
| `Makefile`（含 R1 Minor #3） | `ENV_FLAG` 雙引號保護 `"$(ENV_FILE)"` 與 `=` 延遲展開實測 `make help`、`make -n dry-run ENV_FILE="my env/.env"`、`make -n run` 全數通過 | PASS | `Makefile:1-25`、獨立 command 實測 |
| 個資匿名化稽核 | 檢視 `tests/test_parser.py:517-620` 與 `tests/test_browser.py:968-1208`，僅使用 `****0000`、`王**`、`周醫師`、`陳醫師`、`王小明`、`A123456789` 等假資料，無真實個資 | PASS | `tests/test_parser.py:517-620`、`tests/test_browser.py:968-1208` |

---

## 3. 回歸測試分類明細（443 項全數通過）

- **單元與模組測試（223 項）**：
  - `tests/test_browser.py`：16 passed（新增就地取消、回退 `qryRes.do`、歧義列防呆、防誤點側邊欄連結 4 項）
  - `tests/test_parser.py`：29 passed（新增 10 欄表格、6 欄向後相容、`queue_number` 提示 3 項）
  - `tests/test_env_config.py`：28 passed
  - `tests/test_cli.py`：21 passed
  - `tests/test_config_and_main.py`：3 passed
  - `tests/test_console.py`：6 passed
  - `tests/test_e2e_cli.py`：3 passed
  - `tests/test_fake_server.py`：1 passed
  - `tests/test_models.py`：4 passed
  - `tests/test_orchestrator.py`：12 passed
  - `tests/test_scheduler.py`：19 passed
  - `tests/test_security.py`：7 passed
  - `tests/test_validation.py`：74 passed
- **Captcha-Assist 整合與瀏覽器測試（173 項）**：
  - `tests/test_captcha_assist.py`：107 passed
  - `tests/test_captcha_assist_browser.py`：66 passed
- **M1–M3 驗收與合規測試（47 項）**：
  - `tests/test_qa_m1_acceptance.py`：32 passed
  - `tests/test_qa_m2_acceptance.py`：6 passed
  - `tests/test_qa_m3_acceptance.py`：9 passed

---

## 4. 重跑命令

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
make help
make -n dry-run ENV_FILE="my env/.env"
make -n run
# 註：含 FakeVghtpeServer / FakeGeminiServer (127.0.0.1) 與 Playwright 測試須於允許迴環連線環境執行
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v
```
