status: draft

# 任務卡 20261216-001-coder-readme-sync

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/brief.md
- 目標：依案卷與近期 commits 更新 `/Users/jonas/Git/personal/vghtpe-booking/README.md` 的 6 項文件同步內容，並寫出 `evidence.md`。
- 材料：
  - /Users/jonas/Git/personal/vghtpe-booking/README.md
  - /Users/jonas/Git/personal/vghtpe-booking/Makefile
  - /Users/jonas/Git/personal/vghtpe-booking/.env.example
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/vghtpe_config.py
  - /Users/jonas/Git/personal/vghtpe-booking/docs/adr/0001-captcha-assist-human-submit.md
- 規矩：遵守 /Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md；本卡額外限制：
  1. **僅可修改 `/Users/jonas/Git/personal/vghtpe-booking/README.md`**（與本卡 `evidence.md`）。嚴禁修改 `.env.example`、`Makefile`、`src/`、`tests/` 或任何其他檔案。
  2. 嚴禁執行 `git commit`、`git push` 或 `gh pr` 操作。
  3. 需涵蓋以下 6 項更新（用字精準、維持繁體中文風格與現有 ADR / 安全邊界敘述）：
     - (1) 於「安裝與啟動」與「開發與測試」補充 `Makefile` 用法：`make` / `make help`（顯示可用指令）、`make dry-run`、`make run`（註明 macOS 會自動加 `caffeinate -i` 防休眠）、`make test`、`make lint`，以及 `ENV_FILE=<路徑>` 範例（如 `make dry-run ENV_FILE=.env.mom`）。
     - (2) 更新核心特色取消掛號敘述（第 9 行附近）：掛號成功後若使用者輸入 `取消` / `cancel` / `y` / `yes`，優先於掛號結果頁（`queryResultReturn.do`）就地取消，無法就地定位時才退回開啟 `qryRes.do` 協助取消（見 `browser.py`）。
     - (3) 更新核心特色（第 7、10 行附近）與專案結構說明：補充中文可讀倒數格式（例：`1 小時 28 分 17 秒`）及待機／掛號期間即時 `Ctrl+C` 中斷支援（含 Kitty CSI-u 協定與注音輸入法情境，見 `console.py`、`cli.py`）。
     - (4) 將第 21 行本機寫死路徑 `cd /Users/jonas/Git/personal/vghtpe-booking` 改為通用相對路徑（例：`cd vghtpe-booking`）。
     - (5) 將「開發與測試」檢查指令對齊 `Makefile`：`uv run ruff check src tests` 與 `uv run mypy`（並並列 `make test` / `make lint`）。
     - (6) 更新「專案結構」樹狀圖：補列根目錄 `Makefile`、於 `vghtpe_config.py` 補記 `.env` 載入、於 `console.py` 補記倒數格式化與 TTY 中斷監聽（注意現有檔案清單不含不存在檔案）。
  4. `evidence.md` 首行必須為 `status: draft`，記錄修改摘要、`git diff --stat` 與基本驗證結果（如 `make help`、`uv run ruff check src tests`、`uv run mypy`）。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/evidence.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/evidence.md」
