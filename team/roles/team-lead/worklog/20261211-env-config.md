status: draft

# Worklog — 20261211-env-config（team-lead）

## 學到什麼
- 透過 `/grill-with-docs`（2 輪共 10 題）先與老闆收斂 `.env` 優先序、空密碼語意、fail-fast、遮罩摘要與權限警告，讓 `coder` 一次寫對且 `reviewer` 零 blocker／major。

## 踩到什麼坑
- `agy` 在長跑 `pytest` 期間會提早回報 `done` 狀態燈（產出檔尚未產出），依錯誤處理表先用 `herdr agent read` 確認畫面進度、改用 `schedule` 計時器等候，成功避免重發 prompt 造成重工。
- 修改 `README.md` 雖在設計討論 Q10 已獲老闆同意，但應於 `brief.md` 顯式標註「閘門 3 核准原話」，避免 `reviewer` 需提醒補記。

## 建議改哪條手冊
- 無（既有錯誤處理表與閘門 3 規範已涵蓋）。
