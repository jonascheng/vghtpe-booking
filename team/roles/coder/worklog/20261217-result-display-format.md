status: draft

# coder worklog — 20261217-result-display-format

## 學到什麼
1. **終端呈現與純文字／色碼雙模式分離（Zero-Dependency）**：將 `format_booking_result()`／`format_cancel_result()` 預設設為 `color=False`，僅在 `notify_*` 且 `output_fn is print` 時經 `should_use_color()`（依序檢查 `NO_COLOR`、`FORCE_COLOR`、`TERM=dumb`、`sys.stdout.isatty()`）啟用標準 ANSI SGR 色碼（`src/vghtpe_booking/console.py:50-65,429-437,578-585`），可完全避免非 TTY 測試或 `output_fn=list.append` 注入逃脫序列。
2. **CJK 全半形對齊與先算寬後著色不變量**：表格排版使用 `unicodedata.east_asian_width(ch) in ("W", "F")` 與組合／零寬字元判斷 `unicodedata.category(ch) in ("Mn", "Me", "Cf")`（`src/vghtpe_booking/console.py:88-99`），先對純文字完成欄寬填充，再以整列包覆 ANSI 色碼，使 `color=True` 剝除 `\x1b[...m` 後與 `color=False` 逐字相等（`tests/test_console.py:345-348,403-406`）。
3. **10 欄結果表全列保留與無提示取消安全回退**：透過 `_extract_live_result_rows()` 一次抽取全部列並附帶 `is_active` 旗標（`src/vghtpe_booking/parser.py:574-651`），讓 `parse_reservations()` 維持僅收 `已掛號` 列、而 `BookingResult.records` 與 `CancelResult.records` 保留含 `已取消` 的完整紀錄表；搭配 `_select_live_result_record()` 於 `require_hint_match=True` 且無 `target_*` 提示時僅單列才回退（`src/vghtpe_booking/parser.py:698-699`），可避免多筆歷史 `已取消` 列誤填為本次取消對象。

## 踩到什麼坑
1. **外部 HTML 字串未做終端控制字元清洗（`review.md` #1）**：`parser._clean_fragment()` 僅折疊空白，若遠端 HTML 含實體編碼或原始 `\x1b`、`\x07`、`\x9b` 等 C0/C1 控制字元，即使 `color=False` 仍可能注入終端逃脫序列並破壞對齊；已補上 `_sanitize_terminal_text()` 與 `_clean_console_text()` 在遮罩與量測欄寬前先行剝除（`src/vghtpe_booking/console.py:29-34,68-80`）。
2. **`status_code` 漏接 `secrets` 遮罩與缺欄比對鬆綁（`review.md` #2, #3）**：初版 `status_code` 未經 `_mask_optional(..., secret_list)`（`src/vghtpe_booking/parser.py:721,906`），且 `_find_matching_record_index()` 寫成 `if field and rec.field and ...` 會在候選列缺欄時略過檢查誤標 `（本次）`（`src/vghtpe_booking/console.py:168-179`）；兩者皆已透過先寫失敗測試再修正補齊。
3. **新增預設參數引用未匯入型別與沙盒限制**：在 `browser.py` 新增 `_click_matched_cancel_and_parse()`／`cancel()` 提示參數時使用 `SessionPeriod.ANY` 但檔案未匯入 `SessionPeriod`，導致執行期間 `NameError`（已於 `src/vghtpe_booking/browser.py:31` 補齊）；此外沙盒環境禁止 `.git/index.lock` 寫入與 `127.0.0.1` 迴環／Chrome 啟動，切分支與全套含 `FakeVghtpeServer` 的 `pytest -v`（479 passed）須依最小化原則於允許環境執行並記錄於 `evidence.md`。

- 臨時崗轉記：無

## 建議改哪條手冊（只寫建議，改前先給老闆看）
- `team/roles/coder/AGENTS.md:2`（`## 職責` 第 2 點）：目前僅提及 `uv add` 與 `127.0.0.1` 整合測試遇封鎖時於允許環境重跑 → 建議補充「`git checkout -b` 等需寫入 `.git/` 之分支操作若於沙盒遭 `Operation not permitted` 阻擋，亦比照最小化原則單步於允許環境執行」，理由：本次自 `main` 切出 `feat/result-display-format` 時實測 `.git/index.lock` 受沙盒唯讀保護。
