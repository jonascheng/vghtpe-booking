status: draft

# reviewer worklog — 20261217-result-display-format

## 學到什麼

- **HTML 文字折疊不等於終端控制字元消毒**：`parser.py:147-151` 的 `_clean_fragment()` 會呼叫 `html.unescape()` 並以 `\s+` 折疊空白，但不會清除 `\x1b`（如 `&#27;` 解碼後）、`\x9b`、`\x07`、`\x08` 等 C0/C1 控制字元或 ANSI 逃脫序列。第 1 輪審查揪出 `console.py` 僅過 `mask_sensitive_text()` 未清洗控制字元（意見 #1，`major`），`coder` 於 `src/vghtpe_booking/console.py:29-34,68-80` 補上 `_sanitize_terminal_text()` 與 `_clean_console_text()` 並加測 `test_format_result_strips_ansi_and_control_chars_from_external_fields`（`tests/test_console.py:457-505`）。
- **結構化解析欄位與 `status_code` 的遮罩對稱性檢查**：`parser.py` 雖已對 `ResultRecord` 欄位與 `detail` 套用 `secrets` 遮罩，但 `status_code = _extract_status_code(text)` 漏了 `_mask_optional(..., secret_list)`（意見 #2，`major`），而 `console.py` 端僅有 regex 身分證遮罩、無權存取生日／密碼 `secrets`。第 2 輪確認 `src/vghtpe_booking/parser.py:721,906` 已統一改為 `_mask_optional(_extract_status_code(text), secret_list)`。
- **目標列比對條件勿以 `and rec.<field>` 略過缺欄紀錄**：`console.py` 原 `_find_matching_record_index()`（第 1 輪 `console.py:142-151`）寫成 `if queue_number and rec.queue_number and ...`，當表格某列缺值（`None`/空字串）時會放行該殘缺列誤匹配成為 `（本次）`（意見 #3，`major`）。修正為 `not rec.<field> or rec.<field> != <field>`（`src/vghtpe_booking/console.py:168-179`）後消除此邊界漏洞。
- **CJK 表格對齊與組合字元寬度**：`_display_width()` 若只區分 `east_asian_width` 的 `W`/`F` 與其餘字元，會把 NFD 組合附加符號（`Mn`／`Me`／`Cf`）算成寬度 `1` 導致直欄偏移；已於 `src/vghtpe_booking/console.py:88-94` 修正為計寬度 `0`。

## 踩到什麼坑

- **任務卡路徑引用慣例與實際檔案位置差異**：任務卡 `20261217-002-reviewer-result-display-format.md:8` 寫依 `templates/review.md`，實際路徑為 `<ROOT>/templates/review.md`（而非 `<ROOT>/cockpit/templates/review.md`），先讀取確認後再落檔。
- **沙盒內 `rg` 與迴環測試限制**：沙盒內執行 `rg` 會觸發 `zsh:1: operation not permitted: rg`，須改用 `/usr/bin/grep`；`tests/test_browser.py::test_real_playwright_chrome_hitl_against_fake_vghtpe_server` 於沙盒內因 `net::ERR_ACCESS_DENIED at http://127.0.0.1:.../reg/home.do` 失敗，複審時改以 `-k "not test_real_playwright_chrome_hitl_against_fake_vghtpe_server"` 驗證其餘 16 項 `test_browser.py`（全過），並核對 `work/test.log` 全套 `479 passed in 145.97s`。
- 臨時崗轉記：無（本案兩輪審查皆由 `reviewer` 直接完成，未調用 `scout`）。

## 建議改哪條手冊（只寫建議，改前先給老闆看）

- `team/roles/reviewer/AGENTS.md:8`（`## 職責` 第 2 點）：建議補充「於沙盒執行唯讀搜尋與測試時，搜尋優先使用 `grep` 或內建工具（沙盒可能封鎖 `rg`），並以 `-k` 過濾需本機迴環／實機瀏覽器之整合測試，再交叉核對 `work/test.log`」，理由：減少跨案重複踩到 `rg: operation not permitted` 與 `127.0.0.1` `ERR_ACCESS_DENIED`。
- `team/roles/reviewer/AGENTS.md:8`（`## 職責` 第 2 點 Standards 軸）：建議明列「檢視終端輸出函式時，須確認外部字串先經 ANSI／C0-C1 控制字元剝除再渲染，且所有經由 parser 抽出的新欄位（含 `status_code`）皆與 `detail` 同等套用 `secrets` 遮罩」，理由：本案 3 項 `major` 中有 2 項（終端注入與 `status_code` 遮罩）即屬此類邊界。
