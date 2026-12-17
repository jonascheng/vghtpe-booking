status: draft

# team-lead worklog — 20261217-result-display-format

## 學到什麼
- 實站結果頁資訊過於冗長時，從 `models.py` / `parser.py` 補齊結構化欄位（`ResultRecord`、`location`、`status_code`）並在 `console.py` 依結構分段＋色碼區塊渲染，可同時消除整頁傾印又維持所有既有測試向後相容。
- 面對觸及合規邊界（CAPTCHA 自動送出）的需求，於閘門 1 前即先明確說明阻擋理由（系統規範＋ADR 0001）並提出合規替代選項，讓老闆能快速決策（改開 GitHub Issue #2 追蹤、需求 2 順利開工）。
- `reviewer` 雙輪審查抓到終端控制字元注入、`status_code` 秘密遮罩遺漏與缺欄誤匹配三個高價值問題，驗證獨立審查流程的實質價值。

## 踩到什麼坑
- `coder` 與 `qa` 在執行約 2.5 分鐘的全套 `pytest`（Playwright + `FakeVghtpeServer`）時，`agy` 會在背景指令仍執行中提早回報 `done`；依錯誤處理表先用 `herdr agent read` 確認畫面進度，改以 `schedule` 計時器等候，成功避免重複派發 prompt。
- 臨時崗轉記：無（本次未啟用 `scout`）。

## 建議改哪條手冊（只寫建議，改前先給老闆看）
- 無新增修改建議（既有 `team/AGENTS.md` 對 `agy` 提早回報 `done` 與 `reviewer` 越界檢查的指引皆能完整覆蓋本次流程）。
