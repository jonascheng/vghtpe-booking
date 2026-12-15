status: draft

# QA 驗收與回歸測試報告 — `.env` 自動設定與帶入

- **案卷**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/brief.md`
- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261211-004-qa-env-config.md`
- **執行角色**：`qa`
- **執行時間**：2026-12-11
- **驗收結論**：**PASS**（靜態檢查、型別檢查、單元／整合／E2E／合規回歸測試共 `428 passed` 與獨立 CLI 子行程冒煙測試全數通過；未讀取或修改 repo 根目錄 `.env`）。

---

## 1. 獨立執行結果總覽

| 檢查項目 | 執行環境 | 命令 | 實測結果 | 證據／Log |
| --- | --- | --- | --- | --- |
| Ruff Lint | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests` | `All checks passed!`（exit 0） | 獨立實測輸出 |
| Mypy Strict | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run mypy` | `Success: no issues found in 13 source files`（exit 0） | 獨立實測輸出 |
| 無網路單元／CLI 測試 | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v tests/test_env_config.py tests/test_cli.py ... tests/test_validation.py` | `225 passed in 1.48s`（exit 0） | 獨立實測輸出 |
| 沙盒迴環邊界驗證 | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v tests/test_fake_server.py -x` | 預期受阻：`PermissionError: [Errno 1] Operation not permitted`（`127.0.0.1`） | 確認沙盒阻擋本機迴環 |
| 全套 Pytest（含迴環／Playwright E2E） | 允許迴環連線環境 | `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v` | **`428 passed in 143.68s (0:02:23)`**（exit 0） | `team/cockpit/questions/20261211-env-config/work/qa-test.log` |
| 打包 CLI 子行程獨立冒煙測試 | 標準沙盒（隔離 `/tmp` 目錄） | `uv run --project ... --no-sync vghtpe-booking`（`--help` / `--dry-run` / `--env-file` / `--no-env` / 無效 `.env`） | 全數通過（`EXIT: 0` / `2` 符合預期，無個資洩漏） | 獨立子行程實測輸出 |

> 註：`pyproject.toml` 顯示 `addopts = "-ra -q"` 與無新增外部 runtime 依賴（僅 `beautifulsoup4>=4.15.0`、`playwright>=1.65.3`，見 `pyproject.toml:6-9`）。執行 `tests/test_captcha_assist.py` 期間 fake server 有印出一筆連線中斷雜訊 `Exception occurred during processing of request from ('127.0.0.1', 56087)`，屬既有的錯誤／斷線情境測試觸發，該檔全部 107 項皆通過。

---

## 2. 需求規格逐項驗收（對照 `brief.md` 子問題 Q1–Q3）

### Q1：載入、語法解析與優先序（`CLI > os.environ > .env > default`）

| 驗收項目 | 驗證方式與覆蓋細節 | 結果 | Provenance |
| --- | --- | --- | --- |
| 輕量 `.env` 解析（零外部依賴） | 支援 UTF-8 BOM、空行、整行與縮排 `#` 註解、行內 `#` 註解（引號內 `#` 保留）、`export ` 前綴、單／雙引號與雙引號跳脫（`\n`, `\"`, `\\`）、空值 `KEY=` | PASS | `src/vghtpe_booking/vghtpe_config.py:27-78`、`tests/test_env_config.py:50-73` |
| 嚴格優先序 `CLI > os.environ > .env > default` | `.env` 設 6 個掛號欄、3 個執行參數與 `GEMINI_MODEL`；`os.environ` 覆蓋醫師／URL／`GEMINI_MODEL`；CLI 旗標覆蓋 URL（包含與預設值相同之實院 URL 搭配 `--headless` 觸發安全阻擋 exit 2）與 `--browser-channel` | PASS | `src/vghtpe_booking/cli.py:368,388-482`、`tests/test_env_config.py:283-345,435-465` |
| 支援的執行參數與 Gemini 設定 | 涵蓋 `VGHTPE_PREWARM_SECONDS`、`VGHTPE_BROWSER_CHANNEL`、`VGHTPE_BASE_URL`、`VGHTPE_OPEN_RETRY_ATTEMPTS`、`VGHTPE_OPEN_RETRY_INTERVAL`、`GEMINI_MODEL` 與 `GEMINI_API_KEY`（經 `effective_env` 傳入 `GeminiCaptchaRecognizer`） | PASS | `src/vghtpe_booking/cli.py:419-490,527-532,624`、`tests/test_env_config.py:294-342,556-602` |
| `--env-file` 與 `--no-env` 互斥與缺檔處理 | `--no-env` 忽略 `./.env`；`--env-file` 支援絕對與相對路徑（`sub/rel.env`）；`--env-file` 缺檔 fail-fast exit 2；兩者並用 `SystemExit(2)`；獨立子行程 `vghtpe-booking --help`／`--env-file`／`--no-env` 驗證通過 | PASS | `src/vghtpe_booking/cli.py:317-368`、`tests/test_env_config.py:347-432`、獨立子行程實測 |
| `--headless` 與 `--dry-run` 限 CLI 旗標 | 檢視 `_build_arg_parser` 與 `_validate_cli_args`，兩者僅從 `argparse` 讀取，不讀取環境變數 | PASS | `src/vghtpe_booking/cli.py:290-316,488,599` |

### Q2：部分／全部預填與空密碼語意

| 驗收項目 | 驗證方式與覆蓋細節 | 結果 | Provenance |
| --- | --- | --- | --- |
| 全部預填（7 欄）＋ `VGHTPE_WEB_PASSWORD=` 跳過全部提問 | `input_fn` 與 `secret_input_fn` 設為拋出 `AssertionError` 仍成功建立 `BookingRequest`，`web_password is None`，且不額外暫停等 Enter（含隔離 `/tmp/.env` 子行程 `--dry-run` 實測 exit 0） | PASS | `src/vghtpe_booking/cli.py:129-240`、`tests/test_env_config.py:103-132,236-280`、獨立子行程實測 |
| 部分預填僅詢問缺漏欄位 | 預填身分證／生日／科別／午別並省略日期／醫師／密碼時，精確僅提示 3 次（`len(prompted_messages) == 3`） | PASS | `src/vghtpe_booking/cli.py:162-240`、`tests/test_env_config.py:135-170` |
| `VGHTPE_WEB_PASSWORD` 未定義 vs `=` 語意區分 | `env_pwd_defined = "VGHTPE_WEB_PASSWORD" in source`：未定義時呼叫 `secret_input_fn` 詢問；有寫 `VGHTPE_WEB_PASSWORD=` 則跳過詢問並視為無密碼 | PASS | `src/vghtpe_booking/cli.py:143-154,231-239`、`tests/test_env_config.py:103-170` |

### Q3：Fail-fast 與敏感個資安全

| 驗收項目 | 驗證方式與覆蓋細節 | 結果 | Provenance |
| --- | --- | --- | --- |
| 格式錯誤／超範圍／排程失敗之 Fail-fast | 5 種不合法掛號欄（身分證／生日／日期／午別／短密碼）、11 種無效執行參數或排程檢查失敗皆直接報錯退出（exit 2 / 1），不退回 `input()`（含子行程實測） | PASS | `src/vghtpe_booking/cli.py:76-87,146-160,400-493,583-588`、`tests/test_env_config.py:173-233,468-523` |
| 錯誤訊息／輸出不洩漏敏感值 | `.env` 語法錯、掛號欄驗證錯、`GEMINI_API_KEY` 與遮罩摘要皆只提欄位／變數名，不含原始身分證／生日／密碼／API key；`EnvValidationError` 例外路徑立即呼叫已建 `SecretValue.clear()` | PASS | `src/vghtpe_booking/vghtpe_config.py:41,45,67,71`、`src/vghtpe_booking/cli.py:87,150-152,253-260,645-646`、`tests/test_env_config.py:75-84,208-210,279-280,526-553,602` |
| POSIX 權限過寬警告（`chmod 600`） | `mode & 0o077 != 0`（如 `0o644`）輸出 `[安全警告]` 建議 `chmod 600 <path>`；`0o600` 靜默無警告；子行程實測亦同步驗證 | PASS | `src/vghtpe_booking/vghtpe_config.py:88-93`、`tests/test_env_config.py:86-100,272-273`、獨立子行程實測 |
| 遮罩摘要與啟動安全提示語 | `format_booking_summary` 遮罩身分證／生日／密碼、明文顯示科別／日期／醫師／午別且不暫停；啟動語明確區分「記憶體敏感資料結束即清除」與「本機 `.env` 設定檔由使用者自行保管」 | PASS | `src/vghtpe_booking/console.py:41-61`、`src/vghtpe_booking/cli.py:569-572,592`、`tests/test_env_config.py:274-280` |
| 範本與文件邊界一致性 | `.env.example` 僅含註解與空鍵；`.gitignore` 以 `!.env.example` 保留範本同時排除 `*.env` / `.env.*`；`README.md` 與 `docs/adr/0001-captcha-assist-human-submit.md` 與實作一致 | PASS | `.env.example:1-57`、`.gitignore:23-25`、`README.md:10,48-87`、`docs/adr/0001-captcha-assist-human-submit.md:3,49` |

---

## 3. 回歸測試分類明細（428 項全數通過）

- **單元與模組測試（207 項）**：
  - `tests/test_env_config.py`：28 passed（`.env` 解析、權限警告、預填／空密碼、優先序、fail-fast、secret clear、Gemini key/model 傳遞）
  - `tests/test_cli.py`：21 passed（含 `tmp_path` + `delenv` 環境隔離）
  - `tests/test_config_and_main.py`：3 passed
  - `tests/test_console.py`：6 passed
  - `tests/test_models.py`：4 passed
  - `tests/test_orchestrator.py`：12 passed
  - `tests/test_parser.py`：19 passed
  - `tests/test_scheduler.py`：19 passed
  - `tests/test_security.py`：7 passed
  - `tests/test_validation.py`：74 passed
  - `tests/test_browser.py`：11 passed（本地 Playwright／FakeServer 整合）
  - `tests/test_e2e_cli.py`：3 passed
- **既有 Captcha-Assist 整合與瀏覽器測試（173 項）**：
  - `tests/test_captcha_assist.py`：107 passed
  - `tests/test_captcha_assist_browser.py`：66 passed
- **M1–M3 驗收與合規測試（47 項）＋ FakeServer 契約測試（1 項）**：
  - `tests/test_fake_server.py`：1 passed
  - `tests/test_qa_m1_acceptance.py`：32 passed
  - `tests/test_qa_m2_acceptance.py`：6 passed
  - `tests/test_qa_m3_acceptance.py`：9 passed（含打包入口、`--headless`/retry 安全防護、ARC／民國日期／第 2 頁門診 E2E 與 `src/` 合規檢查 `len(py_files) == 13`）

---

## 4. 重跑命令

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
# 註：含 FakeVghtpeServer / FakeGeminiServer (127.0.0.1) 與 Playwright 測試須於允許迴環連線環境執行
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v
```
