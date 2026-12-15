status: draft

# 交付報告 20261216-readme-sync：依近期 commit 同步 README.md

- **分支**：`feat/captcha-assist`
- **案卷**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/brief.md`
- **執行角色**：`coder`
- **日期**：2026-12-16

## 1. 閘門核准紀錄

- **閘門 3（正式文件修改）**：老闆於 `2026-12-16 07:29` 核准，原話：「`核准`」（`brief.md:26`）。
- **閘門 2（commit 與 push）**：老闆於 `2026-12-16 07:42` 核准，原話：「`核准 commit 並 push`」（`brief.md:27`、`20261216-004-coder-commit-and-push.md:19`）。

## 2. Commit 1（正式文件同步）

- **Commit SHA**：`c2e148de45e68923ea061c14106ec732459aabc7`（短碼 `c2e148d`）
- **Commit 訊息**：`docs: sync README.md with Makefile, in-place cancel, and Ctrl+C updates`
- **變更統計**：`README.md | 58 +++++++++++++++++++++++++++++++++++++++-------------------`（`1 file changed, 39 insertions(+), 19 deletions(-)`）
- **同步內容摘要**：
  1. 補齊 `Makefile` 用法（`make` / `make help`、`make dry-run`、`make run` 含 macOS `caffeinate -i`、`make test`、`make lint` 與 `ENV_FILE=.env.mom` 範例）。
  2. 更新「結果通知與回覆取消閉環」，說明優先於掛號結果頁（`queryResultReturn.do`）原位定位並點選取消，無法原位定位時才回退 `qryRes.do`。
  3. 補齊中文可讀倒數格式（例：`1 小時 28 分 17 秒`）及等待／掛號期間 `Ctrl+C` 即時中斷（含 Kitty CSI-u 與注音輸入法）說明。
  4. 將 `cd /Users/jonas/Git/personal/vghtpe-booking` 改為 `cd vghtpe-booking`。
  5. 將「開發與測試」檢查指令對齊 `Makefile`（`make test`、`make lint`、`uv run pytest -v`、`uv run ruff check src tests`、`uv run mypy`）。
  6. 更新「專案結構」，補列根目錄 `Makefile`，並更新 `cli.py`、`vghtpe_config.py`、`console.py` 職責描述。

## 3. 案卷驗證摘要

- **`work/evidence.md`**：記錄 `README.md` 6 項修改與 `Makefile` / `browser.py` / `console.py` / `cli.py` / `vghtpe_config.py` 對照證據，並實測 `make help`、`make -n dry-run ENV_FILE=.env.mom`、`make -n run`、`UV_CACHE_DIR=/tmp/uv-cache make lint` 皆通過。
- **`work/review.md`**：`reviewer` 輪次 `1 / 2` 結論為**無 blocker、無 major**（3 項 `minor` 文字／紀錄建議，`brief.md` 6 項變更與程式事實 100% 一致，無範圍外改動）。
- **`work/qa-report.md`**：`qa` 驗收結論為 **PASS**（`make help` / `make -n`、`uv run ruff check src tests`、`uv run mypy`、`vghtpe-booking --help`、14 個環境變數與 9 個 CLI 旗標交叉比對、相對路徑與無個資稽核全數通過，`src/vghtpe_booking/*.py` 維持 13 支模組）。

## 4. Commit 2（團隊案卷歸檔）與 Push 目標

Commit 2（訊息：`docs(team): archive readme-sync case`）僅納入以下 9 支檔案（排除 `.reviewer-start`、`.env*`、`*.log`）：

- `team/cockpit/questions/20261216-readme-sync/brief.md`
- `team/cockpit/questions/20261216-readme-sync/report.md`
- `team/cockpit/questions/20261216-readme-sync/work/evidence.md`
- `team/cockpit/questions/20261216-readme-sync/work/review.md`
- `team/cockpit/questions/20261216-readme-sync/work/qa-report.md`
- `team/cockpit/tasks/20261216-001-coder-readme-sync.md`
- `team/cockpit/tasks/20261216-002-reviewer-readme-sync.md`
- `team/cockpit/tasks/20261216-003-qa-readme-sync.md`
- `team/cockpit/tasks/20261216-004-coder-commit-and-push.md`

**Push 目標**：`git push origin feat/captcha-assist`（不執行 `gh pr merge`）。
