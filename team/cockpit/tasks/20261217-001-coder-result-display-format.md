status: draft

# 任務卡 20261217-001-coder-result-display-format

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/brief.md
- 目標：依案卷 `brief.md` 規格，以 TDD 完成掛號成功／取消成功（含失敗）之結構化解析與 ANSI 色碼區塊終端排版，並通過全套 `pytest`、`ruff`、`mypy` 驗證。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/models.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_qa_m3_acceptance.py`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  1. **開新分支**：自 `main` 切出 `feat/result-display-format` 開發（若已存在則切過去）。
  2. **零新增依賴**：不可修改 `pyproject.toml` 新增任何第三方套件；色碼與寬度對齊使用標準 ANSI SGR 與標準庫 `unicodedata.east_asian_width`。
  3. **TDD 開發**：先在 `tests/test_parser.py`、`tests/test_console.py`、`tests/test_browser.py` 補寫失敗測試，再實作功能使測試全綠。
  4. **核心規格（須對齊 `brief.md`）**：
     - `models.py`：新增 frozen dataclass `ResultRecord`（`visit_date`, `weekday`, `department`, `session`, `room_number`, `doctor_name`, `queue_number`, `location`, `status`）；擴充 `BookingResult`（`location`, `status_code`, `records`）與 `CancelResult`（`visit_date`, `session`, `department`, `doctor_name`, `room_number`, `queue_number`, `location`, `status_code`, `records`），全部給預設值保持向後相容。
     - `parser.py`：
       - `_RESULT_HEADER_ALIASES` 加入 `星期`、`位置`、`看診位置`、`診間位置`。
       - 解析實站 10 欄結果表所有列（同時包含 `已掛號` 與 `已取消`）寫入 `records`，並抽取狀態代碼（如 `OK00`）至 `status_code`。
       - `parse_booking_result()` 維持僅從 `已掛號` 列挑選本次掛號紀錄並補填 `location`、`status_code`、`records`。
       - `parse_cancel_result()` 支援選填 `target_visit_date`、`target_doctor_name`、`target_session`、`target_queue_number`，抽出 `status_code`、`records` 及對應被取消目標列之欄位（取消後該列狀態為 `已取消`，須能精準比對）。
       - 維持既有 `detail` 遮罩與失敗判定相容性。
     - `browser.py`：`_click_cancel_and_parse()` 傳入對應目標預約提示（`target_visit_date`、`target_doctor_name`、`target_session`、`target_queue_number`）給 `parse_cancel_result()`。
     - `console.py`：
       - 實作色碼自動偵測 helper（`FORCE_COLOR` 非空強制開、`NO_COLOR` 存在或 `TERM=dumb` 關閉，否則看 `sys.stdout.isatty()`）。
       - `format_booking_result(result, *, color: bool = False)` 與 `format_cancel_result(result, *, color: bool = False)` 預設 `color=False`；`notify_booking_result(..., color: bool | None = None)` 與 `notify_cancel_result(..., color: bool | None = None)` 在 `color is None` 且 `output_fn is print` 時自動偵測是否開色。
       - 視覺區塊設計：
         - 掛號成功（綠色標頭區塊，含狀態代碼標籤）→ 本次掛號資訊卡片（保留 `看診日期：`、`科別：`、`醫師：`、`診間：`、`看診號：` 等關鍵字格式以維持既有測試如 `看診號：15`、`208診間` 相容；若有 `location` 可於診間同列或獨立「位置：」清楚呈現）→ 若有 `records`，呈現對齊的「掛號紀錄」表（`已掛號` 綠字亮顯且標記本次、`已取消` 灰暗字弱化），**不再傾印冗長的整頁 `訊息：...`**；若無 `records` 且有 `detail` 才顯示 `訊息：{result.detail}`。
         - 取消成功（青色或黃色標頭區塊，與掛號成功綠色區隔，含狀態代碼標籤）→ 已取消掛號資訊卡片 → 若有 `records`，呈現對齊的「最新掛號紀錄」表（清楚標示 `已取消` 與仍有效之 `已掛號` 列），不再傾印整頁 `詳細說明：...`；若無結構化欄位與 `records` 才回退顯示 `詳細說明：{detail}`。
         - 掛號失敗／取消失敗（紅色標頭區塊，含原因分類與詳細說明）。
       - 確保 CJK 全形與 ASCII 半形混排在終端表格中對齊工整。
  5. **安全邊界**：
     - 不可修改 `README.md`、`AGENTS.md`、`CLAUDE.md` 等正式文件。
     - 不可直連實院網站，所有測試皆使用匿名化 HTML fixtures 與本地伺服器。
     - **嚴禁執行 `git commit`、`git push` 或 `gh pr create`**。
  6. **驗證與證據**：
     - 執行 `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests`
     - 執行 `UV_CACHE_DIR=/tmp/uv-cache uv run mypy`
     - 執行 `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v`（將完整測試輸出存入 `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/work/test.log`）
     - 依 `templates/evidence.md` 寫 `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/evidence.md`，包含 `git diff --stat`、關鍵改動 `檔:行`、實際渲染預覽與測試重跑命令。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/evidence.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/evidence.md」
