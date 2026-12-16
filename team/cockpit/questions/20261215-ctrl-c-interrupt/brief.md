status: draft

# 修復注音輸入法／Kitty CSI-u 終端下 `Ctrl+C` 無法中斷排程問題

- **提問者／原話**：老闆（Jonas）— 「追加一個bug修復，當我按下ctrl+c無法快速中斷程式 ```[排程倒數] 距離開放掛號尚餘 5147 秒...\n^[[12559;5u^[[12559;5u...```」
- **分支基準**：`feat/captcha-assist`
- **需求時間**：`2026-12-15T22:35:23+08:00`

## 根因分析（Provenance）
1. **注音輸入法＋Kitty 鍵盤協定未觸發 `SIGINT`**：`12559` 為 Unicode `U+310F`（注音 `ㄏ`，對應英文鍵 `C`）。在中文注音輸入法下於支援 Kitty CSI-u 協定的終端按 `Ctrl+C`，終端送出跳脫序列 `\x1b[12559;5u` 而非 ASCII `0x03`（ETX），因此 TTY 線路規程（line discipline）不會送出 `SIGINT`；原程式在等待排程期間又以標準規範模式（canonical mode）執行，鍵盤輸入未觸發即時喚醒 `stop_event`。
2. **`cli.main()` 未將統一 `stop_event` 與 `SIGINT`/`SIGTERM` 訊號處理接線至等待迴圈**：`cli.py:593-639` 當外部未傳入 `stop_event` 時，未建立共用的 `effective_stop_event` 並綁定 `SIGINT`/`SIGTERM` 喚醒機制。

## 修正規格
1. **`src/vghtpe_booking/console.py`**（**嚴禁於 `src/vghtpe_booking/` 新增 `.py` 檔案**，因 `tests/test_qa_m3_acceptance.py` 檢查 `len(py_files) == 13`）：
   - 新增純函式 `is_interrupt_key_sequence(data: bytes) -> bool`：
     - `b"\x03" in data` 回傳 `True`。
     - 比對 Kitty CSI-u 正規式 `rb"\x1b\[(\d+)(?::\d*)?(?::(\d+))?;(\d+)(?::\d+)?u"`：
       - 修飾鍵 `mod = int(m.group(3))` 須含 Ctrl 位元（`mod >= 1 and ((mod - 1) & 4) != 0`）且不含 Alt／Super（`((mod - 1) & ~5) == 0`，允許 Ctrl 或 Ctrl+Shift）。
       - 鍵碼 `int(m.group(1)) in (67, 99, 12559)`（`'C'`、`'c'`、`'ㄏ'`）或基準鍵 `(m.group(2) is not None and int(m.group(2)) in (67, 99))`。
   - 新增 Context Manager `tty_interrupt_watcher(stop_event: threading.Event, *, enabled: bool = True, stream: Any = None, poll_interval: float = 0.05) -> Iterator[None]`：
     - 非真實 TTY、非 POSIX（無 `termios`/`tty`/`select`）、`enabled=False` 或 `isatty()`/`fileno()`/`tcgetattr()` 失敗時直接 `yield; return`（無副作用）。
     - 進入時備份 `old_attrs = termios.tcgetattr(fd)` 並切至 `tty.setcbreak(fd)`（保留 `ISIG` 讓英文 `Ctrl+C` 照常送 `SIGINT`，同時關閉 `ICANON` 與 `ECHO` 即時讀取 CSI-u 位元組且不回顯 `^[[12559;5u`）。
     - 啟動背景 daemon 執行緒輪詢 `select.select([fd], [], [], poll_interval)`，以 `os.read(fd, 64)` 讀入並保留最多 64 bytes 滾動緩衝；偵測 `is_interrupt_key_sequence(buf)` 即呼叫 `stop_event.set()` 並結束執行緒；遇 `b""`（EOF）亦安全結束。
     - `finally:` 設 `local_done`、join 執行緒（`timeout=0.3`）並無條件還原 `termios.tcsetattr(fd, termios.TCSADRAIN, old_attrs)`（抑制 `OSError`）。
2. **`src/vghtpe_booking/orchestrator.py`**：
   - 於 `run()` 中將 `self._wait_and_prewarm(plan)` 與 `self._book_with_retry(request)` 包在 `with tty_interrupt_watcher(self._stop_event, enabled=self._input_fn is input):` 內，並在進入 `_handle_post_booking_cancel(...)` 前離開該 `with` 區塊（確保後續 `input()` 回復正常行編輯與回顯）。
3. **`src/vghtpe_booking/cli.py`**：
   - 於 `main()` 建立 `effective_stop_event = stop_event if stop_event is not None else threading.Event()`，傳入 `BookingScheduler`、`_make_default_client` 與 `BookingOrchestrator`。
   - 若位於主執行緒（`threading.current_thread() is threading.main_thread()`），於執行期間暫時安裝 `signal.SIGINT`（`effective_stop_event.set()` 並 `raise KeyboardInterrupt`）與 `signal.SIGTERM`（`effective_stop_event.set()`）處理函式，並於 `finally:` 還原原訊號處理函式。

## 子問題（每條能被證偽）
1. **Q1（CSI-u 序列偵測準確性）**：`is_interrupt_key_sequence` 是否準確命中 `\x03`、`\x1b[12559;5u`、`\x1b[12559::99;5u`、`\x1b[99;5u`、`\x1b[67;6u` 及含雜訊前綴序列，且拒絕 `b"c"`、`Alt+c`、`Ctrl+a`、無修飾 `ㄏ`？
   - *證偽標準*：任一正例漏判或負例誤判即證偽。
2. **Q2（PTY 即時喚醒與終端狀態還原）**：`tty_interrupt_watcher` 於真實 `pty.openpty()` 寫入 `\x1b[12559;5u` 後是否於 `< 0.5s` 內設定 `stop_event` 並喚醒 `BookingScheduler.wait_for_window()` 立即回傳 `WaitOutcome.CANCELLED`，且離開後完整還原 `termios` 屬性？
   - *證偽標準*：未即時喚醒、阻塞逾時或 `termios` 未還原即證偽。
3. **Q3（合規與回歸）**：`src/vghtpe_booking/` 是否仍維持 13 支 `.py` 檔，且全部 `ruff`、`mypy`、`pytest -v`（含 `test_qa_m3_acceptance.py`）全數通過？
   - *證偽標準*：檔案數變化或任一測試失敗即證偽。
