status: draft

# 審查意見

- 審查者：reviewer
- 輪次：1 / 2
- 結論：**無 blocker、無 major**（共 6 項 `minor` 建議；不阻擋進入 `qa` 驗收測試）。
- 審過的檔案：
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/vghtpe_config.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_env_config.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_cli.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/.env.example`
  - `/Users/jonas/Git/personal/vghtpe-booking/.gitignore`
  - `/Users/jonas/Git/personal/vghtpe-booking/README.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/docs/adr/0001-captcha-assist-human-submit.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/evidence.md`
- 唯讀驗證結果：
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run ruff check --no-cache src tests`：`All checks passed!`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run mypy --cache-dir=/tmp/mypy-cache`：`Success: no issues found in 13 source files`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run pytest -p no:cacheprovider tests/test_cli.py tests/test_env_config.py tests/test_config_and_main.py tests/test_console.py tests/test_models.py tests/test_orchestrator.py tests/test_parser.py tests/test_qa_m1_acceptance.py tests/test_scheduler.py tests/test_security.py tests/test_validation.py`：`224 passed in 1.22s`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run pytest -p no:cacheprovider tests/test_qa_m3_acceptance.py -k "goal1 or subprocess_rejects or final_compliance"`：`7 passed, 2 deselected in 0.72s`
  - Herdr socket 合規檢查（`grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' team/cockpit/questions/20261211-env-config/work`）：無違規命中。
  - （註：沙盒內阻擋 `127.0.0.1` 迴環伺服器與 Playwright 瀏覽器連線，完整 427 項含迴環／E2E 測試係引用 `work/test.log` 紀錄：`427 passed in 141.67s`，將於下一棒 `qa` 在允許迴環連線環境獨立實測驗收。）

## Standards

- **專案規範與領域邊界**（`AGENTS.md`、`GLOSSARY.md`、`team/knowledge/vghtpe-booking-domain.md`）：
  - `--headless` 與 `--dry-run` 維持僅限 CLI 旗標（`src/vghtpe_booking/cli.py:297-323`），實院 `--headless` 防護與 `>= 1.2s` 節流檢查完整保留（`src/vghtpe_booking/cli.py:433-441,474-479`），個資於錯誤訊息與摘要皆不洩漏（`src/vghtpe_booking/vghtpe_config.py:41,45,67,71`、`src/vghtpe_booking/cli.py:86,149-151`、`src/vghtpe_booking/console.py:41-56`）。
  - **閘門 3 流程紀錄註記（minor）**：本次修改 `README.md` 與 `docs/adr/0001-captcha-assist-human-submit.md` 皆明載於閘門 1 已核准之 `brief.md:32` 與任務卡 `20261211-001`，惟 `team/AGENTS.md:36` 規定修改 `<REPO>/README.md` 應記錄「核准修改 README.md」原話；屬流程補記，文件內容本身正確無誤。
- **程式碼品質與 Fowler Smell 基準（Judgement Calls）**：
  1. **Duplicated Code（`src/vghtpe_booking/cli.py:155-167`）**：`env_session is not None` 與 `else` 分支重複呼叫 `compute_schedule` 與拋出 `EnvScheduleError`，可簡化為 `env_session if env_session is not None else SessionPeriod.ANY`。
  2. **Duplicated Code（`src/vghtpe_booking/cli.py:386-459`）**：5 個執行參數重複 `CLI > env > default` 判斷與 `ValueError` 處理邏輯，可抽出共用解析 helper。
  3. **Data Clumps（`src/vghtpe_booking/cli.py:382,539,608-610`）**：`_validate_cli_args` 回傳四元組 `tuple[VghtpeConfig, float, int, float]` 並一路拆包傳入 `BookingOrchestrator`，可考慮以小 dataclass 封裝。
  4. **Divergent Change（`src/vghtpe_booking/vghtpe_config.py:23-100`）**：通用 `.env` parser 與 POSIX 權限檢查放在以北榮端點／selector 為主的 `vghtpe_config.py`，目前體積小可接受，未來若擴充可再獨立模組。
  5. **Duplicated Code（`tests/test_env_config.py:286-301,525-543` vs `tests/test_cli.py:320-340`）**：`_StubClient` / `_CapturedClient` 在測試檔重複定義 3 次。

## Spec

- **缺失／部分實作**：無。`brief.md` 項目 1–4 全部實作完成：
  - 載入與優先序（`CLI > os.environ > .env > default`、`--env-file` / `--no-env` 互斥與缺檔 fail-fast exit 2）：`src/vghtpe_booking/cli.py:324-376,386-469,532-538`。
  - 7 個掛號欄位預填與 `VGHTPE_WEB_PASSWORD` 未定義（詢問）vs 空值 `=`（無密碼不問）語意：`src/vghtpe_booking/cli.py:128-246`。
  - 敏感個資保護（fail-fast 不洩漏值、例外路徑 `clear()`、`SecretRegistry.clear()`、遮罩摘要、`chmod 600` 權限警告）：`src/vghtpe_booking/cli.py:260-267,558-567,620-621`、`src/vghtpe_booking/console.py:41-61`、`src/vghtpe_booking/vghtpe_config.py:88-93`。
  - `GEMINI_MODEL` 與 `GEMINI_API_KEY` 傳遞：`src/vghtpe_booking/cli.py:461,468,501-506,594-600`、`src/vghtpe_booking/captcha_assist.py:138-143`。
  - `cli.py` 介面相容性（保留原有簽章並追加選用 `env` / `cwd` 參數）與 `tests/test_cli.py` 隔離 fixture：`src/vghtpe_booking/cli.py:104-112,518-529`、`tests/test_cli.py:12-35`。
  - 文件與範本一致性：`.env.example:1-57`、`.gitignore:25`、`README.md:10,48-63,69,86-87`、`docs/adr/0001-captcha-assist-human-submit.md:3,49`、`GLOSSARY.md` 未動。
- **範圍外延伸（Scope Check）**：
  - `.gitignore:24-25` 新增 `!.env.example`（因既有 `.env.*` 規則會誤忽略 `.env.example`，屬必要配套）。
  - `src/vghtpe_booking/cli.py:567` 無論是否來自 `.env` 皆輸出遮罩設定摘要（`brief.md:28` 原寫「帶入後印出設定摘要」，純互動模式亦印出遮罩摘要不影響任何測試且提升一致性）。
- **實作細節與邊界發現（minor）**：
  - `src/vghtpe_booking/cli.py:398-400,414-416,433-441`：當 `VGHTPE_PREWARM_SECONDS=-1`、`VGHTPE_OPEN_RETRY_ATTEMPTS=0`、`VGHTPE_OPEN_RETRY_INTERVAL=1.0` 來自 `.env` 或 `os.environ` 且通過型別轉換但超出範圍時，錯誤訊息仍顯示 CLI 旗標名稱（`--prewarm-seconds` 等），而未像型別錯誤（`:393,409,426`）顯示 `VGHTPE_*` 變數名稱（`brief.md:27`：「錯誤訊息只提變數／欄位名稱」）。
  - `tests/test_env_config.py:395`：僅測絕對路徑 `--env-file`，未覆蓋相對路徑 `--env-file`（`cli.py:356`）；亦未直接斷言 `EnvValidationError` 發生時先前建立的 `SecretValue` 已被 `clear()`。

## 軸線摘要

- Standards：6 項發現（全為 `minor` 改善建議／流程註記，無 `blocker`／`major`；最需注意為 `cli.py:386-459` 重複解析與 `team/AGENTS.md:36` 閘門 3 原話補記）。
- Spec：2 項 `minor` 發現（無 `blocker`／`major`；最需注意為 `cli.py:398-441` 環境變數超範圍錯誤訊息仍印 CLI 旗標名）。

## 審查意見清單

| # | 等級（blocker/major/minor） | 檔:行 | 問題 | 驗證法 | 處理（被審者填：採納／不採納＋理由） |
| --- | --- | --- | --- | --- | --- |
| 1 | minor | `src/vghtpe_booking/cli.py:398-400,414-416,433-441` | `VGHTPE_PREWARM_SECONDS`、`VGHTPE_OPEN_RETRY_ATTEMPTS`、`VGHTPE_OPEN_RETRY_INTERVAL` 來自 env/`.env` 且超出有效範圍時，錯誤訊息印出 `--prewarm-seconds` 等 CLI 旗標名而非環境變數名；同時 `:386-459` 5 段 `CLI > env > default` 邏輯重複。 | 執行 `main(env={"VGHTPE_PREWARM_SECONDS": "-1"})` 觀察輸出訊息；抽出共用解析 helper 依來源標籤回報。 | **採納**：已於 `src/vghtpe_booking/cli.py` 抽出共用 `_resolve_param` helper 追蹤參數來源標籤，當超範圍值來自 env／`.env` 時改回報對應 `VGHTPE_*` 變數名稱，並於 `tests/test_env_config.py` 補齊斷言。 |
| 2 | minor | `src/vghtpe_booking/cli.py:155-167` | `env_session is not None` 與 `else` 分支重複呼叫 `compute_schedule` 與 `raise EnvScheduleError`。 | 檢視 `cli.py:155-167`，改用 `target_session = env_session if env_session is not None else SessionPeriod.ANY` 後重跑 `pytest tests/test_env_config.py`。 | **採納**：已於 `src/vghtpe_booking/cli.py` 簡化為單一 `target_session = env_session if env_session is not None else SessionPeriod.ANY` 與單次 `compute_schedule` 呼叫。 |
| 3 | minor | `src/vghtpe_booking/cli.py:382,539,608-610` | `_validate_cli_args` 回傳四元組 `(config, prewarm_seconds, open_retry_attempts, open_retry_interval)`，可考慮改以小型 frozen dataclass 承載以減少位置參數錯位風險。 | 檢視 `_validate_cli_args` 與 `main` 呼叫點並跑 `mypy`。 | **採納**：已新增 `@dataclass(frozen=True) class _RuntimeSettings` 封裝四項設定並更新 `_validate_cli_args` 與 `main` 呼叫點，通過 `mypy` strict 檢查。 |
| 4 | minor | `src/vghtpe_booking/vghtpe_config.py:23-100` | 通用 `.env` 語法解析與權限檢查放在以 VGHTPE 端點／selector 為主的 `vghtpe_config.py`；目前尚屬精簡，若後續擴增可再拆獨立模組。 | 檢視 `vghtpe_config.py:23-100` 與模組職責說明。 | **不採納**：目前 parser 與權限檢查僅約 75 行且零外部依賴，維持於 `vghtpe_config.py` 可保持模組精簡，亦不觸發 `tests/test_qa_m3_acceptance.py:354`（`len(py_files) == 13`）模組數量限制；待日後規格擴張時再獨立拆檔。 |
| 5 | minor | `tests/test_env_config.py:286-301,395,525-543` | `_StubClient`/`_CapturedClient` 與 `tests/test_cli.py:320-340` 重複定義；另建議補相對路徑 `--env-file` 與 `EnvValidationError` 清除 `SecretValue` 之測試。 | 檢查測試覆蓋並執行 `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -p no:cacheprovider tests/test_env_config.py`。 | **採納**：已在 `tests/test_env_config.py` 抽出共用 `_NoopClient` 消除檔案內重複 stub（並維持 `test_cli.py` 獨立不跨檔耦合），且補齊相對路徑 `--env-file`（`sub/rel.env`）與 `EnvValidationError` 觸發時 `SecretValue.is_cleared is True` 測試。 |
| 6 | minor | `README.md:10,48-63,69,86-87`、`docs/adr/0001-captcha-assist-human-submit.md:3,49` | 內容與實作完全一致且已獲閘門 1 `brief.md:7,32` 核准，惟依 `team/AGENTS.md:36` 建議由 `team-lead` 於案卷補記閘門 3「核准修改 README.md」原話。 | 檢視 `brief.md:7,32` 與 `team/AGENTS.md:36`；內容無須更動。 | **知悉（交由 `team-lead` 處理）**：屬流程紀錄補記，`README.md` 與 ADR 內容維持不變，由 `team-lead` 依規範於案卷補記閘門 3 核准原話。 |
