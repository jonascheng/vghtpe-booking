status: draft

# 任務卡 20261215-006-coder-commit-and-push

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/brief.md
- 閘門 2 核准紀錄：
  - 老闆於 `2026-12-12T11:39:43+08:00` 指示「`commit local changes and push`」。
  - 老闆於 `2026-12-15T07:43:40+08:00` 審閱方案 1（「補跑審查與 QA → 收尾 worklog → `coder` 分段 commit 並 push 至 `origin/feat/captcha-assist`」）後回覆「`per rec`」。
  - 目前三份案卷均已完成 `reviewer` 審查與 `qa` 驗收（443 passed、`ruff`、`mypy`、`Makefile` 全數通過）。
- 目標：於 `feat/captcha-assist` 分支將本次變更分段 commit、push 至 `origin/feat/captcha-assist`，並將 commit SHAs 與推播結果記於 `report.md`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking`（當前工作目錄變更）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/qa-report.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/qa-report.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/qa-report.md`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **嚴禁 `git add -f` 或把 `.env`、任何真實個資、或 `*.log` 加入版本控制**；commit 前必用 `git diff --cached --name-only` 確認清單。
  - 請分為 4 個語意清晰的 commit（不含 `.reviewer-start` 空標記檔）：
    1. `feat: support .env auto-loading and booking field prefill`：`.gitignore`、`.env.example`、`README.md`、`docs/adr/0001-captcha-assist-human-submit.md`、`src/vghtpe_booking/cli.py`、`src/vghtpe_booking/console.py`、`src/vghtpe_booking/vghtpe_config.py`、`tests/test_cli.py`、`tests/test_env_config.py`
    2. `fix: parse live queryResultReturn.do results and cancel in place`：`src/vghtpe_booking/parser.py`、`src/vghtpe_booking/browser.py`、`tests/test_parser.py`、`tests/test_browser.py`
    3. `chore: add Makefile for dry-run, run, test, and lint`：`Makefile`
    4. `docs(team): archive env-config, live parser, and in-place cancel cases`：本次新增之 `team/cockpit/questions/`（僅 `.md` 檔，不含 `.reviewer-start` 與 `*.log`）、`team/cockpit/tasks/20261211-*`、`20261212-*`、`20261215-*`、`team/roles/*/worklog/20261211-env-config.md` 與 `20261215-live-parser-and-cancel.md`、以及本卡寫入的 `report.md`（若需將 `report.md` 一併收進第 4 筆 commit，可先寫 `report.md` 記下前 3 筆 commit 再 commit 第 4 筆並 push，或 push 後補充）。
  - 執行 `git push origin feat/captcha-assist`（僅 push `feat/captcha-assist`，不建立或合併 PR）。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/report.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/report.md」
