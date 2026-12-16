status: draft

# 證據表

| # | 結論 | 證據 | provenance | 信心（高／中／低） |
| --- | --- | --- | --- | --- |
| 1 | `format_duration_zh` 依規格將剩餘秒數夾限為非負整數並拆解為天／時／分／秒中文易讀格式（高位起算後保留低位） | 實作 `total = max(0, int(remaining_seconds))` 與 `divmod` 拆解；參數化單元測試覆蓋 `-5`（`0 秒`）、`0`（`0 秒`）、`45`（`45 秒`）、`60`（`1 分 0 秒`）、`5297`（`1 小時 28 分 17 秒`）、`5267`（`1 小時 27 分 47 秒`）、`90061`（`1 天 1 小時 1 分 1 秒`）、`5297.9`（`1 小時 28 分 17 秒`）共 8 組全數通過 | `src/vghtpe_booking/console.py:127-139`、`tests/test_console.py:153-176` | 高 |
| 2 | `notify_wait_tick` 改用 `format_duration_zh` 輸出 `[排程倒數] 距離開放掛號尚餘 ...` 並維持既有前綴相容性 | `notify_wait_tick` 呼叫 `format_duration_zh(remaining_seconds)`；`test_console.py`（14 passed）、`test_orchestrator.py`（12 passed）與 `test_e2e_cli.py`（3 passed）全數通過 | `src/vghtpe_booking/console.py:142-144`、`tests/test_console.py:170-176` | 高 |
| 3 | `ruff`、`mypy` 與完整 `pytest` 回歸測試全數通過 | `ruff check src tests`：`All checks passed!`；`mypy`：`Success: no issues found in 13 source files`；`pytest tests/test_console.py tests/test_orchestrator.py tests/test_e2e_cli.py -v`：`29 passed in 5.29s`；完整 `pytest -v`（於允許 `127.0.0.1` 迴環連線環境重跑）：`451 passed in 142.70s` | `team/cockpit/questions/20261215-countdown-format/work/test.log` | 高 |

## 變更檔案摘要（`git diff --stat -- src/vghtpe_booking/console.py tests/test_console.py`）

- `src/vghtpe_booking/console.py` | 17 ++++++++++++++++-
- `tests/test_console.py` | 30 ++++++++++++++++++++++++++++--
- （`2 files changed, 44 insertions(+), 3 deletions(-)`）

## 沙盒與允許環境註記

- `ruff check src tests`、`mypy` 及非網路測試（`tests/test_console.py` 14 項、`tests/test_orchestrator.py` 12 項）皆先於標準沙盒通過。
- 沙盒內執行 `tests/test_e2e_cli.py` 與 `pytest -x -q` 因 `127.0.0.1` 迴環連線受限失敗（`net::ERR_ACCESS_DENIED`），故依規範於允許迴環連線環境重跑 `pytest tests/test_console.py tests/test_orchestrator.py tests/test_e2e_cli.py -v`（`29 passed in 5.29s`）與完整 `pytest -v`（`451 passed in 142.70s`），完整輸出紀錄於 `work/test.log`。

## 重跑命令

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
UV_CACHE_DIR=/tmp/uv-cache uv run pytest tests/test_console.py tests/test_orchestrator.py tests/test_e2e_cli.py -v
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v
```
