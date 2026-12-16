status: draft

# 任務卡 20261215-012-coder-commit-and-push

- 交出人：team-lead
- 接手人：coder
- 案卷：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/brief.md`
- 閘門 2 核准紀錄：
  - 老闆於 `2026-12-15T23:33:28+08:00` 指示「`commit and push`」，兩案均已通過 `reviewer` 審查（0 blocker／0 major）與 `qa` 驗收（`465 passed`）。
- 目標：於 `feat/captcha-assist` 分支將「人類易讀排程倒數」與「Kitty CSI-u `Ctrl+C` 快速中斷」變更與案卷紀錄分段 commit 並推播至 `origin/feat/captcha-assist`（不合併 PR #1），同時撰寫 `report.md`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/review.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/qa-report.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/report.md`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **嚴禁 `git add -f`；嚴禁加入 `.env`、`.env.*`、`*.log` 或 `.reviewer-start`**；每次 commit 前必用 `git diff --cached --name-only` 檢查暫存區清單。
  - 請建立 2 筆語意清晰的 commit：
    1. `feat: format countdown duration and handle Kitty CSI-u Ctrl+C interrupts`：
       暫存 `src/vghtpe_booking/cli.py`、`src/vghtpe_booking/console.py`、`src/vghtpe_booking/orchestrator.py`、`tests/test_cli.py`、`tests/test_console.py`、`tests/test_orchestrator.py` 並 commit。
    2. `docs(team): archive countdown format, Ctrl+C interrupt, and PR #1 records`：
       先依規範撰寫簡明總結至 `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/report.md`（記錄第 1 筆 commit SHA、閘門 2 核准時間、QA `465 passed` 結果與 PR #1 連結 `https://github.com/jonascheng/vghtpe-booking/pull/1`），再暫存 `team/cockpit/questions/20261212-live-cancel-in-place/report.md`、`team/cockpit/questions/20261215-countdown-format/` 與 `team/cockpit/questions/20261215-ctrl-c-interrupt/` 下所有 `.md` 檔（排除 `.reviewer-start` 與 `*.log`）、以及 `team/cockpit/tasks/20261215-007-coder-open-pr.md` 至 `team/cockpit/tasks/20261215-012-coder-commit-and-push.md` 並 commit。
  - 執行 `git push origin feat/captcha-assist`（**嚴禁執行 `gh pr merge`**）。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/report.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/report.md」
