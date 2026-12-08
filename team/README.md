# VGHTPE Booking 開發團隊操作手冊 (README)

本目錄為 VGHTPE Booking 專案的 AI Agent 開發團隊工作空間（基於 Herdr 與 Antigravity CLI 運作）。

## 怎麼上工
待 Phase 5

## 在哪點頭
待 Phase 4

## 驗收標準
待 Phase 4

## 安全欄杆

- **Herdr Session**：專屬 session `vghtpe-booking`（API socket：`/Users/jonas/.config/herdr/sessions/vghtpe-booking/herdr.sock`），與預設 session 及其他專案隔離。
- **Antigravity CLI (`agy`) 角色權限與欄杆表**：由於 Antigravity CLI 採全域設定（`~/.gemini/antigravity-cli/settings.json`）且以 `--mode auto --add-dir /Users/jonas/Git/personal/vghtpe-booking` 啟動，無法以逐角色設定檔強制區分各路徑權限；各角色邊界與閘門控管如下：

| 角色 | 代號 | 啟動參數與全域規則保護 | 只靠手冊自律與審查兜底的項目 |
| --- | --- | --- | --- |
| `team-lead` | `agy` | `--model gemini-4-neon-high --effort high --mode auto --add-dir /Users/jonas/Git/personal/vghtpe-booking` | 不寫業務程式碼與測試；只寫 `cockpit/`、`knowledge/` 與自身 `worklog/`；閘門 1/2/3 停等老闆核准 |
| `coder` | `agy` | `--model gemini-4-hydrogen-high --effort high --mode auto --add-dir /Users/jonas/Git/personal/vghtpe-booking` | 不審自己；未經 `reviewer` 審查、`qa` 驗收與老闆閘門核准前，不執行 `git push`、`gh pr create` 或改正式文件 |
| `reviewer` | `agy` | `--model gemini-4-hydrogen-high --effort high --mode auto --add-dir /Users/jonas/Git/personal/vghtpe-booking` | 只寫 `cockpit/questions/*/review.md` 與自身 `worklog/`；不改被審檔（由 `team-lead` 執行 `/usr/bin/find` 越界檢查兜底）；不直連正式資料源／資料庫 |
| `qa` | `agy` | `--model gemini-4-hydrogen-high --effort high --mode auto --add-dir /Users/jonas/Git/personal/vghtpe-booking` | 只寫測試與測試報告（`work/qa-report.md`、`evidence.md`、`report.md`）與自身 `worklog/`；不直接修改業務實作碼 |
| `scout` | `agy` | 臨時 subagent（沿用調用者權限，`gemini-3.8-flash-high`） | 嚴格只讀（僅輸出 `cockpit/questions/*/work/scout-*.md`） |

### 殘餘風險（老闆須知）
1. **程式直連正式資料源／資料庫擋不住**：在 `--mode auto` 或腳本內使用程式直連資料庫／外部系統無法由 CLI 參數攔截，靠手冊「禁止」節與 `reviewer` 審查兜底。
2. **Bash 改正式文件或越界寫檔**：`agy --mode auto` 具備 `<REPO>` 寫入權限，且用 Bash（`sed -i`、`>`／`>>`、`cp`）或編輯工具改正式文件無法分角色由設定檔單獨跳框，靠手冊「禁止」節、閘門請示單與 `team-lead` 的 `/usr/bin/find` 越界檢查兜底。
3. **Herdr Socket 全權風險**：角色可存取專屬 session 的 herdr socket（`/Users/jonas/.config/herdr/sessions/vghtpe-booking/herdr.sock`），等同擁有該 session 內所有頁與 agent 的控制權（送鍵、下 prompt、關頁），且直連 socket 的程式可繞過 `herdr agent send-keys` 限制；靠專屬 session 隔離本機其他工作、手冊禁止直連 socket、以及 `reviewer` 檢查 `grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' <案卷>/work` 兜底。
