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
待 Phase 4

## 一題的路徑
待 Phase 4

## 協作規矩
待 Phase 4

## 錯誤處理表與 worklog 迴圈
待 Phase 4

## 產出共通規矩
- 每份產出首行 `status: draft|reviewed|approved`；只有老闆能改成 `approved`。
- 每條結論帶 provenance：命令（`psql`、`bq`…）、`<path>:<行>`、`(inferred, unverified)` 或 `UNKNOWN — verify with: <命令>`。
- 寫的人不審自己。
- durable 知識寫回 `<ROOT>/knowledge/`（若需改 `<REPO>/docs/` 等正式文件，寫前先問老闆）。團隊資料夾其餘部分只放流程、案卷與工作記錄。
- 大型中間檔（parquet、快取、測試暫存）放 `<ROOT>/data/`，不進案卷、不進 git。
