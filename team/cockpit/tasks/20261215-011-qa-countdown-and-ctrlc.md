status: draft

# 任務卡 20261215-011-qa-countdown-and-ctrlc

- 交出人：team-lead
- 接手人：qa
- 案卷：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/brief.md`
- 目標：對「人類易讀排程倒數」與「注音／Kitty CSI-u `Ctrl+C` 快速中斷及 `SIGINT`/`SIGTERM` 接線」兩項變更執行獨立驗收與完整回歸測試，將實測結果寫入 `qa-report.md`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/review.md`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - 獨立重跑 `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests`、`UV_CACHE_DIR=/tmp/uv-cache uv run mypy` 與完整 `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v`（於允許 `127.0.0.1` 迴環連線環境），涵蓋 `test_console.py`、`test_orchestrator.py`、`test_cli.py`、`test_e2e_cli.py` 與 `test_qa_m3_acceptance.py`（確認 `src/vghtpe_booking/*.py` 維持 13 支檔案）。
  - 逐項核對兩份 `brief.md` 可證偽子問題與實測輸出（含 `5297` → `1 小時 28 分 17 秒`、真實 PTY `\x1b[12559;5u` 即時喚醒與 `termios` 還原），並將完整 test log 路徑與通過數寫入 `qa-report.md`。
  - **嚴禁執行 `git commit`、`git push` 或 `gh pr create`**。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/qa-report.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-ctrl-c-interrupt/work/qa-report.md」
