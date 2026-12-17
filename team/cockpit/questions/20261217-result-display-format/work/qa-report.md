status: draft

# QA 驗收與回歸測試報告（20261217-result-display-format）

- **執行角色**：`qa`
- **受測分支**：`feat/result-display-format`（相對於 `main` 異動 8 檔：`src/vghtpe_booking/{browser,console,models,parser}.py`、`tests/test_{browser,console,models,parser}.py`，`+1422 / -88`）
- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261217-005-qa-result-display-format.md`
- **完整測試日誌**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/work/qa-pytest.log`
- **驗收結論**：**PASS（全數通過，准予進入 Gate 2／PR 準備）**

---

## 一、靜態檢查與完整回歸測試結果

| 檢查項目 | 執行命令 | 環境 | 結果 | Provenance |
| --- | --- | --- | --- | --- |
| Lint 檢查 | `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests` | 沙盒內 | `All checks passed!`（exit 0） | `src/vghtpe_booking/*.py`, `tests/*.py` |
| 型別檢查 | `UV_CACHE_DIR=/tmp/uv-cache uv run mypy` | 沙盒內 | `Success: no issues found in 13 source files`（exit 0） | `pyproject.toml`, `src/vghtpe_booking/*.py` |
| 完整回歸測試（單元／整合／E2E／里程碑驗收） | `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v` | 允許 `127.0.0.1` 迴環連線環境 | **`479 passed in 144.19s (0:02:24)`**（exit 0，無 skipped/failed） | `work/qa-pytest.log:1-30` |

### `qa-pytest.log` 涵蓋測試套件明細（479 items，全數通過）
- **單元與靜態模型／解析／排版／安全／排程／CLI**：`tests/test_models.py`、`tests/test_parser.py`、`tests/test_console.py`、`tests/test_validation.py`、`tests/test_security.py`、`tests/test_scheduler.py`、`tests/test_cli.py`、`tests/test_env_config.py`、`tests/test_config_and_main.py`
- **整合測試（含 `FakeVghtpeServer` 與 Playwright 瀏覽器）**：`tests/test_browser.py`、`tests/test_captcha_assist.py`、`tests/test_captcha_assist_browser.py`、`tests/test_orchestrator.py`、`tests/test_fake_server.py`
- **E2E 與里程碑驗收**：`tests/test_e2e_cli.py`、`tests/test_qa_m1_acceptance.py`、`tests/test_qa_m2_acceptance.py`、`tests/test_qa_m3_acceptance.py`

> 註：沙盒預設封鎖本機 `127.0.0.1` 迴環連線，初次於沙盒執行 `pytest` 時在 `test_browser.py` 與 `test_captcha_assist.py` 觸發網路阻擋；依團隊規範改於允許本機迴環連線環境獨立重跑全套 `pytest -v` 並留存完整日誌於 `work/qa-pytest.log`，479 項測試全數通過。

---

## 二、逐項需求驗收（`brief.md` Q1–Q4 與任務卡檢查項目）

### 1. Q1：實站風格 10 欄結果頁解析與匿名化／空病歷號處理
- **驗證方式**：以含重複醫院標題、`跳到主要內容`、匿名化資料、10 欄表頭（`日期/星期/科別/時段/診間/醫師/序號/位置/狀態/取消預約`）、多筆 `已取消` 歷史列與 1 筆目標列之實站風格 HTML（含取消後 `病歷號：  姓名：  代碼：OK00` 空病歷號情境），分別送入 `parse_booking_result()` 與 `parse_cancel_result()` 實測（`src/vghtpe_booking/parser.py:49-72,574-958`）。
- **實測結果**：**通過**
  - `parse_booking_result()` 準確解析 `status_code == "OK00"`、`location == "第二門診"`、`room_number == "208"`、`queue_number == "088"`，並將全部 3 筆紀錄（2 筆 `已取消` + 1 筆 `已掛號`）完整保存至 `records`。
  - `parse_cancel_result()`（帶入 `target_visit_date`、`target_doctor_name`、`target_session`、`target_queue_number`）於空病歷號頁面仍準確抽取出 `status_code == "OK00"`、`visit_date == date(2027, 1, 4)`、`session == SessionPeriod.AFTERNOON`、`department == "心臟內科"`、`doctor_name == "陳醫師"`、`room_number == "208"`、`location == "第二門診"`、`queue_number == "088"` 及 2 筆全 `已取消` 之 `records`。
  - `src/vghtpe_booking/browser.py:623-644,800-808,857-865` 亦於就地取消與 `qryRes.do` 取消路徑透過 `_click_matched_cancel_and_parse()` 正確傳遞目標提示參數。

### 2. Q2：終端區塊排版與去除原頁單行傾印
- **驗證方式**：對上述結構化 `BookingResult` 與 `CancelResult` 呼叫 `format_booking_result(..., color=False)` 與 `format_cancel_result(..., color=False)`（`src/vghtpe_booking/console.py:368-430,513-581`）。
- **實測結果**：**通過**
  - 輸出清楚分段為「狀態標頭區塊 → 資訊卡（`[本次掛號資訊]`／`[已取消掛號資訊]`）→ CJK 寬度對齊表格（`[掛號紀錄]`／`[最新掛號紀錄]`）」，且正確標註 `已掛號（本次）` 與 `已取消（本次）`。
  - 輸出中已完全不再出現 `跳到主要內容`、`臺北榮民總醫院複診預約掛號查詢及取消服務`、`病歷號：`、`掛號紀錄查詢結果` 或整頁單行傾印文字。
  - 實測純文字渲染輸出：

```text
============================================================
[掛號成功]  代碼：OK00
============================================================
[本次掛號資訊]
  看診日期：2027-01-04（下午診）
  科別：心臟內科
  醫師：陳醫師
  診間：208
  位置：第二門診
  看診號：088

[掛號紀錄]
  日期        星期  午別    科別      醫師    診間  位置      序號  狀態
  ----------  ----  ------  --------  ------  ----  --------  ----  --------------
  2026-12-15  二    上午診  一般內科  周醫師  105   第一門診  040   已取消
  2026-12-16  三    下午診  眼科部    吳醫師  302   第三門診  019   已取消
  2027-01-04  一    下午診  心臟內科  陳醫師  208   第二門診  088   已掛號（本次）
```

```text
============================================================
[取消成功]  代碼：OK00
============================================================
[已取消掛號資訊]
  看診日期：2027-01-04（下午診）
  科別：心臟內科
  醫師：陳醫師
  診間：208
  位置：第二門診
  看診號：088

[最新掛號紀錄]
  日期        星期  午別    科別      醫師    診間  位置      序號  狀態
  ----------  ----  ------  --------  ------  ----  --------  ----  --------------
  2026-12-15  二    上午診  一般內科  周醫師  105   第一門診  040   已取消
  2027-01-04  一    下午診  心臟內科  陳醫師  208   第二門診  088   已取消（本次）
```

### 3. Q3：ANSI 色碼區塊區分與 `NO_COLOR`／非 TTY 相容性
- **驗證方式**：比對 `color=True` 與 `color=False` 輸出之 ANSI SGR 序列、正則剝除 `\x1b[...m` 後之字元一致性、非 TTY `output_fn` 行為，以及同時設定 `NO_COLOR=1` 與 `FORCE_COLOR=1` 時 `should_use_color()` 回傳值（`src/vghtpe_booking/console.py:36-65,432-440,583-591`）。
- **實測結果**：**通過**
  - **掛號成功（`color=True`）**：綠色標頭 `\x1b[1;42;30m[掛號成功]\x1b[0m` 與 `\x1b[1;32m代碼：OK00\x1b[0m`、粗綠看診號與本次掛號列 `\x1b[1;32m`、灰暗字歷史 `已取消` 列 `\x1b[90m`。
  - **取消成功（`color=True`）**：青色標頭 `\x1b[1;46;30m[取消成功]\x1b[0m` 與 `\x1b[1;36m代碼：OK00\x1b[0m`、粗黃本次已取消列 `\x1b[1;33m`、灰暗字歷史已取消列 `\x1b[90m`。
  - **掛號／取消失敗（`color=True`）**：紅色標頭 `\x1b[1;41;97m[掛號失敗]\x1b[0m`／`\x1b[1;41;97m[取消失敗]\x1b[0m`、紅框 `\x1b[1;31m` 與黃字原因分類 `\x1b[1;33m`。
  - 以 `re.sub(r"\x1b\[[0-9;]*m", "", colored)` 剝除色碼後與 `color=False` 純文字輸出完全一致。
  - `color=False`、非 TTY `notify_*`（自訂 `output_fn`）輸出皆含 **0 個 `\x1b[`** 逃脫碼；`NO_COLOR=1` 時 `should_use_color()` 優先回傳 `False`。

### 4. 安全防護：外部控制字元剝除與 `status_code` 秘密遮罩
- **驗證方式**：
  1. 構造含 `\x1b[31m` 與 `\x07` 之外部欄位（`status_code`、`doctor_name`、`detail`、`ResultRecord.department`／`doctor_name`／`status`）送入 `format_booking_result(..., color=False)`。
  2. 以含 `<div>代碼：MySecret99</div>` 之 HTML 與 `secrets=["MySecret99"]` 呼叫 `parse_booking_result()` 及 `parse_cancel_result()`。
- **實測結果**：**通過**
  - `format_booking_result(..., color=False)` 輸出中 `\x1b` 與 `\x07` 均完全剝除（`src/vghtpe_booking/console.py:68-80`）。
  - `parse_booking_result()` 與 `parse_cancel_result()` 回傳之 `status_code` 皆為 `"[REDACTED]"`，未外洩原始秘密字串（`src/vghtpe_booking/parser.py:721,906`、`src/vghtpe_booking/security.py:12,81-89`）。

### 5. Q4 與任務範圍／合規約束檢查
- **檔案數檢查**：`ls -1 src/vghtpe_booking/*.py` 共 **13 支檔案**（未增減模組）。
- **禁改檔案檢查**：`git diff main -- pyproject.toml README.md AGENTS.md CLAUDE.md` 無任何輸出（無新增依賴、未動正式文件）。
- **QA 邊界遵守**：未修改任何 `src/` 業務程式碼，亦未執行 `git commit`、`git push` 或 `gh pr create`。

---

## 三、重跑命令備查

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
UV_CACHE_DIR=/tmp/uv-cache uv run mypy
# 於允許本機 127.0.0.1 迴環連線環境執行：
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v
```
