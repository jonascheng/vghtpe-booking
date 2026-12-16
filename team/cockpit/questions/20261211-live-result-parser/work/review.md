status: draft

# 審查意見

- 審查者：reviewer
- 輪次：1 / 2
- 結論：**無 blocker，2 項 `major` 邊界缺陷建議本輪修正、5 項 `minor` 改善建議**（詳見下方意見清單）。
- 審過的檔案：
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/evidence.md`
- 唯讀驗證結果：
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run ruff check --no-cache src tests`：`All checks passed!`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run mypy --cache-dir=/tmp/mypy-cache`：`Success: no issues found in 13 source files`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run pytest -p no:cacheprovider tests/test_parser.py tests/test_browser.py -k "not against_fake_vghtpe_server and not test_real_"`：`34 passed, 1 deselected in 0.19s`
  - Herdr socket 合規檢查（`grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' team/cockpit/questions/20261211-live-result-parser/work`）：無違規命中。
  - 沙盒外完整迴環／E2E 測試引用 `work/test.log` 紀錄：`433 passed in 142.81s`（沙盒內阻擋 `127.0.0.1` 迴環伺服器）。

## Standards

- **專案規範與領域知識**（`AGENTS.md`、`GLOSSARY.md`、`team/knowledge/vghtpe-booking-domain.md`）：
  - 無違反合規／HITL 規範。測試資料全數匿名化（`****0000`、`王**`、`周醫師`、`陳醫師`、`林醫師`、`王小明`；`tests/test_parser.py:321-425`、`tests/test_browser.py:839-854`）。
  - **Soft standard（`minor`）**：`src/vghtpe_booking/parser.py:474,478` 在 `_strip_boilerplate` 內硬編碼 `.sidebar`、`#sidebar`、`.left-sidebar`、`.sidenav`、`.nav-menu`、`.menu` 等 CSS selector；依 `team/knowledge/vghtpe-booking-domain.md:29`（「URL 與 DOM Selector 集中於 `src/vghtpe_booking/vghtpe_config.py`」），可考慮集中至 `VghtpeSelectors`。
- **程式碼品質與 Fowler Smell 基準（Judgement Calls）**：
  1. **Shotgun Surgery / Duplicated Code（`src/vghtpe_booking/parser.py:642-655` vs `74`）**：`patient_banner_only` 內硬編碼 `("查無", "資料錯誤", "密碼錯誤")` 與 `_FAILURE_RULES` 第 74 行重疊，且 `has_explicit_failure_word`、`has_hard_failure_word`、`_MAIN_CONTENT_MARKERS`（`38-45`）分散管理失敗關鍵字。
  2. **Duplicated Code（`src/vghtpe_booking/parser.py:596-616` vs `415-433,781-793`）**：`_select_live_result_record` 重複 `match_clinic_slot`／`match_reservation` 的「日期＋`_doctor_matches`＋午別＋精確醫師優先」比對邏輯；另 `tests/test_parser.py:326-331,368-371,413-416` 與 `tests/test_browser.py:844-845` 重複 10 欄表頭 HTML。
  3. **Data Clumps（`src/vghtpe_booking/browser.py:610-612`、`src/vghtpe_booking/parser.py:586-588,630-632`）**：`target_visit_date`、`target_doctor_name`、`target_session` 三參數結伴傳遞。
  4. **Mysterious Name / Dead Binding（`src/vghtpe_booking/parser.py:622,642,645,651`）**：`has_explicit_failure_word` 與 `has_hard_failure_word` 語意易混淆；`patient_banner_only` 實為關鍵字排除而非檢查 banner 元素；`622` 行 `_ = best_idx` 可直接寫 `_, best_rec = max(...)`。

## Spec

- **核心規格覆蓋**：`brief.md` 項目 1–3 核心路徑皆已實作並通過 `tests/test_parser.py` 與 `_FakePage` 整合測試（實站 `代碼：OK00` 與 `掛號紀錄查詢結果` 表格、`已取消` 略過、多筆 `已掛號` 目標比對、既有成功／失敗向後相容）。
- **範圍外延伸（Scope Check）**：
  - `src/vghtpe_booking/parser.py:796-802` 與 `tests/test_parser.py:431-440` 同步讓 `parse_cancel_result()` 共用 `_extract_main_soup_and_text(html)`（`brief.md:10,14` 原僅列 `parse_booking_result()`，屬合理延伸；惟 `parse_cancel_result` 的 `806-811` 行未檢查 `代碼：E...` 非 `OK00` 錯誤代碼，若取消失敗頁同時帶歷史 `已取消` 列仍有風險）。
- **實作邊界缺陷（經本輪 Python 實測重現）**：
  1. **Major — `_strip_boilerplate` 由外而內拆解會誤刪外層容器內的真實失敗訊息（`src/vghtpe_booking/parser.py:485-495`）**：
     - `soup.find_all(["ul", "ol", "div", "td", "section"])` 依文件順序先掃外層祖先節點再掃內層側邊欄。當失敗頁面用外層 `<div class="container">` 同時包住 `<ul class="nav"><li>掛號首頁</li><li>醫師請假公告</li></ul>` 與 `<div class="msg"><p>此門診名額已額滿，請選擇其他時段。</p></div>`（或取消失敗頁 `<p>驗證碼錯誤</p>`），且頁面不含 `_MAIN_CONTENT_MARKERS`（無 `代碼：`、`掛號失敗`、`取消失敗` 等字眼）時，外層 `div` 因 `_contains_main_marker` 為 `False` 且含 `_SIDEBAR_MARKERS`，在 `492` 行直接被 `decompose()` 整塊刪除，實測回傳 `detail=''` 與 `FailureReason.UNKNOWN_ERROR`（而非 `FULL` / `CAPTCHA_INVALID`）。
  2. **Major — `病歷號：` 頁首標籤會把非 `OK00` 的未知錯誤代碼誤判為 `PATIENT_NOT_FOUND`（`src/vghtpe_booking/parser.py:74,651-662,718-722`）**：
     - 當實站失敗頁帶有頁首 `病歷號：****0000 姓名：王**`、非 `OK00` 錯誤代碼（如 `代碼：E999`）與一般訊息（如 `系統維護中，請稍後再試。`）時，`has_error_code` 正確判定 `is_success=False`，但 `720` 行直接回傳 `explicit_reason`；因 `_FAILURE_RULES`（`74` 行）以 `"病歷"` 命中 `"病歷號：****0000"`，實測回傳 `FailureReason.PATIENT_NOT_FOUND` 而非 `FailureReason.UNKNOWN_ERROR`（`patient_banner_only` 僅在 `661` 行避免誤判成功，未修正 `720` 行的失敗分類）。
  3. **Minor — `target_*` 目標提示全數未命中時仍靜默回傳舊 `已掛號` 列（`src/vghtpe_booking/parser.py:584-623`）**：
     - 當呼叫端傳入 `target_visit_date`／`target_doctor_name`／`target_session`（`browser.py:610-612`）但頁面僅有舊預約（`matched` 為空）時，`_select_live_result_record` 回退取最新列並回傳 `success=True`；雖符合 `brief.md:17`「優先取符合或最新一筆」，實務上若目標掛號未寫入成功表單仍有回傳錯筆預約之風險，可評估是否保留或加上警告／嚴格比對選項。

## 軸線摘要

- Standards：5 項 `minor`（軟性規範＋Fowler smell 改善建議，無 `blocker`／`major`）。
- Spec：2 項 `major`、1 項 `minor`（無 `blocker`；最需修正為 `parser.py:485-495` 外層容器誤刪與 `parser.py:74,720` `病歷號：` 誤判 `PATIENT_NOT_FOUND`）。

## 審查意見清單

| # | 等級（blocker/major/minor） | 檔:行 | 問題 | 驗證法 | 處理（被審者填：採納／不採納＋理由） |
| --- | --- | --- | --- | --- | --- |
| 1 | major | `src/vghtpe_booking/parser.py:485-495` | `_strip_boilerplate` 以由外而內順序掃描 `["ul", "ol", "div", "td", "section"]`，若外層 `<div>`/`<section>` 同時包住含「醫師請假公告」的 `<ul>` 選單與不含 `_MAIN_CONTENT_MARKERS` 的失敗訊息（如「此門診名額已額滿」「驗證碼錯誤」），外層容器會整塊被 `decompose()`，導致 `detail=""` 且分類錯退為 `UNKNOWN_ERROR`。 | 以 `<div class="container"><ul><li>掛號首頁</li><li>醫師請假公告</li></ul><div><p>此門診名額已額滿，請選擇其他時段。</p></div></div>` 呼叫 `parse_booking_result`（與對照 `parse_cancel_result`），確認改用 `reversed(...)` 由內而外拆解後仍正確回傳 `FULL`／`CAPTCHA_INVALID`。 | **採納**：已於 `_strip_boilerplate` 先移除獨立 `<a>`/`<li>` 導覽葉節點，並對 `.sidebar` 等區塊與 `["ul", "ol", "div", "td", "section"]` 改用 `reversed(...)` 由內而外拆解，確保共用外層容器內的失敗訊息保留；並於 `tests/test_parser.py` 補齊 `test_parse_result_preserves_failure_inside_shared_container_with_sidebar` 驗證通過。 |
| 2 | major | `src/vghtpe_booking/parser.py:74,651-662,718-722` | 若實站失敗頁含頁首 `病歷號：****0000`、非 `OK00` 錯誤代碼（如 `代碼：E999`）與一般訊息（如 `系統維護中，請稍後再試。`），`720` 行直接回傳 `explicit_reason`，因 `74` 行 `"病歷"` 命中 `"病歷號："` 而誤判為 `PATIENT_NOT_FOUND`（應為 `UNKNOWN_ERROR`）。 | 餵入含 `病歷號：****0000`、`代碼：E999`、`系統維護中，請稍後再試。` 之 HTML 至 `parse_booking_result`，驗證回傳 `success=False` 且 `failure_reason == FailureReason.UNKNOWN_ERROR`（而 `查無病歷`／`病歷資料錯誤` 仍為 `PATIENT_NOT_FOUND`）。 | **採納**：已將 `_FAILURE_RULES` 中易與頁首欄位名稱撞詞的裸字（`"身分證"`、`"病歷"`、`"生日"`）改為明確錯誤片語（`"查無"`、`"資料錯誤"`、`"資料不符"`、`"密碼錯誤"`、`"病歷錯誤"`、`"病歷不符"` 等），使頁首 `病歷號：****0000` 搭配 `代碼：E999` 正確歸類為 `UNKNOWN_ERROR`，而 `查無病歷`／`病歷資料錯誤` 仍為 `PATIENT_NOT_FOUND`；並補齊測試驗證。 |
| 3 | minor | `src/vghtpe_booking/parser.py:584-623` | 當傳入 `target_visit_date`／`target_doctor_name`／`target_session` 且 `matched` 為空時，`_select_live_result_record` 回退取最新 `已掛號` 列並回傳 `success=True`；雖合乎 `brief.md:17` 原文，但實務上若目標掛號未成功寫入、僅剩舊預約時會回報錯筆紀錄。 | 檢視規格是否維持回退或於 `target_*` 全不符時標記警告，並補對應測試案例。 | **不採納（維持規格回退）**：依閘門 1 核准之 `brief.md:17`「優先取符合或最新一筆 `已掛號` 列」，若實站回傳簡稱／別名醫師名稱導致 `target_doctor_name` 未精確命中但交易已回 `代碼：OK00`，回退最新 `已掛號` 列可避免將實際成功的掛號誤判失敗；已於 `tests/test_parser.py` 補齊 `target_*` 未命中回退最新列之測試。 |
| 4 | minor | `src/vghtpe_booking/parser.py:474,478,796-819` | (a) `_strip_boilerplate` 將 `.sidebar` 等 CSS selector 硬編碼於 `parser.py`，與 `team/knowledge/vghtpe-booking-domain.md:29` 集中於 `VghtpeSelectors` 慣例略異；(b) `parse_cancel_result` 亦共用 `_extract_main_soup_and_text`（超出 `brief.md` 原列範圍），且尚未檢查 `代碼：E...` 錯誤碼。 | 檢視 `VghtpeSelectors` 與 `parse_cancel_result` 是否需納入 `has_error_code` 檢查並跑 `pytest tests/test_parser.py`。 | **(a) 不採納**：`VghtpeSelectors` 主要集中 Playwright 互動表單與操作元素 selector，純 HTML 解析內部結構 selector（如同既有 `parser.py:730` 的 `table.reservation-table`）置於 `parser.py` 較內聚；**(b) 採納**：已於 `parse_cancel_result` 加入共用 `_has_non_ok_code(text)` 檢查，並新增 `test_parse_cancel_result_rejects_non_ok_error_code_even_with_cancelled_history` 驗證通過。 |
| 5 | minor | `src/vghtpe_booking/parser.py:622,642-655` | `has_explicit_failure_word`／`has_hard_failure_word` 與 `patient_banner_only` 關鍵字與 `_FAILURE_RULES:74` 分散重複；`622` 行 `_ = best_idx` 可改寫為 `_, best_rec = max(...)`。 | 整理關鍵字常數與移除多餘變數後重跑 `ruff`、`mypy`、`pytest tests/test_parser.py`。 | **採納**：已於 `src/vghtpe_booking/parser.py` 抽出共用關鍵字常數（`_BOOKING_HARD_FAILURE_KEYWORDS`、`_BOOKING_FAILURE_KEYWORDS`、`_BOOKING_SUCCESS_KEYWORDS`、`_CANCEL_FAILURE_KEYWORDS`、`_CANCEL_SUCCESS_KEYWORDS`），移除 `patient_banner_only` 暫補邏輯，並改為 `_, best_rec = max(...)`。 |
