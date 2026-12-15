status: draft

# 任務卡 20261216-003-qa-readme-sync

- 交出人：team-lead
- 接手人：qa
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/brief.md
- 目標：獨立驗證 `/Users/jonas/Git/personal/vghtpe-booking/README.md` 中所有文件化指令、環境變數、CLI 旗標與跨檔案變更範圍皆正確可執行且無個資洩漏。
- 材料：
  - /Users/jonas/Git/personal/vghtpe-booking/README.md
  - /Users/jonas/Git/personal/vghtpe-booking/Makefile
  - /Users/jonas/Git/personal/vghtpe-booking/.env.example
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/review.md
- 規矩：遵守 /Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md；不可修改 `README.md`、業務碼或測試檔。
- 驗收項目：
  1. 實跑 `make help`、`uv run ruff check src tests`、`uv run mypy`（以及 `make -n dry-run ENV_FILE=.env.mom`、`make -n run`），確認指令與 `README.md` 記載完全一致且全數通過。
  2. 以指令交叉核對 `README.md` 所列 14 個環境變數與 9 個 CLI 旗標（含預設值與互斥條件）是否與 `.env.example` 及 `cli.py`（`uv run vghtpe-booking --help`）一致。
  3. 檢查 `git diff --stat` 僅更動 `README.md`，`README.md` 無個人本機絕對路徑或真實個資（`grep` 檢查），且 `src/vghtpe_booking/*.py` 模組數仍為 13。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/qa-report.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/qa-report.md」
