status: draft

# qa worklog — 20261211-env-config

## 學到什麼
- **`.env` 自動設定與既有回歸的獨立分層驗收**：於不讀取也不觸碰 repo 根目錄 `.env` 的前提下，先在標準沙盒完成 `uv run ruff check src tests`（`All checks passed!`）、`uv run mypy`（`Success: no issues found in 13 source files`）、225 項純本機測試（`1.48s`）與 `/tmp` 隔離工作目錄的 `vghtpe-booking` 子行程冒煙測試（`--help`、`--dry-run`、`--env-file`、`--no-env` 互斥、無效 `.env` fail-fast 與 `0644` `chmod 600` 警告）；再於允許 `127.0.0.1` 迴環連線環境實跑全套 `uv run pytest -v`，確認 428 項（含 `test_env_config.py` 28 項、M1–M3 驗收 47 項與 `captcha-assist` 173 項）在 `143.68s` 全數通過並留存於 `work/qa-test.log`。
- **以 `--collect-only -q` 精確核對各檔案例數**：`pyproject.toml` 設定了 `addopts = "-ra -q"`，實跑輸出以點號呈現；搭配 `uv run pytest --collect-only -q` 列出 18 個測試檔的精確數量（合計 428 項），可避免於 `qa-report.md` 統計分類時產生加減誤差。

## 踩到什麼坑
- **沙盒內直接跑全套 `pytest` 會在迴環失敗處久等**：在標準沙盒直接執行 `uv run pytest -v` 時，`tests/test_browser.py` 與 `tests/test_captcha_assist.py` 遇 `127.0.0.1` 阻擋（`PermissionError: [Errno 1] Operation not permitted`）後仍繼續跑大量瀏覽器／重試測試，耗時較久；改以 `tests/test_fake_server.py -x` 秒速確認沙盒迴環限制後，將無網路 225 項於沙盒跑完、全套 428 項移至允許迴環環境單次跑完，大幅節省等待時間。
- **子行程 CLI 冒煙測試須清掉宿主 `VGHTPE_*`／`GEMINI_*` 並隔離 `cwd`**：驗證打包入口 `vghtpe-booking` 時，若不先移除環境中的 `VGHTPE_*`／`GEMINI_*` 與切到暫存 `/tmp` 目錄，容易受當前目錄或宿主環境變數干擾；明確過濾後即可穩定驗證零互動 `--dry-run` 與安全錯誤輸出。
- 臨時崗轉記：無

## 建議改哪條手冊（只寫建議，改前先給老闆看）
- `team/roles/qa/AGENTS.md:6-7`（`## 職責` 第 3–4 點）：現在寫什麼「遇本地 `127.0.0.1` 測試伺服器整合／E2E 測試遭沙盒阻擋時，依最小化原則申請於允許迴環連線環境重跑並留存完整 log；記錄至案卷 `work/qa-report.md`（並更新 `evidence.md` / `report.md` 的測試驗收小節）」→ 建議改成「補充一條：遇需 `127.0.0.1` 迴環之全套回歸，可先以單一迴環測試（如 `tests/test_fake_server.py -x`）確認沙盒限制再切往允許迴環環境執行全套，避免沙盒內無謂等待；並註明 `qa` 階段若 `report.md` 尚未建立（待閘門 2 後才產出），僅產出 `work/qa-report.md` 與 log 即可，無須更動 `evidence.md`」，理由：本次全套 `pytest` 在沙盒內因迴環重試耗時不必要等待，且依 `team/AGENTS.md` 流程，`qa` 執行於 `report.md` 建立之前，寫明可減少手冊與實際流程落差。
