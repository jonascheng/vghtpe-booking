status: draft

# 審查意見

- 審查者：reviewer
- 輪次：1 / 2
- 結論：**無 blocker、無 major**（共 4 項 `minor` 改善建議；兩案變更皆符合規格，可直接進入 `qa` 驗收測試）。
- 審過的檔案：
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/orchestrator.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_orchestrator.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_cli.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/evidence.md`
- 唯讀驗證結果：
  - `ls -1 src/vghtpe_booking/*.py | wc -l`：`13`（符合 `tests/test_qa_m3_acceptance.py:354` 合規限制）
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run ruff check --no-cache src tests`：`All checks passed!`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run mypy --cache-dir=/tmp/mypy-cache`：`Success: no issues found in 13 source files`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run pytest -p no:cacheprovider tests/test_console.py tests/test_orchestrator.py tests/test_cli.py`：`61 passed in 0.15s`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run pytest -p no:cacheprovider tests/test_qa_m3_acceptance.py -k "goal1 or subprocess_rejects or final_compliance"`：`7 passed, 2 deselected in 0.67s`
  - 額外 PTY 跨 chunk 切割實測（`b"\x1b[1255"` + `b"9::99;5u"` 寫入 `pty.openpty()`）：`< 0.5s` 即時喚醒 `stop_event`（`True`）。
  - Herdr socket 合規檢查（`grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' team/cockpit/questions/20261215-ctrl-c-interrupt/work`）：無違規命中。
  - 沙盒外完整迴環／E2E 測試引用 `work/test.log` 紀錄：`465 passed in 141.35s`（沙盒內阻擋 `127.0.0.1` 迴環伺服器）。

## Standards

- **專案規範與領域知識**（`AGENTS.md`、`GLOSSARY.md`、`team/knowledge/vghtpe-booking-domain.md`、`team/AGENTS.md`）：
  - 無任何規範違規；`src/vghtpe_booking/` 維持 13 支 `.py` 檔，未新增模組、未引入外部依賴、無個資洩漏或合規邊界破壞。
- **程式碼品質與 Fowler Smell 基準（Judgement Calls）**：
  1. **Divergent Change（`src/vghtpe_booking/console.py:23-25,191-275`）**：`console.py` 同時承擔文字格式化與 POSIX `termios`/`select` TTY 監聽執行緒；但因專案規範要求 `len(py_files) == 13`（`tests/test_qa_m3_acceptance.py:354`），維持於 `console.py` 屬合理取捨。
  2. **Primitive Obsession（`src/vghtpe_booking/console.py:24-25,196-198,257,262`）**：鍵碼（`67, 99, 12559`）、修飾位元遮罩（`4`, `~5`）與緩衝長度（`64`）以字面值撰寫，可用具名常數（如 `_READ_CHUNK_BYTES = 64`、`_MOD_CTRL = 4`）提升可讀性。
  3. **Speculative Generality（`src/vghtpe_booking/orchestrator.py:283-287`）**：`watcher_stop` 在 `self._stop_event is None` 時仍建立區域 `threading.Event()`，但同行的 `enabled=self._input_fn is input and self._stop_event is not None` 已確保此時 `tty_interrupt_watcher` 不啟用（`minor`）。
  4. **Duplicated Code（`tests/test_console.py:215-233` vs `tests/test_orchestrator.py:520-566`）**：兩處各自重覆 `pty.openpty()` 與 `termios` 旗標還原斷言（為保持測試檔案獨立可接受）。

## Spec

- **`20261215-countdown-format/brief.md` 核對**：
  - `format_duration_zh` 與 `notify_wait_tick`（`src/vghtpe_booking/console.py:137-154`）完全符合規格：負數／`0` 夾限為 `"0 秒"`、`< 60s`、分、時、天高位起算後保留低位、浮點數 `int(...)` 截斷、`[排程倒數] 距離開放掛號尚餘 ...` 前綴相容 `tests/test_e2e_cli.py:100` 與 `tests/test_orchestrator.py:136`。
- **`20261215-ctrl-c-interrupt/brief.md` 核對**：
  - **Kitty CSI-u 偵測**（`console.py:23-25,191-205`）：精準命中 `\x03`、`\x1b[12559;5u`、`\x1b[12559::99;5u`、`\x1b[99;5u`、`\x1b[67;6u`，拒絕無修飾鍵、`Alt+c`、`Ctrl+a`、無修飾注音 `ㄏ`。（註：依 `brief.md:18` `((mod - 1) & ~5) == 0`，若終端同時送出 CapsLock `64`／NumLock `128` 位元則不會命中，符合現行規格。）
  - **TTY 監聽與衝突檢查**（`console.py:208-275`、`orchestrator.py:283-344`）：非 TTY／`enabled=False` 為純 no-op；`with tty_interrupt_watcher(...)` 僅包住 `_wait_and_prewarm` 與 `_book_with_retry`，於進入 `_handle_post_booking_cancel` 的 `input()` 前已 join 執行緒（`timeout=0.3`）並還原 `termios.TCSADRAIN`，不會吞掉取消確認輸入；`book()` 期間於可見瀏覽器人工送出驗證碼，亦不依賴終端 `stdin`。
  - **訊號接線**（`cli.py:546-679`）：主執行緒安裝 `SIGINT`（設 `effective_stop_event` 並拋 `KeyboardInterrupt`）與 `SIGTERM`（設 `effective_stop_event`），於 `finally:` 還原原 handler，且 `effective_stop_event` 一致傳入 `BookingScheduler`、`_make_default_client` 與 `BookingOrchestrator`。
- **範圍外延伸（Scope Check）**：無（`orchestrator.py:286` 多加 `and self._stop_event is not None` 防止未傳 `stop_event` 時在無監聽者下切入 `cbreak` 模式，屬合理防呆）。
- **實作細節與測試覆蓋建議（minor）**：
  1. `src/vghtpe_booking/console.py:262-263`：`buf = (buf + chunk)[-64:]` 在切片後才呼叫 `is_interrupt_key_sequence(buf)`；若極端情況下前一次讀入 `\x1b[12559` 結尾、下一次單次 `os.read(fd, 64)` 同時讀入 `;5u` 與 57+ bytes 後續資料，`[-64:]` 會切掉前綴。先檢查 `combined = buf + chunk` 再裁切 `buf = combined[-64:]` 可徹底消除此邊界。
  2. `src/vghtpe_booking/console.py:240,268-275`：`watcher.start()`（`268` 行）位於 `try:`（`269` 行）之外，若 `watcher.start()` 拋出 `RuntimeError` 會跳過 `finally:` 的 `termios.tcsetattr` 還原。
  3. `src/vghtpe_booking/cli.py:563-571`：`signal.signal(signal.SIGINT, _on_sigint)` 位於 `try:` 之外；移入 `try:` 並在還原時判斷 `if prev_sigint is not None:` 可提升例外安全性。
  4. `tests/test_cli.py:384-440`、`tests/test_console.py:182-234`：目前主要測試 `SIGTERM` 與正常離開的 `termios` 還原，建議可補 `SIGINT` handler 測試、例外路徑 `termios` 還原測試與跨 chunk 切割測試。

## 軸線摘要

- Standards：4 項 `minor`（`console.py` 單檔取捨／具名常數、`orchestrator.py` 小防呆、測試小重複；無 `blocker`／`major`）。
- Spec：4 項 `minor`（`console.py` 滾動緩衝順序與 `watcher.start()` 位置、`cli.py` signal 安裝順序、測試補邊界；無 `blocker`／`major`）。

## 審查意見清單

| # | 等級（blocker/major/minor） | 檔:行 | 問題 | 驗證法 | 處理（被審者填：採納／不採納＋理由） |
| --- | --- | --- | --- | --- | --- |
| 1 | minor | `src/vghtpe_booking/console.py:262-263` | `buf = (buf + chunk)[-64:]` 先截斷再比對；若前次結尾為 `\x1b[12559` 且下次單次讀取含 `;5u` 加 57+ bytes 雜訊，前綴會先被截掉。 | 改為 `combined = buf + chunk`，先對 `combined` 呼叫 `is_interrupt_key_sequence(combined)` 再設 `buf = combined[-64:]`，並以跨 read 邊界單元測試驗證。 | |
| 2 | minor | `src/vghtpe_booking/console.py:240,268-275` | `watcher.start()` 在 `try:` 外執行；若啟動執行緒失敗（如 `RuntimeError`），`finally:` 不會執行 `termios.tcsetattr` 還原終端模式。 | 將 `watcher.start()` 移入 `try:` 區塊內，並以 mock `Thread.start` 拋錯測試 `termios` 仍正確還原。 | |
| 3 | minor | `src/vghtpe_booking/cli.py:563-571` | `signal.signal(signal.SIGINT, _on_sigint)` 位於 `try:` 外；若後續 `SIGTERM` 註冊失敗將漏還原 `SIGINT`。另還原 `prev_sigint` 可加上 `is not None` 保護。 | 將兩條 `signal.signal(...)` 安裝移入 `try:` 內，重跑 `pytest tests/test_cli.py`。 | |
| 4 | minor | `tests/test_cli.py:384-440`、`tests/test_console.py:182-234` | `test_cli.py` 僅觸發 `SIGTERM` 未覆蓋 `SIGINT` handler；`test_console.py` 未涵蓋異常離開 `tty_interrupt_watcher` 之 `termios` 還原與跨 chunk 切割測試。 | 補測 `SIGINT` 設 `stop_event`＋拋 `KeyboardInterrupt`、`KeyboardInterrupt` 離開 PTY watcher 還原、以及 `\x1b[1255` + `9;5u` 切割讀取。 | |
