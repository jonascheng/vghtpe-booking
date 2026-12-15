status: draft

# 任務卡 20261215-002-qa-live-cancel-in-place

- 交出人：team-lead
- 接手人：qa
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/brief.md
- 目標：對就地取消、10 欄 `parse_reservations` 修正、R1 審查修正（防誤點側邊欄、`queue_number` 提示）及 `Makefile` 執行獨立驗收與全套回歸測試，將實測結果寫入 `qa-report.md`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/review.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/Makefile`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - 獨立執行 `uv run ruff check src tests`、`uv run mypy`、`uv run pytest -v`（於允許 `127.0.0.1` 迴環連線環境）與 `make help`、`make -n dry-run ENV_FILE="my env/.env"`、`make -n run`。
  - 驗證全部 443 項測試通過，並確認無任何真實個資進入程式碼與測試。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/qa-report.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/qa-report.md」
