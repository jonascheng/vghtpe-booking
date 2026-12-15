status: draft

# 任務卡 20261215-009-coder-ctrl-c-interrupt

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/brief.md
- 目標：修復注音輸入法／Kitty CSI-u 終端（`\x1b[12559;5u`）下 `Ctrl+C` 無法快速中斷排程問題，並統一 `cli.main()` 的 `stop_event` 與 `SIGINT`/`SIGTERM` 接線，通過 TDD 與全套驗證。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/orchestrator.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/scheduler.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_orchestrator.py`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **嚴禁在 `src/vghtpe_booking/` 下新增任何 `.py` 檔案**（`tests/test_qa_m3_acceptance.py` 強制檢查 `len(py_files) == 13`）。請將新輔助函式寫入 `src/vghtpe_booking/console.py`。
  - 依 `brief.md` 規格實作：
    1. `console.py`：`is_interrupt_key_sequence(data: bytes) -> bool`（偵測 `b"\x03"` 與 Kitty CSI-u `rb"\x1b\[(\d+)(?::\d*)?(?::(\d+))?;(\d+)(?::\d+)?u"`：Ctrl 位元 `mod >= 1 and ((mod - 1) & 4) != 0` 且 `((mod - 1) & ~5) == 0`，鍵碼 `in (67, 99, 12559)` 或基準鍵 `in (67, 99)`）與 `tty_interrupt_watcher(stop_event: threading.Event, *, enabled: bool = True, stream: Any = None, poll_interval: float = 0.05) -> Iterator[None]`（非 TTY／非 POSIX／無 `termios` 時為 no-op；真實 TTY 切 `tty.setcbreak(fd)`，背景 daemon thread 用 `select.select` + `os.read(fd, 64)` 累積至多 64 bytes 滾動緩衝偵測中斷並設 `stop_event.set()`；`finally` 停執行緒 `join(timeout=0.3)` 並還原 `termios.tcsetattr(fd, termios.TCSADRAIN, old_attrs)`）。
    2. `orchestrator.py`：在 `run()` 將 `self._wait_and_prewarm(plan)` 與 `self._book_with_retry(request)` 包在 `with tty_interrupt_watcher(self._stop_event, enabled=self._input_fn is input):` 內，且在 `_handle_post_booking_cancel(...)` 之前離開 `with` 區塊。
    3. `cli.py`：在 `main()` 建立 `effective_stop_event = stop_event if stop_event is not None else threading.Event()` 並傳入 `BookingScheduler`、`_make_default_client` 與 `BookingOrchestrator`；於主執行緒安裝暫時 `SIGINT`（`effective_stop_event.set()` + `raise KeyboardInterrupt`）與 `SIGTERM`（`effective_stop_event.set()`）處理函式，於 `finally` 還原。
  - **TDD 測試**（寫於 `tests/test_console.py` 與 `tests/test_orchestrator.py`）：
    - 測試 `is_interrupt_key_sequence` 全部正例與負例（`b"\x03"`、`b"\x1b[12559;5u"`、`b"\x1b[12559::99;5u"`、`b"\x1b[99;5u"`、`b"\x1b[67;6u"`、`b"abc\x1b[12559;5u"`；負例 `b"c"`、`b"\x1b[99;3u"`、`b"\x1b[97;5u"`、`b"\x1b[12559;1u"`）。
    - 用真實 `pty.openpty()`（POSIX）驗證 `tty_interrupt_watcher` 收到 `b"\x1b[12559;5u"` 時於 `< 0.5s` 內設 `stop_event`、還原 `termios` 屬性，並整合驗證 `BookingScheduler.wait_for_window()` 立即回傳 `WaitOutcome.CANCELLED`。
  - 執行 `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests`、`UV_CACHE_DIR=/tmp/uv-cache uv run mypy` 與完整 `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v`（於允許 `127.0.0.1` 迴環環境），結果寫入 `evidence.md`。
  - **嚴禁執行 `git commit`、`git push` 或 `gh pr create`**。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/evidence.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/evidence.md」
