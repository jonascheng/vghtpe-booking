status: draft

# 任務卡 20261215-010-reviewer-countdown-and-ctrlc

- 交出人：team-lead
- 接手人：reviewer
- 案卷：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/brief.md`
- 目標：對「人類易讀排程倒數（`format_duration_zh` + `notify_wait_tick`）」與「注音／Kitty CSI-u `Ctrl+C` 快速中斷及 `SIGINT`/`SIGTERM` 接線」兩項變更進行雙軸審查（Standards + Spec），將意見寫入 `review.md`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/orchestrator.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_orchestrator.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_cli.py`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **只寫 `review.md`，嚴禁修改任何業務程式碼、測試、設定或正式文件**（回合後會執行 `-newer .reviewer-start` 越界檢查）。
- 請特別檢查（審查卡用）：
  1. `format_duration_zh` 與 `notify_wait_tick` 是否精確符合規格（負數、`0`、`<60s`、分、時、天、浮點截斷與 `[排程倒數]` 前綴）。
  2. `is_interrupt_key_sequence` 對 Kitty CSI-u 序列（`\x1b[12559;5u`、`\x1b[12559::99;5u`、`\x1b[99;5u`、`\x1b[67;6u` 等）與修飾位／負例之精確性，以及滾動緩衝邊界（split reads / 超過 64 bytes 時的緩衝截斷是否可能截斷不完整 CSI-u 序列）。
  3. `tty_interrupt_watcher` 的資源與 TTY 安全：非 TTY／`enabled=False` 是否完全 no-op；異常時（包含 `KeyboardInterrupt`、`SystemExit`、thread 啟動失敗）是否確保 join 執行緒並還原 `termios`；與 `orchestrator.py` 後續 `input()`（`_handle_post_booking_cancel`）是否絕不衝突或吞掉使用者的取消輸入（例如 `tty.setcbreak` 是否已於 `_handle_post_booking_cancel` 前還原、在 `book()` 人工驗證碼等待時不會搶走關鍵 stdin 或影響 Playwright）。
  4. `cli.main()` 的 `SIGINT`/`SIGTERM` 處理函式與 `effective_stop_event` 接線是否安全並於 `finally` 還原。
  5. `src/vghtpe_booking/` 維持 13 支 `.py` 檔，未增新檔案。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/review.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/review.md」
