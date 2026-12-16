status: draft

# 案卷 20261216-readme-sync：依近期 commit 同步 README.md

## 目標
根據近期功能 commits（`926f136`、`d92aa9c`、`9e575e4`、`ecd5df2`）更新 `/Users/jonas/Git/personal/vghtpe-booking/README.md`，使文件與現行程式及 `Makefile` 行為一致；`.env.example` 經比對已與程式完全同步，維持不變。

## 範圍與變更項目
僅修改 `/Users/jonas/Git/personal/vghtpe-booking/README.md`（不改 `.env.example`、`src/`、`tests/`）：
1. 補充 `Makefile` 用法（`make` / `make help`、`make dry-run`、`make run` 並說明 macOS 自動加上 `caffeinate -i` 防休眠、`make test`、`make lint` 與 `ENV_FILE=<路徑>` 範例）。
2. 更新第 9 行取消掛號流程描述：優先於掛號結果頁（`queryResultReturn.do`）就地取消，無法就地定位時才退回開啟 `qryRes.do`（對應 `src/vghtpe_booking/browser.py:747-766`）。
3. 更新第 7、10、111 行相關說明，補充中文可讀倒數格式（例：`1 小時 28 分 17 秒`）及排程待機／掛號期間即時 `Ctrl+C` 中斷支援（含終端機 Kitty CSI-u／注音輸入法情境，`src/vghtpe_booking/console.py`、`src/vghtpe_booking/cli.py`）。
4. 將第 21 行寫死的本機絕對路徑 `cd /Users/jonas/Git/personal/vghtpe-booking` 改為通用相對路徑（例：`cd vghtpe-booking`）。
5. 統一「開發與測試」節檢查指令為與 `Makefile` 一致的 `uv run ruff check src tests` 與 `uv run mypy`（並並列 `make test` / `make lint`）。
6. 更新「專案結構」節：補列 `Makefile`、`vghtpe_config.py`（補記 `.env` 載入）與 `console.py`（補記倒數格式化／TTY 中斷監聽）。

## 推翻條件
- 若發現 `.env.example` 存在未反映於程式碼的環境變數或說明錯誤，則退回 `team-lead` 重新請示閘門。
- 若文件描述與現行程式碼行為不一致，優先確認實際程式碼行為；不可擅改業務程式碼。

## 資料源與預估成本
- 資料源：`README.md`、`.env.example`、`Makefile`、`src/vghtpe_booking/{browser,cli,console,vghtpe_config}.py`、`docs/adr/0001-captcha-assist-human-submit.md`。
- 成本：僅文件修改、審查與命令驗證，無新增外部相依。

## 閘門記錄
- **閘門 3（正式文件修改）**：老闆於 `2026-12-16 07:29` 核准，原話：「`核准`」。
- **閘門 2（commit 與 push）**：老闆於 `2026-12-16 07:42` 核准，原話：「`核准 commit 並 push`」。
