status: draft

# 任務卡 20261211-008-coder-live-result-parser

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/brief.md
- 目標：修正 `parse_booking_result()` 對北榮實站 `queryResultReturn.do` 成功頁誤判 `CLOSED_OR_LEAVE` 的問題，支援 `代碼：OK00` 與 `掛號紀錄查詢結果` 表格解析並排除側邊欄／注意事項樣板干擾，補齊 TDD 測試並通過全套驗證。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - 採 TDD 開發：先寫重現實站結構（含側邊選單「醫師請假公告」、`代碼：OK00`、`掛號紀錄查詢結果` 同時有「已取消」與「已掛號」列、頁尾「一般門診預約掛號結果及注意事項」）的失敗測試，再修正實作。
  - **嚴禁將使用者回報的真實病歷號、姓氏（如 `高**`）或真實個資寫入測試或程式碼**，測試一律使用虛構匿名資料（如 `王小明`、`****0000`）。
  - 不可破壞任何既有單元／整合／E2E 測試；完成後執行 `uv run ruff check src tests`、`uv run mypy`、`uv run pytest -v`。
  - 不可執行 `git push` 或 `gh pr create`。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/evidence.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/evidence.md」
