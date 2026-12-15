status: draft

# 分支提交與 QA 驗收報告 — `.env` 設定、實站結果解析與就地取消

- **對應案卷**：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/brief.md`
- **PR 連結（若已發布）**：https://github.com/jonascheng/vghtpe-booking/pull/1 （`feat/captcha-assist` → `main`，不合併）
- **閘門 2 核准紀錄**：
  - 老闆於 `2026-12-12T11:39:43+08:00` 指示「`commit local changes and push`」。
  - 老闆於 `2026-12-15T07:43:40+08:00` 審閱方案 1 後回覆「`per rec`」。
  - 老闆於 `2026-12-15T08:04:04+08:00` 指示「`open pr`」。

## 變更摘要

```text
feat/captcha-assist (base: 448437f, pushed to origin/feat/captcha-assist)
├── 926f136 feat: support .env auto-loading and booking field prefill
├── d92aa9c fix: parse live queryResultReturn.do results and cancel in place
├── 9e575e4 chore: add Makefile for dry-run, run, test, and lint
└── f294495 docs(team): archive env-config, live parser, and in-place cancel cases
```

1. **`.env` 自動載入與欄位預填（`926f136`）**：內建輕量單行 `.env` 解析與 POSIX 權限檢查（`chmod 600` 警告）、`CLI > os.environ > .env > 程式預設值` 優先序、`--env-file` / `--no-env` 互斥旗標、7 個掛號欄位部分／全部預填與 `VGHTPE_WEB_PASSWORD=` 空密碼語意、fail-fast 不洩漏個資驗證、遮罩摘要輸出，並更新 `.env.example`、`.gitignore`（`!.env.example`）、`README.md` 與 ADR 0001。
2. **實站 `queryResultReturn.do` 解析與就地取消（`d92aa9c`）**：由內而外排除側邊欄（含「醫師請假公告」「查詢及取消掛號」）與頁尾「一般門診預約掛號結果及注意事項」，支援 `代碼：OK00` 與 10 欄 `掛號紀錄查詢結果` 表頭對齊、過濾 `已取消` 列並以目標列提示（含 `queue_number`）抽出／定位目標「取消掛號」按鈕；`cancel()` 優先就地取消（不跳轉 `qryRes.do`），無目標時安全回退 `qryRes.do` 流程。
3. **開發與執行捷徑（`9e575e4`）**：新增 `Makefile`（`help`、`dry-run`、`run`、`test`、`lint`，含 `"$(ENV_FILE)"` 雙引號保護與延遲展開、macOS `caffeinate -i`）。
4. **團隊案卷歸檔（`f294495`）**：收錄三份案卷之 `brief.md`、`evidence.md`、`review.md`、`qa-report.md`、初版 `report.md`、任務卡與各角色 worklog（不含 `.env`、`.reviewer-start` 與 `*.log`），已推播至 `origin/feat/captcha-assist`（`448437f..f294495`）並建立 PR #1。

### Merge Danger
- **Door:** Two-way（已發布未合併之 PR #1，可安全修改或關閉／`git revert`）。
- **Blast Radius:** Low（既有掛號／驗證碼／`FakeVghtpeServer` 與 `qryRes.do` 回退流程全數保留並經回歸驗證）。

## 關聯證據（對照 `evidence.md` 與 `git diff --stat`）

- **`926f136`（`9 files changed, 1161 insertions(+), 88 deletions(-)`）**：`.env.example`、`.gitignore`、`README.md`、`docs/adr/0001-captcha-assist-human-submit.md`、`src/vghtpe_booking/cli.py`、`src/vghtpe_booking/console.py`、`src/vghtpe_booking/vghtpe_config.py`、`tests/test_cli.py`、`tests/test_env_config.py`。詳見 [20261211-env-config/work/evidence.md](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/evidence.md)。
- **`d92aa9c`（`4 files changed, 1194 insertions(+), 77 deletions(-)`）**：`src/vghtpe_booking/browser.py`、`src/vghtpe_booking/parser.py`、`tests/test_browser.py`、`tests/test_parser.py`。詳見 [20261211-live-result-parser/work/evidence.md](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/evidence.md) 與 [20261212-live-cancel-in-place/work/evidence.md](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/evidence.md)。
- **`9e575e4`（`1 file changed, 25 insertions(+)`）**：`Makefile`。

## 測試與 QA 驗收結果

- **三份案卷 QA 獨立驗收皆為 PASS**：
  - [20261211-env-config/work/qa-report.md](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/qa-report.md)：`ruff`／`mypy`／子行程冒煙測試／`428 passed in 143.68s`。
  - [20261211-live-result-parser/work/qa-report.md](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/qa-report.md)：R1 審查修正後 `ruff`／`mypy`／`436 passed in 141.90s`。
  - [20261212-live-cancel-in-place/work/qa-report.md](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/qa-report.md)：R1 審查修正後 `ruff`／`mypy`／`Makefile` 指令驗證／**`443 passed in 144.58s`**（`coder` 本機最後一次重跑亦為 `443 passed in 148.93s`）。
- **本機驗證 log 路徑（未入版控）**：
  - `team/cockpit/questions/20261211-env-config/work/qa-test.log`
  - `team/cockpit/questions/20261211-live-result-parser/work/qa-test.log`
  - `team/cockpit/questions/20261212-live-cancel-in-place/work/qa-test.log`
- **重跑命令**：

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
make help && make -n dry-run ENV_FILE="my env/.env" && make -n run
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v
```
