status: draft

# 證據表

| # | 結論 | 證據 | provenance | 信心（高／中／低） |
| --- | --- | --- | --- | --- |
| 1 | `is_interrupt_key_sequence` 準確偵測 `0x03` 與 Kitty CSI-u 中斷序列（含注音 `ㄏ` = `12559`、`C`/`c` 及 Ctrl／Ctrl+Shift 修飾位），並排除未修飾鍵、Alt+c 與其他按鍵 | 依規格實作 `_KITTY_CSI_U_RE`、`mod >= 1 and ((mod - 1) & 4) != 0 and ((mod - 1) & ~5) == 0` 與鍵碼／基準鍵檢查；10 組參數化測試（6 正例＋4 負例）全數通過 | `src/vghtpe_booking/console.py:21-23,191-206`、`tests/test_console.py:182-198` | 高 |
| 2 | `tty_interrupt_watcher` 於真實 POSIX `pty.openpty()` 切換 `tty.setcbreak`、背景以 `select.select` + `os.read(fd, 64)` 偵測 `\x1b[12559;5u` 並於 `< 0.5s` 內設 `stop_event`，離開 `with` 後正確 join 執行緒並還原 `termios` 屬性（非 TTY／停用為 no-op） | `test_tty_interrupt_watcher_noop_when_non_tty_or_disabled` 與 `test_tty_interrupt_watcher_pty_wakes_on_kitty_bopomofo_ctrl_c_and_restores_termios` 通過（含進入 `cbreak` 清除 `ICANON|ECHO` 與離開後還原 `iflag/oflag/cflag/ICANON|ECHO|ISIG/cc` 驗證） | `src/vghtpe_booking/console.py:209-277`、`tests/test_console.py:201-233` | 高 |
| 3 | `BookingOrchestrator.run()` 將 `_wait_and_prewarm` 與 `_book_with_retry` 包於 `tty_interrupt_watcher` 內並於 `_handle_post_booking_cancel` 前離開；真實 PTY 整合測試驗證注音 `Ctrl+C` 立即喚醒 `BookingScheduler.wait_for_window()` 回傳 `ABORTED`（exit 130）且清除個資 | `test_orchestrator_pty_bopomofo_kitty_ctrl_c_aborts_wait_quickly` 以 `pty.openpty()` 寫入 `\x1b[12559;5u` 於 `< 0.8s` 內完成中斷、清除 `request.credentials` 並還原 `termios` | `src/vghtpe_booking/orchestrator.py:283-325`、`tests/test_orchestrator.py:508-568` | 高 |
| 4 | `cli.main()` 建立共用 `effective_stop_event` 並接線至 `BookingScheduler`、`_make_default_client` 與 `BookingOrchestrator`，且於主執行緒安裝暫時 `SIGINT`/`SIGTERM` 處理函式並於 `finally` 還原 | `_install_signal_handlers` 與 `effective_stop_event` 實作完成；`test_main_wires_shared_stop_event_and_restores_signal_handlers` 驗證 `SIGTERM` 設定共用 `stop_event`、回傳 `130` 並還原原訊號處理函式 | `src/vghtpe_booking/cli.py:547-670`、`tests/test_cli.py:384-441` | 高 |
| 5 | `src/vghtpe_booking/` 維持 13 支 `.py` 檔，無違反合規檢查；`ruff`、`mypy` 與完整 `pytest`（465 項）全數通過 | `ls -1 src/vghtpe_booking/*.py \| wc -l` = `13`；`ruff check src tests`：`All checks passed!`；`mypy`：`Success: no issues found in 13 source files`；`pytest -v`（於允許 `127.0.0.1` 迴環連線環境重跑）：`465 passed in 141.35s` | `team/cockpit/questions/20261215-ctrl-c-interrupt/work/test.log` | 高 |

## 變更檔案摘要（本次案卷相關 `git diff --stat`）

- `src/vghtpe_booking/cli.py` | 44 ++++++++++++--
- `src/vghtpe_booking/console.py` | 116 ++++++++++++++++++++++++++++++++++++-（含前卡 `format_duration_zh` 累加）
- `src/vghtpe_booking/orchestrator.py` | 80 +++++++++++++------------
- `tests/test_cli.py` | 59 +++++++++++++++++++
- `tests/test_console.py` | 89 +++++++++++++++++++++++++++-（含前卡倒數測試累加）
- `tests/test_orchestrator.py` | 61 +++++++++++++++++++
- （合計 `6 files changed, 403 insertions(+), 46 deletions(-)`）

## 沙盒與允許環境註記

- `ruff check src tests`、`mypy`、PTY 單元／整合測試及 CLI 測試（`tests/test_console.py`、`tests/test_orchestrator.py`、`tests/test_cli.py` 共 61 項）皆先於標準沙盒通過。
- 沙盒內執行 `pytest -x -q` 於首個 `127.0.0.1` 迴環測試（`test_real_playwright_chrome_hitl_against_fake_vghtpe_server`）回報 `net::ERR_ACCESS_DENIED`，故依作業規範於允許迴環連線環境重跑完整 `uv run pytest -v`，結果 `465 passed in 141.35s`，完整輸出紀錄於 `work/test.log`。
- （註：於 macOS PTY 測試中觀察到 `termios.tcsetattr` 回復 `ICANON` 後核心偶發設起 `PENDIN` 位元 `0x20000000`，故於 `termios` 還原斷言明確比對 `iflag/oflag/cflag`、`ICANON|ECHO|ISIG` 與 `ispeed/ospeed/cc`。）

## 重跑命令

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
UV_CACHE_DIR=/tmp/uv-cache uv run pytest tests/test_console.py tests/test_orchestrator.py tests/test_cli.py -v
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v
```
