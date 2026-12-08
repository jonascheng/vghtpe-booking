# Roles 角色目錄說明

- **放什麼**：各角色的專屬資料夾 `roles/<資料夾名>/`，內含該角色的五段式手冊 `AGENTS.md`、`CLAUDE.md` 軟連結與 `worklog/` 工作記錄。
- **不放什麼**：不放跨角色的任務卡（放 `<ROOT>/cockpit/tasks/`）、不放案卷（放 `<ROOT>/cockpit/questions/`）、不放權限設定檔（放 `<ROOT>/config/`）。
- **怎麼組織**：每個角色一個子資料夾 `roles/<資料夾名>/`，下設 `worklog/`。
- **怎麼命名**：資料夾名用小寫字母開頭，只用小寫、數字、`-`、`_`，≤ 32 字元（如 `team-lead`, `coder`, `reviewer`, `qa`, `scout`）。

## 新建角色六步

日後需新增角色時，由 `team-lead` 依序執行以下六步：

1. 定資料夾名，確認名冊沒有重複，且 `PREFIX`＋資料夾名不在 `herdr agent list` 裡。
2. 建資料夾、worklog、軟連結（`mkdir -p <ROOT>/roles/<資料夾名>/worklog && touch <ROOT>/roles/<資料夾名>/worklog/.gitkeep && ln -s AGENTS.md <ROOT>/roles/<資料夾名>/CLAUDE.md`）。
3. 寫五節手冊（第一行寫 `先讀 /Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`，含 `## 職責`、`## 可寫範圍`、`## 禁止`、`## 交付標準`、`## 交接對象`）。
4. 若以 Herdr 頁上崗：照 Phase 3 加權限檔（Antigravity 角色則在 `README.md`「安全欄杆」表加一列）；若用到新 harness，請老闆裝 integration。
5. 更新名冊（`roster.md`）與上崗命令、`check.py` 的角色常數（常駐角色改 `bin/team.env` 的 `RESIDENT`）、`team-lead` 手冊派卡行；常駐角色另加進 `bin/up.sh` 的 `role_launch`；跑 `python3 <ROOT>/bin/check.py` 必須印出 `OK`。
6. 給老闆看，點頭後 `git -C <ROOT> add -A -- . && git -C <ROOT> commit -m "新建角色 <名>" -- .`，問要不要立即上崗。
