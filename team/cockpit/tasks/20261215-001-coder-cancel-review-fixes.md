status: draft

# 任務卡 20261215-001-coder-cancel-review-fixes

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/brief.md
- 目標：修正 `review.md` 的 1 項 `major` 安全邊界（#1 避免 `total_reservations == 1` 誤點側邊欄「查詢及取消掛號」）與 `minor` #2（`match_reservation` 選用 `queue_number`）、#3（`Makefile` 雙引號保護與延遲展開），逐條回覆 `review.md`「處理」欄，重跑全套驗證並更新 `evidence.md`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/review.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/Makefile`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - 採納並修正：
    - #1（major）：在 `_find_cancel_locator()` 中，當頁面已有 `<tr>` 列（`row_count > 0`）卻未於目標列內找到唯一取消按鈕時直接回傳 `None`，不可落入整頁 `page.locator(cancel_action)` 以防誤點側邊欄連結；並補齊含 `<nav><a href="qryRes.do">查詢及取消掛號</a></nav>`＋無按鈕單列之單元／整合測試。
    - #2（minor）：為 `match_reservation()` 增加選用 `queue_number: str | None = None` 提示（相容原呼叫簽章），並由 `browser.py` `cancel()` 傳入 `booking_result.queue_number`（若有）。
    - #3（minor）：`Makefile` 將 `ENV_FLAG` 加上雙引號 `--env-file "$(ENV_FILE)"`，`CAFFEINATE`／`RUN_PREFIX` 改用 `=` 延遲展開並以 `make -n dry-run ENV_FILE="my env/.env"` 驗證。
  - #4（minor）：可視範圍精簡處理或於 `review.md` 填寫「不採納＋維持模組內聚理由」。
  - 全部測試資料嚴禁包含真實個資；修正後重跑 `uv run ruff check src tests`、`uv run mypy`、`uv run pytest -v` 並更新 `evidence.md`。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/evidence.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/evidence.md」
