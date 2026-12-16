status: draft

# 支援 `.env` 自動設定與帶入（減少重複人工輸入）

- **提問者／原話**：老闆（Jonas）— 「基於目前的branch幫我調整設計成可以支援.env設定，如果使用者有設定就自動帶入，不用人工再填寫一次」
- **分支基準**：`feat/captcha-assist`
- **閘門 1 核准**：老闆於 `2026-12-11T07:55:43+08:00` 審閱設計共識摘要後回覆「`ok`」。
- **閘門 3 核准（正式文件 `README.md`）**：老闆於第二輪 Q10（含更新 `README.md` 與 `ADR 0001` 修訂註記）於 `2026-12-11T07:55:17+08:00` 回覆「`per rec`」，並於 `2026-12-11T07:55:43+08:00` 回覆「`ok`」核准修改 `README.md`。

## 共識設計規格

1. **載入與優先序**：
   - 程式啟動時自動尋找並讀取工作目錄 `./.env`（內建輕量 `.env` parser，不新增外部執行期依賴；檔案不存在時靜默略過）。
   - 優先序：`CLI 旗標 > os.environ（含 shell export / uv --env-file）> .env 檔案 > 程式預設值`。
   - 新增互斥 CLI 旗標：`--env-file PATH`（顯式指定但檔案不存在時 fail-fast 報錯）、`--no-env`（略過讀取 `.env` 檔，僅讀 `os.environ` 與互動輸入）。
2. **支援 `.env` 的變數清單**：
   - **7 個掛號欄位**（有設跳過互動提問、未設才互動問）：
     - `VGHTPE_NATIONAL_ID`（身分證或新式居留證號）
     - `VGHTPE_BIRTH_DATE`（出生年月日，`YYYY-MM-DD` 或民國 `YYY-MM-DD`）
     - `VGHTPE_DEPARTMENT`（掛號科別）
     - `VGHTPE_VISIT_DATE`（複診日期）
     - `VGHTPE_DOCTOR_NAME`（看診醫師姓名）
     - `VGHTPE_SESSION`（看診午別：`上午` / `下午` / `夜診` / `不限`）
     - `VGHTPE_WEB_PASSWORD`（網路掛號密碼，選填；未定義該 key 才問，有寫且為空值 `VGHTPE_WEB_PASSWORD=` 視為「明確無密碼」並跳過詢問）
   - **執行參數與模型設定**（`--headless`、`--dry-run` 維持僅限 CLI 旗標）：
     - `VGHTPE_PREWARM_SECONDS`、`VGHTPE_BROWSER_CHANNEL`、`VGHTPE_BASE_URL`、`VGHTPE_OPEN_RETRY_ATTEMPTS`、`VGHTPE_OPEN_RETRY_INTERVAL`、`GEMINI_MODEL`（另保留既有 `GEMINI_API_KEY`）。
3. **驗證、摘要與安全性**：
   - **Fail-fast**：`.env` 帶入值格式不合法、執行參數不合法、或複診日期排程檢查未通過時，直接報錯退出（exit code 2／1），不退回 `input()` 重問；錯誤訊息只提變數／欄位名稱，不印出敏感值。
   - **遮罩摘要**：帶入後印出設定摘要（身分證／生日／密碼一律遮罩，科別／日期／醫師／午別明文顯示），不額外暫停等按 Enter，直接進入排程或 `--dry-run`。
   - **權限檢查與提示**：讀取 `.env` 時若 POSIX 權限對同群組或其他人可讀（`mode & 0o077 != 0`），印出建議 `chmod 600 <檔案>` 警告（僅警告、不阻擋）；啟動提示語區分「記憶體敏感資料結束即清除」與「本機 `.env` 由使用者保管」。
4. **文件與範本**：
   - 新增 `.env.example`（僅註解與空鍵）。
   - 更新 `README.md` 與 `docs/adr/0001-captcha-assist-human-submit.md` 修訂註記；`GLOSSARY.md` 維持不變。

## 子問題（每條能被證偽）

1. **Q1（載入與優先序）**：程式是否能正確解析 `.env`（註解、空行、引號、`export ` 前綴等），並嚴格遵守 `CLI > os.environ > .env > default` 與 `--env-file` / `--no-env` 互斥行為？
   - *證偽標準*：`.env` 覆蓋了已存在的 `os.environ`、CLI 旗標未能覆蓋 `.env`、或顯式 `--env-file` 缺檔未 fail-fast 即證偽。
2. **Q2（部分／全部預填與空密碼語意）**：是否僅針對未設定的掛號欄位進行互動詢問，且能正確區分「未定義 `VGHTPE_WEB_PASSWORD`（問）」與「`VGHTPE_WEB_PASSWORD=`（不問、無密碼）」？
   - *證偽標準*：已設定的欄位仍跳出詢問、或空字串密碼仍跳出詢問即證偽。
3. **Q3（Fail-fast 與敏感個資安全）**：`.env` 值驗證失敗時是否 fail-fast 退出且不洩漏身分證／生日／密碼至錯誤訊息或 log？權限過寬時是否發出 `chmod 600` 警告？帶入後是否印出遮罩摘要並正確註冊進 `SecretRegistry` 且結束時清除？
   - *證偽標準*：錯誤訊息或 log 出現明文敏感值、驗證失敗卡在 `input()`、或權限 `0644` 未警告即證偽。

## 假設與推翻條件

| 假設 | 什麼結果會推翻它 | 緩解設計 |
| --- | --- | --- |
| H1：現有 `cli.py` 與 `tests/` 未依賴「一定要從 `input_fn` 讀取全部 7 欄」的環境污染 | 測試環境剛好存在 `VGHTPE_*` 或 `./.env` 導致既有互動測試跳過輸入 | 測試中使用隔離環境映射或 `--no-env`／顯式 `env` 參數注入，不依賴真實 CWD `.env` |
| H2：內建輕量 `.env` parser 足以涵蓋常見格式（`KEY=VALUE`、單雙引號、`#` 註解、`export`） | 需要多行私鑰或複雜變數展開語法 | 目前所有欄位皆為單行短字串；註明僅支援標準單行 `KEY=VALUE` |

## 資料源與預估成本
- **資料源**：現有 `src/vghtpe_booking/`、`tests/`、本機 `uv run pytest` / `ruff` / `mypy`。
- **成本**：純本機程式與測試修改，零外部 API 呼叫、零新 PyPI 依賴。
