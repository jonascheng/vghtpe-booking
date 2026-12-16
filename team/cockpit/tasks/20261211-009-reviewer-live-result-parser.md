status: draft

# 任務卡 20261211-009-reviewer-live-result-parser

- 交出人：team-lead
- 接手人：reviewer
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/brief.md
- 目標：對實站 `queryResultReturn.do` 掛號結果解析修正進行雙軸審查（Standards + Spec），將意見寫入 `review.md`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **只寫 `review.md`，嚴禁修改任何業務程式碼、測試、設定或正式文件**（回合後會執行 `-newer .reviewer-start` 越界檢查）。
- 請特別檢查（審查卡用）：
  1. `_strip_boilerplate`／側邊欄／頁尾注意事項排除邏輯是否安全，會不會誤刪真正的失敗原因訊息。
  2. `代碼：OK00`、非 `OK00` 錯誤代碼與 `病歷號：` 頁首標籤之失敗／成功優先序是否無誤（不會把失敗頁誤判成成功，也不會把成功頁誤判成 `PATIENT_NOT_FOUND`／`CLOSED_OR_LEAVE`）。
  3. 歷史 `已取消` 列與多筆 `已掛號` 列的目標比對邏輯（`target_visit_date`、`target_doctor_name`、`target_session`）與向後相容性。
  4. 測試資料是否全數匿名化，無任何真實病歷號、姓氏或個資。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/review.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/review.md」
