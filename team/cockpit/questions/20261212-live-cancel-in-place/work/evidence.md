status: draft

# 證據表

| # | 結論 | 證據 | provenance | 信心（高／中／低） |
| --- | --- | --- | --- | --- |
| 1 | `_find_cancel_locator()` 修正安全邊界：當頁面存在 `<tr>` 表格列（`row_count > 0`）卻未於目標列內找到唯一取消按鈕時直接回傳 `None`，不再落入整頁 `page.locator(cancel_action)` 誤點側邊欄 `<a href="qryRes.do">查詢及取消掛號</a>` | `_find_cancel_locator` 限定僅於 `row_count == 0 and total_reservations == 1` 才做整頁 fallback；`_FakePage._refresh_selectors` 補齊含 `<a>` 的 `cancel_action` 計數後，新增單元／整合測試驗證單列無取消按鈕＋側邊欄連結回傳 `None` 並於 `cancel()` 安全回退 `qryRes.do` | `src/vghtpe_booking/browser.py:524-586`、`tests/test_browser.py:180-191,1132-1208` | 高 |
| 2 | `match_reservation()` 新增選用 `queue_number: str | None = None` 提示並於 `cancel()` 傳入 `booking_result.queue_number`（若有），區分同日同醫師同時段不同序號之預約且相容既有呼叫簽章 | `match_reservation` 在候選列有序號時嚴格比對 `queue_number`，未命中回傳 `None` 防誤刪；`cancel()` 就地與 `qryRes.do` 兩路徑皆傳入 `target_queue`；新增 `test_match_reservation_uses_optional_queue_number_hint` 通過 | `src/vghtpe_booking/parser.py:818-841`、`src/vghtpe_booking/browser.py:740-757,794-800`、`tests/test_parser.py:575-621` | 高 |
| 3 | `Makefile` 補上 `--env-file "$(ENV_FILE)"` 雙引號保護並將 `ENV_FLAG`、`CAFFEINATE`、`RUN_PREFIX` 改為 `=` 延遲展開，並精簡 `_format_date_variants` 未使用之無分隔符民國日期格式 | `make -n dry-run ENV_FILE="my env/.env"` 輸出 `uv run vghtpe-booking --dry-run --env-file "my env/.env"`；`make -n run` 與 `make help` 驗證通過；`_format_date_variants` 移除 `1160104` 格式 | `Makefile:4-6,15,18`、`src/vghtpe_booking/browser.py:252-272` | 高 |
| 4 | 已逐條回覆 `review.md` 4 項審查意見（採納並修正 #1、#2、#3，部分採納 #4 並說明模組內聚與測試獨立理由） | `review.md` 表格 4 列均已填寫處理結果；測試資料全數匿名化（`****0000`、`王**`、`周醫師`、`陳醫師`、`王小明`） | `team/cockpit/questions/20261212-live-cancel-in-place/work/review.md:59-64` | 高 |
| 5 | 審查修正後全套單元／整合／E2E 測試、`ruff` 與 `mypy` 全數通過 | `ruff check src tests`：`All checks passed!`；`mypy`：`Success: no issues found in 13 source files`；`pytest -v`（於允許 `127.0.0.1` 迴環連線環境重跑）：`443 passed in 148.93s`（含原 441 項與本次新增 2 項） | `team/cockpit/questions/20261212-live-cancel-in-place/work/test.log` | 高 |

## 變更檔案摘要（`git diff --stat` ＋ `Makefile`）

- `src/vghtpe_booking/browser.py` | 177 +++++++++++++++----
- `src/vghtpe_booking/parser.py` | 370 +++++++++++++++++++++++++++++++++++-----
- `tests/test_browser.py` | 387 +++++++++++++++++++++++++++++++++++++++++-
- `tests/test_parser.py` | 337 ++++++++++++++++++++++++++++++++++++
- （已追蹤 4 檔合計 `1194 insertions(+), 77 deletions(-)`；另含未追蹤 `Makefile:4-6` 修正）

## 沙盒與允許環境註記

- `ruff check src tests`、`mypy`、`make -n dry-run ENV_FILE="my env/.env"`、`make -n run`、`make help` 及非網路測試（`tests/test_parser.py`、`tests/test_browser.py -k "not against_fake_vghtpe_server"` 共 44 項）皆先於標準沙盒通過驗證。
- 沙盒內執行 `pytest -x -q` 於首個 `127.0.0.1` 迴環測試（`test_real_playwright_chrome_hitl_against_fake_vghtpe_server`）回報 `net::ERR_ACCESS_DENIED`，故依作業規範於允許迴環連線環境重跑完整 `uv run pytest -v`，結果 `443 passed in 148.93s`，完整輸出紀錄於 `work/test.log`。

## 重跑命令

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
make -n dry-run ENV_FILE="my env/.env"
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v
```
