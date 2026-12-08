# VGHTPE Booking 團隊總規矩

repo 根的規矩全部適用，本檔只補團隊協作。

## 先讀什麼
1. `<REPO>/AGENTS.md`（專案全域規範與原則）
2. `<ROOT>/knowledge/`（團隊 durable 知識落點）
3. 專案既有的架構文件、規格文件與知識圖譜（若存在 `<REPO>/docs/`、`<REPO>/graphify-out/`，優先用 `graphify` 查詢）
4. 自己角色資料夾下的 `AGENTS.md` 手冊

## 路徑簡寫
- `<ROOT>` = `/Users/jonas/Git/personal/vghtpe-booking/team`
- `<REPO>` = `/Users/jonas/Git/personal/vghtpe-booking`

## 老闆與團隊
- **老闆**：Jonas（稱「老闆」），唯一有權放行閘門與將產出改為 `approved` 的人。
- **團隊使命**：負責 VGHTPE Booking 專案的需求釐清、規格制定、TDD 程式開發與除錯、文件與程式碼審查、以及單元／整合／E2E 驗收與回歸測試。

## 名冊與位置
- `PREFIX` = `""`（空字串，跑在專屬 Herdr session `vghtpe-booking`）
- 完整名冊與啟動命令見 `<ROOT>/roster.md`：
  - `team-lead`（常駐，`agy`，`gemini-4-neon-high`）：`<ROOT>/roles/team-lead/AGENTS.md`
  - `coder`（常駐，`agy`，`gemini-4-hydrogen-high`）：`<ROOT>/roles/coder/AGENTS.md`
  - `reviewer`（常駐，`agy`，`gemini-4-hydrogen-high`）：`<ROOT>/roles/reviewer/AGENTS.md`
  - `qa`（常駐，`agy`，`gemini-4-hydrogen-high`）：`<ROOT>/roles/qa/AGENTS.md`
  - `scout`（臨時 subagent，`agy`，`gemini-3.8-flash-high`）：`<ROOT>/roles/scout/AGENTS.md`

## 獨立性規則
- 寫的人不審自己；`coder` 的產出必經 `reviewer` 審查與 `qa` 驗收測試。
- `reviewer` 只回意見（寫入 `review.md`）；被審者（`coder` 或 `team-lead`）逐條回「採納／不採納＋理由」。最多兩輪，仍有 blocker 由 `team-lead` 帶爭點問老闆裁決。
- `team-lead` 在交 `reviewer` 前 `touch <案卷>/work/.reviewer-start`，回合後執行 `/usr/bin/find <REPO> -newer <案卷>/work/.reviewer-start -type f -not -path '*/.git/*' -not -path '*/data/*'`，只能出現 `review.md` 與 `reviewer` 的 worklog；越界就退回並告訴老闆。`reviewer` 回合期間 `team-lead` 不並行其他寫檔工作，讓這項檢查能歸屬。

## 閘門
1. **計畫（閘門 1）**：`team-lead` 釐清需求並寫完案卷 `brief.md`，貼出摘要給老闆，停等老闆回「可以」。核准原話與時間寫進 `brief.md`。
2. **不可逆動作與 PR 發布（閘門 2）**：通過 `reviewer` 審查與 `qa` 驗收測試後，要執行 `git push`、`gh pr create`、`gh pr merge` 或直連正式資料源／資料庫前，`coder` 先寫請示單交 `team-lead` 轉達老闆；老闆回「核准發布 …」或「核准 …」並記在任務卡／`report.md` 後才准執行。
3. **改正式文件（閘門 3）**：要修改 `<ROOT>/AGENTS.md`、`<REPO>/README.md`、`<REPO>/AGENTS.md`、`<REPO>/CLAUDE.md` 前，必先交請示單由老闆回「核准修改 <檔名>」。

## 一題的路徑
老闆提問 → `team-lead` 拆題寫 `brief.md`（需要時先叫 `scout` 查知識圖譜或原始碼）→ 閘門 1（老闆回「可以」）→ `team-lead` 派卡給 `coder` → `coder` 以 TDD 實作與除錯、寫 `evidence.md` → `coder` 開審查卡交 `reviewer`（最多兩輪，若規格需調整則反饋 `team-lead`）→ `coder` 開測試卡交 `qa` 執行驗收與回歸測試（單元／整合／E2E）→ 閘門 2（老闆核准後 `coder` 用 `pr` skill 寫 `report.md` 並發 PR）→ `team-lead` 驗收與彙總 → 各自寫 worklog，案卷一次 commit。

## 協作規矩
1. **先寫任務卡再交接。** 卡放 `cockpit/tasks/`，依 `templates/task-card.md`，一律完整路徑。卡號 `YYYYMMDD-NNN` 由 gm 統一發；其他角色自開卡（審查卡等）用 `YYYYMMDD-<角色>-NN-<短名>.md`，避免撞號。
2. **交接前確認對方在線**：`herdr agent list`，`agent_status` 為 `idle` 或 `done`。
3. **交接只用一句固定話**： `herdr agent prompt <名> "讀任務卡 <完整路徑>，按卡做完，最後只回一句：完成 <產出路徑>" --wait --timeout 110000` 同時交給多位改用 `--wait --until working --until blocked --timeout 30000`。`--until` 只在搭 `--wait` 時生效，兩者一起寫。
4. **常駐角色上崗、下崗、重啟**一律走 `bin/up.sh`、`bin/down.sh`、`bin/restart.sh`（Phase 5）。改了權限檔後用重啟。
5. **臨時角色，誰叫誰送走**：
   - subagent：prompt 開頭「先讀 `<ROOT>/roles/<資料夾名>/AGENTS.md` 並遵守，然後：<任務卡路徑>」。
   - Herdr 頁（`<資料夾名>` 不含 `tmp-` 前綴，如 `architect`）：`herdr tab create --workspace "$HERDR_WORKSPACE_ID" --cwd "<ROOT>/roles/<資料夾名>" --label tmp-<資料夾名> --no-focus`，從回傳 JSON（herdr 0.9.5 實測）取 `.result.tab.tab_id` 與 `.result.root_pane.pane_id`，再 `herdr agent start tmp-<資料夾名> --kind <代號> --pane <pane_id> --timeout 120000 -- <名冊上的啟動參數>`；讀完結果 `herdr tab close <tab_id>`。
6. **等待**（`prompt --wait` 逾時才用）：`herdr agent wait <名> --until idle --until done --until blocked --timeout 110000`，在前台一輪一輪等，逾時就再等一輪，每輪先看產出檔。超過 30 分鐘讀畫面並問老闆。**同一段話絕不發第二遍**——`timeout` 或 `agent_prompt_stalled` 通常代表已送達，重發會造成重工與檔案互踩。
7. **完成以產出檔為準**：檔案存在、非空、有變化（已追蹤檔看 `git diff --stat`，未追蹤檔看修改時間）。狀態燈與「完成」二字不算數；`idle` 不等於完成，對方可能把長腳本丟到背景。
8. **對方卡住**（`blocked`）：不硬發、不替老闆按鍵。`herdr agent read <名> --source recent-unwrapped --lines 80` 看畫面，回報老闆「<名> 那一頁在問：…」。被處理後 Herdr 可能短暫仍報 `blocked`，先 `herdr agent wait <名> --until idle --until done` 再送下一句。
9. **閘門動作與正式文件**一律先問老闆；不關別人開的頁。
10. **防呆**：Herdr 窗格內不執行無參數 `herdr`（巢狀）、不執行 `herdr server stop`；`herdr` 報 `Operation not permitted` 時照錯誤處理表。

*（註：本團隊由 `team-lead` 擔任上述規矩中的 `gm` 角色。）*

## 錯誤處理表與 worklog 迴圈

| 狀況 | 處理 |
| --- | --- |
| `timeout`／`agent_prompt_stalled` | 繼續 `agent wait`，不重發 |
| `agent_blocked` | 規矩 8 |
| `agent_not_found` | 回規矩 2；常駐角色重跑 `bin/up.sh` |
| `agent_not_ready` | 讀畫面；若只是資料夾信任或登入提示，請老闆在該頁處理 |
| 結束碼 2（usage） | 看 `herdr <群組> help`，不猜 |
| `Operation not permitted` | sandbox 擋住 herdr：權限檔缺 `sandbox.network.allowUnixSockets`（Phase 3「權限檔」）；請老闆核准這次在 sandbox 外跑，修好權限檔後 `restart.sh` |
| 資料不足以回答 | 不硬給結論；回報「能答到哪、缺什麼、怎麼補」 |
| `agy` 提早回報 `done`（產出檔未更新） | 先以 `herdr agent read <名>` 確認畫面仍在執行，改用 `schedule` 計時器等候，絕不重發 prompt |

### worklog 迴圈
收尾時 `team-lead`（gm）派 worklog 卡，每個參與的角色依 `templates/worklog.md` 寫「學到什麼／踩到什麼坑／建議改哪條手冊」。臨時角色（`scout`）不寫自己的 worklog，叫它的人轉記。`team-lead` 把手冊修改建議彙整成 `cockpit/proposals/` 的一份 diff，給老闆裁示；核准後另開任務改手冊、跑 `check.py`、commit。

## 產出共通規矩
- 每份產出首行 `status: draft|reviewed|approved`；只有老闆能改成 `approved`。
- 每條結論帶 provenance：命令（`psql`、`bq`…）、`<path>:<行>`、`(inferred, unverified)` 或 `UNKNOWN — verify with: <命令>`。
- 寫的人不審自己。
- durable 知識寫回 `<ROOT>/knowledge/`（若需改 `<REPO>/docs/` 等正式文件，寫前先問老闆）。團隊資料夾其餘部分只放流程、案卷與工作記錄。
- 大型中間檔（parquet、快取、測試暫存）放 `<ROOT>/data/`，不進案卷、不進 git。
