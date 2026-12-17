status: draft

# qa worklog — 20261217-result-display-format

## 學到什麼
- **終端排版、ANSI 色碼與安全清洗的雙環境獨立驗收**：
  - 於標準沙盒通過 `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests`（`All checks passed!`）與 `UV_CACHE_DIR=/tmp/uv-cache uv run mypy`（`Success: no issues found in 13 source files`）。
  - 於允許本機 `127.0.0.1` 迴環連線環境重跑全套 `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v`，達成 **`479 passed in 144.19s (0:02:24)`**（含單元、整合、E2E 與 `tests/test_qa_m1_acceptance.py`～`test_qa_m3_acceptance.py`），日誌存於 `team/cockpit/questions/20261217-result-display-format/work/qa-pytest.log`。
- **實站 10 欄結果頁與色碼區塊實測確認**：
  - 以獨立驗收腳本驗證 `parse_booking_result()`／`parse_cancel_result()` 對 10 欄表頭、多筆 `已取消` 歷史列與取消後空病歷號（`病歷號：  姓名：  代碼：OK00`）皆準確抽出 `location`、`status_code`、`records` 及目標預約欄位。
  - 驗證 `format_booking_result()`／`format_cancel_result()` 不再傾印「跳到主要內容」或整頁單行文字；`color=True` 清楚區分綠（掛號成功／本次）、青＋黃（取消成功／本次）、紅（失敗）與灰（歷史已取消），正則剝除 `\x1b[...m` 後與 `color=False` 完全一致；`NO_COLOR=1` 與非 TTY `output_fn` 零 `\x1b[` 逃脫碼。
  - 驗證外部控制字元（`\x1b[31m`、`\x07`）完全剝除，且 `status_code` 內含秘密字串會被遮罩為 `"[REDACTED]"`。

## 踩到什麼坑
- **沙盒阻擋 `127.0.0.1` 迴環連線**：初次在沙盒跑全套 `pytest` 會在 `test_browser.py` 與 `test_captcha_assist.py` 失敗，需先中斷並在允許 `127.0.0.1` 迴環環境單次重跑完整 `pytest -v` 留存 `qa-pytest.log`。
- **自訂驗收腳本不可憑記憶猜常數**：撰寫獨立驗收腳本時誤寫 `FailureReason.SLOT_FULL`（實際為 `FailureReason.FULL`，見 `src/vghtpe_booking/models.py:43`）及預期遮罩字串為 `"***"`（`mask_sensitive_text` 實際替換為 `REDACTED_TOKEN = "[REDACTED]"`，見 `src/vghtpe_booking/security.py:12`），先讀原始碼核對名稱再執行可避免無謂重試。
- 臨時崗轉記：無

## 建議改哪條手冊（只寫建議，改前先給老闆看）
- 無（`team/roles/qa/AGENTS.md` 對沙盒快取導向與 `127.0.0.1` 迴環測試環境規範已足夠清楚）。
