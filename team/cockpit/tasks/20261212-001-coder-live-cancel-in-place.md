status: draft

# 任務卡 20261212-001-coder-live-cancel-in-place

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/brief.md
- 目標：修正掛號成功後立即取消於 `qryRes.do` `input[name="pid"]` 逾時問題：支援 `parse_reservations()` 解析實站 10 欄表格、`_find_cancel_locator()` 依目標列定位「取消掛號」、以及 `cancel()` 優先於當前 `queryResultReturn.do` 頁面就地取消。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - 採 TDD 開發：先寫重現「10 欄 `掛號紀錄查詢結果` 解析」與「`cancel()` 於當前頁面就地取消不跳 `qryRes.do`」的失敗測試，再實作修正。
  - **嚴禁將真實病歷號、姓氏或個資寫入測試或程式碼**，一律使用匿名假資料。
  - 若當前頁面找不到可取消的目標紀錄，仍須保留回退至 `qryRes.do` 的既有流程，確保全部既有 E2E／FakeServer 測試通過。
  - 完成後執行 `uv run ruff check src tests`、`uv run mypy`、`uv run pytest -v`，並將實測結果寫入 `evidence.md`。
  - 不可執行 `git push` 或 `gh pr create`。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/evidence.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/evidence.md」
