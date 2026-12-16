status: draft

# 排程倒數顯示改為人類易讀格式

- **提問者／原話**：老闆（Jonas）— 「目前排程倒數顯示不好閱讀 ```[排程倒數] 距離開放掛號尚餘 5297 秒...\n[排程倒數] 距離開放掛號尚餘 5267 秒...```, 幫我修改適合人類閱讀」
- **分支基準**：`feat/captcha-assist`
- **需求時間／核准**：`2026-12-15T22:33:33+08:00` 老闆直接指定修改。

## 設計規格

1. **目標檔案**：`src/vghtpe_booking/console.py`
   - 新增純函式 `format_duration_zh(remaining_seconds: float) -> str`：
     - 負數或零夾限為 `0`：`total = max(0, int(remaining_seconds))`。
     - 以 `divmod` 拆解：`days, rem = divmod(total, 86400)`、`hours, rem = divmod(rem, 3600)`、`minutes, seconds = divmod(rem, 60)`。
     - 顯示規則（高位起算後保留低位以維持跳秒寬度穩定）：
       - `days > 0`: `f"{days} 天 {hours} 小時 {minutes} 分 {seconds} 秒"`
       - `elif hours > 0`: `f"{hours} 小時 {minutes} 分 {seconds} 秒"`
       - `elif minutes > 0`: `f"{minutes} 分 {seconds} 秒"`
       - `else`: `f"{seconds} 秒"`
     - 範例：`5297` → `"1 小時 28 分 17 秒"`、`5267` → `"1 小時 27 分 47 秒"`、`90061` → `"1 天 1 小時 1 分 1 秒"`、`60` → `"1 分 0 秒"`、`45` → `"45 秒"`、`0` / `-5` → `"0 秒"`。
   - 更新 `notify_wait_tick(remaining_seconds: float, output_fn: OutputFn = print) -> None`：
     - `output_fn(f"[排程倒數] 距離開放掛號尚餘 {format_duration_zh(remaining_seconds)}...")`
     - 保留 `[排程倒數]` 前綴以相容 `tests/test_e2e_cli.py:100` 與 `tests/test_orchestrator.py:136`。

2. **測試**：`tests/test_console.py`
   - 依 TDD 新增單元測試，覆蓋 `format_duration_zh` 與 `notify_wait_tick` 的負數、`0`、`< 60` 秒、整分鐘、小時（`5297`、`5267`）、天數（`90061`）與浮點數（如 `5297.9`）。

## 子問題（每條能被證偽）

1. **Q1（時間拆解正確性與邊界夾限）**：`format_duration_zh` 對負數、`0`、秒、分、時、天與浮點數輸入是否皆回傳準確格式？
   - *證偽標準*：任一邊界或進位（如 `-5`、`0`、`60`、`5297`、`5267`、`90061`、`5297.9`）輸出與規格不符即證偽。
2. **Q2（終端倒數輸出與既有測試相容）**：`notify_wait_tick` 是否輸出 `[排程倒數] 距離開放掛號尚餘 ...` 且既有 `test_orchestrator.py`、`test_e2e_cli.py` 與全套回歸測試皆通過？
   - *證偽標準*：任一既有測試或 `ruff`/`mypy` 失敗即證偽。

## 假設與推翻條件

| 假設 | 什麼結果會推翻它 | 緩解設計 |
| --- | --- | --- |
| H1：專案內僅 `console.notify_wait_tick` 產出 `[排程倒數]` 字串，且無其他測試斷言純秒數格式 | 執行完整 `pytest` 時出現其他檔案對 `"5297 秒"` 的精確比對失敗 | 由 `coder` 跑完整驗證，若遇未預期斷言失敗即回報重規劃 |
