# VGHTPE Booking 開發團隊操作手冊 (README)

本目錄為 VGHTPE Booking 專案的 AI Agent 開發團隊工作空間（基於 Herdr 與 Antigravity CLI 運作）。

## 怎麼上工

### 1. 啟動常駐角色（上崗）
團隊跑在專屬 Herdr session `vghtpe-booking`，支援兩種跑法：

- **方法 A（進入 Herdr UI 內跑）**：
  ```bash
  cd /Users/jonas/Git/personal/vghtpe-booking/team
  herdr --session vghtpe-booking
  ```
  切到 `vghtpe-booking` 工作區（`w1`），在終端窗格執行：
  ```bash
  /Users/jonas/Git/personal/vghtpe-booking/team/bin/up.sh
  ```
- **方法 B（從 session 外直接驅動）**：
  ```bash
  HERDR_SOCKET_PATH=/Users/jonas/.config/herdr/sessions/vghtpe-booking/herdr.sock \
  HERDR_WORKSPACE_ID=w1 \
  /Users/jonas/Git/personal/vghtpe-booking/team/bin/up.sh
  ```

### 2. 資料夾信任框處理
新角色第一次上崗若停在資料夾信任框（角色資料夾與其上層都沒被信任過時才會出現），請到該頁選 trust：
- **Claude Code / Codex 信任框**：游標預設停在「No, exit」，請**先按 ↓ 移到「Yes, I trust this folder」再按 Enter**（直接按 Enter 會讓該角色退出）。
- **Antigravity CLI (`agy`) 信任框**：游標預設停在「Yes, I trust this folder」，確認游標位置後按 Enter 即可。

### 3. 日常交辦、下崗與重啟
- **交辦任務**：切到 `team-lead` 頁直接打字向它提問或交辦需求。
- **離開 UI 但保持背景運作**：在 Herdr UI 按 `Ctrl+B` 再按 `q` 離開 UI 時，所有常駐 agent 仍在背景運作。
- **下崗（關閉常駐角色）**：
  ```bash
  HERDR_SOCKET_PATH=/Users/jonas/.config/herdr/sessions/vghtpe-booking/herdr.sock \
  HERDR_WORKSPACE_ID=w1 \
  /Users/jonas/Git/personal/vghtpe-booking/team/bin/down.sh
  ```
- **重啟角色（改權限檔或手冊後）**：
  ```bash
  HERDR_SOCKET_PATH=/Users/jonas/.config/herdr/sessions/vghtpe-booking/herdr.sock \
  HERDR_WORKSPACE_ID=w1 \
  /Users/jonas/Git/personal/vghtpe-booking/team/bin/restart.sh <資料夾名>
  ```

## 在哪點頭

團隊設有三個閘門，只有老闆（Jonas）能放行：

1. **閘門 1（計畫核准）**：
   - **在哪看**：`<ROOT>/cockpit/questions/YYYYMMDD-<短名>/brief.md`（`team-lead` 會在對話貼出摘要與路徑）。
   - **回什麼原話**：回「可以」（`team-lead` 會把原話與時間寫進 `brief.md` 才開始派卡）。
2. **閘門 2（不可逆動作與 PR 發布）**：
   - **在哪看**：`coder` 通過 `reviewer` 與 `qa` 後，由 `team-lead` 轉達請示單與 `<ROOT>/cockpit/questions/YYYYMMDD-<短名>/report.md`。
   - **回什麼原話**：回「核准發布 PR」（或「核准執行 `<命令>`」），`coder` 才執行 `git push`／`gh pr create`。
3. **閘門 3（修改正式文件）**：
   - **在哪看**：`team-lead` 轉達的正式文件修改請示單或 `<ROOT>/cockpit/proposals/` 提案（正式文件含 `<ROOT>/AGENTS.md`、`<REPO>/README.md`、`<REPO>/AGENTS.md`、`<REPO>/CLAUDE.md`）。
   - **回什麼原話**：回「核准修改 `<檔名>`」。

## 驗收標準

### 案卷結構（程式類團隊）
每題一個資料夾 `<ROOT>/cockpit/questions/YYYYMMDD-<短名>/`：

| 檔 | 誰寫 | 合格條件 |
| --- | --- | --- |
| `brief.md` | `team-lead` | 子問題、假設、**每條假設的推翻條件**、資料源與預估成本、閘門 1 核准原話 |
| `evidence.md` | `coder` / `qa` | 每條結論有 provenance（`git diff --stat`、關鍵改動 `檔:行`、測試輸出 log）；末尾附重跑命令 |
| `work/` | `coder` / `qa` / `scout` | 存放測試輸出（如 `work/test.log`、`work/qa-report.md`）與 `work/scout-*.md` 考證紀錄 |
| `review.md` | `reviewer` 寫意見欄、`coder` 寫處理欄 | 每條意見有等級（`blocker`／`major`／`minor`）、`檔:行`、問題、驗證法；處理欄全填；沒意見也寫「無 blocker」並列審過的檔 |
| `report.md` | `coder`（含 `qa` 驗收結果） | PR 描述與連結、變更摘要、關聯證據、單元／整合／E2E 與回歸測試結果及重跑命令 |

### `team-lead` (gm) 驗收四項（全過才彙總給老闆）
1. `evidence.md` 每條結論皆有 provenance。
2. `review.md` 沒有未處理的 blocker，處理欄與最後一輪狀態一致（沒有「待修正」與「已採納」並存）。
3. `report.md`（PR 描述）存在，且 `qa` 驗收與最終回歸測試（單元、整合、E2E）重跑測試通過。
4. `reviewer` 越界檢查通過（執行 `/usr/bin/find <REPO> -newer <案卷>/work/.reviewer-start -type f -not -path '*/.git/*' -not -path '*/data/*'` 僅出現 `review.md` 與 `reviewer` 的 worklog）。

彙總給老闆時：每條結論標信心（高／中／低），對到 `evidence.md` 的行，附 `report.md` 路徑與 PR 連結。答不出時，合格產出是「能答到哪、缺什麼、怎麼補」。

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
