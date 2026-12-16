status: draft

# QA 驗收與回歸測試報告 — 人類易讀排程倒數與注音／Kitty CSI-u `Ctrl+C` 快速中斷

- **案卷**：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/brief.md`
- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261215-011-qa-countdown-and-ctrlc.md`
- **執行角色**：`qa`
- **執行時間**：2026-12-15
- **驗收結論**：**PASS**（兩案所有可證偽子問題、`src/vghtpe_booking/*.py` 維持 13 支檔案、`ruff`、`mypy` 與完整 `pytest` 共 `465 passed` 全數通過；未執行任何 `git commit`、`git push` 或 `gh pr create`）。

---

## 1. 獨立執行結果總覽

| 檢查項目 | 執行環境 | 命令 | 實測結果 | 證據／Log |
| --- | --- | --- | --- | --- |
| 模組數量合規檢查 | 標準沙盒 | `ls -1 src/vghtpe_booking/*.py \| wc -l` | `13`（符合 `test_qa_m3_acceptance.py:354`） | 獨立實測輸出 |
| Ruff Lint | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests` | `All checks passed!`（exit 0） | 獨立實測輸出 |
| Mypy Strict | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run mypy` | `Success: no issues found in 13 source files`（exit 0） | 獨立實測輸出 |
| 焦點單元／PTY 整合測試 | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v tests/test_console.py tests/test_orchestrator.py tests/test_cli.py` | `61 passed in 0.16s`（exit 0） | 獨立實測輸出 |
| M3 合規與入口子測試 | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v tests/test_qa_m3_acceptance.py -k "goal1 or subprocess_rejects or final_compliance"` | `7 passed, 2 deselected in 0.70s`（exit 0） | 獨立實測輸出 |
| 實測倒數／PTY 跨 chunk／SIGINT／異常還原驗證 | 標準沙盒 | `UV_CACHE_DIR=/tmp/uv-cache uv run python -c ...` | `COUNTDOWN_5297: 1 小時 28 分 17 秒 \| [排程倒數] 距離開放掛號尚餘 1 小時 28 分 17 秒...`；`PTY_SPLIT_CHUNK_WAKE: ok=True elapsed=0.030s termios_restored=True`；`SIGINT_AND_EXC_TERMIOS_VERIFIED: OK` | 獨立實測輸出 |
| 全套 Pytest（含迴環／Playwright E2E） | 允許迴環連線環境 | `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v` | **`465 passed in 139.94s (0:02:19)`**（exit 0） | `team/cockpit/questions/20261215-ctrl-c-interrupt/work/qa-test.log` |

---

## 2. 需求規格逐項驗收

### 案卷 A：`20261215-countdown-format`（人類易讀排程倒數）

| 子問題／驗收項目 | 驗證方式與實測輸出 | 結果 | Provenance |
| --- | --- | --- | --- |
| Q1：`format_duration_zh` 時間拆解正確性與邊界夾限 | 參數化測試覆蓋 `-5`（`0 秒`）、`0`（`0 秒`）、`45`（`45 秒`）、`60`（`1 分 0 秒`）、`5297`（`1 小時 28 分 17 秒`）、`5267`（`1 小時 27 分 47 秒`）、`90061`（`1 天 1 小時 1 分 1 秒`）、`5297.9`（`1 小時 28 分 17 秒`）全數通過；獨立 Python 實測確認 `format_duration_zh(5297) == "1 小時 28 分 17 秒"` | PASS | `src/vghtpe_booking/console.py:137-149`、`tests/test_console.py:158-179` |
| Q2：`notify_wait_tick` 終端倒數輸出與既有測試相容 | `notify_wait_tick(5297)` 實測輸出 `[排程倒數] 距離開放掛號尚餘 1 小時 28 分 17 秒...`；`test_orchestrator.py`（13 passed）、`test_e2e_cli.py`（3 passed）與全套 465 項回歸無退化 | PASS | `src/vghtpe_booking/console.py:152-154`、`tests/test_e2e_cli.py:100`、`tests/test_orchestrator.py:136` |

### 案卷 B：`20261215-ctrl-c-interrupt`（注音／Kitty CSI-u `Ctrl+C` 快速中斷與訊號接線）

| 子問題／驗收項目 | 驗證方式與實測輸出 | 結果 | Provenance |
| --- | --- | --- | --- |
| Q1：`is_interrupt_key_sequence` CSI-u 序列偵測準確性 | 10 組參數化測試驗證正例 `b"\x03"`、`b"\x1b[12559;5u"`、`b"\x1b[12559::99;5u"`、`b"\x1b[99;5u"`、`b"\x1b[67;6u"`、`b"abc\x1b[12559;5u"` 全數 `True`；負例 `b"c"`、`b"\x1b[99;3u"`（Alt+c）、`b"\x1b[97;5u"`（Ctrl+a）、`b"\x1b[12559;1u"`（無修飾注音 `ㄏ`）全數 `False` | PASS | `src/vghtpe_booking/console.py:23-25,191-205`、`tests/test_console.py:182-198` |
| Q2：`tty_interrupt_watcher` 真實 PTY 即時喚醒、`termios` 還原與協調器整合 | `pty.openpty()` 寫入 `b"\x1b[12559;5u"` 於 `< 0.5s` 喚醒 `stop_event`；獨立測試跨 read chunk 寫入 `b"\x1b[1255"` + `b"9;5u"` 於 `0.030s` 喚醒且完整還原 `termios`；`test_orchestrator_pty_bopomofo_kitty_ctrl_c_aborts_wait_quickly` 驗證在 `< 0.8s` 內中斷 `BookingScheduler.wait_for_window()` 回傳 `ABORTED`（exit 130）、清除 `request.credentials` 且還原 `termios`；另獨立驗證 `KeyboardInterrupt` 離開 `with tty_interrupt_watcher(...)` 仍正確還原 `termios`，且非 TTY／停用為 no-op；`with tty_interrupt_watcher(...)` 於 `_handle_post_booking_cancel` 前離開不干擾後續 `input()` | PASS | `src/vghtpe_booking/console.py:208-275`、`src/vghtpe_booking/orchestrator.py:283-328`、`tests/test_console.py:201-233`、`tests/test_orchestrator.py:508-566` |
| Q2 延伸：`cli.main()` 統一 `stop_event` 與 `SIGINT`/`SIGTERM` 接線 | `effective_stop_event` 一致傳入 `BookingScheduler`、`_make_default_client` 與 `BookingOrchestrator`；`test_main_wires_shared_stop_event_and_restores_signal_handlers` 驗證 `SIGTERM` 設 `stop_event`、回傳 `130` 並還原原訊號處理函式；獨立實測驗證 `_install_signal_handlers` 觸發 `SIGINT` 時設 `stop_event`、拋 `KeyboardInterrupt` 且還原 `SIGINT`/`SIGTERM` 原 handler | PASS | `src/vghtpe_booking/cli.py:546-571,596-672`、`tests/test_cli.py:384-440` |
| Q3：合規與回歸（13 支 `.py` 檔與全套測試） | `src/vghtpe_booking/*.py` 確認維持 13 支（無新增檔案）；`test_qa_m3_acceptance.py` 9 項全數通過；`ruff`、`mypy` 與全套 `pytest -v` **465 passed** | PASS | `tests/test_qa_m3_acceptance.py:343-356`、`work/qa-test.log` |

> 備註（來自 `review.md` 之 `minor` 觀察）：`console.py:262` 先執行 `(buf + chunk)[-64:]` 再檢查、以及 `console.py:268` `watcher.start()` 與 `cli.py:563` `signal.signal` 在 `try:` 前僅屬極端系統錯誤防禦細節（`minor`），不影響本次規格驗收與所有正常／中斷路徑。

---

## 3. 回歸測試分類明細（465 項全數通過）

- **單元與模組測試（245 項）**：
  - `tests/test_console.py`：26 passed（含 `format_duration_zh`／`notify_wait_tick` 8 項、CSI-u 10 項、no-op 1 項、PTY 即時喚醒＋`termios` 還原 1 項）
  - `tests/test_orchestrator.py`：13 passed（含 PTY 注音 `Ctrl+C` 快速中斷等待與清除個資 1 項）
  - `tests/test_cli.py`：22 passed（含共用 `stop_event` 接線與 `SIGINT`/`SIGTERM` 還原 1 項）
  - `tests/test_browser.py`：16 passed
  - `tests/test_parser.py`：29 passed
  - `tests/test_env_config.py`：28 passed
  - `tests/test_config_and_main.py`：3 passed
  - `tests/test_e2e_cli.py`：3 passed
  - `tests/test_fake_server.py`：1 passed
  - `tests/test_models.py`：4 passed
  - `tests/test_scheduler.py`：19 passed
  - `tests/test_security.py`：7 passed
  - `tests/test_validation.py`：74 passed
- **Captcha-Assist 整合與瀏覽器測試（173 項）**：
  - `tests/test_captcha_assist.py`：107 passed
  - `tests/test_captcha_assist_browser.py`：66 passed
- **M1–M3 驗收與合規測試（47 項）**：
  - `tests/test_qa_m1_acceptance.py`：32 passed
  - `tests/test_qa_m2_acceptance.py`：6 passed
  - `tests/test_qa_m3_acceptance.py`：9 passed（含 `src/vghtpe_booking/*.py` 檔案數 `== 13` 合規檢查）

---

## 4. 重跑命令

```bash
ls -1 src/vghtpe_booking/*.py | wc -l
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v tests/test_console.py tests/test_orchestrator.py tests/test_cli.py
# 註：含 FakeVghtpeServer / FakeGeminiServer (127.0.0.1) 與 Playwright 測試須於允許迴環連線環境執行
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v
```
