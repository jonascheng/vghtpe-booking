# Cockpit 協作艙說明

- **放什麼**：團隊日常交接的任務卡（`tasks/`）、每題的完整案卷（`questions/`）、以及手冊修改提案（`proposals/`）。
- **不放什麼**：不放大型中間檔或測試暫存檔（放 `<ROOT>/data/`）、不放角色個人 worklog（放 `<ROOT>/roles/<資料夾名>/worklog/`）、不放長期知識（放 `<ROOT>/knowledge/`）。
- **怎麼組織**：分為三個子資料夾：`tasks/`（任務卡）、`questions/`（一題一資料夾的案卷）、`proposals/`（手冊修改 diff 提案）。
- **怎麼命名**：
  - `tasks/`：`YYYYMMDD-NNN-<短名>.md`（由 `team-lead` 統一發號）或 `YYYYMMDD-<角色>-NN-<短名>.md`（其他角色自開審查／測試卡）。
  - `questions/`：`YYYYMMDD-<短名>/`，內含 `brief.md`、`evidence.md`、`work/`、`review.md`、`report.md`。
  - `proposals/`：`YYYYMMDD-<短名>.md`。
