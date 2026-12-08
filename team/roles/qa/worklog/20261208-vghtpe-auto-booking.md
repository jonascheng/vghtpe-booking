status: draft

# qa worklog — 20261208-vghtpe-auto-booking

## 學到什麼
- **子行程 CLI 雙環境驗證（無 TTY 管線 + 真實 PTY）**：在 M1 QA 實測 `uv run --no-sync vghtpe-booking` 時，驗證出具備控制終端（PTY）時 `getpass.getpass()` 會透過 `/dev/tty` 正確關閉密碼回顯；脫離控制終端（`start_new_session=True`）時可測試純 stdin/stdout 管線互動、錯誤重試不回顯與工作目錄零寫檔（`tests/test_qa_m1_acceptance.py:55-227`）。
- **本地 `FakeVghtpeServer` + 真實 Chrome 閉環驗收**：M2 與 M3 結合 `127.0.0.1:0` `FakeVghtpeServer` 與本機 Google Chrome（`channel="chrome"`, `headless=True`），在不產生任何真實醫院流量的前提下完整實測了 Cloudflare 暫停、跨頁門診（`opdTimetable.do?page=2`）、額滿／停診不誤觸 CAPTCHA、錯誤驗證碼／重複掛號分類、多筆預約精準取消（含 JS `confirm` dialog）、`SLOT_NOT_FOUND` 重試與 CLI 參數安全邊界（`tests/test_qa_m2_acceptance.py`、`tests/test_qa_m3_acceptance.py`）。
- **三階段累計回歸驗證**：從 M1（151 passed）→ M2（191 passed）→ M3 最終全專案回歸（227 passed in 15.11s），搭配 `ruff check .` 與 `mypy src`（12 檔 `--strict` 零錯誤），並留存完整紀錄於 `work/qa-m1.log`、`work/qa-m2.log`、`work/qa-final.log`。

## 踩到什麼坑
- **沙盒快取與本機迴環連線限制**：沙盒預設封鎖 `~/.cache/uv`、專案快取寫入與 `127.0.0.1` TCP 迴環連線（`PermissionError: Operation not permitted` / `net::ERR_ACCESS_DENIED`）。單元與靜態檢查須透過 `UV_CACHE_DIR=/tmp/uv-cache`、`-o cache_dir=/tmp/pytest-cache`、`--cache-dir=/tmp/mypy-cache` 與 `--no-cache` 導向 `/tmp`；而 `FakeVghtpeServer` 與 Chrome 整合／E2E 測試須在允許本機迴環連線環境執行。
- **子行程呼叫 `getpass` 繼承 `/dev/tty` 造成管線卡死**：初次以 `subprocess.run(..., input=...)` 呼叫 `vghtpe-booking` 時，因程序仍繼承控制終端，`getpass.getpass()` 向 `/dev/tty` 讀取而逾時（`task-32`）；改為 `start_new_session=True`（無 TTY 管線測試）與 `pty.openpty()`（真實 TTY 密碼遮罩測試）後穩定通過。
- **Fixture 表單欄位範圍差異**：`tests/fixtures/opd_timetable_page2.html` 未含 `<input name="ppwd">`（僅 `qry_res_login.html` 設有 `ppwd`），測試時設定 `FakeVghtpeState.require_web_password_on_book` 導致掛號階段驗證失敗；改為驗證 `require_web_password` 於 `qryRes.do` 生效後全數通過。
- **臨時崗轉記**：無（`qa` 本次未調用 `scout`）。

## 建議改哪條手冊（只寫建議，改前先給老闆看）
- `team/roles/qa/AGENTS.md:1-35`：現在寫什麼「未載明沙盒快取路徑與本地迴環（`127.0.0.1`）整合測試環境處理方式」→ 建議改成「補充一條：沙盒內執行工具鏈時將快取導向 `/tmp`（如 `UV_CACHE_DIR=/tmp/uv-cache`），若遇本地 `127.0.0.1` 測試伺服器整合／E2E 測試遭沙盒阻擋，應依最小化原則申請於允許迴環連線環境執行並留存完整 log」，理由：本次 M2 與 M3 QA 皆需實跑本地 HTTP Server 與真實 Chrome，明載慣例可減少後續專案試錯成本。
