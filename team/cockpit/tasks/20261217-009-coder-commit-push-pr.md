status: draft

# 任務卡 20261217-009-coder-commit-push-pr

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/brief.md
- 閘門 2 核准紀錄：
  - 老闆（Jonas）於 `2026-12-17T08:24:08+08:00` 回覆：「`核准發布 PR`」。
  - 本案已完成 `reviewer` 雙輪審查通過（0 blocker，6 項意見全採納）與 `qa` 獨立驗收（`479 passed`、`ruff`、`mypy` 全綠）。
- 目標：在 `feat/result-display-format` 分支分段 commit、push 至 `origin/feat/result-display-format`，使用 `pr` skill 建立 Pull Request（`feat/result-display-format` → `main`，不合併），並撰寫完整 `report.md` 後將案卷文件歸檔推送。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/review.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/work/qa-report.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/templates/report.md`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  1. **嚴禁 `git add -f`**，嚴禁把 `.env`、`.env.*`（`.env.example` 除外）、`*.log`、`.reviewer-start` 或任何真實個資／金鑰加入 commit；每次 commit 前必用 `git diff --cached --name-only` 確認 staged 清單。
  2. **執行順序**：
     - **步驟 A（程式碼與測試 Commit）**：stage `src/vghtpe_booking/{models,parser,browser,console}.py` 與 `tests/test_{models,parser,browser,console}.py`，建立 Commit 1：`feat: format booking and cancel results with structured ANSI blocks`。
     - **步驟 B（推送分支）**：執行 `git push -u origin feat/result-display-format`。
     - **步驟 C（建立 PR）**：先以 `gh pr list --head feat/result-display-format` 確認無重複 PR；遵循 `pr` skill 撰寫 PR 標題與內文（涵蓋實站 10 欄結果解析、ANSI 色碼區塊排版與 CJK 對齊、終端控制字元消毒與 `status_code` 遮罩、479 項 QA 驗收摘要，並附註需求 1 已另立 Issue #2 遵守 ADR 0001），執行 `gh pr create --base main --head feat/result-display-format`。**嚴禁合併 PR（`gh pr merge`）**。
     - **步驟 D（撰寫 `report.md`）**：依 `team/templates/report.md` 寫 `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/report.md`，記錄閘門 2 核准原話與時間、PR URL、Commit SHAs、變更摘要、關聯證據、479 項 QA 驗收結果與重跑命令。
     - **步驟 E（案卷歸檔 Commit 並推送）**：stage 本案所有 `.md` 團隊文件（**不含** `.reviewer-start` 與 `*.log`）：
       - `team/cockpit/questions/20261217-result-display-format/brief.md`
       - `team/cockpit/questions/20261217-result-display-format/evidence.md`
       - `team/cockpit/questions/20261217-result-display-format/review.md`
       - `team/cockpit/questions/20261217-result-display-format/report.md`
       - `team/cockpit/questions/20261217-result-display-format/work/qa-report.md`
       - `team/cockpit/tasks/20261217-001-coder-result-display-format.md` 至 `20261217-009-coder-commit-push-pr.md`
       - `team/cockpit/proposals/20261217-handbook-updates.md`
       - `team/roles/team-lead/worklog/20261217-result-display-format.md`
       - `team/roles/coder/worklog/20261217-result-display-format.md`
       - `team/roles/reviewer/worklog/20261217-result-display-format.md`
       - `team/roles/qa/worklog/20261217-result-display-format.md`
       建立 Commit 2：`docs(team): archive 20261217-result-display-format case`，再執行 `git push origin feat/result-display-format`。
  3. **嚴禁於 PR 或 `report.md` 放入任何真實病歷號、身分證、姓名、金鑰**。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/report.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/report.md」
