status: draft

# Milestone 1 證據表（核心專案骨架、領域模型、排程器與 CLI 介面）

- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261208-002-coder-m1-core-cli.md`、`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261208-004-coder-m1-review-fixes.md`
- **測試與靜態檢查完整紀錄**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m1-test.log`

| # | 結論 | 證據 | provenance | 信心（高／中／低） |
| --- | --- | --- | --- | --- |
| 1 | 完成 `uv` Python 專案骨架與嚴格工具鏈設定，未修改任何正式文件 | 新增 `pyproject.toml`、`uv.lock`、`.gitignore`、`src/vghtpe_booking/`（7 檔）、`tests/`（7 檔）；`git status --short` 確認 `AGENTS.md` / `CLAUDE.md` / `README.md` 無變動 | `/Users/jonas/Git/personal/vghtpe-booking/pyproject.toml:1-44`、`uv.lock`、`git status --short` | 高 |
| 2 | 領域模型與輸入驗證覆蓋國民身分證、新式居留證、西元／民國生日、科別、複診日期、醫師、午別與選用網路密碼 | `validate_taiwan_id` 檢核 `[A-Z][1289]\d{8}` 權重與自動大寫去空白；`parse_birth_date` 與 `BirthDate` 支援西元／民國多格式（含 6 碼民國日 `790520`、禁止混用分隔符與民國前轉換防呆）並輸出 `pbirth_mm` / `pbirth_dd` / 西元／民國字串；`validate_web_password` 嚴格驗證 5–10 碼英數（不接受前後空白）；`tests/test_validation.py` 與 `tests/test_models.py` 78 項測試全過 | `src/vghtpe_booking/validation.py:77-191`、`src/vghtpe_booking/models.py:13-234`、`tests/test_validation.py:1-204`、`tests/test_models.py:1-110` | 高 |
| 3 | 敏感個資零落盤、遮罩與記憶體清除（含子 logger 傳播、traceback/stack 與 Ctrl+C 情境）已驗證通過 | `SecretValue` 以 `bytearray` 儲存並在 `clear()` / context manager 歸零、`__repr__`/`__str__` 固定回傳遮罩字串；`BirthDate.sensitive_representations()` 產生西元與民國 2/3 碼補零／非補零變體；`SensitiveDataFilter`（遮罩訊息、args、`exc_info`、`stack_info` 及邊界 `(?![A-Za-z0-9])`）透過 `safe_logging_scope()` 掛載於 handler 層保護所有子 logger；`test_main_m1_flow_outputs_schedule_and_writes_zero_files_to_disk` 確認工作目錄零寫檔 | `src/vghtpe_booking/security.py:16-154`、`src/vghtpe_booking/models.py:88-110`、`tests/test_security.py:1-136`、`tests/test_models.py:93-103`、`tests/test_cli.py:103-134` | 高 |
| 4 | 北榮 `Asia/Taipei` 27 天／00:00 開放與當日截止排程計算器已驗證通過，支援預熱喚醒、Clock 注入、截止逾時防護與優雅中斷 | `compute_schedule` 依 `visit_date - 27 days` 計算 `00:00:00` 開放時刻與上午 `10:00` / 下午 `15:00` / 夜診或 `ANY` `19:00` 截止時刻，過去日期或逾時明確回報 `PAST_DATE` / `PAST_CUTOFF`；`BookingScheduler` 支援 `prewarm_seconds`、`Clock`/`sleep_fn` 注入、喚醒後跨截止時間檢查（`_ensure_not_past_cutoff`）、`OPEN_NOW` / `WAITING_OPEN` 之 `threading.Event` 與 `KeyboardInterrupt` 優雅中斷；18 項測試全過 | `src/vghtpe_booking/scheduler.py:31-243`、`tests/test_scheduler.py:1-316` | 高 |
| 5 | CLI 互動輸入流與 Console 通知／取消確認介面已實作並通過測試 | `prompt_booking_request` 支援可注入 `input_fn` / `secret_input_fn` / `output_fn`、驗證 `now` 須帶時區、驗證失敗重填且中斷時清除已輸入秘密；`main()` 先驗證 `--prewarm-seconds` 為非負有限數且跨截止時間回傳非 0 退出碼；`console.py` 提供 `notify_schedule_plan`、`notify_booking_result`、`prompt_cancel_confirmation`（接受 `取消` / `cancel` / `y` / `yes` 並處理 `EOFError`/`KeyboardInterrupt`）與 `notify_cancel_result`；CLI 與 Console 16 項測試全過 | `src/vghtpe_booking/cli.py:44-226`、`src/vghtpe_booking/console.py:17-103`、`tests/test_cli.py:1-255`、`tests/test_console.py:1-129` | 高 |
| 6 | 全部單元／整合測試、`ruff` 與 `mypy --strict` 檢查全數通過 | `pytest -v` 119 passed in 0.09s；`ruff check .` All checks passed!；`mypy src` Success: no issues found in 7 source files | `team/cockpit/questions/20261208-vghtpe-auto-booking/work/m1-test.log` | 高 |

## 新增檔案清單

- `.gitignore`
- `pyproject.toml`
- `uv.lock`
- `src/vghtpe_booking/__init__.py`
- `src/vghtpe_booking/security.py`
- `src/vghtpe_booking/models.py`
- `src/vghtpe_booking/validation.py`
- `src/vghtpe_booking/scheduler.py`
- `src/vghtpe_booking/console.py`
- `src/vghtpe_booking/cli.py`
- `tests/__init__.py`
- `tests/test_security.py`
- `tests/test_models.py`
- `tests/test_validation.py`
- `tests/test_scheduler.py`
- `tests/test_console.py`
- `tests/test_cli.py`

## 重跑命令

```bash
cd /Users/jonas/Git/personal/vghtpe-booking
uv run --no-sync pytest -v
uv run --no-sync ruff check .
uv run --no-sync mypy src
```

---

# Milestone 2 證據表（VGHTPE 頁面解析器、Fake Server 與 Playwright HITL 瀏覽器引擎）

- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261208-007-coder-m2-vghtpe-hitl.md`、`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261208-009-coder-m2-review-fixes.md`
- **測試與靜態檢查完整紀錄**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m2-test.log`

| # | 結論 | 證據 | provenance | 信心（高／中／低） |
| --- | --- | --- | --- | --- |
| 1 | 補齊 `uv` M2 依賴、`__main__.py` 模組入口及集中式站台設定，未修改任何正式文件 | 新增 `beautifulsoup4`、`playwright` 與 dev `types-beautifulsoup4`（`pyproject.toml:6-19`、`uv.lock`）；新增 `__main__.py` 使 `python -m vghtpe_booking --help` 正常退出 0；`VghtpeConfig` 集中管理路徑（保留 `regResultRuturn.do` 原字）、選擇器、`min_request_interval_seconds >= 1.2` 與 `navigation_timeout_ms > 0` 防呆、`channel="chrome"` 與 `is_live_hospital_url()` 檢核；`tests/test_config_and_main.py` 3 項測試全過，`git status --short` 確認 `AGENTS.md` 無變動 | `pyproject.toml:1-48`、`src/vghtpe_booking/__main__.py:1-8`、`src/vghtpe_booking/vghtpe_config.py:14-113`、`tests/test_config_and_main.py:1-56` | 高 |
| 2 | 完成 VGHTPE 純函式 HTML 解析器與結構化 Fixtures | 實作 `is_cloudflare_challenge`、`has_image_captcha`、`parse_department_list`、`resolve_department`、`parse_timetable`（支援 `<br/>` 清理、格內與 form 層級平行陣列隱藏欄位、內部 `<caption>`、畸形 `regKey` 防護、6 種時段狀態）、`match_clinic_slot`、`parse_booking_result`（先檢查明確失敗詞再判定成功，辨識成功詳情與 8 類失敗分類並依 `secrets` 遮罩個資）、`parse_reservations`（優先掃 `table.reservation-table` 且支援無 `<tbody>` 表格）、`match_reservation`（精準醫師優先）與 `parse_cancel_result`；`tests/test_parser.py` 19 項測試全過 | `src/vghtpe_booking/parser.py:41-573`、`src/vghtpe_booking/models.py:36-58`、`tests/fixtures/*.html`、`tests/test_parser.py:1-284` | 高 |
| 3 | 完成抽象 `BookingClient` Protocol 與合規之 `PlaywrightHitlBookingClient` | 定義 `BookingClient` Protocol；`PlaywrightHitlBookingClient` 實作 `prewarm()`（含 Cloudflare 人工暫停等待與公開例外轉譯）、`book()`（查科別 → 時段表 `page=1/2` → 額滿／停診直返失敗 → 自動代填非驗證碼欄位 → 圖形驗證碼人工暫停送出 → 解析結果）、`cancel()`（`qryRes.do` 代填 → CAPTCHA HITL → 依 `cancel_token`／`regKey`／`data-reg-key` 精準鎖定取消鈕，多列未定位絕不誤點第一筆 → JS `confirm` dialog 清理）；支援 `secrets` 完整遮罩、Playwright `TimeoutError`/`TargetClosedError` 精準分類、HITL 跳轉暫態容錯、資源清理與節流後中斷檢查；`tests/test_browser.py` FakePage 10 項測試全過 | `src/vghtpe_booking/browser.py:61-593`、`tests/test_browser.py:1-370,427-829` | 高 |
| 4 | 完成零外部流量本地 Fake VGHTPE HTTP Server（`127.0.0.1:0`）並以真實 Chrome 通過 HITL 整合測試 | `FakeVghtpeServer` 模擬 `home.do`（Cloudflare 切換）、`sectList.do`、`opdTimetable.do?page=1,2`、`captcha.jpg`、`validateCaptcha.do`、`regResultRuturn.do`（Session Cookie / 驗證碼 / 重複掛號 / 密碼檢核）與 `qryRes.do`（登入清單與取消）；`test_fake_vghtpe_server_end_to_end_http_contracts` 與真實本機 Chrome（`channel="chrome"`, `headless=True`）之 `test_real_playwright_chrome_hitl_against_fake_vghtpe_server` 全數通過 | `tests/fake_vghtpe_server.py:1-348`、`tests/test_fake_server.py:1-107`、`tests/test_browser.py:371-424` | 高 |
| 5 | 靜態合規檢查確認零破解／零繞過實作 | `grep -rnEi 'tesseract\|ddddocr\|easyocr\|paddleocr\|2captcha\|anticaptcha\|capsolver\|stealth\|webdriver.*false\|undetected' src/` 僅命中註解 `without stealth hacks`，無任何驗證碼破解或反偵測繞過程式碼 | `src/vghtpe_booking/browser.py:149` | 高 |
| 6 | M1 + M2 全套單元／整合／QA 驗收回歸測試、`ruff` 與 `mypy --strict` 全數通過 | `pytest -v` 185 passed in 2.59s（含既有 M1 151 項測試＋新增 M2 34 項測試）；`ruff check .` All checks passed!；`mypy src` Success: no issues found in 11 source files | `team/cockpit/questions/20261208-vghtpe-auto-booking/work/m2-test.log` | 高 |

## M2 新增與更新檔案清單

- `pyproject.toml`（更新依賴）、`uv.lock`
- `src/vghtpe_booking/__main__.py`
- `src/vghtpe_booking/models.py`（擴充 `FailureReason`）
- `src/vghtpe_booking/vghtpe_config.py`
- `src/vghtpe_booking/parser.py`
- `src/vghtpe_booking/browser.py`
- `tests/fixtures/`（`cloudflare_challenge.html`、`sect_list_return.html`、`opd_timetable_page1.html`、`opd_timetable_page2.html`、`booking_success.html`、`qry_res_login.html`、`qry_res_list.html`、`cancel_success.html`）
- `tests/fake_vghtpe_server.py`
- `tests/test_config_and_main.py`
- `tests/test_parser.py`
- `tests/test_fake_server.py`
- `tests/test_browser.py`

## M2 備註（Sandbox 執行環境）

- 本機沙盒預設封鎖對 `127.0.0.1` TCP 迴環連線（`Operation not permitted` / `net::ERR_ACCESS_DENIED`），故執行 `tests/test_fake_server.py` 與 `test_real_playwright_chrome_hitl_against_fake_vghtpe_server` 須於允許本機迴環連線之環境執行；上述 185 項實跑結果係於本機實測 `FakeVghtpeServer`（`127.0.0.1:0`）與系統 Chrome（`158.0.8127.108`）全數通過。

---

# Milestone 3 證據表（端對端常駐 CLI 主流程編排、回覆取消閉環與 E2E 驗證）

- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261208-012-coder-m3-orchestration.md`、`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261208-014-coder-m3-review-fixes.md`
- **測試與靜態檢查完整紀錄**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m3-test.log`

| # | 結論 | 證據 | provenance | 信心（高／中／低） |
| --- | --- | --- | --- | --- |
| 1 | 完成 `BookingOrchestrator` 主流程編排器，串接排程、預熱、開搶重試（H3）、通知與取消閉環 | 定義 `OrchestratorStatus`（7 種終態）與 `OrchestratorOutcome`；`BookingOrchestrator.run()` 依序執行 `plan()`（不可排程直接回傳 `NOT_SCHEDULABLE` 不開瀏覽器）→ `wait_for_window()`（含節流倒數 `on_wait_tick` 與有限浮點數防呆、`prewarm()` 失敗/中斷轉譯）→ `_book_with_retry()`（以 `not current_plan.is_schedulable` 同時防護 `PAST_CUTOFF` 與跨日 `PAST_DATE`，僅對 `FailureReason.SLOT_NOT_FOUND` 依 `open_retry_attempts` 與 `>= 1.2s` 間隔重試，對其餘失敗原因立即停止）→ 成功後進入 `_handle_post_booking_cancel()`（支持取消與驗證碼／逾時重試一次，中斷回傳 `ABORTED` 130）→ 雙層 `finally` 強制 `client.close()` 與 `request.clear()`；`tests/test_orchestrator.py` 12 項測試全過 | `src/vghtpe_booking/orchestrator.py:51-351`、`src/vghtpe_booking/models.py:53,141-194`、`src/vghtpe_booking/scheduler.py:18,189-256`、`src/vghtpe_booking/console.py:91-125`、`tests/test_orchestrator.py:1-505` | 高 |
| 2 | 完成 CLI M3 參數擴充、實院可見視窗安全防護（含尾點網域／URL scheme 檢查）與編排器整合 | 新增 `--base-url`、`--browser-channel`（`chrome`/`chromium`）、`--headless`、`--open-retry-attempts`（`>=1`）、`--open-retry-interval`（有限數且 `>=1.2`）、`--dry-run`；`VghtpeConfig.__post_init__` 嚴格驗證 `base_url` 無空白、`http`/`https` scheme 與非空 `hostname`，`is_live_hospital_url()` 正規化尾點（`www6.vghtpe.gov.tw.`）與大小寫；`cli.py` 以 `contextlib.closing(client)` 保護資源並串接 `BookingOrchestrator`；`tests/test_cli.py` 21 項與 `tests/test_config_and_main.py` 3 項測試全過 | `src/vghtpe_booking/vghtpe_config.py:40-90`、`src/vghtpe_booking/cli.py:178-359`、`tests/test_cli.py:103-360`、`tests/test_config_and_main.py:1-67` | 高 |
| 3 | 舊有 M1 排程計算後即結束之回歸測試加上 `--dry-run` 保持對排程／個資／PTY 行為保護 | `tests/test_cli.py`（`test_main_m1_flow_outputs_schedule_and_writes_zero_files_to_disk`、`test_main_returns_nonzero_if_clock_crosses_cutoff_during_input`）與 `tests/test_qa_m1_acceptance.py`（`test_qa_cli_subprocess_stdin_stdout_zero_leak_and_zero_disk_writes`、`test_qa_cli_subprocess_pty_hides_password_and_writes_zero_files`）加入 `--dry-run`，其餘 M1／M2 QA 測試原樣保留並全數通過 | `tests/test_cli.py:120,215`、`tests/test_qa_m1_acceptance.py:75,120`、`tests/test_qa_m2_acceptance.py` | 高 |
| 4 | 完成端對端 E2E 測試（含 `cli.main()` + 本地 `FakeVghtpeServer` + 真實本機 Chrome 閉環） | `tests/test_e2e_cli.py` 驗證：(1) CLI 互動輸入 → 27 天排程倒數 → 預熱喚醒通過 Cloudflare → HITL 掛號成功 → Console 通知詳情 → 使用者回覆「取消」→ HITL 取消成功；(2) 掛號保留、取消驗證碼錯後重試取消成功、`FULL` 失敗通知；(3) H3 `SLOT_NOT_FOUND` 重試後成功與 `USER_ABORTED` 清理退出；全程工作目錄零寫檔、日誌與輸出零明文個資 | `tests/test_e2e_cli.py:1-292` | 高 |
| 5 | 靜態合規檢查與 M1+M2+M3 全套單元／整合／QA／E2E 回歸測試、`ruff`、`mypy --strict` 全數通過 | `grep` `src/` 僅命中註解 `without stealth hacks`、`git status --short` 確認正式文件無變動；`pytest -v` 218 passed in 10.61s；`ruff check .` All checks passed!；`mypy src` Success: no issues found in 12 source files | `team/cockpit/questions/20261208-vghtpe-auto-booking/work/m3-test.log` | 高 |

## M3 新增與更新檔案清單

- `src/vghtpe_booking/orchestrator.py`（新增）
- `src/vghtpe_booking/models.py`（新增 `FailureReason.SLOT_NOT_FOUND`）
- `src/vghtpe_booking/scheduler.py`（新增 `WaitTickCallback`、`on_wait_tick` 與 `wait_tick_interval_seconds`）
- `src/vghtpe_booking/console.py`（新增 `prompt_cancel_retry()`）
- `src/vghtpe_booking/browser.py`（查無時段回傳 `FailureReason.SLOT_NOT_FOUND`）
- `src/vghtpe_booking/cli.py`（擴充 M3 參數、安全防護與串接 `BookingOrchestrator`）
- `tests/test_orchestrator.py`（新增）
- `tests/test_e2e_cli.py`（新增）
- `tests/test_scheduler.py`、`tests/test_console.py`、`tests/test_browser.py`、`tests/test_cli.py`、`tests/test_qa_m1_acceptance.py`（補齊測試與 `--dry-run` 回歸標記）

## 重跑命令

```bash
cd /Users/jonas/Git/personal/vghtpe-booking
uv run --no-sync pytest -v
uv run --no-sync ruff check .
uv run --no-sync mypy src
```
