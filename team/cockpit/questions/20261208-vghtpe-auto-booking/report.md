status: draft

# PR 與驗收報告 — 20261208-vghtpe-auto-booking

- **對應案卷**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking`
- **PR 連結（若已發布）**：本機 repo 尚未設定 git remote，已依老闆核准（「可以」，2026-12-09 07:04 +08:00）完成本機 commit（後續設定 remote 後即可 push／發 PR）

---

## Summary（變更摘要）

實作基於 `uv` 的臺北榮總（VGHTPE）複診自動排程與人機協作（HITL）可見瀏覽器掛號／取消 CLI 工具（`vghtpe-booking`），涵蓋三個里程碑：

1. **M1（核心領域模型、個資安全與排程器）**：國民身分證／新式居留證檢核碼驗證、西元／民國出生與看診日期解析、記憶體內 `bytearray` 歸零（`SecretValue`）、handler 層日誌遮罩（`safe_logging_scope` + `SensitiveDataFilter`）、`Asia/Taipei` 27 天／`00:00:00` 開放與當日三時段截止（`10:00`/`15:00`/`19:00`）排程計算器及互動輸入流。
2. **M2（VGHTPE 頁面解析器與 Playwright HITL 瀏覽器引擎）**：集中化端點與選擇器設定（保留站方 `regResultRuturn.do` 原字與 `>= 1.2s` 節流）、純函式 HTML 解析器（`sectList.do`、`opdTimetable.do` 平行欄位與 6 種狀態、`regResultRuturn.do`、`qryRes.do`）、`BookingClient` Protocol 與可見瀏覽器 `PlaywrightHitlBookingClient`（遇 Cloudflare Managed Challenge 與 `captcha.jpg` 一律暫停交由使用者手動完成，零破解／零繞過），以及零外部網路之本地 `FakeVghtpeServer`（`127.0.0.1:0`）。
3. **M3（端對端主流程編排與回覆取消閉環）**：`BookingOrchestrator` 串接排程倒數 → 預熱喚醒過 Cloudflare → `00:00` 開搶與 `SLOT_NOT_FOUND` 節流重試（H3）→ Console 結果通知 → 成功後互動詢問「取消」並自動啟動 `qryRes.do` HITL 取消（含驗證碼／逾時重試一次）→ 雙層 `finally` 關閉瀏覽器與清除個資；並補齊實院 `--headless` 禁止與 `--base-url` scheme／尾點防呆。

### 檔案責任樹狀圖（`src/vghtpe_booking/`）

```text
src/vghtpe_booking/
├── __init__.py       # 套件入口
├── __main__.py       # `python -m vghtpe_booking` 入口
├── security.py       # SecretValue 歸零、SecretRegistry 與 SensitiveDataFilter/safe_logging_scope
├── models.py         # 領域與結果模型（BookingRequest/BookingResult/CancelResult/FailureReason）
├── validation.py     # 身分證/居留證、西元/民國日期、科別/午別/網路掛號密碼驗證
├── scheduler.py      # Asia/Taipei 27 天/00:00 開放與截止排程器、預熱與倒數回呼
├── vghtpe_config.py  # 集中式 URL、DOM Selector、>=1.2s 節流與實院網域防呆
├── parser.py         # Cloudflare/圖形驗證碼偵測與科別/時段表/結果/預約清單純函式解析
├── browser.py        # BookingClient Protocol 與 PlaywrightHitlBookingClient 可見視窗引擎
├── console.py        # 排程、掛號與取消結果 Console 通知與取消確認／重試互動
├── orchestrator.py   # BookingOrchestrator 端對端主流程、H3 重試與資源/個資清理保證
└── cli.py            # CLI 參數驗證、互動輸入與常駐執行入口
```

---

## 快速使用方式（CLI 啟動與參數說明）

### 1. 檢查環境與說明
```bash
cd /Users/jonas/Git/personal/vghtpe-booking
uv sync
uv run vghtpe-booking --help
# 或使用模組啟動：
uv run python -m vghtpe_booking --help
```

### 2. 實際執行（排程與可見瀏覽器人機協作）
```bash
uv run vghtpe-booking
```
依提示輸入：身分證字號或新式居留證號、出生年月日（西元或民國）、掛號科別、複診日期、看診醫師、看診午別、選用網路掛號密碼（無設定直接按 Enter）。
- 開放前 `180` 秒將自動啟動可見 Chrome 開啟北榮首頁；若出現 Cloudflare 驗證請於瀏覽器視窗手動點選通過。
- 到達開放時刻自動選診代填證號／生日；出現圖形驗證碼時請於瀏覽器手動輸入並點擊「掛號」。
- 掛號成功後 Console 將顯示看診號與診間，若輸入 `取消` / `cancel` / `y` / `yes` 即進入 `qryRes.do` 協助取消掛號；直接按 Enter 則保留掛號並安全清除記憶體敏感資料退出。

### 3. Dry-Run（僅驗證輸入與查看排程時刻，不開瀏覽器）
```bash
uv run vghtpe-booking --dry-run --prewarm-seconds 180
```

### 4. 主要 CLI 參數一覽

| 參數 | 預設值 | 說明 |
| --- | --- | --- |
| `--prewarm-seconds` | `180.0` | 開搶前提前預熱喚醒秒數（須 `>= 0` 有限數） |
| `--base-url` | `https://www6.vghtpe.gov.tw/reg` | 站台基底 URL（限 `http://` 或 `https://` 且含有效主機名） |
| `--browser-channel` | `chrome` | 瀏覽器通道（`chrome` 或 `chromium`） |
| `--headless` | `False` | 無頭模式（僅限本地測試伺服器；連線實院時自動拒絕並退出 `2`） |
| `--open-retry-attempts` | `3` | 開搶剛過 `00:00` 查無時段（`SLOT_NOT_FOUND`）之最大嘗試次數（`>= 1`） |
| `--open-retry-interval` | `1.5` | 重試間隔秒數（須 `>= 1.2` 秒以遵守請求節流） |
| `--dry-run` | `False` | 僅檢查輸入與計算排程計畫，不啟動瀏覽器 |

---

## Merge Danger

- **Door:** Two-way（純新增之本地 CLI 工具與測試套件，未修改既有正式文件與外部系統狀態）
- **Blast Radius:** Low（所有自動化測試僅連本地 `127.0.0.1:0`，實院操作僅於使用者親自執行可見瀏覽器時進行）

---

## 關聯證據（對照 `evidence.md` 與變更規模）

- **Evidence（Before / After）**：
  - **Before**：專案僅含團隊文件，無任何 Python 業務程式碼與測試。
  - **After**：完整 M1–M3 實作（`src/vghtpe_booking/` 12 檔共 2,987 行、`tests/` 17 檔與 8 個 HTML fixtures 共 4,974 行）並通過審查與 QA 驗收；詳見 [`evidence.md`](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md) 與 [`review.md`](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/review.md)。
- **檔案清單與規模**（目前皆為未 commit 新檔案，`git diff --stat` 為空）：
  - `pyproject.toml`（48 行）、`.gitignore`（25 行）、`uv.lock`（514 行）
  - `src/vghtpe_booking/`：`__init__.py`（1）、`__main__.py`（8）、`security.py`（154）、`models.py`（253）、`validation.py`（191）、`scheduler.py`（256）、`vghtpe_config.py`（118）、`parser.py`（573）、`browser.py`（581）、`console.py`（140）、`orchestrator.py`（351）、`cli.py`（359）
  - `tests/`：`fake_vghtpe_server.py`（348）、`test_security.py`（136）、`test_models.py`（110）、`test_validation.py`（204）、`test_scheduler.py`（346）、`test_console.py`（150）、`test_cli.py`（360）、`test_config_and_main.py`（67）、`test_parser.py`（284）、`test_fake_server.py`（107）、`test_browser.py`（829）、`test_orchestrator.py`（505）、`test_e2e_cli.py`（292）、`test_qa_m1_acceptance.py`（445）、`test_qa_m2_acceptance.py`（331）、`test_qa_m3_acceptance.py`（353）、`tests/fixtures/*.html`（8 檔）

---

## 測試與 QA 驗收結果

- **QA 最終驗收結論**：**通過（0 未解缺陷）**，詳見 [`work/qa-report.md`](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/qa-report.md#L93-L153)。
- **完整測試與靜態檢查紀錄**：
  - [`work/m1-test.log`](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m1-test.log)（M1 119 passed）
  - [`work/m2-test.log`](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m2-test.log)（M1+M2 185 passed）
  - [`work/m3-test.log`](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m3-test.log)（M1+M2+M3 218 passed）
  - [`work/qa-final.log`](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/qa-final.log)：
    - `uv run --no-sync pytest -v` → **`227 passed in 15.11s`**（含 M1/M2/M3 單元、整合、`FakeVghtpeServer` 真實 Chrome HITL 與 CLI 子行程／PTY／E2E 驗收測試）
    - `uv run --no-sync ruff check .` → **`All checks passed!`**
    - `uv run --no-sync mypy src` → **`Success: no issues found in 12 source files`**
    - 合規掃描：`NO_BYPASS_OR_OCR_IN_SRC`（零 OCR／求解／stealth 繞過）
    - 正式文件檢查：`AGENTS.md` 無變動，工作目錄零寫檔。

### 重跑命令

```bash
cd /Users/jonas/Git/personal/vghtpe-booking
uv run --no-sync pytest -v
uv run --no-sync ruff check .
uv run --no-sync mypy src
```
