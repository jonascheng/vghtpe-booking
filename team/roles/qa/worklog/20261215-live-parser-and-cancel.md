status: draft

# qa worklog — 20261215-live-parser-and-cancel

## 學到什麼
- **實站頁面結構與 R1 審查邊界修正的連續回歸驗收**：
  - `20261211-live-result-parser`：於標準沙盒通過 `uv run ruff check src tests`、`uv run mypy`（13 檔 strict 零錯）與 `tests/test_parser.py`（`26 passed in 0.14s`），再於允許 `127.0.0.1` 迴環連線環境跑完 `uv run pytest -v`（`436 passed in 141.90s`，留存 `work/qa-test.log`），驗證實站側邊欄與注意事項排除（含共用容器內失敗保留、頁首 `病歷號：` 不誤判 `PATIENT_NOT_FOUND`、多筆 `已掛號` 目標提示比對及 `parse_cancel_result` 非 `OK00` 錯誤碼處理）。
  - `20261212-live-cancel-in-place`：於標準沙盒通過 `ruff`、`mypy`、`tests/test_parser.py`（`29 passed in 0.14s`）及 `Makefile` 驗證（`make help`、`make -n dry-run ENV_FILE="my env/.env"` 雙引號保護空白路徑、`make -n run` 串接 `/usr/bin/caffeinate -i`），再於允許迴環連線環境跑完 `uv run pytest -v`（`443 passed in 144.58s`，留存 `work/qa-test.log`），驗證 `queryResultReturn.do` 就地取消不跳轉 `qryRes.do`、10 欄表格對齊與過濾 `已取消` 列、`match_reservation` 選用 `queue_number` 精準匹配、歧義列中止及非結果頁安全回退 `qryRes.do`。
- **Test-double 擬真度與 DOM 干擾元素覆蓋**：`20261212-live-cancel-in-place` R1 顯示若 `_FakePage` 未對 `a:has-text("取消")` 計數，無法重現「單筆無按鈕表格列誤點側邊欄 `<a href="qryRes.do">查詢及取消掛號</a>`」邊界；補強 `_FakePage._refresh_selectors()` 後，整合測試即可鎖住 `row_count > 0` 不走整頁 fallback 的安全邊界。
- **實站案例測試資料匿名化稽核**：逐行檢查 `tests/test_parser.py` 與 `tests/test_browser.py` 全部新增案例，僅使用 `****0000`、`王**`、`周醫師`、`陳醫師`、`林醫師`、`王小明`、`A123456789` 等假資料，確認無真實個資進入測試與程式碼。

## 踩到什麼坑
- **單列無取消鈕＋側邊欄導覽連結的整頁 fallback 風險**：若 `total_reservations == 1` 且 `<tr>` 比對未找到取消鈕時仍退回 `page.locator(cancel_action)`，會命中側邊欄「查詢及取消掛號」連結；限定 `row_count == 0 and total_reservations == 1` 才做整頁 fallback 後，即能安全回退 `qryRes.do`。
- **連續案卷的 142–145 秒全套回歸節奏**：含 `FakeVghtpeServer`／`FakeGeminiServer` 與實機 Chrome 的 436–443 項全套測試每次約需 2 分 20 秒且須於允許迴環環境執行；先在沙盒完成 `ruff`、`mypy`、`make -n` 與純單元測試（~0.14s）確認無誤後，再於允許迴環環境單次跑完完整 `pytest -v`，可避免多次重跑浪費時間。
- 臨時崗轉記：無

## 建議改哪條手冊（只寫建議，改前先給老闆看）
- `team/roles/qa/AGENTS.md:5`（`## 職責` 第 2 點）：現在寫什麼「針對新增或修改的功能進行**驗收測試（Acceptance Testing）**，逐項驗證需求規格與邊界條件是否達成。」→ 建議改成「補充：若案卷源自實站 HTML／錯誤畫面回報，驗收時須同步稽核新增測試與 fixture 是否全數匿名化（不含真實病歷號、身分證號、姓名或本機 `.env`），並確認 test-double（如 `_FakePage`）已納入導覽列／頁尾等實際 DOM 干擾元素。」，理由：本次兩案皆由實站截圖與錯誤回報衍生，個資匿名化稽核與 test-double 對側邊欄連結的模擬完整度直接決定驗收品質。
