status: draft

# 任務卡 20261208-007-coder-m2-vghtpe-hitl

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking
- 目標：完成 Milestone 2（VGHTPE 端點與選擇器設定、純函式 HTML 解析器與 Fixtures、抽象 `BookingClient` 與 Playwright 可見瀏覽器人機協作 HITL 引擎、本地 Fake VGHTPE HTTP Server 與完整單元／整合測試），並補上 `__main__.py`，更新 `evidence.md` 與 `work/m2-test.log`。
- 材料：
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/brief.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/scout-vghtpe-flow.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/qa-report.md
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **嚴格合規（零破解／零繞過）**：嚴禁任何自動辨識、OCR、求解或繞過圖形驗證碼（CAPTCHA）或 Cloudflare Managed Challenge 之程式碼、stealth 偽裝外掛或反偵測 hack。遇 Cloudflare 挑戰或圖形驗證碼一律暫停並提示使用者在可見瀏覽器手動完成。
  - **嚴格 TDD**：先寫失敗測試再寫實作（Red-Green-Refactor）；所有既有的 151 項 M1 測試（含 `tests/test_qa_m1_acceptance.py`）必須保持全數通過。
  - **依賴管理**：使用 `uv add` 加入 `beautifulsoup4`、`playwright`（及必要之 dev 型別存根如 `types-beautifulsoup4`），更新 `pyproject.toml` 與 `uv.lock`。**勿修改任何正式文件**（`<REPO>/AGENTS.md`、`<REPO>/CLAUDE.md`、`<REPO>/README.md`、`<ROOT>/AGENTS.md`）。
  - **核心規格（M2）**：
    1. **集中式站台設定**（`vghtpe_config.py`）：
       - 預設 `base_url = "https://www6.vghtpe.gov.tw/reg"`（支援覆寫為本地測試伺服器 URL）。
       - 集中管理所有路徑（`home.do`、`sectList.do`、`opdTimetable.do`、`qryRes.do`、`regResultRuturn.do` 保留站方原字 `Ruturn`、`validateCaptcha.do`、`captcha.jpg`）、DOM Selector 與表單欄位名（`oregForm`、`regKey`、`regDocName`、`regDate`、`regRoomNo`、`pid`、`pbirth_mm`、`pbirth_dd`、`inputCode` 與選用密碼／出生年欄位）、最小請求節流間隔（`min_request_interval_seconds >= 1.2`）與瀏覽器啟動選項（預設支援本機已安裝 Chrome `channel="chrome"` 或可配置切換）。
    2. **純函式 HTML 解析器**（`parser.py`）與 `tests/fixtures/`：
       - `is_cloudflare_challenge(html, title="") -> bool`：偵測 Cloudflare Managed Challenge（`_cf_chl_opt`、`challenges.cloudflare.com`、`請稍候...`/`Just a moment...`）。
       - `has_image_captcha(html) -> bool`：偵測 `captcha.jpg` 或 `input[name="inputCode"]`。
       - `parse_department_list(html) -> list[DepartmentOption]` 與 `resolve_department(options, query) -> DepartmentOption | None`（支援精準與子字串名稱或代碼匹配）。
       - `parse_timetable(html) -> list[ClinicSlot]`：解析 `opdTimetable.do` 之上午／下午／夜診時段表，抽出 `regKey`、`regDocName`、`regDate`、`regRoomNo`（清理 `<br/>` 與空白）、日期、午別及狀態（`AVAILABLE`、`FULL`、`FULL_CLOSED`、`CANCELLED`、`ON_LEAVE`、`PAST_CUTOFF`），並實作 `match_clinic_slot(slots, visit_date, doctor_name, session)` 精準配對。
       - `parse_booking_result(html) -> BookingResult`：精準辨識成功（看診號碼、診間、日期午別、醫師）與各項失敗原因（`FULL`、`CLOSED_OR_LEAVE`、`PAST_CUTOFF`、`CAPTCHA_INVALID`、`DUPLICATE_BOOKING`、`PATIENT_NOT_FOUND`、`SUSPENDED`、`UNKNOWN_ERROR`），錯誤摘要不得洩漏個資。
       - `parse_reservations(html) -> list[ReservationRecord]` 與 `parse_cancel_result(html) -> CancelResult`：解析 `qryRes.do` 預約清單、匹配欲取消門診並解析取消結果頁。
    3. **抽象介面與 Playwright HITL 瀏覽器引擎**（`browser.py`）：
       - 定義 `BookingClient` Protocol（`prewarm()`、`book(request)`、`cancel(request, booking_result)`、`close()`），方便 M3 與單元測試注入 Fake。
       - 實作 `PlaywrightHitlBookingClient`（預設 `headless=False` 可見視窗，測試可配置 `headless=True` 連本地 Fake Server，且明確禁止連線至真實 `www6.vghtpe.gov.tw` 進行自動化測試）：
         - `prewarm()`：開啟瀏覽器進入 `home.do`，若遇 Cloudflare 挑戰則暫停透過 callback 通知使用者於瀏覽器手動完成，並以 ≥ 1.2s 節流等待進入真實頁面。
         - `book(request)`：依科別導航 `sectList.do?type=return` → `opdTimetable.do?page=1`（若找不到目標日期再查 `page=2`，遵守 ≥ 1.2s 節流與 HTTP 429 處理）→ 匹配目標門診（若額滿／停診／請假／逾時／查無醫師則直接回傳結構化失敗 `BookingResult`，無須打擾使用者）→ 若可掛號則自動勾選對應 `regKey` 並代填 `pid`、`pbirth_mm`、`pbirth_dd`（及選用密碼若欄位存在）→ 偵測圖形驗證碼時暫停透過 callback 提示使用者於可見視窗手動輸入驗證碼並送出 → 等待結果頁載入後呼叫 `parse_booking_result` 回傳結果。
         - `cancel(request, booking_result)`：導航 `qryRes.do` → 若遇 Cloudflare 則 HITL 暫停 → 自動代填證號、生日（與選用密碼）→ 若遇圖形驗證碼則 HITL 暫停待使用者完成查詢 → 解析預約清單定位目標門診並觸發取消（處理 JS `confirm` dialog）→ 等待結果頁載入並回傳 `CancelResult`。
         - 所有 log 透過 `vghtpe_booking.browser` logger 且嚴禁記錄明文個資；處理瀏覽器提前關閉、逾時與中斷。
    4. **補齊 `src/vghtpe_booking/__main__.py`**：讓 `uv run python -m vghtpe_booking` 正常啟動 CLI。
    5. **本地 Fake VGHTPE HTTP Server**（`tests/fake_vghtpe_server.py`）與整合測試：
       - 啟動於 `127.0.0.1:0`（零外部網路），模擬 `home.do`（含可切換之 Cloudflare 挑戰頁）、`sectList.do`、`opdTimetable.do`（`page=1,2`、多種門診狀態）、`captcha.jpg`、`validateCaptcha.do`、`regResultRuturn.do`（含 Session Cookie 檢核與各類結果）、`qryRes.do`（驗證碼登入、預約清單與取消確認）。
       - 整合測試以 `PlaywrightHitlBookingClient`（或使用本機 Chrome headless 指向 `127.0.0.1` Fake Server；若環境不允許瀏覽器啟動則清楚標記並確保協議／Controller 整合測試全過）驗證 Cloudflare 暫停等待、表單代填、驗證碼 HITL 暫停與模擬人工送出、成功／失敗解析與取消流程。
  - **交接流程**：完成實作、全套測試（`pytest`、`ruff check .`、`mypy src`）並追加 M2 證據至 `evidence.md` 與 `work/m2-test.log` 後回報 `team-lead`，由 `team-lead` 安排 `reviewer` 審查。
- 產出位置：
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m2-test.log
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md」
