status: draft

# 證據表

| # | 結論 | 證據 | provenance | 信心（高／中／低） |
| --- | --- | --- | --- | --- |
| 1 | 內建輕量 `.env` parser 支援註解、空行、`export ` 前綴、單雙引號、行內 `#` 註解、空值與 UTF-8 BOM，無新增外部 runtime 依賴 | `parse_dotenv` 與 `load_dotenv_file` 實作於 config 模組，`pyproject.toml` dependencies 未增改；28 項新測試全數通過 | `src/vghtpe_booking/vghtpe_config.py:23-98`、`tests/test_env_config.py:50-100` | 高 |
| 2 | 嚴格遵守 `CLI 旗標 > os.environ > .env > 程式預設值` 優先序，支援互斥旗標 `--env-file`（含絕對／相對路徑，缺檔 fail-fast exit 2）與 `--no-env`，並依來源標籤回報錯誤 | `_build_arg_parser` 設互斥群組與 `default=None`；`_load_effective_env` 合併 `{**dotenv_values, **os_env}`；`_resolve_param` 與 `_RuntimeSettings` 統一解析與驗證（`VGHTPE_*` 超範圍時回報變數名），`GEMINI_API_KEY` 經 `env=effective_env` 傳入 `GeminiCaptchaRecognizer` | `src/vghtpe_booking/cli.py:263-541`、`tests/test_env_config.py:283-481`、`tests/test_env_config.py:556-604` | 高 |
| 3 | 7 個掛號欄位支援部分／全部預填並區分 `VGHTPE_WEB_PASSWORD` 未定義（問）與空值 `=`（不問、無密碼）；不合法值與環境日期排程失敗皆 fail-fast 退出（exit 2 / 1）且清除已建立秘密 | `prompt_booking_request` 先驗證所有 env 欄位（`EnvValidationError` / `EnvScheduleError`）與單一 `target_session` 排程檢查再對缺漏欄位互動提問；錯誤訊息僅提變數名，例外路徑立即清除已建立的 `SecretValue` / `BirthDate` | `src/vghtpe_booking/cli.py:68-261`、`src/vghtpe_booking/cli.py:576-590`、`tests/test_env_config.py:103-233`、`tests/test_env_config.py:484-553` | 高 |
| 4 | 讀取 `.env` 若權限過寬（`mode & 0o077 != 0`）印出 `chmod 600` 警告；帶入後印出遮罩摘要（身分證／生日／密碼遮罩，科別／日期／醫師／午別明文）且不暫停等 Enter，啟動提示語區分記憶體清除與使用者保管 `.env` | `load_dotenv_file` 檢查 `stat.S_IMODE(file_stat.st_mode) & 0o077`；`format_booking_summary` / `notify_booking_summary` 固定輸出 `***` / `已設定（***）` / `未設定（無密碼）`；`main` 印出更新後啟動提示語並於 `request.register_secrets(registry)` 後輸出摘要 | `src/vghtpe_booking/vghtpe_config.py:88-91`、`src/vghtpe_booking/console.py:41-61`、`src/vghtpe_booking/cli.py:570-594`、`tests/test_env_config.py:86-100`、`tests/test_env_config.py:236-280` | 高 |
| 5 | `.env.example`（僅註解與空鍵）、`.gitignore` 例外（`!.env.example`）、`README.md` 與 ADR 0001 修訂註記已更新，且已逐條回覆 `review.md` 6 項審查意見（採納並修正 #1、#2、#3、#5，#4 說明維持精簡理由，#6 交 `team-lead` 補記閘門 3） | `.env.example`、`.gitignore`、`README.md`、`docs/adr/0001-captcha-assist-human-submit.md` 與 `review.md` 處理欄完成更新；`tests/test_cli.py` 維持局部隔離 fixture；`tests/test_env_config.py` 共用 `_NoopClient` 消除重複 stub | `.env.example:1-58`、`.gitignore:25`、`README.md:10,49-71,88-89`、`docs/adr/0001-captcha-assist-human-submit.md:3,49`、`tests/test_cli.py:12-34`、`tests/test_env_config.py:28-48`、`team/cockpit/questions/20261211-env-config/work/review.md:63-70` | 高 |
| 6 | 審查修正後全部單元／整合／E2E 測試、`ruff` 與 `mypy` 全數通過 | `ruff check src tests`：`All checks passed!`；`mypy`：`Success: no issues found in 13 source files`；`pytest -v`（於允許 `127.0.0.1` 迴環連線之本機環境重跑）：`428 passed in 142.80s`（含原 400 項與新增 28 項） | `team/cockpit/questions/20261211-env-config/work/test.log` | 高 |

## 變更檔案摘要（`git diff --stat` + 未追蹤檔）

- 已追蹤修改（7 檔）：`.gitignore`、`README.md`、`docs/adr/0001-captcha-assist-human-submit.md`、`src/vghtpe_booking/cli.py`、`src/vghtpe_booking/console.py`、`src/vghtpe_booking/vghtpe_config.py`、`tests/test_cli.py`（`7 files changed, 502 insertions(+), 88 deletions(-)`）
- 新增檔案：`.env.example`、`tests/test_env_config.py`

## 沙盒與允許環境註記

- 審查修正後已先於標準沙盒通過 `ruff check src tests`、`mypy` 及純本機無網路測試（`tests/test_env_config.py`、`tests/test_cli.py` 共 49 項）。
- 沙盒內執行 `pytest -x -q` 仍於首個本地 `127.0.0.1` 連線測試回報 `net::ERR_ACCESS_DENIED`，故依作業規範於允許迴環連線環境重跑完整 `uv run pytest -v`，結果 `428 passed in 142.80s`，完整輸出紀錄於 `work/test.log`。

## 重跑命令

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v
```
