status: draft

# 任務卡 20261215-008-coder-countdown-format

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/brief.md
- 目標：依 TDD 將 `src/vghtpe_booking/console.py` 的排程倒數改為人類易讀中文時間格式（`format_duration_zh` + `notify_wait_tick`），補齊單元測試並通過 `ruff`、`mypy` 與測試驗證。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_orchestrator.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_e2e_cli.py`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - 採 TDD 開發：先在 `tests/test_console.py` 新增失敗測試（覆蓋 `format_duration_zh` 與 `notify_wait_tick`：負數 `-5`、`0`、`45`、`60`、`5297`、`5267`、`90061`、`5297.9`），再於 `src/vghtpe_booking/console.py` 實作 `format_duration_zh` 並更新 `notify_wait_tick`。
  - **嚴格遵循規格**：
    - `total = max(0, int(remaining_seconds))`
    - `days, rem = divmod(total, 86400)`、`hours, rem = divmod(rem, 3600)`、`minutes, seconds = divmod(rem, 60)`
    - `days > 0`: `f"{days} 天 {hours} 小時 {minutes} 分 {seconds} 秒"`
    - `elif hours > 0`: `f"{hours} 小時 {minutes} 分 {seconds} 秒"`
    - `elif minutes > 0`: `f"{minutes} 分 {seconds} 秒"`
    - `else`: `f"{seconds} 秒"`
    - `notify_wait_tick`: `output_fn(f"[排程倒數] 距離開放掛號尚餘 {format_duration_zh(remaining_seconds)}...")`
  - 執行驗證：
    - `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests`
    - `UV_CACHE_DIR=/tmp/uv-cache uv run mypy`
    - `UV_CACHE_DIR=/tmp/uv-cache uv run pytest tests/test_console.py tests/test_orchestrator.py tests/test_e2e_cli.py -v`
    - 並執行完整非迴環測試或完整 `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v`（將實測結果寫入 `evidence.md`）。
  - **嚴禁執行 `git commit`、`git push` 或 `gh pr create`**。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/work/evidence.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261215-countdown-format/work/evidence.md」
