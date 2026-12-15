status: draft

# 證據表

依任務卡 `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261216-001-coder-readme-sync.md` 與 `brief.md:26`（老闆已於 `2026-12-16 07:29` 核准閘門 3）同步 `/Users/jonas/Git/personal/vghtpe-booking/README.md`，未更動 `.env.example`、`Makefile`、`src/`、`tests/` 或執行任何 `git commit` / `git push` / `gh pr` 操作。

| # | 結論 | 證據 | provenance | 信心（高／中／低） |
| --- | --- | --- | --- | --- |
| 1 | `安裝與啟動` 補齊 `Makefile` 用法（`make` / `make help`、`make dry-run`、`make run` 含 macOS `caffeinate -i`、`make test`、`make lint` 與 `ENV_FILE=<路徑>` 範例） | 與 `Makefile:4-25` 目標及變數完全一致，且 `make help`、`make -n dry-run ENV_FILE=.env.mom`（輸出 `uv run vghtpe-booking --dry-run --env-file ".env.mom"`）、`make -n run`（輸出 `/usr/bin/caffeinate -i uv run vghtpe-booking`）皆驗證通過 | `README.md:25-39`、`Makefile:4-25`、`make help && make -n dry-run ENV_FILE=.env.mom && make -n run` | 高 |
| 2 | `結果通知與回覆取消閉環` 已更新為優先原位取消，無法定位時才回退 `qryRes.do` | 說明輸入 `取消` / `cancel` / `y` / `yes` 後優先於 `queryResultReturn.do` 原位定位並點選取消掛號，僅無法原位定位時回退至 `qryRes.do`，與 `browser.py:718-800` 實作一致 | `README.md:9`、`src/vghtpe_booking/browser.py:718-800` | 高 |
| 3 | `核心特色` 與 `cli.py`/`console.py` 說明已補齊中文可讀倒數格式與等待／掛號期間 `Ctrl+C` 即時中斷（含 Kitty CSI-u 與注音輸入法） | 補入「中文可讀格式（例如 `1 小時 28 分 17 秒`）」與 TTY 監聽支援 Kitty CSI-u 協定及注音輸入法狀態下的 `Ctrl+C` 即時中斷清理，與 `console.py`、`cli.py` 實作一致 | `README.md:7,10,124,131`、`src/vghtpe_booking/console.py:1-277`、`src/vghtpe_booking/cli.py:544-672` | 高 |
| 4 | 移除寫死個人本機絕對路徑，改為相對路徑 | 將 `cd /Users/jonas/Git/personal/vghtpe-booking` 改為 `cd vghtpe-booking` | `README.md:21` | 高 |
| 5 | `開發與測試` 指令已與 `Makefile` 對齊 | 列出 `make test`、`make lint` 與 `uv run pytest -v`、`uv run ruff check src tests`、`uv run mypy`；實跑 `UV_CACHE_DIR=/tmp/uv-cache make lint` 輸出 `All checks passed!` 與 `Success: no issues found in 13 source files` | `README.md:109-116`、`Makefile:20-25`、`UV_CACHE_DIR=/tmp/uv-cache make lint` | 高 |
| 6 | `專案結構` 樹狀圖補列根目錄 `Makefile` 並更新模組說明（僅列實際存在檔案） | 補列 `Makefile`（說明 `run` / `dry-run` 含 macOS `caffeinate -i`、`test`、`lint`）；更新 `vghtpe_config.py`（補 `.env` 載入與權限檢查）與 `console.py`（補中文倒數格式、TTY 即時中斷監聽）；既有 ADR 0001／HITL／Gemini 隱私邊界原文未動 | `README.md:8,118-135`、`src/vghtpe_booking/vghtpe_config.py:1-245` | 高 |
| 7 | 變更範圍嚴格限定於 `README.md` 與本案卷證據 | `git diff --stat -- README.md` 顯示 `README.md \| 58 +++++++++++++++++++++++++++++++++++++++-------------------`（`1 file changed, 39 insertions(+), 19 deletions(-)`）；`git status -s` 顯示 repo 追蹤檔僅 `M README.md` | `git diff --stat -- README.md`、`git status -s` | 高 |

## 重跑命令

```bash
make help
make -n dry-run ENV_FILE=.env.mom
make -n run
UV_CACHE_DIR=/tmp/uv-cache make lint
git diff --stat -- README.md
git status -s
```
