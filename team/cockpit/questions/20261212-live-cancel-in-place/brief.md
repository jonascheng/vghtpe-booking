status: draft

# 修正掛號成功後立即取消於 `qryRes.do` `input[name="pid"]` 逾時問題

- **提問者／原話**：老闆（Jonas）— 「可以掛號成功了，但是取消失敗 ... `TIMEOUT: Locator.fill: Timeout 30000ms exceeded. waiting for locator("input[name=\"pid\"]")`」
- **分支基準**：`feat/captcha-assist`
- **閘門 1 核准**：老闆於 `2026-12-12T11:03:10+08:00` 審閱排查報告與建議修正方案後回覆「`可以`」。

## 根因分析（Provenance）
1. **多餘跳轉至 `qryRes.do`**（`src/vghtpe_booking/browser.py:641-644`）：`book()` 成功後頁面已停在 `queryResultReturn.do`，畫面上已有 `掛號紀錄查詢結果` 表格與「取消掛號」按鈕；但 `cancel()` 硬性導航至 `qryRes.do` 並等待 `input[name="pid"]`，在實站逾時 30 秒失敗。
2. **`parse_reservations()` 欄序寫死**（`src/vghtpe_booking/parser.py:739-780`）：寫死舊版 6 欄位置索引，對實站 10 欄表格（`日期 | 星期 | 科別 | 時段 | 診間 | 醫師 | 序號 | 位置 | 狀態 | 取消/再次掛號`）會抓錯欄位且未過濾 `已取消` 列。
3. **`_find_cancel_locator()` 依賴假站 token**（`src/vghtpe_booking/browser.py:499-523`）：多筆紀錄（如同時含 `已取消` 與 `已掛號`）時，若無 `data-cancel-token`／`regKey` 會回傳 `None`。

## 修正規格
1. **`parse_reservations()` 支援實站 10 欄表格**：
   - 支援表頭欄位對齊（複用或對齊 `_extract_live_result_records` 邏輯），僅保留 `狀態 == 已掛號` 的列（過濾 `已取消` 列）。
   - 完整保留既有 `table.reservation-table` 6 欄格式向後相容性。
2. **`_find_cancel_locator()` 支援以目標列內容定位「取消掛號」按鈕**：
   - 保留既有 `data-cancel-token`／`regKey`／`data-reg-key` 與 `total_reservations == 1` 邏輯。
   - 新增 fallback：在 `page` 中依目標列特徵（`visit_date` + `doctor_name` + `queue_number`（若有），且不含 `已取消`）定位該 `<tr>`，並在該 `<tr>` 內尋找 `selectors.cancel_action`（如「取消掛號」按鈕／連結）；若無法唯一鎖定（例如多筆無法區分）仍安全回傳 `None` 避免誤刪。
3. **`cancel()` 優先就地取消**：
   - 進入 `cancel()` 時先讀取當前頁面 HTML；若 `parse_reservations(current_html)` 找到匹配的 `已掛號` 紀錄且 `_find_cancel_locator()` 成功定位取消按鈕，直接處理 `dialog` 並點擊取消按鈕回傳 `parse_cancel_result(...)`，不導航 `qryRes.do` 也不重填驗證碼。
   - 若當前頁面無匹配紀錄或無取消按鈕，才回退原本導航 `qryRes.do` 流程。
4. **測試覆蓋**：以匿名化資料補齊 TDD 單元與 `_FakePage` 整合測試（涵蓋：實站 10 欄同含 `已取消`＋`已掛號`、`cancel()` 就地取消不跳轉 `qryRes.do`、無當前預約時回退 `qryRes.do`），並通過全套 `ruff`、`mypy`、`pytest`。

## 子問題（每條能被證偽）
1. **Q1（就地取消不跳轉 `qryRes.do`）**：當頁面已停留在含 `掛號紀錄查詢結果`（含「取消掛號」按鈕）之結果頁時，呼叫 `cancel()` 是否直接點擊目標列「取消掛號」並回傳取消結果，完全不呼叫 `goto(qryRes.do)` 或 `fill(pid)`？
   - *證偽標準*：`_FakePage` 記錄到前往 `qryRes.do` 或呼叫 `input[name="pid"]` 即證偽。
2. **Q2（10 欄表格解析與精準列定位）**：`掛號紀錄查詢結果` 同列歷史 `已取消`（`040` 周醫師）與目標 `已掛號`（`089` 陳醫師）時，`parse_reservations()` 是否只回傳 `已掛號` 列且 `_find_cancel_locator()` 精準點中該列「取消掛號」而非誤點「再次掛號」？
   - *證偽標準*：回傳 `已取消` 列、欄位錯位或點錯列即證偽。
3. **Q3（回退 `qryRes.do` 與既有測試相容）**：當當前頁面非結果頁（例如獨立呼叫取消或 FakeServer 流程）時，是否仍正常走 `qryRes.do` 流程，且全部既有測試維持通過？
   - *證偽標準*：既有 `test_browser.py`、`test_e2e_cli.py`、`test_qa_m3_acceptance.py` 任一失敗即證偽。
