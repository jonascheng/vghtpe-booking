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
待 Phase 2

## 獨立性規則
待 Phase 2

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
