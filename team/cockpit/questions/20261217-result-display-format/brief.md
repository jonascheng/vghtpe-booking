status: draft

# 優化掛號成功與取消成功（含失敗）終端訊息排版與色碼區塊顯示

- **提問者／原話**：老闆（Jonas）於 2026-12-17 提出兩項需求：
  1. 「現在會等待我核對送出Enter, 改成自動幫我點選掛號, 避免沒有人看守時超時而結束」
  2. 「掛號成功後的訊息排版要容易閱讀，目前一整串訊息不好閱讀跟理解，可以的話可以利用一些色碼區塊區分 ... 成功跟取消訊息都要優化」
- **分支基準**：`main`（實作時另開新分支如 `feat/result-display-format`）

## 需求範疇與合規界線

### 需求 1（圖形驗證碼自動送出）：不予實作（受合規與系統規則阻擋）
- **原因**：
  1. 系統硬性安全規範禁止以任何工具／腳本自動求解、點擊通過或繞過 CAPTCHA／防機器人驗證；無人看守下「辨識驗證碼＋自動點擊掛號送出」屬自動通過 CAPTCHA 關卡。
  2. 專案已採納 [ADR 0001](file:///Users/jonas/Git/personal/vghtpe-booking/docs/adr/0001-captcha-assist-human-submit.md)（`docs/adr/0001-captcha-assist-human-submit.md`）與 `team/knowledge/vghtpe-booking-domain.md` 明文規定「工具永遠不替使用者送出含驗證碼的表單」。
- **可選合規替代（待老闆確認是否順帶納入）**：
  - 選項 A：僅調整等待逾時設定（目前 `VghtpeConfig.hitl_timeout_seconds = 300.0` 秒寫死未開放設定，可開放 `--hitl-timeout` / `VGHTPE_HITL_TIMEOUT` 讓使用者自訂更長等待時間）。
  - 選項 B：驗證碼代填就緒時發出終端響鈴（`\a`）或 macOS 系統通知（`osascript`），提醒使用者立即核對並按 Enter。
  - 選項 C：暫不更動驗證碼流程，本案卷僅處理需求 2。

### 需求 2（掛號與取消結果訊息排版與色碼區塊）：本案卷實作目標

## 根因分析（Provenance）
1. **`parser.py` 原始純文字直接塞入 `detail`**：
   - `parse_booking_result()`（`src/vghtpe_booking/parser.py:674-759`）與 `parse_cancel_result()`（`src/vghtpe_booking/parser.py:844-867`）將 `_extract_main_soup_and_text()` 壓平成單行的整頁文字（含重複標題 `臺北榮民總醫院複診預約掛號查詢及取消服務`、`跳到主要內容`、`病歷號/姓名/代碼` 及整張 `掛號紀錄查詢結果` 10 欄歷史表）原樣放入 `detail`。
   - `parse_cancel_result()` 未抽取任何結構化欄位（日期、午別、科別、醫師、診間、序號、位置、狀態代碼、紀錄表）。
   - `_RESULT_HEADER_ALIASES`（`src/vghtpe_booking/parser.py:48-67`）尚未涵蓋 `星期`、`位置` 欄位。
2. **`console.py` 缺乏區塊視覺層級與紀錄表渲染**：
   - `format_booking_result()`（`src/vghtpe_booking/console.py:74-97`）在輸出結構化欄位後仍直接印出 `訊息：{result.detail}`，造成實站頁整串文字黏成一大坨。
   - `format_cancel_result()`（`src/vghtpe_booking/console.py:175-184`）僅輸出 `詳細說明：{detail}`，毫無摘要卡片或表格排版，且沒有 ANSI 色碼區塊區分。

## 設計規格

1. **領域模型擴充（`src/vghtpe_booking/models.py`，完全向後相容）**：
   - 新增 `@dataclass(frozen=True) class ResultRecord`：
     - `visit_date: date | None = None`
     - `weekday: str | None = None`
     - `department: str | None = None`
     - `session: SessionPeriod | None = None`
     - `room_number: str | None = None`
     - `doctor_name: str | None = None`
     - `queue_number: str | None = None`
     - `location: str | None = None`
     - `status: str | None = None`
   - `BookingResult` 新增選填預設欄位：
     - `location: str | None = None`
     - `status_code: str | None = None`
     - `records: tuple[ResultRecord, ...] = ()`
   - `CancelResult` 新增選填預設欄位：
     - `visit_date: date | None = None`
     - `session: SessionPeriod | None = None`
     - `department: str | None = None`
     - `doctor_name: str | None = None`
     - `room_number: str | None = None`
     - `queue_number: str | None = None`
     - `location: str | None = None`
     - `status_code: str | None = None`
     - `records: tuple[ResultRecord, ...] = ()`

2. **解析器強化（`src/vghtpe_booking/parser.py` 與 `src/vghtpe_booking/browser.py`）**：
   - `_RESULT_HEADER_ALIASES` 補上 `"星期": "weekday"`、`"位置": "location"`、`"看診位置": "location"`、`"診間位置": "location"`。
   - 抽取頁面所有掛號紀錄列（同時保留 `已掛號` 與 `已取消` 列）存入 `records`，並抽取狀態代碼（如 `OK00`）至 `status_code`；`parse_booking_result()` 選取本次掛號紀錄時維持僅從 `已掛號` 列挑選，同時填寫 `location`、`status_code`、`records`。
   - `parse_cancel_result()` 新增選填參數 `target_visit_date`、`target_doctor_name`、`target_session`、`target_queue_number`，解析 `status_code`、`records` 及對應被取消之目標紀錄欄位；`browser.py` 的 `_click_cancel_and_parse()` 傳入對應目標資訊（若無對應表列則僅保留 `detail`）。
   - 維持 `detail` 遮罩與原有失敗判定邏輯不變，確保既有 `test_parser.py` 全部相容。

3. **終端區塊排版與 ANSI 色碼（`src/vghtpe_booking/console.py`，零新增第三方套件）**：
   - 新增色碼自動判斷函式（尊重 `NO_COLOR`、`FORCE_COLOR`、`TERM=dumb` 與 `sys.stdout.isatty()`）：
     - `format_booking_result(result, *, color: bool = False)` / `format_cancel_result(result, *, color: bool = False)` 預設純文字（易測試且無逃脫碼污染），`notify_booking_result(..., color: bool | None = None)` / `notify_cancel_result(..., color: bool | None = None)` 在 `color is None` 且 `output_fn is print` 時自動依 TTY 啟用色碼。
   - **視覺區塊與色碼設計**（使用標準 ANSI SGR 色碼 + `unicodedata.east_asian_width` CJK 對齊）：
     - **掛號成功**：綠色標題區塊（含 `掛號成功` 與 `代碼：OK00` 標籤）→ 「本次掛號資訊」區塊（看診日期含午別、科別、醫師、診間、位置、粗體亮顯看診號；維持 `看診號：...` 等相容字串）→ 若有 `records`，另起「掛號紀錄」對齊表格區塊（`已掛號` 綠字亮顯且標註本次、`已取消` 灰暗字弱化）；僅在無 `records` 且有簡短 `detail` 時顯示 `訊息：...`（不再傾印整頁原始表格文字）。
     - **取消成功**：青色／黃色標題區塊（與掛號成功綠色清楚區隔，含 `取消成功` 與 `代碼：OK00` 標籤）→ 「已取消掛號資訊」區塊（日期午別、科別、醫師、診間、位置、看診號）→ 若有 `records`，另起「最新掛號紀錄」對齊表格區塊（標示各筆最新狀態：`已取消` 灰／黃字、`已掛號` 綠字）；若無結構化欄位與 `records`，回退顯示 `詳細說明：{detail}`。
     - **掛號失敗 / 取消失敗**：紅色標題區塊（含失敗標題、原因分類、精簡詳細說明），與成功區塊風格一致。
   - **個資安全**：所有欄位與表格輸出經 `mask_sensitive_text`／遮罩保護，不外洩身分證、生日、密碼。

4. **TDD 測試覆蓋**：
   - `tests/test_parser.py`：覆蓋實站 10 欄頁面（同含多筆 `已取消` 與目標 `已掛號`／取消後全變 `已取消`）的 `records`、`location`、`status_code` 與 `parse_cancel_result` 結構化抽取。
   - `tests/test_console.py`：覆蓋 `format_booking_result` 與 `format_cancel_result` 的純文字與 `color=True`（ANSI 色碼存在、NO_COLOR/非 TTY 關閉、CJK 對齊、無原始冗長頁首 `跳到主要內容` 傾印、結構化欄位與紀錄表呈現）。
   - `tests/test_browser.py`：確認 `_click_cancel_and_parse` 傳遞目標資訊並正確填入 `CancelResult`。
   - 全套回歸：`uv run pytest -v`、`uv run ruff check src tests`、`uv run mypy`。

## 子問題（每條能被證偽）

1. **Q1（實站 HTML 結構化解析）**：將老闆提供的實站風格 10 欄結果頁（含 `病歷號`/`姓名`/`代碼：OK00`、多筆 `已取消` 與 1 筆目標列）分別送入 `parse_booking_result()` 與 `parse_cancel_result()`，是否能準確解析出 `location`、`status_code`、完整 `records` 與目標被取消預約欄位？
   - *證偽標準*：任一欄位錯位、缺漏 `location`/`status_code`/`records`，或 `parse_cancel_result` 未抽出已取消目標列即證偽。
2. **Q2（終端區塊排版與去除冗長原頁傾印）**：對結構化 `BookingResult`（成功）與 `CancelResult`（成功）呼叫 `format_booking_result` / `format_cancel_result` 時，是否分段呈現「狀態標頭區塊 → 本次／已取消資訊卡片 → 對齊的掛號紀錄表」，且不再傾印「跳到主要內容／重複醫院標題／整串單行表格」？
   - *證偽標準*：輸出仍出現單行原始整頁傾印或未呈現清晰區塊／紀錄表即證偽。
3. **Q3（色碼區塊與 TTY / NO_COLOR 相容）**：`color=True` 時是否包含區分成功（綠）／取消（青或黃）／失敗（紅）／已取消列（灰）之 ANSI 色碼，且 `color=False`、非 TTY 或設定 `NO_COLOR=1` 時不輸出任何 `\x1b[` 逃脫碼？
   - *證偽標準*：色碼未區分狀態，或非 TTY／`NO_COLOR` 洩漏 ANSI 逃脫碼即證偽。
4. **Q4（既有測試與靜態檢查向後相容）**：全套既有的 `pytest`（含 `test_qa_m3_acceptance.py`）、`ruff` 與 `mypy --strict` 是否全數通過且未引入新外部依賴？
   - *證偽標準*：任一既有測試、lint 或型別檢查失敗，或 `pyproject.toml` 新增依賴即證偽。

## 假設與推翻條件

| 假設 | 什麼結果會推翻它 | 緩解設計 |
| --- | --- | --- |
| H1：實站掛號與取消結果頁皆使用表頭含 `日期/星期/科別/時段/診間/醫師/序號/位置/狀態` 之表格，且可能含空病歷號（如取消後 `病歷號：`） | 出現不含表頭或結構不同之簡易成功頁 | 簡易頁回退既有 labeled-fields / `detail` 顯示，不強制要求 `records` 非空 |
| H2：終端環境（macOS Terminal / iTerm2 / Ghostty / VS Code）皆支援標準 ANSI 16 色 SGR 色碼，且自動化測試與導向檔案時 `stdout.isatty()` 為 `False` | 測試環境 `pytest` 擷取輸出時意外印出 ANSI 碼導致字串斷言失敗 | `format_*` 預設 `color=False`，`notify_*` 僅於 `output_fn is print` 且 `sys.stdout.isatty()` 且未設 `NO_COLOR` 時自動開色 |
| H3：既有測試（含 `test_qa_m3_acceptance.py:184` 的 `看診號：15`、`208診間`）仰賴純文字關鍵字與冒號格式 | 改動欄位標籤格式造成 `test_qa_m3_acceptance.py` 或 `test_e2e_cli.py` 失敗 | 卡片欄位保留 `看診日期：`、`科別：`、`醫師：`、`診間：`、`看診號：`、`掛號成功`、`取消成功` 等關鍵字格式 |

## 資料源與預估成本（取自 dry-run）
- 資料源：本地程式碼（`src/vghtpe_booking/{models,parser,browser,console}.py`）、匿名化 HTML fixtures 與本地 `FakeVghtpeServer`（零實院連線）。
- 預估成本：純本地 Python 程式碼與單元／整合測試修改，無外部 API 呼叫費用。

## 要叫的臨時角色
- 無（由常駐 `coder`、`reviewer`、`qa` 依序完成）。

## 閘門 1
- 老闆核准原話與時間：`2026-12-17T07:48:03+08:00` 老闆回覆：「`需求 1 用github issue記錄下來，需求2照計劃開工`」（需求 1 已立 GitHub Issue #2：`https://github.com/jonascheng/vghtpe-booking/issues/2`；需求 2 放行開工）

## 閘門 2
- 老闆核准原話與時間：`2026-12-17T08:24:08+08:00` 老闆回覆：「`核准發布 PR`」
