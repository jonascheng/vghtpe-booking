status: draft

# Milestone 1 獨立品質保證與驗收報告（QA）

- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261208-006-qa-m1.md`
- **執行角色**：`qa`
- **案卷**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking`
- **完整測試與檢查紀錄**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/qa-m1.log`
- **新增獨立 QA 驗收測試**：`/Users/jonas/Git/personal/vghtpe-booking/tests/test_qa_m1_acceptance.py`
- **驗收結論**：**Milestone 1 驗收通過**（0 未解缺陷；全套 151 項測試、`ruff check .`、`mypy src` 與子行程實跑 CLI 皆通過）

---

## 1. 驗收項目總覽與證據（Provenance）

| # | 驗收項目 | 結果 | 證據／Provenance |
| --- | --- | --- | --- |
| 1 | 全套單元／整合／QA 驗收測試回歸（`pytest`） | **通過（151 passed in 0.50s）** | 原有 119 項單元／整合測試 + 新增 32 項獨立 QA 驗收測試（`tests/test_qa_m1_acceptance.py:1-455`），完整輸出見 `work/qa-m1.log` |
| 2 | 程式碼風格與靜態檢查（`ruff check .`） | **通過（All checks passed!）** | `pyproject.toml:29-37`（規則 `E, F, I, UP, B, SIM, RUF`），輸出見 `work/qa-m1.log` |
| 3 | 嚴格型別檢查（`mypy src`） | **通過（Success: no issues found in 7 source files）** | `pyproject.toml:39-44`（`strict = true`, `warn_unreachable = true`），輸出見 `work/qa-m1.log` |
| 4 | 子行程實跑 CLI entrypoint（`uv run --no-sync vghtpe-booking`） | **通過** | 驗證 `--help`（exit 0）、無 TTY 管線 stdin/stdout 互動與錯誤重試不回顯、真實 PTY 互動密碼不回顯（`getpass`）、無效 `--prewarm-seconds`（`-1`, `-0.01`, `nan`, `inf`, `-inf`, `not-a-number`）皆回傳非 0（exit 2）且不觸發互動提問、Ctrl+C（`SIGINT`）優雅中斷不吐 traceback、工作目錄 `cwd` 零寫檔（`tests/test_qa_m1_acceptance.py:55-227`、`work/qa-m1.log`） |
| 5 | 跨月、跨年、閏年 27 天排程與當日三時段截止時間邊界 | **通過** | 實測跨月（`2026-05-01` → `2026-04-04`、`2026-03-31` → `2026-03-04`）、跨年（`2027-01-01` → `2026-12-05`、`2027-01-27` → `2026-12-31`）、閏年（`2024-02-29` → `2024-02-02`、`2024-03-27` → `2024-02-29`）、平年（`2025-03-27` → `2025-02-28`）、`prewarm_seconds=0`／`86400` 排程喚醒，及上午 `09:59:59.999999` vs `10:00:00`、下午 `14:59:59.999999` vs `15:00:00`、夜診／不限 `18:59:59.999999` vs `19:00:00`（`tests/test_qa_m1_acceptance.py:230-385`） |
| 6 | 台灣身分證／新式居留證與西元／民國生日邊界與遮罩 | **通過** | 實測多縣市字母權重（`A, B, F, I, O, W, Z`）、男女與新式居留證（`1, 2, 8, 9`）、檢核碼錯誤拒絕、小寫空白正規化；實測西元 `1900-01-01` 下限與 `1900-02-29` 非閏年拒絕、`1899-12-31` 拒絕、民國元年 `1912-01-01`（`0010101`／`1-1-1`）、閏年民國 `089-02-29` vs `088-02-29`、當日生日合法／明日拒絕、2 碼民國年變體日誌 `[REDACTED]` 遮罩（`tests/test_qa_m1_acceptance.py:388-455`） |
| 7 | 獨立性與邊界檢查（未改動 `src/**` 與正式文件） | **通過** | `git status --short` 確認 `src/**` 未被 QA 修改，且正式文件（`AGENTS.md`）無變動（`work/qa-m1.log`） |

---

## 2. 補充觀察紀錄（非缺陷，供後續里程碑參考）

1. **CLI 啟動入口方式**：`pyproject.toml:8-9` 定義 console script `vghtpe-booking = "vghtpe_booking.cli:main"`，`uv run --no-sync vghtpe-booking` 可正常執行；套件內未設 `src/vghtpe_booking/__main__.py`，故直接執行 `python -m vghtpe_booking` 會回報 `No module named vghtpe_booking.__main__`（不影響 M1 規格需求）。
2. **`getpass` 與控制終端（TTY）行為**：`src/vghtpe_booking/cli.py:61,183` 使用標準庫 `getpass.getpass`。於真實互動終端（PTY）下可正確關閉回顯隱藏網路掛號密碼；若在具備控制終端（`/dev/tty`）的 shell 中僅重導 `stdin` 管線而未脫離 session，`getpass` 依 POSIX 慣例會向 `/dev/tty` 讀取輸入。此為預期行為，自動化測試須於 PTY 或無控制終端（`start_new_session=True`）環境執行。

---

## 3. 重跑命令

```bash
cd /Users/jonas/Git/personal/vghtpe-booking
uv run --no-sync pytest -v
uv run --no-sync ruff check .
uv run --no-sync mypy src
```


---

# Milestone 2 獨立品質保證與驗收報告（QA）

- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261208-011-qa-m2.md`
- **執行角色**：`qa`
- **案卷**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking`
- **完整測試與檢查紀錄**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/qa-m2.log`
- **新增獨立 QA 驗收測試**：`/Users/jonas/Git/personal/vghtpe-booking/tests/test_qa_m2_acceptance.py`
- **驗收結論**：**Milestone 2 驗收通過**（0 未解缺陷；全套 M1 + M2 + Fake Server + 真實本機 Chrome 共 191 項測試、`ruff check .`、`mypy src` 與合規／個資檢查全數通過）

---

## 1. M2 驗收項目總覽與證據（Provenance）

| # | 驗收項目 | 結果 | 證據／Provenance |
| --- | --- | --- | --- |
| 1 | 完整回歸測試：`uv run --no-sync pytest -v`（含全部 M1 + M2 + Fake Server + 真實本機 Chrome 整合測試） | **通過（191 passed in 6.39s）** | 既有 M1+M2 185 項測試 + 新增 6 項 M2 獨立 QA 驗收測試（`tests/test_qa_m2_acceptance.py:1-331`），完整輸出見 `work/qa-m2.log` |
| 2 | 程式碼風格與靜態檢查（`ruff check .`） | **通過（All checks passed!）** | `pyproject.toml:29-37`，輸出見 `work/qa-m2.log` |
| 3 | 嚴格型別檢查（`mypy src`） | **通過（Success: no issues found in 11 source files）** | `pyproject.toml:39-44`（覆蓋 11 個 `src/vghtpe_booking/*.py` 模組），輸出見 `work/qa-m2.log` |
| 4 | Fake Server + 真實 Chrome：額滿／停診／請假／額滿關診／已逾時間門診直返失敗且不誤觸 CAPTCHA 暫停 | **通過** | 以 `FakeVghtpeServer` + 本機 Chrome（`channel="chrome"`, `headless=True`）驗證 `李大華`（`FULL`）、`張志明`/`陳美麗`/`林建宏`（`CLOSED_OR_LEAVE`）、`黃雅婷`（`PAST_CUTOFF`）皆直返對應 `FailureReason` 且 `on_captcha_required` 觸發 0 次（`tests/test_qa_m2_acceptance.py:72-111`、`work/qa-m2.log`） |
| 5 | Fake Server + 真實 Chrome：錯誤驗證碼與重複掛號精準回傳 `CAPTCHA_INVALID` / `DUPLICATE_BOOKING` | **通過** | 依序測試誤填驗證碼 `9999` → `FailureReason.CAPTCHA_INVALID` 且未新增預約；正確 `1234` → 掛號成功（看診號 `23`）；再次同診同人送出 → `FailureReason.DUPLICATE_BOOKING`（`tests/test_qa_m2_acceptance.py:114-172`、`work/qa-m2.log`） |
| 6 | Fake Server + 真實 Chrome：多筆預約取消情境下，只取消指定門診且保留另一筆預約 | **通過** | 以真實 Chrome 依序跨頁預約第 1 頁 `2026-12-20 上午`（`2026122004601`）與第 2 頁 `2027-01-03 下午`（`2027010304602`，同醫師 `王小明`），指定取消第 2 筆並自動確認 JS `confirm` dialog 後，驗證 `2027010304602` 已移除且 `2026122004601` 仍保留於 `server.state.booked_keys`（`tests/test_qa_m2_acceptance.py:175-229`、`work/qa-m2.log`） |
| 7 | `python -m vghtpe_booking --help` 子行程運作與零寫檔 | **通過** | 子行程執行 `python -m vghtpe_booking --help` 回傳 exit code `0`、輸出含 `--prewarm-seconds` 且工作目錄零寫檔（`tests/test_qa_m2_acceptance.py:56-69`、`work/qa-m2.log`） |
| 8 | 靜態與實測合規驗證（零破解／繞過、零真實醫院連線、個資零洩漏） | **通過** | 全數 `src/vghtpe_booking/*.py` 掃描無 OCR／CAPTCHA 求解／stealth 繞過碼；`allow_live_hospital=False` 攔截實院 URL 並阻止啟動瀏覽器；`parse_booking_result`、`parse_cancel_result` 與 `vghtpe_booking.browser` logger 於 `safe_logging_scope` 下對證號、西元／民國生日變體與密碼皆遮罩為 `[REDACTED]`（`tests/test_qa_m2_acceptance.py:232-331`、`work/qa-m2.log`） |
| 9 | 獨立性與邊界檢查（未改動 `src/**` 與正式文件） | **通過** | `git status --short` 確認 `src/**` 未被 QA 修改，且正式文件（`AGENTS.md`）無變動（`work/qa-m2.log`） |

---

## 2. M2 執行環境備註

- 本地 `FakeVghtpeServer`（`127.0.0.1:0`）與真實系統 Chrome 整合測試需在允許本機 TCP 迴環連線的環境下執行；完整 191 項測試結果已於允許迴環連線環境實跑通過並留存於 `work/qa-m2.log`。

---

## 3. M2 重跑命令

```bash
cd /Users/jonas/Git/personal/vghtpe-booking
uv run --no-sync pytest -v
uv run --no-sync ruff check .
uv run --no-sync mypy src
uv run --no-sync python -m vghtpe_booking --help
```


---

# Milestone 3 與最終全專案回歸驗收報告（QA）

- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261208-016-qa-m3-final.md`
- **執行角色**：`qa`
- **案卷**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking`
- **完整最終測試紀錄**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/qa-final.log`
- **新增最終 QA 驗收測試**：`/Users/jonas/Git/personal/vghtpe-booking/tests/test_qa_m3_acceptance.py`
- **最終驗收結論**：**最終驗收通過（可進入交付準備）**（0 未解缺陷；全專案 M1 + M2 + M3 共 227 項單元／整合／QA／E2E／真實 Chrome 測試、`ruff check .`、`mypy src`、子行程安全邊界與合規掃描全數通過）

---

## 1. 最終全套回歸與靜態檢查（Provenance）

| # | 檢查項目 | 結果 | 證據／Provenance |
| --- | --- | --- | --- |
| 1 | 完整回歸測試：`uv run --no-sync pytest -v`（允許本機迴環連線環境） | **通過（227 passed in 15.11s）** | 涵蓋 M1 + M2 + M3 既有 218 項測試及新增 9 項（含參數化）M3 最終 QA 測試（`tests/test_qa_m3_acceptance.py:1-353`），完整輸出見 `work/qa-final.log` |
| 2 | 程式碼風格檢查：`uv run --no-sync ruff check .` | **通過（All checks passed!）** | `pyproject.toml:29-37`，輸出見 `work/qa-final.log` |
| 3 | 嚴格型別檢查：`uv run --no-sync mypy src` | **通過（Success: no issues found in 12 source files）** | 覆蓋全數 12 個 `src/vghtpe_booking/*.py` 模組（`pyproject.toml:39-44`），輸出見 `work/qa-final.log` |

---

## 2. 子行程與安全邊界實測

| # | 子行程測試命令 | 實測退出碼／結果 | 證據／Provenance |
| --- | --- | --- | --- |
| 1 | `uv run --no-sync vghtpe-booking --base-url https://www6.vghtpe.gov.tw./reg --headless` | **exit 2**（不觸發輸入、零寫檔） | `tests/test_qa_m3_acceptance.py:88-107`、`work/qa-final.log` |
| 2 | `uv run --no-sync vghtpe-booking --base-url www6.vghtpe.gov.tw/reg --headless` | **exit 2**（拒絕無 scheme URL） | `tests/test_qa_m3_acceptance.py:88-107` |
| 3 | `uv run --no-sync vghtpe-booking --base-url ftp://127.0.0.1/reg` | **exit 2**（僅允許 `http`/`https`） | `tests/test_qa_m3_acceptance.py:88-107`、`work/qa-final.log` |
| 4 | `uv run --no-sync vghtpe-booking --open-retry-interval 0.5` | **exit 2**（拒絕低於 1.2s 節流間隔） | `tests/test_qa_m3_acceptance.py:88-107`、`work/qa-final.log` |
| 5 | `uv run --no-sync vghtpe-booking --open-retry-attempts 0` | **exit 2**（拒絕小於 1 之重試次數） | `tests/test_qa_m3_acceptance.py:88-107`、`work/qa-final.log` |
| 6 | `uv run --no-sync python -m vghtpe_booking --help` 與 `uv run --no-sync vghtpe-booking --help` | **皆回傳 exit 0**（含 `--prewarm-seconds`、`--dry-run`、零寫檔） | `tests/test_qa_m3_acceptance.py:54-79`、`work/qa-final.log` |

---

## 3. 全專案 4 項核心需求逐條對照驗收（對照 `brief.md` 目標 1–4）

| 目標 | 規格要求 | 驗收結果與證據（Provenance） |
| --- | --- | --- |
| **目標 1** | Python (`uv`) 專案、`pyproject.toml`、`uv.lock`、可重現環境與零正式文件改動 | **通過**：`pyproject.toml` 與 `uv.lock` 齊全且可執行 `vghtpe-booking` 與 `python -m vghtpe_booking`；`git status --short` 確認 `AGENTS.md` 無變動、無未授權 `README.md` / `CLAUDE.md`（`tests/test_qa_m3_acceptance.py:54-79`、`work/qa-final.log`）。 |
| **目標 2** | 依身分證字號／新式居留證、出生年月日（西元／民國）、科別、複診日期、看診醫生自動排程並於開放時以 HITL 可見瀏覽器完成掛號 | **通過**：以新式居留證（`a800000014`）、2 碼民國生日（`79/05/02`）、民國複診日期（`116-01-03`）、選用網路密碼（`Pass1234`），從 `2026-12-06 23:56:00` 排程預熱通過 Cloudflare、於 `2026-12-07 00:00:00` 開放時以真實 Chrome（`FakeVghtpeServer`）完成第 2 頁時段掛號；另有 `test_e2e_cli_h3_retry_and_abort_cleanup` 驗證 `SLOT_NOT_FOUND` 重試成功（`tests/test_qa_m3_acceptance.py:110-200`、`tests/test_e2e_cli.py:29-107, 196-292`）。 |
| **目標 3** | Console 通知掛號成功（看診號／診間／日期／醫師）或明確失敗原因（全段無明文個資外洩、零寫檔） | **通過**：成功通知含 `掛號成功`、`看診號：15`、`208診間`；失敗實測涵蓋 `CLOSED_OR_LEAVE`（`陳美麗` 請假休診）與 `FULL`，全程 Console 輸出與日誌皆不含證號、西元／民國生日變體或密碼，工作目錄 `tmp_path` 檔案數為 0（`tests/test_qa_m3_acceptance.py:173-199, 252-267`、`tests/test_e2e_cli.py:177-194`）。 |
| **目標 4** | 掛號成功後使用者回覆取消即自動執行 HITL 取消流程並回報結果（並驗證保留不取消、取消驗證碼重試與 Ctrl+C 清理） | **通過**：回覆「取消」自動進入 `qryRes.do` HITL 取消並回報 `取消成功`（`server.state.booked_keys` 確實移除）；回覆「保留」則保留預約並正常退出 0；取消驗證碼錯誤後可重試取消成功；取消重試提問按 Ctrl+C 回傳 `130` 並清理瀏覽器與記憶體敏感資料（`tests/test_qa_m3_acceptance.py:140-221, 269-340`、`tests/test_e2e_cli.py:109-176`）。 |

---

## 4. 合規與獨立性確認

- **零破解／繞過實作**：`grep` 掃描全數 `src/vghtpe_booking/*.py`（12 檔）與 `tests/test_qa_m3_acceptance.py:343-353` 確認無 OCR、CAPTCHA solver 或 stealth 繞過碼（`NO_BYPASS_OR_OCR_IN_SRC`，見 `work/qa-final.log`）。
- **零真實醫院自動連線**：所有整合與 E2E 測試皆對本地 `127.0.0.1:0` `FakeVghtpeServer` 執行，且 `allow_live_hospital=False` 與 CLI 實院 `--headless` 防護已驗證通過。
- **獨立性**：`src/**` 與正式文件（`AGENTS.md`）未遭 QA 修改（`work/qa-final.log`）。

---

## 5. 最終重跑命令

```bash
cd /Users/jonas/Git/personal/vghtpe-booking
uv run --no-sync pytest -v
uv run --no-sync ruff check .
uv run --no-sync mypy src
```
