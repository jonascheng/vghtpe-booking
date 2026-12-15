status: draft

# 任務卡 20261216-004-coder-commit-and-push

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/brief.md
- 目標：依老闆閘門 2 核准，將 `README.md` 與 `20261216-readme-sync` 案卷紀錄分成兩筆乾淨 commit 提交，並 `git push origin feat/captcha-assist`。
- 材料：
  - /Users/jonas/Git/personal/vghtpe-booking/README.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/brief.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/review.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/qa-report.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261216-001-coder-readme-sync.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261216-002-reviewer-readme-sync.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261216-003-qa-readme-sync.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261216-004-coder-commit-and-push.md
- 閘門 2 核准記錄：老闆於 `2026-12-16 07:42` 回覆原話：「`核准 commit 並 push`」。
- 執行步驟與規矩：
  1. 確認目前分支為 `feat/captcha-assist` 且無未預期的業務碼變更；**嚴禁執行 `gh pr merge`**。
  2. **Commit 1（正式文件）**：僅 `git add README.md`，以訊息 `docs: sync README.md with Makefile, in-place cancel, and Ctrl+C updates` 提交，並記下 Commit 1 SHA。
  3. 撰寫 `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/report.md`（首行 `status: draft`），記錄閘門 3 與閘門 2 核准原話與時間、Commit 1 SHA、案卷驗證摘要（`evidence.md` / `review.md` / `qa-report.md`）、以及將提交之案卷檔案清單與 `git push origin feat/captcha-assist` 執行目標。
  4. **Commit 2（團隊案卷歸檔）**：明確只 `git add` 以下 9 支檔案：
     - `team/cockpit/questions/20261216-readme-sync/brief.md`
     - `team/cockpit/questions/20261216-readme-sync/report.md`
     - `team/cockpit/questions/20261216-readme-sync/work/evidence.md`
     - `team/cockpit/questions/20261216-readme-sync/work/review.md`
     - `team/cockpit/questions/20261216-readme-sync/work/qa-report.md`
     - `team/cockpit/tasks/20261216-001-coder-readme-sync.md`
     - `team/cockpit/tasks/20261216-002-reviewer-readme-sync.md`
     - `team/cockpit/tasks/20261216-003-qa-readme-sync.md`
     - `team/cockpit/tasks/20261216-004-coder-commit-and-push.md`
     **嚴禁加入任何 `.reviewer-start`、`.env*` 或 `*.log`**。以訊息 `docs(team): archive readme-sync case` 提交。
  5. 執行 `git push origin feat/captcha-assist` 並確認遠端分支與本地 `HEAD` 同步（勿再改動已追蹤檔案，避免產生未提交變更）。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/report.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/report.md」
