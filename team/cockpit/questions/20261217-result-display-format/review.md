status: draft

# 審查意見

- 審查者：reviewer
- 輪次：2 / 2
- 分支：`feat/result-display-format`（未 commit 工作區變更，8 檔，+1422 / -88）
- 結論摘要：**通過（無 blocker、無未處理 major/minor）** — 第 1 輪 6 項意見（3 major + 3 minor）已全部採納並實證修正到位，可交由 `qa` 執行驗收與回歸測試。
- 審過的檔案：
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/models.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_models.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_console.py`
  - 相關相容檔：`tests/test_qa_m3_acceptance.py`、`tests/fake_vghtpe_server.py`、`src/vghtpe_booking/security.py`、`src/vghtpe_booking/orchestrator.py`、`pyproject.toml`

## 意見清單

| # | 等級（blocker/major/minor） | 檔:行 | 問題 | 驗證法 | 處理（被審者填：採納／不採納＋理由） |
| --- | --- | --- | --- | --- | --- |
| 1 | major | `src/vghtpe_booking/console.py:76-110,156-232,374-376,512-527` | 終端控制字元未轉義／剝除：`parser.py:147-151` 的 `_clean_fragment()` 僅折疊空白，若遠端 HTML 含實體編碼或原始 C0/C1 控制字元（如 `&#27;` 解碼為 `\x1b` ESC、`\x07` BEL、`\x08` BS、`\x7f-\x9f`），`console.py` 僅呼叫 `mask_sensitive_text()` 而未清洗控制字元，在 `color=False` 時仍會注入終端逃脫序列並破壞表格欄寬計算。 | 以 `BookingResult(success=True, status_code="OK00\x1b[31m", detail="\x1b[31mFAKE\x1b[0m")` 及含 `\x1b` 之 `ResultRecord` 呼叫 `format_booking_result(..., color=False)`，確認輸出不含 `\x1b` 與其他非換行控制字元。 | **採納**：於 `src/vghtpe_booking/console.py:29-34,68-80` 新增 `_sanitize_terminal_text()` 與 `_clean_console_text()`，先剝除 ANSI CSI/OSC 序列與 `\x00-\x08\x0b-\x1f\x7f-\x9f` 控制字元並折疊欄位換行，再套用 `mask_sensitive_text()`，套用至 `console.py:111,132,210-232,360-363,420,566`。測試：`tests/test_console.py::test_format_result_strips_ansi_and_control_chars_from_external_fields`。 |
| 2 | major | `src/vghtpe_booking/parser.py:719,904` | `status_code` 繞過 `secrets` 遮罩：`parse_booking_result()` 與 `parse_cancel_result()` 對各結果欄位與 `ResultRecord` 皆有呼叫 `_mask_optional(..., secret_list)`，唯獨 `status_code = _extract_status_code(text)` 直接取自未遮罩之 `text`；`console.py:86` 的 `mask_sensitive_text(status_code)` 未傳 `secrets`，無法遮罩生日或密碼等註冊秘密。 | 以含 `<div>代碼：Pass1234</div>` 之 HTML 與 `secrets=["Pass1234"]` 呼叫 `parse_booking_result()`／`parse_cancel_result()`，確認 `result.status_code` 不得出現 `"Pass1234"`。 | **採納**：於 `src/vghtpe_booking/parser.py:721,906` 將 `parse_booking_result()` 與 `parse_cancel_result()` 的 `status_code` 改為 `_mask_optional(_extract_status_code(text), secret_list)`。測試：`tests/test_parser.py::test_parse_results_mask_secrets_in_status_code`。 |
| 3 | major | `src/vghtpe_booking/console.py:133-152` | `_find_matching_record_index()` 欄位缺值會放行誤匹配：第 142–151 行寫為 `if doctor_name and rec.doctor_name and rec.doctor_name != doctor_name:`（`session`、`department`、`room_number`、`queue_number` 同理）。當 `records` 中某列該欄位為 `None` 或空字串時，`and rec.<field>` 為假而略過比對，可能把殘缺紀錄誤標為 `（本次）`。 | 構造 `records` 第 0 列為同日期 `已掛號` 但 `queue_number=None`、第 1 列 `queue_number="088"`，對 `BookingResult(success=True, visit_date=..., queue_number="088", records=...)` 呼叫 `format_booking_result()`，確認 `（本次）` 標於第 1 列而非第 0 列。 | **採納**：於 `src/vghtpe_booking/console.py:168-179` 修訂 `_find_matching_record_index()`，當目標結果有指定 `session`/`department`/`doctor_name`/`room_number`/`queue_number` 時，候選列若為 `None` 或空字串一律視為不匹配。測試：`tests/test_console.py::test_matching_record_index_does_not_match_missing_fields`。 |
| 4 | minor | `src/vghtpe_booking/console.py:67-68` | `_display_width()` 未處理組合／零寬字元：目前僅依 `unicodedata.east_asian_width(ch) in ("W", "F")` 給 `2` 或 `1`，遇到 Unicode 組合附加符號或格式字元（`unicodedata.category(ch) in ("Mn", "Me", "Cf")`）會誤計為寬度 `1`，導致表格直欄對齊偏移。 | 對含 `"Cafe\u0301"` 之 `ResultRecord` 呼叫 `format_booking_result()`，檢查兩列「狀態」欄起始顯示寬度是否相等。 | **採納**：於 `src/vghtpe_booking/console.py:88-94` 更新 `_display_width()`，對 `unicodedata.category(ch) in ("Mn", "Me", "Cf")` 計寬度 `0`。測試：`tests/test_console.py::test_display_width_treats_combining_marks_as_zero_width_and_no_extra_blank_line`。 |
| 5 | minor | `src/vghtpe_booking/parser.py:654-704` | `_select_live_result_record()` 在 `require_hint_match=True` 且無任何 `target_*` 提示（`has_hints == False`）時，仍會落入第 698–704 行回傳最新日期的 `已取消` 列；若外部直接呼叫 `parse_cancel_result(html)` 且頁面含多筆歷史 `已取消` 列，可能錯認較晚日期的舊紀錄為本次取消標的。另第 690–694 行同名醫師匹配回傳 `matched[0]`，與第 694 行 `matched[-1]` 偏好最新列略不一致。 | 以含兩筆 `已取消` 列之 HTML 呼叫 `parse_cancel_result(html)`（不傳 `target_*`），確認不會錯填歷史取消列之日期／醫師欄位（或明確單列才回退）。 | **採納**：於 `src/vghtpe_booking/parser.py:691,698-699` 修正 `_select_live_result_record()`：同名醫師改以 `reversed(matched)` 偏好最新列；`require_hint_match=True` 且無 `target_*` 提示時僅單筆 `records` 才回退回傳，多筆時回傳 `None`。測試：`tests/test_parser.py::test_parse_cancel_result_without_hints_only_falls_back_on_single_cancelled_row`、`test_parse_booking_result_prefers_latest_exact_doctor_match`。 |
| 6 | minor | `src/vghtpe_booking/console.py:350,365-376,516-527`、`src/vghtpe_booking/browser.py:777-789,838-848` | 小幅重複結構與空行不一致：(1) `console.py` 的掛號／取消失敗區塊（`365-376`、`516-527`）與 `browser.py` 的兩處 `_click_cancel_and_parse` 目標提示組裝（`777-789`、`838-848`）各可抽出共用 helper；(2) `console.py:350` 未如第 499 行先檢查 `if card_rows:` 再插入空行，當 `BookingResult` 有 `records` 但無摘要欄位時，標頭與 `[掛號紀錄]` 間會多出空白行。 | 檢查 `format_booking_result(BookingResult(success=True, records=(rec,)))` 是否於標頭與 `[掛號紀錄]` 間多出一空行；抽取 helper 後重跑 `ruff` 與 `pytest`。 | **採納**：(1) 於 `src/vghtpe_booking/console.py:339-362,420-426,570-577` 抽取共用失敗渲染 helper `_render_failure_result()`；於 `src/vghtpe_booking/browser.py:623-644,800-808,857-865` 抽取 `_click_matched_cancel_and_parse()`。(2) 於 `src/vghtpe_booking/console.py:404-405` 補上 `if card_rows:` 判斷消除多餘空行。測試：`tests/test_console.py::test_display_width_treats_combining_marks_as_zero_width_and_no_extra_blank_line`。 |

## 雙軸檢查報告

### Standards（規範與程式品質）
- **工具檢查（唯讀執行）**：
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run ruff check --no-cache src tests`：`All checks passed!`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run mypy --cache-dir=/tmp/mypy-cache`：`Success: no issues found in 13 source files`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run pytest -p no:cacheprovider tests/test_models.py tests/test_parser.py tests/test_console.py tests/test_browser.py -v`：82 passed，1 failed（`tests/test_browser.py::test_real_playwright_chrome_hitl_against_fake_vghtpe_server` 於沙盒內因 `net::ERR_ACCESS_DENIED at http://127.0.0.1:.../reg/home.do` 失敗，其餘 16 項 `test_browser.py` 與全部 `test_models.py` / `test_parser.py` / `test_console.py` 全數通過）。
  - Socket 禁令檢查：`grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' .../work` 無符合項目。
- **規範與氣味發現**：
  - **Hard / Security**：意見 #1（`console.py` 未剝除終端控制字元）、意見 #2（`parser.py` `status_code` 未經 `secret_list` 遮罩）、意見 #3（`console.py` `_find_matching_record_index` 缺欄誤匹配）。
  - **Code Smells（Judgement Calls）**：意見 #6（`console.py` 失敗區塊與 `browser.py` 取消提示組裝有 Duplicated Code）。
- **軸線摘要**：Standards 軸共 6 項發現（3 major、3 minor），最需優先處理為 `console.py` 控制字元終端注入防護與 `parser.py` `status_code` 秘密遮罩一致性。

### Spec（`brief.md` 規格符合度）
- **Q1（實站 HTML 結構化解析）**：已實作 `ResultRecord`（9 欄）、`BookingResult`/`CancelResult` 擴充欄位（`models.py:232-280`），`_RESULT_HEADER_ALIASES` 補齊 `星期`/`位置`/`看診位置`/`診間位置`（`parser.py:49-72`），`_extract_live_result_rows()` 保留所有列至 `records`（`parser.py:637-651`），`parse_booking_result()` 維持僅挑 `已掛號`（`parser.py:728`），`parse_reservations()` 維持過濾 `已取消`（`parser.py:821-823`），`browser.py` 已傳遞取消目標提示（`browser.py:777-789,838-848`）。唯一邊界瑕疵見意見 #5。
- **Q2（終端區塊排版與去傾印）**：`format_booking_result()` / `format_cancel_result()` 皆正確分段渲染標頭、資訊卡與表格，且在有 `records` 時不再傾印原頁 `detail`（`console.py:311-376,460-527`），無 `records` 時維持短訊息回退；`_display_width()` 支援 CJK 寬字元對齊（組合字元邊界見意見 #4）。
- **Q3（色碼與 TTY / `NO_COLOR`）**：`should_use_color()` 正確依序處理 `NO_COLOR`、`FORCE_COLOR`、`TERM=dumb`、`isatty()`（`console.py:43-58`）；`format_*` 預設 `color=False`，`notify_*` 僅於 `output_fn is print` 自動偵測；綠（掛號成功）／青＋黃（取消成功與本次列）／紅（失敗）／灰（已取消列）區分明確，且 `test_console.py:349,411` 驗證剝除 ANSI 碼後與純文字完全一致。
- **Q4（專案約束與向後相容）**：`src/vghtpe_booking/` 維持 13 支 `.py` 檔、`pyproject.toml` 無新增依賴、正式文件（`README.md`、`AGENTS.md`、`CLAUDE.md`）未更動、無任何驗證碼自動送出邏輯；`test_qa_m3_acceptance.py:184-185` 依賴的 `看診號：15` 與 `208診間` 格式皆維持相容。
- **軸線摘要**：Spec 軸 4 項子問題皆已實作到位（含 `brief.md` 核心要求），僅 2 項邊界補強（意見 #4 組合字元寬度、意見 #5 無提示取消列回退策略）；無規格遺漏或 scope creep。

## 第 2 輪複審結論（輪次 2 / 2）

### 逐條核實結果
1. **意見 #1（major — 終端控制字元防護）**：已核實 `src/vghtpe_booking/console.py:29-34,68-80,111,132,210-232,364,420,566`，`_sanitize_terminal_text()` 與 `_clean_console_text()` 於送入 `mask_sensitive_text()` 前剝除 ANSI CSI/OSC/2-byte ESC 序列與 `\x00-\x08\x0b-\x1f\x7f-\x9f` 控制字元；`tests/test_console.py::test_format_result_strips_ansi_and_control_chars_from_external_fields` 覆蓋成功／失敗與表格欄位，通過。
2. **意見 #2（major — `status_code` 秘密遮罩）**：已核實 `src/vghtpe_booking/parser.py:721,906` 皆已改為 `_mask_optional(_extract_status_code(text), secret_list)`；`tests/test_parser.py::test_parse_results_mask_secrets_in_status_code` 驗證 `secrets` 不外洩，通過。
3. **意見 #3（major — `_find_matching_record_index` 缺欄檢查）**：已核實 `src/vghtpe_booking/console.py:168-179` 改為 `not rec.<field> or rec.<field> != <field>`，缺值列不再放行誤匹配；`tests/test_console.py::test_matching_record_index_does_not_match_missing_fields` 通過。
4. **意見 #4（minor — `_display_width` 組合字元）**：已核實 `src/vghtpe_booking/console.py:88-94` 略過 `unicodedata.category(ch) in ("Mn", "Me", "Cf")`；`tests/test_console.py::test_display_width_treats_combining_marks_as_zero_width_and_no_extra_blank_line` 通過。
5. **意見 #5（minor — 無提示取消列回退與同名醫師最新優先）**：已核實 `src/vghtpe_booking/parser.py:691,698-699` 改為 `reversed(matched)` 偏好最新同名醫師列，且 `require_hint_match=True` 無提示時僅單列回退；`tests/test_parser.py::test_parse_cancel_result_without_hints_only_falls_back_on_single_cancelled_row` 與 `test_parse_booking_result_prefers_latest_exact_doctor_match` 通過。
6. **意見 #6（minor — 重複結構抽取與空行一致性）**：已核實 `src/vghtpe_booking/console.py:339-365,407-408,423-429,573-580` 抽取 `_render_failure_result()` 並補上 `if card_rows:`；`src/vghtpe_booking/browser.py:623-644,800-808,857-865` 抽取 `_click_matched_cancel_and_parse()`。

### 第 2 輪唯讀重跑驗證
- `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run ruff check --no-cache src tests`：`All checks passed!`
- `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run mypy --cache-dir=/tmp/mypy-cache`：`Success: no issues found in 13 source files`
- `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run pytest -p no:cacheprovider tests/test_models.py tests/test_parser.py tests/test_console.py -v`：`72 passed in 0.15s`
- `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run pytest -p no:cacheprovider tests/test_browser.py -k "not test_real_playwright_chrome_hitl_against_fake_vghtpe_server" -v`：`16 passed, 1 deselected in 0.20s`（沙盒僅略過需連 `127.0.0.1` 之實機 Chrome 測試；`coder` 於允許環境寫入 `work/test.log` 之全套紀錄為 `479 passed in 145.97s`）
- Socket 禁令檢查：`grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' .../work` 無符合項目。

### 最終審查判定
- **輪次 2 / 2 通過**：無 blocker、無新增缺陷或安全漏洞、6 項意見全數「採納」並核實解決，無殘留待修正項目。
