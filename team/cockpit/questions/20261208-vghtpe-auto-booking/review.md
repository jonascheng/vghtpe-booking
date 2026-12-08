status: draft

# 審查意見

- 審查者：reviewer
- 輪次：1 / 2
- 審查結論：**無 blocker**（雙軸審查共 0 blocker、3 major、11 minor）
- 審過的檔案：
  - `/Users/jonas/Git/personal/vghtpe-booking/pyproject.toml`（L1-44）
  - `/Users/jonas/Git/personal/vghtpe-booking/.gitignore`（L1-25）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/__init__.py`（L1）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/security.py`（L1-115）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/models.py`（L1-230）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/validation.py`（L1-198）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/scheduler.py`（L1-233）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`（L1-103）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py`（L1-230）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_security.py`（L1-83）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_models.py`（L1-84）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_validation.py`（L1-199）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_scheduler.py`（L1-256）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_console.py`（L1-85）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_cli.py`（L1-159）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/brief.md`（L1-87）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md`（L1-44）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m1-test.log`（L1-23）

## 逐條審查意見

| # | 等級（blocker/major/minor） | 檔:行 | 問題 | 驗證法 | 處理（被審者填：採納／不採納＋理由） |
| --- | --- | --- | --- | --- | --- |
| 1 | major | `src/vghtpe_booking/cli.py:197-198` | `logger.addFilter(redaction_filter)` 只掛在 `logging.getLogger("vghtpe_booking")` 上；Python `logging` 中，子 logger（例如未來 M2/M3 的 `vghtpe_booking.browser`、`vghtpe_booking.client`）向上傳播紀錄時會直接進入 handler 而略過父 logger 的 filter，導致子模組日誌未經個資遮罩。 | 單元測試建立 `logging.getLogger("vghtpe_booking.child")` 並於 `vghtpe_booking` 掛 filter、root/parent 掛 `StreamHandler`，確認子 logger 送出的敏感字串未被遮罩；改掛於對應 handler（或提供共用 `configure_logging` helper）後再重跑驗證通過。 | 採納：新增 `safe_logging_scope()`（`src/vghtpe_booking/security.py:121-154`）將 `SensitiveDataFilter` 掛載於 handler 層並設 `propagate=False`，`cli.py:193` 改用該 context manager；新增 `tests/test_security.py:85-103`（`test_child_logger_redacted_when_safe_logging_configured`）驗證通過。 |
| 2 | major | `src/vghtpe_booking/models.py:87-106` | `BirthDate.sensitive_representations()` 只產生 3 碼補零民國年格式（如 `079-05-20`、`079/05/20`、`0790520`），未包含 `validation.py:104-115,127-133` 所接受的 2 碼民國年格式（如 `79-05-20`、`79/05/20`、`790520`）與非補零月日變體（如 `1990-5-20`）。 | 對 `parse_birth_date("790520")` 註冊 `SecretRegistry` 後呼叫 `mask_sensitive_text("dob=790520 79-05-20", registry.secrets())`，確認皆被替換為 `[REDACTED]`。 | 採納：更新 `BirthDate.sensitive_representations()`（`src/vghtpe_booking/models.py:88-110`），產生西元與民國補零／非補零年份與月日變體（含 `790502`、`79-05-02`、`79/5/2`、`1990-5-2` 等）；新增 `tests/test_models.py:93-103` 驗證通過。 |
| 3 | major | `src/vghtpe_booking/scheduler.py:209-217` | `wait_for_window()` 在 `now >= plan.open_at` 時直接回傳 `WaitOutcome.OPENED`，未檢查是否已超過 `plan.cutoff_at`（例如系統休眠或預熱過程跨過當日掛號截止時間 `10:00`/`15:00`/`19:00`）。 | 使用 `FakeClock` 於 `WAITING_OPEN` 等待期間直接跳越至 `plan.cutoff_at` 之後，驗證 `wait_for_window()` 應拋出 `ScheduleError(ScheduleStatus.PAST_CUTOFF, ...)` 或回報逾時狀態而非 `OPENED`。 | 採納：新增 `_ensure_not_past_cutoff()`（`src/vghtpe_booking/scheduler.py:160-166`），於 `wait_for_window()`（`L194-243`）之 `OPEN_NOW`、`WAITING_OPEN` 迴圈及 `on_prewarm` 後皆檢查 `now >= plan.cutoff_at` 並拋出 `ScheduleError(ScheduleStatus.PAST_CUTOFF, ...)`；新增 `tests/test_scheduler.py:257-285` 驗證通過。 |
| 4 | minor | `src/vghtpe_booking/scheduler.py:198-201` | `OPEN_NOW` 分支呼叫 `on_prewarm(plan)` 位於 `try ... except KeyboardInterrupt`（`L204-232`）之外，與 `WAITING_OPEN` 分支在 `on_prewarm` 期間按 Ctrl+C 回傳 `WaitOutcome.CANCELLED` 行為不一致。 | 在 `OPEN_NOW` 情境注入會拋出 `KeyboardInterrupt` 的 `on_prewarm`，驗證回傳 `WaitOutcome.CANCELLED`。 | 採納：將 `OPEN_NOW` 分支納入 `wait_for_window()` 的 `try ... except KeyboardInterrupt`（`src/vghtpe_booking/scheduler.py:193-243`）；新增 `tests/test_scheduler.py:288-296` 驗證通過。 |
| 5 | minor | `src/vghtpe_booking/cli.py:176-181, 212` | `--prewarm-seconds` 未檢查非負與有限浮點數；傳入負數或 `NaN` 時會先完成互動個資輸入，再於 `scheduler.py:86` 或 `timedelta()` 拋出未處理 `ValueError` traceback（`NaN` 會繞過 `< 0` 檢查）。 | 執行 `main(["--prewarm-seconds", "-1"])` 與 `main(["--prewarm-seconds", "nan"])`，確認於互動輸入前即回傳非 0 退出碼與清楚提示。 | 採納：`cli.py:188-190` 於進入互動輸入前以 `math.isfinite()` 與 `>= 0` 檢查 `--prewarm-seconds`，無效時輸出提示並回傳 `2`（並同步於 `scheduler.py:85-86` 加強 `math.isfinite` 檢查）；新增 `tests/test_cli.py:170-190` 驗證通過。 |
| 6 | minor | `src/vghtpe_booking/cli.py:202, 212-224` | `main()` 先取得 `now_dt` 進行互動輸入，輸入完成後再以 `scheduler.plan()` 重新取時；若使用者輸入期間恰巧跨過截止時間，`notify_schedule_plan` 印出 `[無法排程]` 卻仍回傳 exit code `0`。 | 模擬 `clock` 第一次回傳截止前、第二次回傳截止後，確認 `main()` 回傳非 0 exit code（如 `1` 或 `2`）。 | 採納：`cli.py:210-212` 於 `notify_schedule_plan(plan)` 後檢查 `if not plan.is_schedulable: return 1`；新增 `tests/test_cli.py:193-223` 驗證通過。 |
| 7 | minor | `src/vghtpe_booking/cli.py:68-70` | `prompt_booking_request` 使用 `now.astimezone(TAIPEI_TZ).date()` 未先驗證 `now.tzinfo`；若呼叫端傳入 naive `datetime`（且 `check_schedule=False`），會以系統本地時區解讀而非如 `scheduler.py:91` 明確拒絕。 | 傳入 naive `datetime` 呼叫 `prompt_booking_request(..., now=naive_dt)`，確認一致拋出 `ValueError`。 | 採納：`cli.py:68-69` 於函式開頭檢查 `now.tzinfo is None or now.utcoffset() is None` 並立即拋出 `ValueError("now must be timezone-aware.")`；新增 `tests/test_cli.py:226-237` 驗證通過。 |
| 8 | minor | `src/vghtpe_booking/models.py:80-85` vs `validation.py:45` | `_MIN_GREGORIAN_YEAR = 1900` 允許 1900–1911 年出生日期，但 `BirthDate.to_roc_str()` 於 `roc_year < 1` 時會拋出 `ValidationError`，兩處邊界條件不對稱（若不支援民國前年份，可於文件明載或統一邊界）。 | 對 `parse_birth_date("1910-01-01")` 呼叫 `to_roc_str()` 確認行為是否符合規格預期並補測試。 | 採納：保留 `1900` 西元合理下限以相容百歲長者，於 `BirthDate.to_roc_str()` docstring 及錯誤訊息明確載明不支援 1912 年前民國紀年轉換（`src/vghtpe_booking/models.py:80-86`），並新增 `tests/test_models.py:106-110` 驗證 `1910-01-01` 行為。 |
| 9 | minor | `src/vghtpe_booking/validation.py:43, 193-198` | (a) `_DATE_SEP_RE` 允許混用 `-` 與 `/`（如 `1990-05/20`）；(b) `validate_web_password` 對輸入執行 `raw.strip()`，會靜默接受前後含空白的密碼字串；(c) `validation.py:112-133` 三處重複民國年檢查可抽出共用 helper，以及 `cli.py:102-138` 重複輸入 `visit_date`/`session` 可微幅精簡。 | 測試 `parse_birth_date("1990-05/20")` 與 `validate_web_password(" ab123 ")` 確認是否應拒絕；重構後跑 `pytest`。 | 採納：(a) `_DATE_SEP_RE` 改用反向引用 `\2` 禁止混用分隔符（`src/vghtpe_booking/validation.py:43`）；(b) `validate_web_password` 移除 `.strip()` 拒絕含空白字串（`L185-191`）；(c) 抽出 `_roc_to_gregorian_year()`（`L94-98`）並精簡 `cli.py:104-134` 迴圈重填邏輯；`tests/test_validation.py:108-110, 190-204` 驗證通過。 |
| 10 | minor | `src/vghtpe_booking/security.py:12, 98-115` | (a) `_TAIWAN_ID_PATTERN` 結尾使用 `(?!\d)` 而非 `(?![A-Za-z0-9])`，可能誤截較長英數識別碼前 10 碼；(b) `SensitiveDataFilter.filter` 未遮罩 `record.stack_info`；(c) `scheduler.py:160-161` 的 `if seconds <= 0:` 在現行呼叫條件（`remaining > 0`、`poll_interval > 0`）下為不可達分支。 | 測試 `mask_sensitive_text("A123456789XYZ")` 與含 `stack_info=True` 的 log record。 | 採納：(a) `_TAIWAN_ID_PATTERN` 結尾改為 `(?![A-Za-z0-9])`（`src/vghtpe_booking/security.py:13`）；(b) `SensitiveDataFilter.filter` 新增遮罩 `record.stack_info`（`L115-116`）；(c) 移除 `scheduler.py` 不可達分支與未使用之 `time` 匯入（`src/vghtpe_booking/scheduler.py:156-158`）；`tests/test_security.py:105-136` 驗證通過。 |
| 11 | minor | `team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md:10, 12` & `tests/` | (a) `evidence.md` 行號偏差：第 10 行引用 `pyproject.toml:1-46`（實際為 `1-44`）、第 12 行引用 `tests/test_cli.py:93-127`（實際 `test_main_m1_flow_outputs_schedule_and_writes_zero_files_to_disk` 為 `103-134`）；(b) 測試覆蓋缺口：`console.py:17-37`（`format_schedule_plan`/`notify_schedule_plan`）與 `78-80`（取消確認 `EOFError`/`KeyboardInterrupt`）、`cli.py:225`（`EOFError`）、6 碼民國生日（`790520`）、`scheduler.py` 參數防呆 guard（負 `prewarm_seconds`、naive `now`/`clock`、`poll_interval_seconds <= 0`）。 | 修正 `evidence.md` provenance 行號並補齊上述單元測試後重跑 `pytest`、`ruff`、`mypy`。 | 採納：修正 `evidence.md` 全數行號與最新驗證結果；補齊 `tests/test_console.py:93-129`、`tests/test_cli.py:240-255`、`tests/test_validation.py:65`（`790520`）及 `tests/test_scheduler.py:299-316` 參數防呆測試，重跑 `pytest`（119 passed）、`ruff`、`mypy` 全過。 |

---

## 雙軸獨立審查報告（Code Review）

### Standards
- **規範與正式文件檢查**：`<REPO>/AGENTS.md` 無違規，正式文件（`AGENTS.md`）未遭修改，專案根目錄無 `CLAUDE.md` 或 `README.md`。`<案卷>/work` 經檢查無直連 herdr socket 程式碼。
- **Hard Issues**：
  1. `src/vghtpe_booking/cli.py:197-198`：`SensitiveDataFilter` 僅掛在 `"vghtpe_booking"` logger，子 logger 紀錄傳播至 handler 時會繞過過濾器。
  2. `src/vghtpe_booking/scheduler.py:209-217`：`wait_for_window` 喚醒超過 `open_at` 時未再檢查是否已逾 `cutoff_at`。
  3. `src/vghtpe_booking/cli.py:176-181, 212`：`--prewarm-seconds` 未驗證非負與有限數（`NaN` 會略過 `< 0` 檢查）。
  4. `src/vghtpe_booking/cli.py:202, 212-224`：跨過截止時間後印出 `[無法排程]` 仍回傳 exit code `0`。
  5. `src/vghtpe_booking/security.py:12, 98-115`：身分證正則結尾 `(?!\d)` 與 `record.stack_info` 未遮罩。
  6. `src/vghtpe_booking/validation.py:193-198`：`validate_web_password` 採 `.strip()` 接受前後空白。
  7. `tests/`：`console.py:17-37, 78-80`、`cli.py:225`、6 碼民國日期、1900–1911 `to_roc_str()` 及 `scheduler.py` 參數驗證缺口。
- **Judgement Calls（Fowler Code Smells）**：
  - *Duplicated Code*：`src/vghtpe_booking/validation.py:112-133` 三處重複 `roc_year < 1` 驗證與 `+ 1911` 轉換；`src/vghtpe_booking/cli.py:102-138` 重複 `visit_date`/`session` 提問。
  - *Speculative Generality*：`src/vghtpe_booking/scheduler.py:160-161` 的 `if seconds <= 0: time_mod.sleep(0)` 為不可達分支。

### Spec
- **需求核對（對照 `brief.md` 與 `20261208-002-coder-m1-core-cli.md`）**：
  - 台灣國民身分證與新式居留證檢核演算法（`[A-Z][1289]\d{8}`、權重 `(1,9,8,7,6,5,4,3,2,1,1)`、自動大寫去空白）：符合規格。
  - 出生年月日解析（西元／民國格式、閏年、未來日拒絕、`pbirth_mm`/`pbirth_dd`/西元／民國輸出）：核心正確，但 `models.py:87-106` `BirthDate.sensitive_representations()` 遺漏 2 碼民國年格式，且 `validation.py:43` 允許混用分隔符（`1990-05/20`）；`models.py:80-85` 對 1900–1911 年份呼叫 `to_roc_str()` 會拋錯。
  - 敏感個資零落盤、遮罩與記憶體清除：`SecretValue`（`bytearray` 歸零）、`__repr__`/`__str__` 遮罩、例外不回顯輸入、工作目錄零寫檔、Ctrl+C 清除皆已實作並驗證；惟 `cli.py:197-198` 過濾器掛載層級須改進以保障子模組日誌。
  - 北榮 27 天／`00:00`（`Asia/Taipei`）開放與當日截止（`10:00`/`15:00`/`19:00`）、跨月／跨年／時區、預熱喚醒與優雅中斷：核心完全符合；`scheduler.py:198-201` `OPEN_NOW` 分支呼叫 `on_prewarm` 未包於 `KeyboardInterrupt` 處理，`cli.py:212-224` 跨過截止時間仍回傳 `0`，`cli.py:176-181` 負數 `--prewarm-seconds` 拋出未捕捉 `ValueError`。
  - **Scope Creep**：無。
  - **`evidence.md` 查核**：第 10、12 行 provenance 行號偏移（`pyproject.toml:1-44` 誤寫 `1-46`、`tests/test_cli.py:103-134` 誤寫 `93-127`）。

- **雙軸結論摘要**：Standards 軸共 10 項問題（最重為 `cli.py:197-198` 子 logger 略過個資遮罩過濾器）；Spec 軸共 8 項問題（最重為 `cli.py:197-198` 與 `models.py:87-106` 2 碼民國生日遮罩缺口）；兩軸皆 **0 blocker**。

---

## Reviewer 唯讀驗證紀錄

1. **測試與靜態檢查**（全程 `PYTHONDONTWRITEBYTECODE=1`、快取導向 `/tmp`）：
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync pytest -p no:cacheprovider -v` → `97 passed in 0.07s`
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync ruff check --no-cache .` → `All checks passed!`
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync mypy --cache-dir=/tmp/mypy-cache src` → `Success: no issues found in 7 source files`
2. **違規直連 herdr socket 檢查**：
   - `grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work` → 無匹配（exit code 1）。
3. **正式文件未改動檢查**：
   - `git --no-optional-locks status --short` → `AGENTS.md` 無變動（repo 無 `CLAUDE.md` / `README.md`）。

---

## 第 2 輪複查結論

- **審查者**：reviewer
- **輪次**：2 / 2
- **複查結論**：**無 blocker、無未解 major（#1–#11 全部修正驗證通過，可放行進入 QA）**
- **複查範圍**：
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/security.py`（L1-154）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/models.py`（L1-234）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/validation.py`（L1-191）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/scheduler.py`（L1-243）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py`（L1-226）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_security.py`（L80-136）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_models.py`（L80-110）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_validation.py`（L55-204）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_scheduler.py`（L250-316）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_console.py`（L80-129）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_cli.py`（L155-255）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md`（L1-44）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m1-test.log`（L1-23）

### 第 1 輪意見修正驗證結果（#1–#11）

| # | 原等級 | 驗證結果 | 複查依據（`檔:行`） |
| --- | --- | --- | --- |
| 1 | major | **通過（已修正）** | `security.py:121-154` 新增 `safe_logging_scope()` 將 `SensitiveDataFilter` 掛於 handler 層並設 `propagate=False`；`cli.py:195` 已改用；`tests/test_security.py:85-103` 驗證子 logger `vghtpe_booking.browser` 個資遮罩通過。 |
| 2 | major | **通過（已修正）** | `models.py:88-110` 產生西元及民國 2/3 碼與補零／非補零日期變體；`tests/test_models.py:93-103` 驗證 `790502`、`79-05-02`、`79/5/2` 等皆被 `[REDACTED]` 遮罩。 |
| 3 | major | **通過（已修正）** | `scheduler.py:160-166, 204-227` 新增 `_ensure_not_past_cutoff()`，於 `OPEN_NOW`、`WAITING_OPEN` 迴圈與 `on_prewarm` 後均檢查截止時間；`tests/test_scheduler.py:257-286` 驗證通過。 |
| 4 | minor | **通過（已修正）** | `scheduler.py:203-242` 已將 `OPEN_NOW` 納入 `try ... except KeyboardInterrupt`；`tests/test_scheduler.py:288-296` 驗證通過。 |
| 5 | minor | **通過（已修正）** | `cli.py:189-191` 於輸入前檢查 `math.isfinite()` 與 `>= 0` 並回傳 `2`；`scheduler.py:85-86` 同步補上 `math.isfinite()`；`tests/test_cli.py:161-190` 驗證通過。 |
| 6 | minor | **通過（已修正）** | `cli.py:213-214` 於 `!plan.is_schedulable` 回傳 `1`；`tests/test_cli.py:193-223` 驗證通過。 |
| 7 | minor | **通過（已修正）** | `cli.py:68-69` 驗證 `now` 須具時區否則拋出 `ValueError`；`tests/test_cli.py:226-237` 驗證通過。 |
| 8 | minor | **通過（已修正）** | `models.py:80-86` docstring 與錯誤訊息載明不支援 1912 年前民國紀年轉換；`tests/test_models.py:106-110` 驗證 `1910-01-01` 行為。 |
| 9 | minor | **通過（已修正）** | `validation.py:43` 禁止混用分隔符；`L94-98` 抽出 `_roc_to_gregorian_year()`；`L185-191` 移除 `.strip()` 拒絕含空白密碼；`cli.py:101-134` 精簡提問迴圈；`tests/test_validation.py:108-109, 190-203` 驗證通過。 |
| 10 | minor | **通過（已修正）** | `security.py:13` 改為 `(?![A-Za-z0-9])`；`L115-116` 遮罩 `record.stack_info`；`scheduler.py:156-158` 移除不可達分支與未使用匯入；`tests/test_security.py:105-134` 驗證通過。 |
| 11 | minor | **通過（已修正）** | `evidence.md:10-15` 行號與數據已對齊（`pyproject.toml:1-44`、`tests/test_cli.py:103-134`、119 passed）；`tests/test_console.py:93-129`、`tests/test_cli.py:240-254`、`tests/test_validation.py:65`、`tests/test_scheduler.py:299-315` 補齊缺口測試。 |

### 第 2 輪 Reviewer 唯讀複驗紀錄

1. **測試與靜態檢查**（全程 `PYTHONDONTWRITEBYTECODE=1`、快取導向 `/tmp`）：
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync pytest -p no:cacheprovider -v` → `119 passed in 0.07s`
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync ruff check --no-cache .` → `All checks passed!`
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync mypy --cache-dir=/tmp/mypy-cache src` → `Success: no issues found in 7 source files`
2. **違規直連 herdr socket 與正式文件檢查**：
   - `grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work` → 無匹配（exit code 1）。
   - `git --no-optional-locks status --short` → `AGENTS.md` 無變動（repo 無 `CLAUDE.md` / `README.md`）。

---

# Milestone 2 審查意見（輪次 1 / 2）

- 審查者：reviewer
- 輪次：1 / 2
- 審查結論：**無 blocker**（雙軸審查共 0 blocker、6 major、9 minor；合規性完全通過，零驗證碼／Cloudflare 破解或繞過、零真實醫院自動連線）
- 審過的檔案：
  - `/Users/jonas/Git/personal/vghtpe-booking/pyproject.toml`（L1-48）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/__main__.py`（L1-8）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/vghtpe_config.py`（L1-109）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/models.py`（L1-238）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`（L1-530）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`（L1-456）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/fake_vghtpe_server.py`（L1-348）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_config_and_main.py`（L1-47）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`（L1-185）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_fake_server.py`（L1-107）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`（L1-420）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/fixtures/*.html`（8 個 HTML fixture）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md`（L48-79）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m2-test.log`（L1-28）

## M2 逐條審查意見

| # | 等級（blocker/major/minor） | 檔:行 | 問題 | 驗證法 | 處理（被審者填：採納／不採納＋理由） |
| --- | --- | --- | --- | --- | --- |
| M2-1 | major | `src/vghtpe_booking/browser.py:323,329,335,342,417,423,429,436` & `src/vghtpe_booking/parser.py:406,517` | `mask_sensitive_text(...)` 在 `browser.py` 例外 `detail` 與 `parser.py` 結果 `detail` 均未傳入 `secrets` 參數，僅套用身分證正則而未遮罩 `birth_date`（西元／民國各種變體）與 `web_password`；若錯誤頁或 Playwright 例外訊息回顯生日或密碼將直接洩漏至 `BookingResult.detail` / `CancelResult.detail`。 | 在 HTML 錯誤頁或模擬 Playwright 例外訊息中夾帶 `1990-05-20`、`790520` 與 `Pass1234`，驗證 `book()` / `cancel()` / `parse_booking_result(..., secrets=...)` 回傳之 `detail` 均已替換為 `[REDACTED]`。 | 採納：`parser.py:419-426,549-556` 新增 `secrets` 參數；`browser.py:85-94` 新增 `_collect_request_secrets()` 並於 `book()`、`cancel()` 呼叫 `parse_*_result(..., secrets=secrets)` 及所有例外 `mask_sensitive_text(str(exc), secrets)`（`L453,562`）；`tests/test_parser.py:134-153` 與 `tests/test_browser.py:427-484` 驗證通過。 |
| M2-2 | major | `src/vghtpe_booking/browser.py:325,419` | `book()` 與 `cancel()` 僅捕捉 Python 內建 `TimeoutError`，但實測 `issubclass(playwright.sync_api.TimeoutError, TimeoutError) is False`（其繼承自 `playwright._impl._errors.Error`），導致 Playwright 導航、填表或等待載入逾時落入 `except Exception` 回傳 `UNKNOWN_ERROR` 而非 `FailureReason.TIMEOUT`。同理，使用者中途關閉瀏覽器引發之 Playwright `TargetClosedError` 亦應明確歸為 `USER_ABORTED`。 | 以假頁面或真實 Playwright 觸發 `playwright.sync_api.TimeoutError` 及 `TargetClosedError`，驗證回傳 `FailureReason.TIMEOUT` 與 `FailureReason.USER_ABORTED`。 | 採納：`browser.py:97-137` 新增 `_is_playwright_timeout()`、`_is_target_closed_error()` 與共用 `_classify_exception()`，統一將 `playwright.sync_api.TimeoutError` 歸為 `TIMEOUT`、`TargetClosedError` / `_BrowserClosedError` 歸為 `USER_ABORTED`；`tests/test_browser.py:427-484` 驗證通過。 |
| M2-3 | major | `src/vghtpe_booking/browser.py:197,242` | `_wait_through_cloudflare` 與 `_wait_for_captcha_submission` 輪詢時直接呼叫 `page.content()` / `page.title()`；真實有頭瀏覽器在人工送出表單或重導向瞬間呼叫 `page.content()` 常會拋出 Playwright「page is navigating」暫態 `Error`，目前未捕捉重試而會直接中斷 HITL 並回報 `UNKNOWN_ERROR`。 | 模擬 `page.content()` 首次拋出含 `navigating` 之例外、第二次回傳正常結果頁，驗證輪詢可平順度過而不中斷 HITL。 | 採納：`browser.py:118-127,252-335` 抽出 `_is_transient_nav_error()`、`_call_resilient_nav()` 與共用 `_poll_until()`，於 Cloudflare 與 CAPTCHA 輪詢及前後讀取 `page.content()`/`page.title()` 時安全重試暫態跳轉錯誤；`tests/test_browser.py:487-543` 驗證通過。 |
| M2-4 | major | `src/vghtpe_booking/browser.py:402-409` | `cancel()` 僅檢查 `button[data-cancel-token="{matched.cancel_token}"]`；若 `matched.cancel_token` 來自 `input[name="regKey"]` 或 `<tr data-reg-key="...">`（`parser.py:473-480` 支援的來源），該選擇器計數為 0 而退回 `cancel_action.first.click()`，在多筆預約時會誤點第一筆預約的取消鈕。 | 建立兩筆預約但按鈕無 `data-cancel-token` 屬性（僅有 `input[name="regKey"]` 或 `data-reg-key`），取消第二筆預約時確認不會誤觸發第一筆。 | 採納：`browser.py:337-357,518-524` 新增 `_find_cancel_locator()`，依序鎖定 `data-cancel-token`、`tr[data-reg-key]` 與 `tr:has(input[name="regKey"][value=...])`，僅於單筆預約（`total_reservations == 1`）才允許備援，多筆無法精準定位時回傳明確失敗且絕不誤點第一筆；`tests/test_browser.py:546-622` 驗證通過。 |
| M2-5 | major | `src/vghtpe_booking/parser.py:408-411,519-522` | `parse_booking_result` 之 `is_failure` 僅比對 `"掛號失敗"/"預約失敗"/"無法掛號"/"失敗"`，若錯誤頁文句為「您的掛號因驗證碼錯誤無法完成」（含 `"您的掛號"` 但不含 `"失敗"`）會誤判為 `success=True`；同時應在判斷成功前排除已命中明確失敗關鍵字（如 `驗證碼錯誤`/`額滿`/`已逾`/`停權`）之頁面。 | 輸入 `"<div>您的掛號驗證碼輸入錯誤</div>"` 呼叫 `parse_booking_result()`，確認 `success is False` 且 `failure_reason == FailureReason.CAPTCHA_INVALID`。 | 採納：`parser.py:427-433,557-563` 於判斷成功前先檢查 `_classify_failure_reason(text) != FailureReason.UNKNOWN_ERROR` 及失敗／錯誤關鍵字，避免「您的掛號驗證碼輸入錯誤」誤判為成功；`tests/test_parser.py:134-153` 驗證通過。 |
| M2-6 | major | `src/vghtpe_booking/parser.py:459` | `parse_reservations` 使用 `"table.reservation-table tbody tr, table tbody tr"`；在 CSS 聯集下若 `reservation-table` 外層包有版面用 `<table>` 會重複匹配，且若醫院舊版 JSP 表格省略 `<tbody>` 則完全抓不到列。 | 測試外層包有版面 `<table>` 之預約頁與不含 `<tbody>` 之預約表格 HTML，確認各解析出正確筆數且無重複。 | 採納：`parser.py:483-489` 改為優先選取 `table.reservation-table`（不存在時才退回 `table`）並支援無 `<tbody>` 表格直接讀取 `table.find_all("tr", recursive=False)`；`tests/test_parser.py:156-206` 驗證通過。 |
| M2-7 | minor | `src/vghtpe_booking/browser.py:95-103,164-166` | (a) `_default_browser_launcher` 若在 `launch()` / `new_context()` / `new_page()` 失敗，未於 `except` 關閉已啟動的 `pw` / `browser`；(b) `_ensure_page()` 在 `self._page.is_closed()` 重新啟動瀏覽器時未先呼叫舊 `self._cleanup()`，會遺留舊 Playwright instance。 | 模擬 `browser.new_page()` 拋錯確認 `pw.stop()` 被呼叫；模擬 `page.is_closed()` 後重跑 `_ensure_page()` 確認舊 `_cleanup()` 先被執行。 | 採納：`browser.py:153-170` 於 `_default_browser_launcher` 例外時依序關閉 `context`/`browser`/`pw`；`L224-228` `_ensure_page()` 於重啟前先呼叫 `self.close()`；`tests/test_browser.py:640-653,787-829` 驗證通過。 |
| M2-8 | minor | `src/vghtpe_booking/browser.py:179-181,250-256,312-315,401` | (a) `_goto()` 在 `_throttle()` 休眠後未再呼叫 `_check_aborted()`，若於等待期間設 `stop_event` 仍會送出一次 `goto`；(b) `prewarm()` 未攔截私有 `_RateLimitedError` / `_BrowserClosedError`，或與 `book()`/`cancel()` 不一致；(c) `_book_done` 強制要求 `"掛號" in html`，若送出後錯誤頁未含「掛號」二字會等待至 300s 逾時；(d) `cancel()` `page.once("dialog", ...)` 建議於 `finally` 移除避免無彈窗時殘留；(e) `poll_interval_seconds` 與 `navigation_timeout_ms`（`vghtpe_config.py:57`）欠缺正值／有限數檢查。 | 測試 `_throttle()` 休眠中設定 `stop_event` 不應觸發 `page.goto()`；測試 `navigation_timeout_ms <= 0` 或 `poll_interval_seconds <= 0` 拋出 `ValueError`。 | 採納：(a) `browser.py:241-243` `_throttle()` 後補 `_check_aborted()`；(b) `L359-377` `prewarm()` 轉譯為公開 `TimeoutError`/`InterruptedError`/`RuntimeError`；(c) `L428-431` `_book_done` 移除 `"掛號" in html` 限制；(d) `L529-539` `finally` 移除 dialog listener；(e) `browser.py:194-195` 與 `vghtpe_config.py:59-63` 驗證有限正數；`tests/test_browser.py:517-543,635-707` 與 `tests/test_config_and_main.py:42-45` 驗證通過。 |
| M2-9 | minor | `src/vghtpe_booking/parser.py:216,305,496-510` | (a) `_table_session` 使用 `table.find_all_previous([..., "caption"])` 會漏掉寫在 `<table>` 內部的 `<caption>上午門診</caption>`；(b) `parse_timetable` 第 305 行 `parse_visit_date(reg_key[:8])` 在 `clean_date` 與 `row_date` 皆無且 `reg_key` 非日期前綴時會拋出未攔截 `ValidationError`；(c) `match_reservation` 未如 `match_clinic_slot`（`L370-375`）優先精準比對醫師全名；(d) `parse_timetable`（`L261-264`）與 `browser.py`（`L359`）硬編碼選擇器可改讀 `VghtpeSelectors`。 | 測試含內部 `<caption>` 之表格與畸形 `regKey="BADKEY1234"` 時段表不會崩潰。 | 採納：(a) `parser.py:217-222` 先查表格內部 `<caption>`；(b) `L261-267` 新增 `_try_parse_reg_key_date()` 防止畸形 `regKey` 拋錯；(c) `L527-546` `match_reservation` 優先精準醫師全名；(d) `parser.py:147-153,270-310` 與 `browser.py:397,469` 全面讀取 `VghtpeSelectors`；`tests/test_parser.py:173-230` 驗證通過。 |
| M2-10 | minor | `src/vghtpe_booking/models.py:39-54` & `src/vghtpe_booking/vghtpe_config.py:33,51-52,102-109` & `browser.py:209` | 清理 M1/M2 重複／未用項目：`FailureReason` 併存同義成員（`FULL_CLOSED`/`CANCELLED_CLINIC` vs `CLOSED_OR_LEAVE`、`CAPTCHA_ERROR` vs `CAPTCHA_INVALID`、`INVALID_CREDENTIALS` vs `PATIENT_NOT_FOUND`、`UNKNOWN` vs `UNKNOWN_ERROR`）；`include_password: bool = True`、未使用的 `VghtpeSelectors.qry_form`／`validate_captcha_*`／`captcha_img_*`。另外 `browser.py:235,405,409` 點擊送出亦建議經 `_throttle()` 保守計時。 | 若保留 M1 向下相容別名可補註解說明對應關係或統一；移除死參數並重跑全套檢查。 | 採納：`models.py:36-58` 註記 M1 相容別名與 M2 正規分類對應（維持 M1 驗收測試相容）；`vghtpe_config.py` 移除未使用之 `qry_form`（保留規格要求之 `validate_captcha_*` / `captcha_img_*` 並於 `tests/test_config_and_main.py:29-33` 補測試）；`browser.py:291,316,529` 移除 `include_password` 並於非驗證碼送出／取消點擊前呼叫 `_throttle()`。 |
| M2-11 | minor | `tests/test_browser.py` & `team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md:55,57-58` | (a) `tests/test_browser.py` 尚缺 `on_cloudflare_challenge` / `on_captcha_required` 逾時（`TimeoutError`）、瀏覽器手動關閉（`_BrowserClosedError`）、連續 `>2` 次 HTTP 429 耗盡重試、查無科別／查無時段、以及 `cancel()` 查無預約與無 `data-cancel-token` 列之測試；(b) `evidence.md:55` 引用 `pyproject.toml:6-18`（`types-beautifulsoup4` 在第 19 行）、`L57-58` 引用 `tests/test_browser.py:1-324` 與 `326-420`（實際 FakePage 測試為 `1-364`，真實 Chrome 整合測試為 `367-420`）。 | 補齊上述測試並修正 `evidence.md` 行號後重跑 `pytest`、`ruff`、`mypy`。 | 採納：補齊 `tests/test_browser.py:427-829`（含 Cloudflare/CAPTCHA 逾時、瀏覽器關閉、`>2` 次 429、查無科別／時段／預約、無 `data-cancel-token` 多列取消與 launcher 失敗清理），並校正 `evidence.md` 所有 provenance 行號與 `185 passed` 結果。 |

---

## M2 雙軸獨立審查報告（Code Review）

### Standards
- **合規性與正式文件檢查**：`<REPO>/AGENTS.md` 無變動（repo 無 `CLAUDE.md`/`README.md`）。`grep` 全數 `src/` 與 `tests/` 未見任何 OCR／驗證碼求解／stealth 繞過碼（僅 `browser.py:92` docstring 註記 `without stealth hacks`）；無任何自動化測試連線 `www6.vghtpe.gov.tw`；`<案卷>/work` 無直連 herdr socket 程式碼。
- **Hard Issues**：
  1. `browser.py` 錯誤 `detail` 與 `parser.py` 結果 `detail` 呼叫 `mask_sensitive_text()` 未傳入 `secrets`，漏遮罩 `birth_date` 與 `web_password`。
  2. `browser.py:325,419` 未捕捉 `playwright.sync_api.TimeoutError` 與 `TargetClosedError`。
  3. `browser.py:197,242` HITL 輪詢未防禦頁面跳轉瞬間的 `page.content()` 例外。
  4. `browser.py:402-409` `cancel()` 退回點擊全頁 `.first` 按鈕可能誤取消他筆預約。
  5. `browser.py:95-103,164-166` `_default_browser_launcher` 與 `_ensure_page` 失敗／重開時未釋放舊資源；`L181` `_throttle()` 後少 `_check_aborted()`；`L250` `prewarm()` 漏接私有例外；`L315` `_book_done` 依賴 `"掛號" in html`。
  6. `parser.py:216,305,408-411,459,496-510` 多處 DOM/文字邊界（內部 `<caption>`、畸形 `regKey`、`"您的掛號"` 誤判、外層 `table` 聯集／缺 `<tbody>`、精準醫師優先）。
  7. `tests/test_browser.py` 錯誤路徑覆蓋缺口。
- **Judgement Calls（Fowler Code Smells）**：
  - *Duplicated Code*：`browser.py:197-202,242-247` 重複 HITL 輪詢迴圈；`browser.py:319-343,413-437` 重複 4 段例外轉結構化結果之 `except` 區塊。
  - *Shotgun Surgery*：`parser.py:149-151,261-264` 與 `browser.py:359,403` 硬編碼選擇器重複 `VghtpeSelectors`。
  - *Speculative Generality*：`models.py:39-54` 重複 `FailureReason` 成員、`browser.py:209` 未使用 `include_password` 參數、`vghtpe_config.py:33,51-52,102-109` 未使用設定欄位與輔助方法。

### Spec
- **需求核對（對照 `brief.md`、`scout-vghtpe-flow.md` 與 `20261208-007-coder-m2-vghtpe-hitl.md`）**：
  - **集中式站台設定 & `__main__.py`**：保留 `regResultRuturn.do` 原字、`min_request_interval_seconds >= 1.2`、`channel="chrome"`、支援覆寫 `base_url` 與 `python -m vghtpe_booking` 入口，符合規格。
  - **純函式 HTML 解析器與 Fixtures**：Cloudflare 挑戰偵測、圖形驗證碼偵測、科別解析、`opdTimetable.do` 平行欄位與 `<br/>` 清理及 6 種狀態解析、預約清單與取消結果解析皆已實作並附完整 fixtures；需修正 `parse_booking_result` `"您的掛號"` 誤判失敗頁、`parse_reservations` `table tbody tr` 選取器、`_table_session` 內部 `<caption>` 與 `reg_key[:8]` `ValidationError` 防護。
  - **HITL 瀏覽器與 Fake Server**：Cloudflare／CAPTCHA 全採人工暫停無自動繞過、`FakeVghtpeServer` 綁定 `127.0.0.1:0` 零外部流量、真實系統 Chrome 通過 HITL 整合流程；需補強 `birth_date`/`web_password` `detail` 遮罩、`playwright.sync_api.TimeoutError` 捕捉、HITL 跳轉暫態容錯與 `cancel()` 精準鎖定目標列。
  - **Scope Creep**：無。
  - **`evidence.md` 查核**：`L55, 57-58` 存在輕微行號偏移（`pyproject.toml:6-19`、`tests/test_browser.py:1-364, 367-420`）。

- **雙軸結論摘要**：Standards 軸共 10 項問題（含 6 項實質/安全風險與 3 項 Fowler smells 群組）；Spec 軸共 9 項問題（最重為 `browser.py`/`parser.py` `detail` 缺 `birth_date`/`web_password` 遮罩與 `playwright.sync_api.TimeoutError` 漏接）；兩軸皆 **0 blocker**。

---

## M2 Reviewer 唯讀驗證紀錄

1. **測試與靜態檢查**（全程 `PYTHONDONTWRITEBYTECODE=1`、快取導向 `/tmp`）：
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync ruff check --no-cache .` → `All checks passed!`
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync mypy --cache-dir=/tmp/mypy-cache src` → `Success: no issues found in 11 source files`
   - 沙盒內執行 `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync pytest -p no:cacheprovider -v` → `175 passed, 2 failed`（`tests/test_fake_server.py` 與 `tests/test_browser.py::test_real_playwright_chrome_hitl_against_fake_vghtpe_server` 因沙盒限制迴環連線回報 `Operation not permitted`）。
   - 允許迴環連線環境單獨重跑上述 2 項整合測試（`tests/test_fake_server.py` 與 `test_real_playwright_chrome_hitl_against_fake_vghtpe_server`）→ `2 passed, 5 deselected in 2.04s`。
2. **合規與安全檢查**：
   - `grep -rnEi 'tesseract|ddddocr|easyocr|paddleocr|2captcha|anticaptcha|capsolver|stealth|webdriver.*false|undetected' src tests` → 僅命中註解 `src/vghtpe_booking/browser.py:92`，無任何驗證碼破解／繞過實作。
   - `grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work` → 無匹配（exit code 1）。
   - `git --no-optional-locks status --short` → `AGENTS.md` 無變動（repo 無 `CLAUDE.md` / `README.md`）。

---

## Milestone 2 第 2 輪複查結論

- **審查者**：reviewer
- **輪次**：2 / 2
- **複查結論**：**無 blocker、無未解 major（M2-1 至 M2-11 修正全部驗證通過，合規零破解／零繞過／零真實醫院連線，可放行進入 M2 QA）**
- **複查範圍**：
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`（L1-593）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`（L1-573）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/vghtpe_config.py`（L1-113）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/models.py`（L30-70）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`（L420-829）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`（L125-284）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_config_and_main.py`（L1-56）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md`（L48-79）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m2-test.log`（L1-28）

### M2 第 1 輪意見修正驗證結果（M2-1 至 M2-11）

| # | 原等級 | 驗證結果 | 複查依據（`檔:行`） |
| --- | --- | --- | --- |
| M2-1 | major | **通過（已修正）** | `parser.py:419-427, 549-557` 支援傳入 `secrets` 進行完整遮罩；`browser.py:85-94, 458, 474, 499, 557, 573` 抽出 `_collect_request_secrets()` 並套用於所有 `parse_*_result` 及例外 `detail`；`tests/test_parser.py:134-153` 與 `tests/test_browser.py:427-484` 驗證身分證、西元／民國生日與密碼均被遮罩。 |
| M2-2 | major | **通過（已修正）** | `browser.py:97-116, 130-137, 459-475, 558-574` 新增 `_is_playwright_timeout()`、`_is_target_closed_error()` 與 `_classify_exception()`，正確分類 `playwright.sync_api.TimeoutError`（`TIMEOUT`）與 `TargetClosedError`（`USER_ABORTED`）；`tests/test_browser.py:427-484` 驗證通過。 |
| M2-3 | major | **通過（已修正）** | `browser.py:118-127, 265-298` 新增 `_is_transient_nav_error()`、`_poll_until()` 與 `_call_resilient_nav()`，於 Cloudflare 與 CAPTCHA 輪詢安全重試跳轉暫態錯誤；`tests/test_browser.py:487-543` 驗證通過。 |
| M2-4 | major | **通過（已修正）** | `browser.py:352-376, 535-541` 新增 `_find_cancel_locator()` 依 `data-cancel-token`、`tr[data-reg-key]` 與 `tr:has(input[name="regKey"])` 精準鎖定目標列，僅單筆時允許備援，多筆無法精準定位則安全中止；`tests/test_browser.py:546-622` 驗證通過。 |
| M2-5 | major | **通過（已修正）** | `parser.py:429-435, 559-565` 先判斷 `_classify_failure_reason(text) != UNKNOWN_ERROR` 與失敗／錯誤關鍵字，杜絕「您的掛號驗證碼輸入錯誤」等誤判成功；`tests/test_parser.py:134-153` 驗證通過。 |
| M2-6 | major | **通過（已修正）** | `parser.py:483-489` 優先選取 `table.reservation-table` 且支援無 `<tbody>` 表格並採 `recursive=False` 防止外層版面表格重複匹配；`tests/test_parser.py:156-176` 驗證通過。 |
| M2-7 | minor | **通過（已修正）** | `browser.py:155-170` launcher 失敗時依序關閉資源；`L235-238` `_ensure_page()` 重開前先呼叫 `self.close()`；`tests/test_browser.py:641-660, 787-829` 驗證通過。 |
| M2-8 | minor | **通過（已修正）** | `browser.py:253-254` `_throttle()` 後補 `_check_aborted()`；`L386-395` `prewarm()` 轉譯公開例外；`L452-455` `_book_done` 移除 `"掛號"` 限制；`L543-555` `finally` 移除 dialog listener；`browser.py:196-197` 與 `vghtpe_config.py:70-74` 補有限正數檢查；`tests/test_browser.py:517-543, 638-700` 與 `tests/test_config_and_main.py:42-45` 驗證通過。 |
| M2-9 | minor | **通過（已修正）** | `parser.py:217-227` 先查內部 `<caption>`；`L261-267` `_try_parse_reg_key_date()` 防護畸形 `regKey`；`L527-546` `match_reservation` 精準醫師優先；`parser.py:147-153, 270-310` 與 `browser.py:397, 469` 改用 `VghtpeSelectors`；`tests/test_parser.py:178-230` 驗證通過。 |
| M2-10 | minor | **通過（已修正）** | `models.py:36-58` 註記 M1 相容別名；`vghtpe_config.py` 移除未使用 `qry_form` 並於 `tests/test_config_and_main.py:27-31` 補 `validate_captcha_url`/`captcha_img_url` 測試；`browser.py:313, 338, 546` 移除死參數並於送出／取消點擊前呼叫 `_throttle()`。 |
| M2-11 | minor | **通過（已修正）** | `tests/test_browser.py:427-829` 補齊所有錯誤與邊界測試；`evidence.md:55-60` 全數 provenance 行號與 `185 passed` 對齊（僅 `evidence.md:79` 沙盒附註文字仍留 `177` 舊字樣，不影響表格數據與後續 QA 驗收）。 |

### M2 第 2 輪 Reviewer 唯讀複驗紀錄

1. **測試與靜態檢查**（全程 `PYTHONDONTWRITEBYTECODE=1`、快取導向 `/tmp`）：
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync ruff check --no-cache .` → `All checks passed!`
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync mypy --cache-dir=/tmp/mypy-cache src` → `Success: no issues found in 11 source files`
   - 沙盒內單元／Mock 整合測試（`-k "not test_fake_vghtpe_server_end_to_end_http_contracts and not test_real_playwright_chrome_hitl_against_fake_vghtpe_server"`）→ `183 passed, 2 deselected in 0.65s`
   - 允許迴環連線環境執行 2 項 localhost 整合測試（`tests/test_fake_server.py` 與 `tests/test_browser.py::test_real_playwright_chrome_hitl_against_fake_vghtpe_server`）→ `2 passed, 10 deselected in 2.07s`（合計 185 項全數通過）。
2. **合規、socket 與正式文件檢查**：
   - `grep -rnEi 'tesseract|ddddocr|easyocr|paddleocr|2captcha|anticaptcha|capsolver|stealth|webdriver.*false|undetected' src tests` → 僅命中註解 `src/vghtpe_booking/browser.py:149`（`without stealth hacks`），零驗證碼／Cloudflare 破解實作。
   - `grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work` → 無匹配（exit code 0）。
   - `git --no-optional-locks status --short` → `AGENTS.md` 無變動（repo 無 `CLAUDE.md` / `README.md`）。

---

# Milestone 3 審查意見（輪次 1 / 2）

- 審查者：reviewer
- 輪次：1 / 2
- 審查結論：**無 blocker**（雙軸審查共 0 blocker、2 major、3 minor；合規與資源／個資清理主流程穩健，建議先修補實院 `--base-url` 邊界與跨日重試邊界兩項 major）
- 審過的檔案：
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/orchestrator.py`（L1-345）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py`（L1-357）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/scheduler.py`（L1-256）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`（L1-122）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/models.py`（L35-70）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`（L420-450）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/vghtpe_config.py`（L1-113）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_orchestrator.py`（L1-377）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_e2e_cli.py`（L1-292）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_cli.py`（L240-356）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_scheduler.py`（L300-341）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_console.py`（L80-142）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_qa_m1_acceptance.py`（L60-135）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md`（L83-115）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m3-test.log`（L1-31）

## M3 逐條審查意見

| # | 等級（blocker/major/minor） | 檔:行 | 問題 | 驗證法 | 處理（被審者填：採納／不採納＋理由） |
| --- | --- | --- | --- | --- | --- |
| M3-1 | major | `src/vghtpe_booking/vghtpe_config.py:61-84` & `src/vghtpe_booking/cli.py:250-265` | `--base-url` 與 `VghtpeConfig.base_url` 未驗證 `urlparse(base_url)` 之 `scheme in {"http", "https"}`、非空 `hostname` 及前後空白，且 `is_live_hospital_url()` 未對 `hostname` 執行 `.rstrip(".")`。若傳入 `--base-url https://www6.vghtpe.gov.tw./reg --headless`（FQDN 尾點）或 `--base-url www6.vghtpe.gov.tw/reg --headless`（漏 scheme），`is_live_hospital_url()` 會誤判為 `False` 進而繞過 `cli.py:260` 與 `browser.py:228` 之實院 `--headless` 安全防護；亦允許 `file://` 等非法 scheme 通過 CLI 參數檢查。 | 呼叫 `main(["--base-url", "https://www6.vghtpe.gov.tw./reg", "--headless"])`、`main(["--base-url", "www6.vghtpe.gov.tw/reg", "--headless"])` 與 `main(["--base-url", "ftp://127.0.0.1/reg"])`，確認皆於互動輸入前拒絕並回傳 exit code `2`。 | 採納：`vghtpe_config.py:61-89` 於 `__post_init__` 驗證 `base_url` 無前後空白、`scheme in {"http", "https"}` 且含有效 `hostname`，並於 `is_live_hospital_url()` 正規化 `.lower().rstrip(".")`；`cli.py:251-266` 攔截 `ValueError` 與尾點實院 `--headless` 並於互動輸入前退出 `2`；`tests/test_config_and_main.py:47-56` 與 `tests/test_cli.py:257-284` 驗證通過。 |
| M3-2 | major | `src/vghtpe_booking/orchestrator.py:183` | `_book_with_retry()` 僅檢查 `current_plan.status == ScheduleStatus.PAST_CUTOFF`。但 `compute_schedule()`（`scheduler.py:101-110`）在跨過 `visit_date` 午夜後會優先回傳 `ScheduleStatus.PAST_DATE`（位於 `PAST_CUTOFF` 檢查之前），導致重試迴圈仍繼續呼叫 `self._client.book(request)`。改為檢查 `not current_plan.is_schedulable`（並將 `PAST_DATE`／`PAST_CUTOFF` 統一回報 `PAST_CUTOFF` 或對應明確失敗原因）可一併涵蓋跨日邊界。 | 模擬 `clock` 在第一次 `SLOT_NOT_FOUND` 休眠後跳至 `visit_date + 1 day` 之 `00:01`，驗證 `_book_with_retry` 立即停止且不發起第二次 `book()`。 | 採納：`orchestrator.py:184-190` 改以 `if not current_plan.is_schedulable:` 涵蓋 `PAST_CUTOFF` 與跨日 `PAST_DATE` 並立即中止重試；新增 `tests/test_orchestrator.py:380-405` 驗證跨午夜停止且不發起第二次 `book()`。 |
| M3-3 | minor | `src/vghtpe_booking/scheduler.py:148-149, 202-203, 243-248` | `BookingScheduler.__init__` 與 `wait_for_window()` 檢查 `poll_interval_seconds <= 0` 與 `wait_tick_interval_seconds <= 0` 時未檢查 `math.isfinite(...)`，傳入 `float("nan")` 或 `float("inf")` 會靜默通過檢查（`>= nan` 恆為 `False`，使 `on_wait_tick` 僅觸發一次後失效）；另 `on_wait_tick`（`L247`）若拋出非中斷例外目前未決定是否容錯或有測試保護。 | 測試 `BookingScheduler(poll_interval_seconds=float("nan"))` 與 `scheduler.wait_for_window(plan, wait_tick_interval_seconds=float("nan"))` 應拋出 `ValueError`。 | 採納：`scheduler.py:148-149, 202-203` 補上 `math.isfinite()` 檢核拒絕 `nan`/`inf`（`on_wait_tick` 採直接拋錯不吞例外以利除錯）；`tests/test_scheduler.py:341-344` 驗證通過。 |
| M3-4 | minor | `src/vghtpe_booking/console.py:98-100` & `src/vghtpe_booking/orchestrator.py:230, 342-345` & `src/vghtpe_booking/cli.py:322-352` | (a) `prompt_cancel_retry()` 攔截 `(EOFError, KeyboardInterrupt)` 回傳 `False`，導致使用者於重試取消詢問按 Ctrl+C 時 `orchestrator.py:253` 回傳 `CANCEL_FAILED`（`exit_code=1`）而非 `ABORTED`（`130`）；(b) `orchestrator.py:343` 使用 `contextlib.suppress(Exception)` 包住 `self._client.close()`，若極端狀況拋出非 `Exception` 之 `BaseException` 將略過 `L345 request.clear()`，改以內層 `try ... finally: request.clear()` 更嚴謹；(c) `cli.py:322-352` 建立 `client` 後與 `orchestrator.run()` 之間若發生中斷，可包上 `contextlib.closing(client)` 雙重確保資源關閉。 | 測試 `prompt_cancel_retry` 期間觸發 `KeyboardInterrupt` 之預期行為，以及 `client.close()` 拋出 `KeyboardInterrupt` 時 `request.credentials.is_cleared` 仍為 `True`。 | 採納：(a) `console.py:91-101` 移除 `prompt_cancel_retry` 異常攔截，使 `KeyboardInterrupt`/`EOFError` 由 `orchestrator.run()` 統一轉為 `ABORTED`（`130`）；(b) `orchestrator.py:347-351` 改採雙層 `try ... finally: request.clear()`；(c) `cli.py:338-349` 以 `contextlib.closing(client)` 雙重保護關閉；`tests/test_console.py:140-149` 與 `tests/test_orchestrator.py:456-499` 驗證通過。 |
| M3-5 | minor | `src/vghtpe_booking/orchestrator.py:12, 162, 198-201, 282, 284` & `tests/` & `evidence.md:90` | (a) 結構整潔度：`orchestrator.py:12` 跨模組匯入 `browser._collect_request_secrets`（可改為 `BookingRequest.collect_secrets()` 或置於 `security.py`）；`orchestrator.py` 直接組裝多行 Console 提示字樣（可移至 `console.py`）；(b) 測試缺口：尚缺無效 `--base-url` scheme/host 與尾點實院 URL（`https://www6.vghtpe.gov.tw./reg`）、`SLOT_NOT_FOUND` 重試全數耗盡回傳 `BOOKING_FAILED`、以及 `cancel()` 回傳 `USER_ABORTED` 轉為 `exit_code=130` 測試；(c) `evidence.md:90` 行號偏差：`models.py:52` 實為 `DUPLICATE_BOOKING`（`SLOT_NOT_FOUND` 在 `L53`），`scheduler.py:21,189-260` 實為 `L18, 189-256`（`scheduler.py` 共 256 行）。 | 補齊上述單元測試、修正 `evidence.md:90` 行號並重跑 `pytest`、`ruff`、`mypy`。 | 採納：(a) `models.py:141-194` 抽出公開 `collect_secrets()` 並讓 `browser.py`/`orchestrator.py` 共用，將提示格式移至 `console.py:104-124`；(b) `tests/test_orchestrator.py:380-499`、`tests/test_cli.py:257-284`、`tests/test_config_and_main.py:47-56` 補齊所有測試；(c) 校正 `evidence.md` 行號與 `185`/`218` 測試數並重跑全過。 |

---

## M3 雙軸獨立審查報告（Code Review）

### Standards
- **合規性與正式文件檢查**：`<REPO>/AGENTS.md` 無變動（repo 無 `CLAUDE.md`/`README.md`）。靜態檢查零 CAPTCHA／Cloudflare 破解與 stealth 繞過（`browser.py:149` 僅註解）、自動化測試零實院連線、`<案卷>/work` 無 herdr socket 違規。
- **Hard Issues**：
  1. `vghtpe_config.py:61-84` & `cli.py:250-265`：`--base-url` 欠缺 `http`/`https` scheme 與 `hostname` 驗證，且 `is_live_hospital_url()` 未 `.rstrip(".")`，尾點 FQDN（`www6.vghtpe.gov.tw.`）或無 scheme URL 可繞過 `--headless` 安全攔截。
  2. `orchestrator.py:183`：`_book_with_retry` 僅檢查 `PAST_CUTOFF`，跨日跳轉時會漏判 `PAST_DATE`。
  3. `scheduler.py:148, 202`：缺少 `math.isfinite()` 防護 `NaN`/`inf`。
  4. `orchestrator.py:342-345` & `cli.py:322-352` & `console.py:98-100`：清理路徑雙重保護與取消重試中斷退出碼一致性。
  5. 測試覆蓋缺口（無效 `--base-url`、尾點實院 URL、重試耗盡與取消 `USER_ABORTED`）。
- **Judgement Calls（Fowler Code Smells）**：
  - *Inappropriate Intimacy*：`orchestrator.py:12` 匯入私有函式 `browser._collect_request_secrets`。
  - *Duplicated Code*：參數下限驗證重複於 `cli.py:233-247` 與 `orchestrator.py:97-110`；`_FakeClock` 測試替身重複於 `tests/test_scheduler.py`、`tests/test_orchestrator.py`、`tests/test_e2e_cli.py`。
  - *Divergent Change*：`orchestrator.py:162, 198-201, 282, 284` 內嵌 Console 顯示格式而非集中於 `console.py`。

### Spec
- **需求核對（對照 `brief.md` 與 `20261208-012-coder-m3-orchestration.md`）**：
  - **主流程編排器（`orchestrator.py`）**：7 種 `OrchestratorStatus`、排程先檢不開瀏覽器、倒數回呼、預熱異常／中斷處理、`SLOT_NOT_FOUND` H3 節流重試與立即停試其餘原因、掛號通知與取消閉環（含 `CAPTCHA_INVALID`/`TIMEOUT` 重試一次）、`finally` 清理皆符合規格；需修正 `_book_with_retry` 改用 `not current_plan.is_schedulable` 以涵蓋 `PAST_DATE`。
  - **CLI 整合（`cli.py`）**：7 項 M3 CLI 參數齊全、預設實院 `--headless` 阻擋回傳 `2`、`--dry-run` 保護 M1 舊回歸測試皆已落實；需補齊 `--base-url` scheme/host 驗證與尾點實院網域阻擋（`www6.vghtpe.gov.tw.`）。
  - **E2E 測試**：涵蓋 `cli.main()` + 本地 `FakeVghtpeServer` + 真實 Chrome 完整排程／預熱／掛號／取消與重試／`FULL`／`SLOT_NOT_FOUND`／`USER_ABORTED` 閉環，工作目錄零寫檔且零明文個資輸出。
  - **Scope Creep**：無。
  - **`evidence.md` 查核**：`L90` 引用 `models.py:52` 與 `scheduler.py:21,189-260` 存在輕微行號偏移（實際分別為 `models.py:53` 與 `scheduler.py:18,189-256`）。

- **雙軸結論摘要**：Standards 軸共 5 項問題組（最重為 `vghtpe_config.py` / `cli.py` `--base-url` 與尾點實院 URL 繞過 `--headless` 防護）；Spec 軸共 5 項問題（最重同為 `--base-url` 尾點／無 scheme 防呆與 `orchestrator.py:183` `PAST_DATE` 漏檢）；兩軸皆 **0 blocker**。

---

## M3 Reviewer 唯讀驗證紀錄

1. **測試與靜態檢查**（全程 `PYTHONDONTWRITEBYTECODE=1`、快取導向 `/tmp`）：
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync ruff check --no-cache .` → `All checks passed!`
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync mypy --cache-dir=/tmp/mypy-cache src` → `Success: no issues found in 12 source files`
   - 沙盒內單元／Mock 測試（排除 7 項 localhost 測試）→ `205 passed, 4 deselected in 4.11s`（`test_qa_m2_acceptance.py` 3 項 localhost 測試於沙盒回報 `net::ERR_ACCESS_DENIED`）。
   - 允許迴環連線環境重跑全部 7 項 localhost 整合／E2E／QA 測試（`tests/test_fake_server.py`、`tests/test_browser.py::test_real_playwright_chrome_hitl_against_fake_vghtpe_server`、`tests/test_e2e_cli.py` 2 項 Chrome E2E、`tests/test_qa_m2_acceptance.py` 3 項）→ `7 passed, 14 deselected in 9.64s`（合計 212 項全數通過）。
2. **合規、socket 與正式文件檢查**：
   - `grep -rnEi 'tesseract|ddddocr|easyocr|paddleocr|2captcha|anticaptcha|capsolver|stealth|webdriver.*false|undetected' src tests` → `src/` 僅命中註解 `src/vghtpe_booking/browser.py:149`（`without stealth hacks`），`tests/` 僅命中 `tests/test_qa_m2_acceptance.py:235-241` 合規守衛斷言。
   - `grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work` → 無匹配（exit code 0）。
   - `git --no-optional-locks status --short` → `AGENTS.md` 無變動（repo 無 `CLAUDE.md` / `README.md`）。

---

## Milestone 3 第 2 輪複查結論

- **審查者**：reviewer
- **輪次**：2 / 2
- **複查結論**：**無 blocker、無未解 major（M3-1 至 M3-5 修正全部驗證通過，合規零破解／零繞過／零真實醫院連線，可放行進入 M3 QA 最終回歸驗收）**
- **複查範圍**：
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/vghtpe_config.py`（L1-118）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/orchestrator.py`（L1-351）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/scheduler.py`（L140-256）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`（L85-130）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/models.py`（L130-210）
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py`（L230-359）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_orchestrator.py`（L375-505）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_cli.py`（L255-360）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_config_and_main.py`（L1-67）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_scheduler.py`（L335-346）
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_console.py`（L120-150）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md`（L80-115）
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m3-test.log`（L1-31）

### M3 第 1 輪意見修正驗證結果（M3-1 至 M3-5）

| # | 原等級 | 驗證結果 | 複查依據（`檔:行`） |
| --- | --- | --- | --- |
| M3-1 | major | **通過（已修正）** | `vghtpe_config.py:61-66, 87-89` 驗證 `base_url` 無空白、`http`/`https` scheme 與有效 `hostname`，並對 `hostname` 正規化 `.lower().rstrip(".")`；`cli.py:251-266` 攔截無效 URL 與尾點／無 scheme 實院 `--headless` 並於輸入前退出 `2`；`tests/test_config_and_main.py:47-56` 與 `tests/test_cli.py:257-284` 驗證通過。 |
| M3-2 | major | **通過（已修正）** | `orchestrator.py:185-190` 改以 `if not current_plan.is_schedulable:` 涵蓋 `PAST_CUTOFF` 與跨日 `PAST_DATE` 並立即中止重試；`tests/test_orchestrator.py:380-408` 驗證跨午夜停止且僅發起一次 `book()`。 |
| M3-3 | minor | **通過（已修正）** | `scheduler.py:148-149, 202-203` 補上 `math.isfinite()` 拒絕 `NaN`/`inf`；`tests/test_scheduler.py:341-344` 驗證通過。 |
| M3-4 | minor | **通過（已修正）** | `console.py:91-101` 移除 `prompt_cancel_retry` 攔截使中斷統一由 `orchestrator.run()` 回傳 `ABORTED`（`130`）；`orchestrator.py:347-351` 改用雙層 `try ... finally: request.clear()`；`cli.py:340-352` 使用 `contextlib.closing(client)`；`tests/test_console.py:132-148` 與 `tests/test_orchestrator.py:436-505` 驗證通過。 |
| M3-5 | minor | **通過（已修正）** | `models.py:144-157, 197-199` 抽出公開 `collect_secrets()` 並移至 `console.py:104-124` 統一格式化提示；`tests/test_orchestrator.py:410-433` 補齊重試耗盡與 `USER_ABORTED` 測試；`evidence.md:90-94` 行號與 `218 passed` 數據已全數對齊。 |

### M3 第 2 輪 Reviewer 唯讀複驗紀錄

1. **測試與靜態檢查**（全程 `PYTHONDONTWRITEBYTECODE=1`、快取導向 `/tmp`）：
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync ruff check --no-cache .` → `All checks passed!`
   - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run --no-sync mypy --cache-dir=/tmp/mypy-cache src` → `Success: no issues found in 12 source files`
   - 沙盒內單元／Mock 測試（排除 7 項 localhost 測試）→ `211 passed, 7 deselected in 1.11s`
   - 允許迴環連線環境重跑全部 7 項 localhost 整合／E2E／QA 測試→ `7 passed, 14 deselected in 10.47s`（合計 218 項全數通過）。
2. **合規、socket 與正式文件檢查**：
   - `grep -rnEi 'tesseract|ddddocr|easyocr|paddleocr|2captcha|anticaptcha|capsolver|stealth|webdriver.*false|undetected' src tests` → `src/` 僅命中註解 `src/vghtpe_booking/browser.py:137`（`without stealth hacks`），`tests/` 僅命中 `tests/test_qa_m2_acceptance.py:235-241` 合規守衛斷言。
   - `grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work` → 無匹配（exit code 0）。
   - `git --no-optional-locks status --short` → `AGENTS.md` 無變動（repo 無 `CLAUDE.md` / `README.md`）。
