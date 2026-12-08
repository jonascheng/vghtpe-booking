status: draft

# 實作臺北榮總（VGHTPE）Python (`uv`) 自動排程人機協作掛號與取消 CLI 工具

- **提問者／原話**：老闆（Jonas）—
  1. 實作一個 python (以 uv 為套件管理) 的專案
  2. 根據使用者提供的身份字號，出生年月日，科別，複診日期，看診醫生 自動排程，在開放掛號時自動完成掛號
  3. 通知使用者掛號結果，包括成功或失敗的原因
  4. 掛號成功後，若使用者回覆取消，則自動取消掛號
  - 團隊分工：先用 `scout` 及瀏覽器探索蒐集資訊 → 規劃開發及驗收計畫與里程碑 → `coder` TDD 開發測試 → `reviewer` 審查反覆修正 → `qa` 品質保證，迭代至目標完成。
- **老闆已確認設計決策（2026-12-08）**：
  - **驗證關卡處理（合規 HITL）**：排程＋可見瀏覽器人機協作（到點自動開啟可見瀏覽器並代填表單，Cloudflare Managed Challenge 與圖形驗證碼由使用者在可見視窗手動完成；嚴禁自動破解或繞過）。
  - **通知與回覆取消管道**：CLI / Console 互動輸出與指令輸入。
  - **排程執行模式**：手動啟動 CLI 常駐進程即可（不需 launchd / Docker 等系統服務整合）。
  - **敏感個資管理**：每次啟動時由 CLI 互動輸入，僅存於記憶體、log 遮罩個資、流程結束即清除，不寫入磁碟。

## 前置考證摘要（Provenance）
- `scout` 公開考證：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/scout-vghtpe-flow.md`
  - 官網入口：`https://www6.vghtpe.gov.tw/reg/home.do`、`sectList.do?type=return`、`opdTimetable.do`、`qryRes.do`、`regResultRuturn.do`（站方原字 `Ruturn`）。
  - 開放規則：可預約 27 天內（含當日）門診，每日 00:00（`Asia/Taipei`）開放新名額；當日網路截止時間為上午 10:00、下午 15:00、夜診 19:00。
- 實機無頭瀏覽器驗證（2026-12-08，`Google Chrome --headless=new --dump-dom https://www6.vghtpe.gov.tw/reg/home.do`）：
  - 實測確認 `www6.vghtpe.gov.tw/reg/home.do` 啟用 Cloudflare Managed Challenge（`cType: 'managed'`、`cZone: 'www6.vghtpe.gov.tw'`、Ray ID `a66cdb6219272722`），且掛號與取消頁具 `captcha.jpg` 圖形驗證碼。

## 子問題（每條能被證偽）
1. **Q1（排程與時程精準度）**：給定複診日期與看診午別，程式能否依北榮「27 天內、每日 00:00（Asia/Taipei）開放」規則正確計算開放時刻、提前預熱時間與當日截止時間，並在到達開放時刻時自動觸發掛號流程？
   - *證偽標準*：跨月、閏年、當日已開放、超過 27 天尚未開放、已逾掛號截止時間等測試案例任一計算錯誤即證偽。
2. **Q2（敏感個資零落盤與遮罩）**：使用者透過 CLI 互動輸入身分證字號、出生年月日等敏感資訊後，是否全程僅留存於記憶體、所有日誌與例外訊息均遮罩、且程式結束或 Ctrl+C 中斷時確實清除？
   - *證偽標準*：程式執行後工作目錄／暫存目錄出現含明文個資之檔案，或 log／repr 輸出洩漏完整身分證字號或生日即證偽。
3. **Q3（北榮頁面解析與 HITL 瀏覽器流程）**：面對北榮門診時段表（`opdTimetable.do`）、掛號結果頁與查詢取消頁（`qryRes.do`），程式能否正確定位目標醫師與時段、在 Cloudflare／圖形驗證碼處暫停交由使用者手動完成、代填非驗證碼欄位並精準解析成功（看診號／診間／日期）或各類失敗原因（額滿、額滿關診、停診、請假、逾時、驗證碼錯誤、重複掛號等）？
   - *證偽標準*：對標準化 Fixture 與本地 Fake VGHTPE 測試伺服器執行整合測試時，解析誤判、未於驗證關卡暫停、或包含任何自動破解／繞過驗證碼邏輯即證偽。
4. **Q4（Console 通知與回覆取消閉環）**：掛號成功並於 Console 顯示掛號詳情後，使用者回覆取消指令時，系統能否自動進入取消流程（HITL 完成驗證與取消操作）並回報取消成功或失敗原因？若掛號失敗或使用者選擇不取消，是否正確通知並安全清理退出？
   - *證偽標準*：E2E 測試中取消指令未觸發取消流程、狀態轉換錯亂或未回報最終取消結果即證偽。

## 假設與推翻條件

| 假設 | 什麼結果會推翻它 | 緩解設計 |
| --- | --- | --- |
| H1：北榮複診表單 `opdTimetable.do` 欄位為 `regKey`、`pid`、`pbirth_mm`、`pbirth_dd`、`inputCode`，action 為 `regResultRuturn.do` | 實機有頭瀏覽器通過 Cloudflare 後檢視 DOM，發現欄位名、出生年格式或 action URL 已更動 | 將 URL 與 DOM Selector 集中配置於獨立模組，且 HITL 可見視窗允許使用者手動補填未預期欄位 |
| H2：取消掛號頁 `qryRes.do` 同樣以證號、生日與圖形驗證碼登入並提供對應預約之取消動作 | 實機檢視 `qryRes.do` 發現需額外欄位（如完整西元出生年或網路掛號密碼）或二段確認視窗 | 預留可選欄位（完整出生年月日與選用網路掛號密碼），並處理瀏覽器 confirm dialog |
| H3：每日 00:00（Asia/Taipei）準時開放第 27 天名額，無固定跨日停機維護 | 實機於 23:55–00:05 出現頁面延遲更新或短暫錯誤 | 排程器支援可設定預熱啟動與節流重試（請求間隔 ≥ 1.2s，避開 HTTP 429） |
| H4：Playwright 啟動可見瀏覽器（優先支援本機已安裝之 Google Chrome `channel="chrome"` 或 Chromium）可讓使用者手動通過 Cloudflare Managed Challenge | 若 Cloudflare 阻擋 Playwright 預設啟動參數導致人工點選仍無法過關 | 支援切換系統 Chrome 與乾淨設定檔參數，並將瀏覽器驅動抽離為可替換介面 |

## 資料源與預估成本（取自 dry-run）
- **資料源**：
  - 開發與自動化測試階段：**完全使用本地 HTML Fixtures 與本地 Fake VGHTPE HTTP Server**（零真實醫院流量、零副作用）。
  - 實機操作：僅由使用者本人於需要掛號時執行 CLI 並在可見瀏覽器手動完成驗證。
- **依賴套件與環境成本**：
  - 本機已有 `uv`（`/opt/homebrew/bin/uv`）、`python3`、`/Applications/Google Chrome.app`。
  - Python 套件（由 `uv` 管理）：`playwright`、`beautifulsoup4`（或 `lxml`）、`pydantic`（或 dataclass 校驗）、`rich` / `typer`（CLI 互動），開發工具 `pytest`、`pytest-asyncio`、`ruff`、`mypy`。
  - 團隊派卡（`herdr`）與安裝 PyPI 套件時需於 sandbox 外執行網路／Unix socket 操作，將依規定最小化範圍請示執行。

## 開發與驗收里程碑計畫（Iterative TDD → Review → QA）

每一階段皆嚴格執行：`coder`（TDD 開發＋單元／整合測試＋`evidence.md`）→ `reviewer`（雙軸審查 `review.md`，最多兩輪）→ `qa`（驗收與回歸測試 `work/qa-report.md`）。

### Milestone 1：專案基礎建設、領域模型、排程器與 CLI 互動輸入
- **交付目標**：
  - `uv` 專案初始化（`pyproject.toml`、`uv.lock`、`src/vghtpe_booking/`、`tests/`、`ruff`/`mypy`/`pytest` 設定）。
  - 領域模型與驗證（身分證字號格式與檢核碼驗證、西元／民國出生年月日解析、科別／醫師／複診日期／午別／選用網路掛號密碼、個資遮罩與記憶體清除）。
  - 排程核心（`Asia/Taipei` 27 天開放時刻計算、提前預熱喚醒、當日截止判斷、可注入 `Clock` 與優雅取消）。
  - CLI 互動輸入介面與 Console 通知／取消詢問介面（不寫入磁碟）。
- **驗收條件**：`uv run pytest`、`uv run ruff check .`、`uv run mypy src` 全數通過；個資零落盤與日誌遮罩測試通過；`reviewer` 無 blocker；`qa` 階段驗收通過。

### Milestone 2：VGHTPE HTML 解析器與 HITL 可見瀏覽器引擎
- **交付目標**：
  - VGHTPE 頁面純函式解析器（科別列表、門診時段表 `opdTimetable.do`、掛號結果頁成功／失敗原因分類、`qryRes.do` 預約列表與取消結果頁），附完整結構化 HTML Fixtures。
  - 抽象 `BookingClient` 介面與 Playwright 可見瀏覽器 HITL 實作：
    - 自動開啟頁面、偵測 Cloudflare Challenge 並暫停提示使用者手動通過（絕不繞過）。
    - 自動選取目標門診並代填非驗證碼表單欄位。
    - 遇 `captcha.jpg` 圖形驗證碼時暫停提示使用者於可見瀏覽器手動輸入並送出，等待結果頁後自動解析。
    - 取消掛號流程（`qryRes.do` 自動代填＋HITL 驗證＋定位目標預約取消＋解析結果）。
  - 本地 Fake VGHTPE HTTP Server（模擬開放、額滿、停診、Cloudflare 挑戰頁、圖形驗證碼頁、成功掛號與查詢取消）供無副作用整合測試。
- **驗收條件**：解析器與 Fake Server 整合測試全過；靜態與人工審查確認零 CAPTCHA／Cloudflare 破解或繞過程式碼；`reviewer` 無 blocker；`qa` 階段驗收通過。

### Milestone 3：完整常駐 CLI 編排、回覆取消閉環與最終回歸測試
- **交付目標**：
  - 主流程編排器（CLI 輸入 → 排程等待／倒數顯示 → 預熱喚醒 → HITL 掛號 → Console 通知成功或失敗詳情 → 成功時互動等待回覆取消 → 觸發 HITL 取消並通知結果 → 清理記憶體敏感資料並退出）。
  - 補齊邊界錯誤處理（網路逾時、HTTP 429 節流、使用者 Ctrl+C 中斷、瀏覽器被手動關閉）。
  - 完整 E2E 測試（含本地 Fake VGHTPE Server 搭配真實 Playwright 或 Fake Browser 閉環）與全套回歸測試。
  - 彙整 `evidence.md` 與 `report.md`（若需撰寫 `<REPO>/README.md` 或推 PR，另依閘門 2/3 請示老闆）。
- **驗收條件**：單元、整合、E2E 與最終回歸測試由 `qa` 全數重跑通過並留存 log；通過 `team-lead` 4 項驗收檢查（含 `reviewer` 越界檢查）。

## 要叫的臨時角色
- `scout`（已完成前置公開資訊考證：`work/scout-vghtpe-flow.md`；後續若有架構查詢需求可再調用）。

## 閘門 1
- 老闆核准原話與時間：「可以」（2026-12-08 23:47 +08:00）
