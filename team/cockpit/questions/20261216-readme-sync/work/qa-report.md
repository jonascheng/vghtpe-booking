status: draft

# QA 驗收報告 — `README.md` 文件同步驗證

- **案卷**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/brief.md`
- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261216-003-qa-readme-sync.md`
- **執行角色**：`qa`
- **執行時間**：2026-12-16
- **驗收結論**：**PASS**（`README.md` 所列 `Makefile` 指令、檢查命令、14 個環境變數、9 個 CLI 旗標與專案結構皆與現行程式碼一致；無本機絕對路徑或真實個資；變更範圍僅限 `README.md`，`src/vghtpe_booking/*.py` 維持 13 支模組）。

---

## 1. 獨立執行結果總覽

| 驗收項目 | 命令 | 實測結果 | Provenance |
| --- | --- | --- | --- |
| `Makefile` 說明與乾跑目標 | `make help`、`make -n dry-run ENV_FILE=.env.mom`、`make -n run`、`make -n dry-run`、`make -n test`、`make -n lint` | `make help` 顯示 `help`/`dry-run`/`run`/`test`/`lint`；`make -n dry-run ENV_FILE=.env.mom` 輸出 `uv run vghtpe-booking --dry-run --env-file ".env.mom"`；`make -n run` 輸出 `/usr/bin/caffeinate -i uv run vghtpe-booking`；`test`／`lint` 與 `README.md:110-115` 完全一致 | `Makefile:1-25`、`README.md:25-39,109-116` |
| Ruff 靜態檢查 | `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests` | `All checks passed!`（exit 0） | 獨立實測輸出 |
| Mypy 型別檢查 | `UV_CACHE_DIR=/tmp/uv-cache uv run mypy` | `Success: no issues found in 13 source files`（exit 0） | 獨立實測輸出 |
| CLI `--help` 檢查 | `UV_CACHE_DIR=/tmp/uv-cache uv run vghtpe-booking --help` | 正常印出所有 9 個 CLI 旗標與說明（exit 0） | `src/vghtpe_booking/cli.py:265-332` |
| 14 個環境變數與 9 個 CLI 旗標交叉比對 | `UV_CACHE_DIR=/tmp/uv-cache uv run python -c ...` | `ENV_COUNT: 14 MATCH_EXAMPLE_AND_CODE: True`；`CLI_FLAGS_COUNT: 9 MATCH_PARSER: True`；`TREE_FILES_VERIFIED: 12 Makefile+py` | `README.md:74,95-103,121-135`、`.env.example:13-57`、`src/vghtpe_booking/cli.py:129-145,270-331,419-482`、`src/vghtpe_booking/captcha_assist.py:46` |
| 變更範圍與模組數量檢查 | `git diff --stat`、`git status --short -- README.md Makefile .env.example src tests`、`ls -1 src/vghtpe_booking/*.py \| wc -l` | Tracked 變更僅 `README.md`（`1 file changed, 39 insertions(+), 19 deletions(-)`）；`src/vghtpe_booking/*.py` 維持 `13` 支 | 獨立實測輸出 |
| 本機絕對路徑與個資稽核 | `grep -rnE '/Users/\|/home/\|C:\\\\' README.md` 與全文目視檢查 | `NO_ABS_PATH_MATCH`（exit 0）；`README.md:21` 已改為 `cd vghtpe-booking`；僅含通用範例（`1990-05-20`、`79/05/20`、`ENV_FILE=.env.mom`、`你的金鑰`、`1 小時 28 分 17 秒`），無任何真實個資或金鑰 | `README.md:1-135` |

---

## 2. 規格與跨檔細節核對明細

1. **`Makefile` 與開發測試指令（`README.md:25-39,109-116`）**：
   - `make` / `make help`、`make dry-run`、`make run`（macOS 自動加 `/usr/bin/caffeinate -i`）、`make test`、`make lint` 與 `ENV_FILE=.env.mom` 範例皆已於實機執行確認，與 `Makefile:1-25` 完全一致。
   - 直接命令 `uv run pytest -v`、`uv run ruff check src tests`、`uv run mypy` 與 `Makefile:20-25` 完全一致。
2. **14 個環境變數一致對照（`README.md:74` vs `.env.example:13-57` vs 程式碼）**：
   - 7 個掛號欄位：`VGHTPE_NATIONAL_ID`、`VGHTPE_BIRTH_DATE`、`VGHTPE_DEPARTMENT`、`VGHTPE_VISIT_DATE`、`VGHTPE_DOCTOR_NAME`、`VGHTPE_SESSION`、`VGHTPE_WEB_PASSWORD`（`cli.py:129-145`）。
   - 7 個執行與模型參數：`VGHTPE_PREWARM_SECONDS`、`VGHTPE_BROWSER_CHANNEL`、`VGHTPE_BASE_URL`、`VGHTPE_OPEN_RETRY_ATTEMPTS`、`VGHTPE_OPEN_RETRY_INTERVAL`、`GEMINI_MODEL`（`cli.py:419-482`）、`GEMINI_API_KEY`（`captcha_assist.py:46`）。
   - 經 Python 集合比對三方完全一致（`14 == 14`，零差異）。
3. **9 個 CLI 旗標與預設值／互斥條件對照（`README.md:95-103` vs `cli.py:270-332,419-489`）**：
   - `--prewarm-seconds`（`180.0`，`cli.py:424` / `DEFAULT_PREWARM_SECONDS`）
   - `--base-url`（`https://www6.vghtpe.gov.tw/reg`，`cli.py:451` / `DEFAULT_VGHTPE_BASE_URL`）
   - `--browser-channel`（`chrome`，`cli.py:460`）
   - `--headless`（`False`，`cli.py:295`）
   - `--open-retry-attempts`（`3`，`cli.py:433`）
   - `--open-retry-interval`（`1.5`，須 `>= 1.2`，`cli.py:442`）
   - `--dry-run`（`False`，`cli.py:315`）
   - `--env-file`（`None`，與 `--no-env` 互斥，`cli.py:319-325`）
   - `--no-env`（`False`，與 `--env-file` 互斥，`cli.py:319,326-331`）
   - 經 `_build_arg_parser()` 集合比對與 `--help` 輸出完全一致（`9 == 9`，零差異）。
4. **近期功能說明與專案結構一致性（`README.md:7-10,118-135`）**：
   - 中文倒數格式範例（`1 小時 28 分 17 秒`）、結果頁 `queryResultReturn.do` 原位取消優先並於無法定位時回退 `qryRes.do`、以及等待／掛號期間 `Ctrl+C` 即時中斷（含 Kitty CSI-u 與注音輸入法）均與 `console.py`、`browser.py`、`orchestrator.py`、`cli.py` 一致。
   - `README.md:121-135` 所列 `Makefile` 與 12 支 `src/vghtpe_booking/*.py` 檔案全部存在（含 `__init__.py` 共 `13` 支模組）。

---

## 3. 重跑命令

```bash
make help
make -n dry-run ENV_FILE=.env.mom
make -n run
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
UV_CACHE_DIR=/tmp/uv-cache uv run vghtpe-booking --help
git diff --stat
ls -1 src/vghtpe_booking/*.py | wc -l
```
