status: draft

# 任務卡 20261208-009-coder-m2-review-fixes

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking
- 目標：針對 `review.md` Milestone 2 第 1 輪審查意見（M2-1 至 M2-11，含 6 項 major、5 項 minor）以 TDD 逐條修正程式碼與測試、填寫 `review.md` 每一條的「處理」欄，並更新 `evidence.md` 與 `work/m2-test.log`。
- 材料：
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/review.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/
  - /Users/jonas/Git/personal/vghtpe-booking/tests/
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **全部 6 項 `major`（M2-1 至 M2-6）必採納並先補失敗測試再修正（TDD）**：
    - M2-1：`parse_booking_result`、`parse_cancel_result` 與 `browser.py` 所有 `mask_sensitive_text()` 呼叫皆傳入 `request` 對應之完整 `secrets`（涵蓋身分證、生日所有變體、網路掛號密碼）。
    - M2-2：捕捉 Playwright `TimeoutError`（`playwright.sync_api.TimeoutError` 或名稱／繼承判斷）歸類為 `FailureReason.TIMEOUT`，以及 `TargetClosedError` 歸類為 `FailureReason.USER_ABORTED`。
    - M2-3：HITL 輪詢（Cloudflare／CAPTCHA）對頁面跳轉瞬間之暫態 `navigating` / `Execution context was destroyed` 例外採安全重試，不中斷 HITL。
    - M2-4：`cancel()` 精準依 `cancel_token` 對應之按鈕、`input[name="regKey"]` 所在列或 `tr[data-reg-key]` 所在列點擊取消，多筆預約時**絕不**退回盲點全頁 `.first` 按鈕（若無法精準定位則回報明確失敗）。
    - M2-5：`parse_booking_result` 與 `parse_cancel_result` 先檢查明確失敗關鍵字（含「驗證碼錯誤」「額滿」「已逾」「停權」「重複掛號」「查無」等），防止「您的掛號因驗證碼錯誤…」誤判為成功。
    - M2-6：`parse_reservations` 若存在 `table.reservation-table` 則只掃該表（避免外層版面 table 重複），並支援不含 `<tbody>` 的表格列。
  - **建議全數採納 `minor`（M2-7 至 M2-11）**：資源釋放清理（`_default_browser_launcher` / `_ensure_page`）、`_throttle()` 後 `_check_aborted()`、`prewarm()` 例外處理與 `_book_done` 條件、dialog listener 清理、正數／有限數檢核、內部 `<caption>` 與畸形 `regKey` 防護、`match_reservation` 精準醫師優先、清理未用參數／統整或註記 `FailureReason`、補齊錯誤路徑測試與校正 `evidence.md` 行號。若有任一不採納須詳寫技術理由。
  - 填寫 `review.md` M2-1 至 M2-11 所有「處理」欄，重跑全套 `pytest -v`（含 Fake Server 與真實 Chrome 整合測試）、`ruff check .`、`mypy src`，更新 `work/m2-test.log` 與 `evidence.md`。
  - 嚴禁加入任何驗證碼破解／繞過碼或修改正式文件。完成後回報 `team-lead` 安排第 2 輪複查。
- 產出位置：
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/review.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m2-test.log
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/review.md」
