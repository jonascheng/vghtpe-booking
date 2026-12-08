# 團隊名冊 (Roster)

| 名 | 資料夾名 | 代號 | 型態 | 一行職責 | 手冊路徑 |
| --- | --- | --- | --- | --- | --- |
| `team-lead` | `team-lead` | `agy` | 常駐 | 老闆唯一對口：釐清需求、任務規劃與分配、追蹤專案進度與最終驗收 | `<ROOT>/roles/team-lead/AGENTS.md` |
| `coder` | `coder` | `agy` | 常駐 | 使用 `tdd` 編寫程式與測試、`diagnosing-bugs` 分析 root cause 除錯，通過驗收後用 `pr` 發布 PR | `<ROOT>/roles/coder/AGENTS.md` |
| `reviewer` | `reviewer` | `agy` | 常駐 | 使用 `code-review` 進行文件與程式碼審查，提出建議給 `coder` 修正或反饋 `team-lead` 調整規格 | `<ROOT>/roles/reviewer/AGENTS.md` |
| `qa` | `qa` | `agy` | 常駐 | 依需求執行驗收測試與最終回歸測試（含單元、整合、E2E 測試），確保專案品質 | `<ROOT>/roles/qa/AGENTS.md` |
| `scout` | `scout` | `agy` | 臨時 subagent | 接受任何角色調用，優先透過知識圖譜或唯讀檢索考證並回應提問，寫入 `work/scout-*.md` | `<ROOT>/roles/scout/AGENTS.md` |

## 上崗命令

- `/Users/jonas/Git/personal/vghtpe-booking/team/roles/team-lead`：`agy --model gemini-4-neon-high --effort high --mode auto --add-dir /Users/jonas/Git/personal/vghtpe-booking`
- `/Users/jonas/Git/personal/vghtpe-booking/team/roles/coder`：`agy --model gemini-4-hydrogen-high --effort high --mode auto --add-dir /Users/jonas/Git/personal/vghtpe-booking`
- `/Users/jonas/Git/personal/vghtpe-booking/team/roles/reviewer`：`agy --model gemini-4-hydrogen-high --effort high --mode auto --add-dir /Users/jonas/Git/personal/vghtpe-booking`
- `/Users/jonas/Git/personal/vghtpe-booking/team/roles/qa`：`agy --model gemini-4-hydrogen-high --effort high --mode auto --add-dir /Users/jonas/Git/personal/vghtpe-booking`
