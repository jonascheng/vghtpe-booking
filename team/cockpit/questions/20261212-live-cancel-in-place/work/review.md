status: draft

# 審查意見

- 審查者：reviewer
- 輪次：1 / 2
- 結論：**無 blocker，1 項 `major` 安全邊界問題建議本輪修正、4 項 `minor` 改善建議**（詳見下方意見清單）。
- 審過的檔案：
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/Makefile`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261212-live-cancel-in-place/work/evidence.md`
- 唯讀驗證結果：
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run ruff check --no-cache src tests`：`All checks passed!`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run mypy --cache-dir=/tmp/mypy-cache`：`Success: no issues found in 13 source files`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run pytest -p no:cacheprovider tests/test_parser.py tests/test_browser.py -k "not against_fake_vghtpe_server and not test_real_"`：`42 passed, 1 deselected in 0.30s`
  - `make -n help` / `make -n dry-run` / `make -n dry-run ENV_FILE=.env.mom` / `make -n run` / `make help`：執行正常（macOS 正確串接 `/usr/bin/caffeinate -i`）。
  - Herdr socket 合規檢查（`grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' team/cockpit/questions/20261212-live-cancel-in-place/work`）：無違規命中。
  - 沙盒外完整迴環／E2E 測試引用 `work/test.log` 紀錄：`441 passed in 142.92s`（沙盒內阻擋 `127.0.0.1` 迴環伺服器）。

## Standards

- **專案規範與領域知識**（`AGENTS.md`、`GLOSSARY.md`、`team/knowledge/vghtpe-booking-domain.md`）：
  - 無違反合規／HITL 規範。測試資料全數匿名化（`****0000`、`王**`、`周醫師`、`陳醫師`、`王小明`；`tests/test_parser.py:516-571`、`tests/test_browser.py:956-1117`）。
  - **Soft standard（`minor`）**：`team/knowledge/vghtpe-booking-domain.md:29` 建議將 DOM Selector 集中於 `src/vghtpe_booking/vghtpe_config.py`（`VghtpeSelectors`）；本次新增／改動在 `parser.py:559,566,767` 與 `browser.py:546,560` 仍直接硬編碼 `table.reservation-table`、`[data-cancel-token]`、`input[name="regKey"]` 與 `"tr"`。
- **程式碼品質與 Fowler Smell 基準（Judgement Calls）**：
  1. **Duplicated Code（`src/vghtpe_booking/browser.py:549-581` vs `src/vghtpe_booking/parser.py:591-617`；`tests/test_parser.py:517-543` vs `tests/test_browser.py:957-979`）**：兩處各自過濾 `"已取消"` 並比對日期／醫師／序號；10 欄 `record-table` HTML 在兩支測試檔完整重複。
  2. **Feature Envy / Primitive Obsession（`src/vghtpe_booking/browser.py:252-273,558-577`、`src/vghtpe_booking/parser.py:540-555,581-599`）**：`_format_date_variants` 產生 12 種原始字串供子字串比對（其中無分隔符／未補零民國日期如 `1160104` 與 `parser._extract_date_from_text` 未對稱，屬 **Speculative Generality**）；`_find_result_table_header` 與 `_parse_header_mapped_rows` 以字串鍵值 `dict[str, int]` 傳遞欄位位置。
  3. **Data Clumps（`src/vghtpe_booking/browser.py:696-698,748-750,783`）**：`(target_date, target_doctor, target_session)` 在多處呼叫間結伴傳遞。

## Spec

- **核心規格覆蓋**：
  - `parse_reservations()` 已完整支援 10 欄實站表格表頭對齊並過濾 `已取消` 列、僅保留 `已掛號` 列，且完整保留既有 `table.reservation-table` 6 欄（有表頭／無表頭）向後相容性（`src/vghtpe_booking/parser.py:540-618,762-815`、`tests/test_parser.py:156-207,233-244,516-571`）。
  - `cancel()` 優先讀取當前頁面並走就地取消，找不到匹配列或取消按鈕時回退 `qryRes.do`（`src/vghtpe_booking/browser.py:718-800`、`tests/test_browser.py:956-1074`）。
- **範圍外延伸（Scope Check）**：
  - `Makefile:1-25` 未列於 `brief.md:14-25`，係依本次任務卡 `20261212-002` 一併納入審查。
- **實作邊界缺陷**：
  1. **Major — `_find_cancel_locator()` 在 `total_reservations == 1` 時可能誤點側邊欄 `<a href="qryRes.do">查詢及取消掛號</a>`（`src/vghtpe_booking/browser.py:546-586`、`src/vghtpe_booking/vghtpe_config.py:150-153`）**：
     - `VghtpeSelectors.cancel_action` 包含 `a:has-text("取消")`，會命中北榮頁面左側導覽列固定連結 `<a href="qryRes.do">查詢及取消掛號</a>`。當頁面僅有 1 筆 `已掛號` 列（`total_reservations == 1`）且該列內無可點取消按鈕（例如已逾取消期限顯示「已逾取消期限」、或日期文字格式未命中）時，`<tr>` 迴圈取得 `matching_buttons == []`，接著仍落入 `browser.py:583-586`（`if total_reservations == 1: loc = page.locator(self._config.selectors.cancel_action)`），若全頁僅側邊欄連結符合 `a:has-text("取消")`（`count() == 1`），便會誤點導覽列連結而非安全回傳 `None` 走 `qryRes.do` 回退（`_FakePage` 因未自動為 `a:has-text("取消")` 計數而未測出此情境，已以 Python 實測重現）。
     - 建議修正：當頁面存在 `<tr>` 表格列（`row_count > 0`）或已進入表格列比對卻未於目標列內找到唯一取消按鈕時，直接回傳 `None`，不應再退回整頁範圍的 `page.locator(cancel_action)`（`total_reservations == 1` 全頁 fallback 僅於無 `<tr>` 時保留，或限定只查 `tbody tr` 內之 `button`/`input`）。
  2. **Minor — `cancel()` 未核對 `booking_result` 與 `request` 一致性且未傳入 `queue_number`（`src/vghtpe_booking/browser.py:727-756`、`src/vghtpe_booking/parser.py:818-837`）**：
     - 若傳入的 `booking_result` 與 `request` 目標不一致，`727-741` 行會優先採用 `booking_result` 欄位（預先存在邏輯）；另 `match_reservation()` 無 `queue_number` 參數，當同日同醫師同時段有多筆 `已掛號` 時只會取 `candidates[0]` 再交由 `_find_cancel_locator` 處理，若直接把 `booking_result.queue_number` 納入篩選或在 `booking_result` 與 `request` 衝突時回退／報錯會更嚴謹。
  3. **Minor — `_find_cancel_locator()` 列比對未檢查午別與診間邊界（`src/vghtpe_booking/browser.py:552-571`）**：
     - 僅比對日期、醫師、`queue_number` 與 `"已取消" not in row_text`；若同日同醫師有兩診且一筆的 `queue_number` 剛好等於另一筆的診間號（如 `105`），`queue_re` 可能同時命中兩列而回傳 `None`（安全回退 `qryRes.do`，不會誤刪）。
  4. **Minor — `Makefile` 引數未加引號與無條件執行 `$(shell ...)`（`Makefile:4-6,15,18`）**：
     - `ENV_FLAG := $(if $(ENV_FILE),--env-file $(ENV_FILE),)` 在 `ENV_FILE` 含空白時會斷開，建議改為 `--env-file "$(ENV_FILE)"`；另 `CAFFEINATE := $(shell ...)` 目前會在 `make help`／`make lint` 時也執行子殼層，可改為 `=` 延遲展開或僅於 `run` 內判斷。

## 軸線摘要

- Standards：4 項 `minor`（軟性規範＋Fowler smell 改善建議，無 `blocker`／`major`）。
- Spec：1 項 `major`、3 項 `minor`（無 `blocker`；最需修正為 `browser.py:583-586` 在 `total_reservations == 1` 時落入整頁 `cancel_action` 可能誤點側邊欄「查詢及取消掛號」）。

## 審查意見清單

| # | 等級（blocker/major/minor） | 檔:行 | 問題 | 驗證法 | 處理（被審者填：採納／不採納＋理由） |
| --- | --- | --- | --- | --- | --- |
| 1 | major | `src/vghtpe_booking/browser.py:546-586`、`src/vghtpe_booking/vghtpe_config.py:150-153` | `cancel_action` 含 `a:has-text("取消")`，會命中側邊欄 `<a href="qryRes.do">查詢及取消掛號</a>`。當 `total_reservations == 1` 且 `<tr>` 迴圈未找到按鈕（例如該列已逾取消期限無按鈕）時，落入 `583-586` 行整頁搜尋 `cancel_action` 會誤回傳側邊欄連結而非 `None`。 | 以含 `<nav><a href="qryRes.do">查詢及取消掛號</a></nav>` 及 1 筆無取消按鈕之 `已掛號` 列的 HTML 驗證 `_find_cancel_locator(..., total_reservations=1)`，確認修後回傳 `None` 並於 `cancel()` 正確回退 `qryRes.do`。 | **採納**：已於 `_find_cancel_locator()` 修正：當 `not token` 且頁面存在 `<tr>` 列（`row_count > 0`）卻未於目標列內找到唯一取消按鈕時直接回傳 `None`，僅於 `row_count == 0` 且 `total_reservations == 1`（無 DOM 表格列之單元測試樁）保留整頁 fallback；同時強化 `_FakePage._refresh_selectors()` 自動計算含 `<a>` 的 `cancel_action` 數量並補齊 `test_find_cancel_locator_ignores_sidebar_cancel_link_when_single_row_has_no_button` 驗證回傳 `None` 且 `cancel()` 回退 `qryRes.do`。 |
| 2 | minor | `src/vghtpe_booking/browser.py:727-756`、`src/vghtpe_booking/parser.py:818-837` | `cancel()` 未校驗 `booking_result` 與 `request` 是否衝突（會優先採用 `booking_result` 欄位），且 `match_reservation()` 未納入 `booking_result.queue_number`，同日同醫師同時段多筆 `已掛號` 時只取 `candidates[0]`。 | 檢視 `cancel()` 傳入不符之 `booking_result` 時是否應以 `request` 為準或回退 `qryRes.do`，並評估替 `match_reservation` 增加選用 `queue_number` 提示。 | **採納**：已於 `match_reservation()` 新增選用參數 `queue_number: str | None = None`（保留原 3–4 參數呼叫簽章相容性），在候選列有序號欄位時精準篩選符合之序號（未命中時回傳 `None` 防誤刪），並由 `browser.py` `cancel()` 傳入 `booking_result.queue_number`（保留既有 `booking_result` 優先以相容現有測試），另補齊 `test_match_reservation_uses_optional_queue_number_hint`。 |
| 3 | minor | `Makefile:4-6,15,18` | `ENV_FLAG` 中的 `$(ENV_FILE)` 未加雙引號，路徑含空白時會拆成多參數；`CAFFEINATE := $(shell ...)` 會在 `make help`／`make lint` 等不需防睡眠的目標也觸發 shell 檢查。 | 執行 `make -n dry-run ENV_FILE="my env/.env"` 驗證引號保護與 `make help` 行為。 | **採納**：已於 `Makefile` 將 `ENV_FLAG` 改為 `--env-file "$(ENV_FILE)"`，並將 `ENV_FLAG`、`CAFFEINATE`、`RUN_PREFIX` 改用 `=` 延遲展開，經 `make -n dry-run ENV_FILE="my env/.env"`、`make -n run` 與 `make help` 實測通過。 |
| 4 | minor | `src/vghtpe_booking/parser.py:540-618,767-770`、`src/vghtpe_booking/browser.py:252-273,549-581` | `parser.py:559,566,767` 與 `browser.py:546,560` 直接硬編碼 selector；`_format_date_variants` 產生部分 `parser` 未使用的格式；`browser.py` 與 `parser.py` 存在重複列比對邏輯，兩支測試檔亦重複 10 欄表格 HTML。 | 檢視程式碼重構可行性並維持 `ruff`、`mypy` 與 `pytest` 全數通過。 | **部分採納**：已移除 `_format_date_variants` 中未使用的無分隔符民國格式（`1160104`）；其餘內部 HTML 表格 selector（`table.reservation-table`、`[data-cancel-token]`、`tr`）與各自測試檔 fixture 維持原地放置以保持模組內聚（`VghtpeSelectors` 專責 Playwright 操作表單與動作 selector）及測試檔案獨立不跨檔耦合。 |
