status: draft

# PR 與驗收報告 — 20261217-result-display-format

- 對應案卷：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/brief.md`
- 目標分支：`feat/result-display-format` → `main`（不合併）
- PR 連結：https://github.com/jonascheng/vghtpe-booking/pull/3
- 閘門 2 核准紀錄：老闆（Jonas）於 `2026-12-17T08:24:08+08:00` 回覆：「`核准發布 PR`」
- 程式碼與測試 Commit SHA：`b95e29b9810c4ea63436763b2678815bba8f13d1`（`b95e29b`，`feat: format booking and cancel results with structured ANSI blocks`）

## 變更摘要
- **領域模型擴充（`src/vghtpe_booking/models.py`）**：新增 frozen dataclass `ResultRecord`（9 欄：`visit_date`、`weekday`、`department`、`session`、`room_number`、`doctor_name`、`queue_number`、`location`、`status`），並為 `BookingResult` 與 `CancelResult` 新增預設值相容之選填欄位（`location`、`status_code`、`records` 與取消明細欄位）。
- **實站 10 欄解析與遮罩（`src/vghtpe_booking/parser.py`）**：擴充 `_RESULT_HEADER_ALIASES`（涵蓋 `星期`、`位置`、`看診位置`、`診間位置`）；抽取狀態碼並經 `_mask_optional(..., secret_list)` 遮罩；一次保留 `已掛號` 與 `已取消` 列至 `records`；`parse_cancel_result()` 新增 `target_visit_date`、`target_doctor_name`、`target_session`、`target_queue_number` 精準比對並規範無提示時僅單列回退。
- **取消提示傳遞（`src/vghtpe_booking/browser.py`）**：於 `_click_cancel_and_parse()` 支援目標預約提示參數，並抽取 `_click_matched_cancel_and_parse()` 統一就地取消與 `qryRes.do` 取消路徑之提示傳遞。
- **終端色碼區塊與安全清洗（`src/vghtpe_booking/console.py`）**：實作 `should_use_color()`（尊重 `NO_COLOR`、`FORCE_COLOR`、`TERM=dumb`、`sys.stdout.isatty()`）；預設 `format_*` 為純文字、`notify_*` 於 `output_fn is print` 自動開色；實作 `_sanitize_terminal_text()` 剝除外部 ANSI CSI/OSC 與 C0/C1 控制字元、`_display_width()` 支援 CJK 與組合零寬字元對齊、分區塊渲染掛號成功（綠）／取消成功（青＋黃）／失敗（紅）與歷史紀錄表（已取消灰字），去除整頁單行文字傾印。
- **單元／整合測試補強（`tests/test_{models,parser,browser,console}.py`）**：覆蓋資料模型、10 欄表格與無提示回退解析、`status_code` 遮罩、瀏覽器取消提示傳遞、控制字元消毒、CJK＋組合字元寬度對齊與 TTY/`NO_COLOR` 色碼行為。
- **合規備忘**：原需求 1（圖形驗證碼自動送出）依系統安全規範與 [ADR 0001](file:///Users/jonas/Git/personal/vghtpe-booking/docs/adr/0001-captcha-assist-human-submit.md) 不予實作，已另立 GitHub Issue #2（https://github.com/jonascheng/vghtpe-booking/issues/2）。

## 關聯證據（對照 `evidence.md` 與 `git diff --stat`）
- **證據表**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/evidence.md`
- **審查紀錄**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/review.md`（雙輪審查 0 blocker，6 項建議全數採納修正）
- **QA 驗收報告**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/work/qa-report.md`
- **Commit 1 `git diff --stat`（8 檔，`+1422 / -88`，零新增依賴、未動正式文件）**：

```text
 src/vghtpe_booking/browser.py |  58 +++++-
 src/vghtpe_booking/console.py | 475 ++++++++++++++++++++++++++++++++++++++----
 src/vghtpe_booking/models.py  |  27 +++
 src/vghtpe_booking/parser.py  | 185 +++++++++++-----
 tests/test_browser.py         | 101 +++++++++
 tests/test_console.py         | 340 +++++++++++++++++++++++++++++-
 tests/test_models.py          |  62 ++++++
 tests/test_parser.py          | 262 ++++++++++++++++++++++-
 8 files changed, 1422 insertions(+), 88 deletions(-)
```

## 測試與 QA 驗收結果（單元／整合／E2E／回歸測試 log 路徑與重跑命令）
- **QA 獨立驗收結論**：**PASS**（`work/qa-report.md:9`）
  - `ruff`：`All checks passed!`（exit 0）
  - `mypy`：`Success: no issues found in 13 source files`（exit 0）
  - `pytest -v`（允許 `127.0.0.1` 迴環連線環境）：**`479 passed in 144.19s (0:02:24)`**（QA 完整日誌存於本機工作檔 `team/cockpit/questions/20261217-result-display-format/work/qa-pytest.log`；coder 驗證日誌存於 `team/cockpit/questions/20261217-result-display-format/work/test.log`，`479 passed in 145.97s`；兩份 `*.log` 依規定不納入 git commit）
- **涵蓋套件**：單元測試（`test_models.py`、`test_parser.py`、`test_console.py`、`test_validation.py`、`test_security.py`、`test_scheduler.py`、`test_cli.py`、`test_env_config.py`、`test_config_and_main.py`）、整合測試（`test_browser.py`、`test_captcha_assist.py`、`test_captcha_assist_browser.py`、`test_orchestrator.py`、`test_fake_server.py`）與 E2E／里程碑驗收（`test_e2e_cli.py`、`test_qa_m1_acceptance.py`、`test_qa_m2_acceptance.py`、`test_qa_m3_acceptance.py`）。
- **重跑命令**：
  - `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests`
  - `UV_CACHE_DIR=/tmp/uv-cache uv run mypy`
  - `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v`（於允許本機 `127.0.0.1` 迴環連線與 Chrome 啟動之環境執行）
