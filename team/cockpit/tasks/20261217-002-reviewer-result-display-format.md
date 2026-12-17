status: draft

# 任務卡 20261217-002-reviewer-result-display-format

- 交出人：team-lead
- 接手人：reviewer
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/brief.md
- 目標：對 `feat/result-display-format` 分支的結構化結果解析與終端色碼區塊排版變更進行雙軸審查（Standards + Spec），依 `templates/review.md` 寫入 `review.md`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/models.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_models.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_console.py`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **只寫 `review.md`，嚴禁修改任何業務程式碼、測試、設定或正式文件**（回合後會執行 `-newer .reviewer-start` 越界檢查）。
  - 檢查 `grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/work`。
- 請特別檢查（審查卡用）：
  1. **個資與安全遮罩**：`records`、`ResultRecord` 各欄位、`status_code` 與 console 渲染（含取消失敗／掛號失敗）是否會洩漏病歷號／身分證／生日／密碼，或因未過 `mask_sensitive_text` 造成敏感資料外洩。
  2. **解析正確性與邊界**：
     - 實站 10 欄結果頁同時存在多筆 `已取消` 與目標列時，`parse_booking_result()` 與 `parse_cancel_result()` 的目標匹配邏輯是否準確（尤其是取消後所有列都變 `已取消`，同名醫師不同日期／不同序號時是否會選錯列）。
     - 簡易結果頁（無 10 欄表或只有 `detail`）與歷史測試（`test_parser.py`、`test_qa_m3_acceptance.py`）是否維持完全向後相容。
     - `parse_reservations()` 是否仍正確過濾 `已取消` 列，未受 `_extract_live_result_rows()` 改動影響。
  3. **終端色碼與排版**：
     - `should_use_color()` 對 `NO_COLOR`、`FORCE_COLOR`、`TERM=dumb`、`sys.stdout.isatty()` 的優先序與邊界行為是否合理；非 TTY / 測試 `output_fn` 是否不會意外印出 ANSI 逃脫碼。
     - `format_booking_result` / `format_cancel_result` 在有 `records` 時是否確實消除原本單行原頁全文傾印，同時保留無 `records` 時的短訊息回退。
     - CJK 全形／半形／組合字元寬度計算（`_display_width`）與表格欄位空值處理是否穩健。
     - 掛號成功（綠）／取消成功（青或黃）／失敗（紅）與表格內 `已掛號`／`已取消` 列色碼是否明確區分、可讀性佳，且不會把未轉義的控制字元注入終端。
  4. **專案約束**：`src/vghtpe_booking/` 維持 13 支 `.py` 檔、`pyproject.toml` 零新增依賴、未動正式文件、無任何驗證碼自動送出邏輯。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/review.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/review.md」
