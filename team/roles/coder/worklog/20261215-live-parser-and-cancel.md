status: draft

# coder worklog — 20261215-live-parser-and-cancel

## 學到什麼
1. **實站 `queryResultReturn.do` 結構與就地取消閉環**：北榮實站送出 `regResultRuturn.do` 後會導向 `queryResultReturn.do`，頁面包含左側導覽列（含「醫師請假公告」、「查詢及取消掛號」）、頁首 `病歷號：****0000` 與 `代碼：OK00`、`掛號紀錄查詢結果` 10 欄表格（同時列有 `已取消` 歷史列與 `已掛號` 目標列），以及頁尾「一般門診預約掛號結果及注意事項」（含「暫停預約掛號權限」）。將 `parse_booking_result()`、`parse_reservations()` 共用表頭對齊解析與目標列提示（`target_visit_date`/`target_doctor_name`/`target_session`/`queue_number`），並讓 `cancel()` 優先於當前頁面就地取消，成功消除跳轉 `qryRes.do` 等 `input[name="pid"]` 逾時 30 秒問題（`src/vghtpe_booking/parser.py:540-845`、`src/vghtpe_booking/browser.py:524-805`）。
2. **由內而外（`reversed`）拆解樣板節點才不會誤刪共用容器**：先移除獨立導覽葉節點（`<a>`/`<li>`），再以 `reversed(...)` 由內而外移除無主內容標記的側邊欄／注意事項區塊，才能在「沒有 `代碼：`／`掛號失敗` 字眼、但外層 `<div>` 同時包住導覽清單與失敗訊息」時保留真實失敗原因（`src/vghtpe_booking/parser.py:490-523`）。
3. **錯誤規則不可使用中性欄位名詞裸字**：`_FAILURE_RULES` 原本包含 `"病歷"`、`"身分證"`、`"生日"` 裸字，遇實站頁首 `病歷號：****0000` 搭配 `代碼：E999` 會把 `UNKNOWN_ERROR` 誤判成 `PATIENT_NOT_FOUND`；改為明確錯誤片語（如 `查無`、`資料錯誤`、`病歷錯誤`、`病歷不符`）後徹底消除誤判（`src/vghtpe_booking/parser.py:82-98`）。

## 踩到什麼坑
1. **整頁 fallback `cancel_action` 命中側邊欄連結**：`VghtpeSelectors.cancel_action` 含 `a:has-text("取消")`，會匹配左側導覽列 `<a href="qryRes.do">查詢及取消掛號</a>`。當頁面存在 `<tr>` 表格（`row_count > 0`）卻找不到可點取消按鈕（如已逾取消期限）且 `total_reservations == 1` 時，若再落入整頁 `page.locator(cancel_action)` 會誤點側邊欄連結；修正為 `row_count > 0` 且未在目標 `<tr>` 找到唯一按鈕時直接回傳 `None`，僅於無 `<tr>` 的單元樁保留整頁 fallback，並升級 `_FakePage._refresh_selectors()` 自動計算含 `<a>` 的 `cancel_action`（`src/vghtpe_booking/browser.py:544-586`、`tests/test_browser.py:180-191`）。
2. **測試雙身未同步瀏覽器 DOM 行為會漏抓整頁選擇器誤觸**：初版 `_FakePage` 僅對特定 `data-cancel-token` 計數，未對 `<a href="qryRes.do">查詢及取消掛號</a>` 計數，使 `total_reservations == 1` 誤觸側邊欄的缺陷直到審查輪才被揪出；`_FakePage` 應忠實反映 `VghtpeSelectors` 對真實 DOM 的匹配行為。
3. **`token` 存在時的 mock 隔離細節**：既有 `test_cancel_targets_exact_row_without_falling_back_to_first_on_multiple_rows` 透過 `cancel_token` 存在但 `selector_counts` 未設該 token 來模擬「無法定位按鈕」，若 `token` 非空仍進 `<tr>` 文字搜尋會讓該 mock 案例失敗；保留 `if not token:` 分支走 `<tr>` 特徵定位可兼顧實站無 token 表格與既有 token 測試（`src/vghtpe_booking/browser.py:532-580`）。

- 臨時崗轉記：無

## 建議改哪條手冊（只寫建議，改前先給老闆看）
- `team/knowledge/vghtpe-booking-domain.md:3`（HITL／DOM 解析實務備忘）：目前僅記錄 `home.do`、`sectList.do`、`opdTimetable.do`、`regResultRuturn.do` 與 `qryRes.do` → 建議補充「`regResultRuturn.do` 送出成功後實站會導向 `queryResultReturn.do`（含 `代碼：OK00`、頁首 `病歷號：`、10 欄 `掛號紀錄查詢結果`、左側 `醫師請假公告`/`查詢及取消掛號` 選單與頁尾 `一般門診預約掛號結果及注意事項`），取消可優先於當前頁面就地點擊該列 `取消掛號`」，理由：記錄實站真實跳轉與頁框樣板特徵，避免後續維護人員僅依舊假站 `booking_success.html` 假設而重複踩坑。
