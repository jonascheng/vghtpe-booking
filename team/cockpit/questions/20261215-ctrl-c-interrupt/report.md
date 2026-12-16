status: draft

# 分支追加提交與 QA 驗收報告 — 人類易讀排程倒數與注音／Kitty CSI-u `Ctrl+C` 快速中斷

- **對應案卷**：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/brief.md`
- **PR 連結（已發布、不合併）**：https://github.com/jonascheng/vghtpe-booking/pull/1 （`feat/captcha-assist` → `main`）
- **閘門 2 核准紀錄**：
  - 老闆於 `2026-12-15T23:33:28+08:00` 指示「`commit and push`」（兩案均已通過 `reviewer` 審查 0 blocker／0 major 與 `qa` 驗收 `465 passed`）。

## 變更摘要

```text
feat/captcha-assist (base: f294495, pushed to origin/feat/captcha-assist)
├── ecd5df2 feat: format countdown duration and handle Kitty CSI-u Ctrl+C interrupts
└── (第 2 筆歸檔 commit) docs(team): archive countdown format, Ctrl+C interrupt, and PR #1 records
```

1. **人類易讀排程倒數（`ecd5df2`）**：於 `src/vghtpe_booking/console.py` 新增 `format_duration_zh(remaining_seconds)`（支援天／時／分／秒中文格式化並夾限負值為 `0 秒`）並更新 `notify_wait_tick()` 維持 `[排程倒數]` 前綴。
2. **注音／Kitty CSI-u `Ctrl+C` 快速中斷與訊號統一接線（`ecd5df2`）**：
   - 於 `console.py` 新增 `is_interrupt_key_sequence()`（偵測 `0x03` 與 `\x1b[12559;5u` 等 Kitty CSI-u Ctrl+C 序列）與 `tty_interrupt_watcher()`（真實 POSIX TTY 切 `tty.setcbreak`、背景 `select`＋64 bytes 滾動緩衝偵測、離開還原 `termios`；非 TTY／停用為 no-op）。
   - 於 `orchestrator.py` 以 `tty_interrupt_watcher` 包住 `_wait_and_prewarm()` 與 `_book_with_retry()` 並於 `_handle_post_booking_cancel()` 前離開。
   - 於 `cli.py` 建立共用 `effective_stop_event` 接線至 `BookingScheduler`、`_make_default_client` 與 `BookingOrchestrator`，並於主執行緒安裝暫時 `SIGINT`/`SIGTERM` handler 且於 `finally` 還原。
3. **團隊案卷歸檔（第 2 筆 commit）**：收錄 `20261212-live-cancel-in-place/report.md`、`20261215-countdown-format/` 與 `20261215-ctrl-c-interrupt/` `.md` 紀錄、本 `report.md` 及任務卡 `20261215-007` 至 `20261215-012`（不含 `.reviewer-start` 與 `*.log`）。

### Merge Danger
- **Door:** Two-way（追加 commit 至已發布未合併之 PR #1，可安全 `git revert`；不執行 `gh pr merge`）。
- **Blast Radius:** Low（`src/vghtpe_booking/*.py` 維持 13 支合規，既有 451 項與新增 14 項測試共 465 項全數通過）。

## 關聯證據（對照 `evidence.md` 與 `git diff --stat`）

- **`ecd5df2`（`6 files changed, 403 insertions(+), 46 deletions(-)`）**：`src/vghtpe_booking/cli.py`、`src/vghtpe_booking/console.py`、`src/vghtpe_booking/orchestrator.py`、`tests/test_cli.py`、`tests/test_console.py`、`tests/test_orchestrator.py`。
  - 詳見 [20261215-countdown-format/work/evidence.md](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/work/evidence.md) 與 [20261215-ctrl-c-interrupt/work/evidence.md](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/evidence.md)。

## 測試與 QA 驗收結果

- **審查結果**：[20261215-ctrl-c-interrupt/work/review.md](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/review.md)（0 blocker、0 major，4 項 `minor` 觀察）。
- **QA 獨立驗收（PASS）**：[20261215-ctrl-c-interrupt/work/qa-report.md](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/qa-report.md)
  - `ls -1 src/vghtpe_booking/*.py | wc -l` → `13`
  - `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests` → `All checks passed!`
  - `UV_CACHE_DIR=/tmp/uv-cache uv run mypy` → `Success: no issues found in 13 source files`
  - `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v tests/test_console.py tests/test_orchestrator.py tests/test_cli.py` → `61 passed in 0.16s`
  - `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v`（允許 `127.0.0.1` 迴環環境）→ **`465 passed in 139.94s (0:02:19)`**
- **本機驗證 log 路徑（未入版控）**：
  - `team/cockpit/questions/20261215-countdown-format/work/test.log`
  - `team/cockpit/questions/20261215-ctrl-c-interrupt/work/test.log`
  - `team/cockpit/questions/20261215-ctrl-c-interrupt/work/qa-test.log`
- **重跑命令**：

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v
```
