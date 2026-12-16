status: draft

# Worklog — 20261215-live-parser-and-cancel（team-lead）

## 學到什麼
- 實站測試（`queryResultReturn.do` 截圖與輸出）能直接揭露假站未覆蓋的真實 DOM 差異：左側選單「醫師請假公告」誤觸 `CLOSED_OR_LEAVE`、頁首「病歷號：」誤觸 `PATIENT_NOT_FOUND`、10 欄結果表與就地「取消掛號」按鈕。
- 堅持讓 `reviewer` 審查再交 `qa` 獨立驗收，接連抓出 3 項真實邊界缺陷（外層容器拆解順序、`病歷號：` 誤判、單列無按鈕時誤點側邊欄「查詢及取消掛號」連結），大幅提升實站可靠性。

## 踩到什麼坑
- 2026-12-12 派卡給 `reviewer` 時因 Gemini 4 Hydrogen 七日額度歸零導致空轉回報 `done`；先用 `herdr agent read` 檢查畫面才即時識別為額度上限而非產出完成，避免誤判。

## 建議改哪條手冊
- 可考慮於 `team/AGENTS.md` 錯誤處理表補一列「`Individual quota reached`：不重發，向老闆回報並等候額度重置或經核准切換模型」。
