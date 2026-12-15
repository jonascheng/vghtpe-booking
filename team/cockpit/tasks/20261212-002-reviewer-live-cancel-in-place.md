status: draft

# 任務卡 20261212-002-reviewer-live-cancel-in-place

- 交出人：team-lead
- 接手人：reviewer
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/brief.md
- 目標：對就地取消、10 欄 `parse_reservations` 修正與新增 `Makefile` 進行雙軸審查（Standards + Spec），將意見寫入 `review.md`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/Makefile`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **只寫 `review.md`，嚴禁修改任何業務程式碼、測試、設定或正式文件**（回合後會執行 `-newer .reviewer-start` 越界檢查）。
- 請特別檢查（審查卡用）：
  1. `parse_reservations()` 在 10 欄實站表格下是否確實過濾 `已取消` 列並保留 `已掛號` 列，且不破壞舊版 6 欄 `reservation-table` 相容性。
  2. `_find_cancel_locator()` 依目標列特徵定位取消按鈕時，會不會因巢狀 `<tr>`、多筆同名醫師／同日預約、或 `再次掛號` 按鈕而誤點，且多筆模糊時是否安全回傳 `None`。
  3. `cancel()` 就地取消與回退 `qryRes.do` 的邊界：若當前頁面有 `已掛號` 但 `booking_result` 與 `request` 目標不符、或就地取消按鈕找不到時是否正確回退。
  4. 測試資料全數匿名化，無任何真實個資。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/review.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/review.md」
