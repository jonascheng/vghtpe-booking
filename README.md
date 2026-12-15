# VGHTPE Booking — 臺北榮總自動排程與人機協作掛號 CLI

以 Python（`uv` 管理）實作的臺北榮民總醫院（VGHTPE）複診自動排程、人機協作（HITL）可見瀏覽器掛號與取消 CLI 工具。

## 核心特色

- **自動排程與預熱喚醒**：依北榮「可預約 27 天內（含當日）門診、每日 `00:00`（`Asia/Taipei`）開放新名額」與當日截止時間（上午 `10:00`、下午 `15:00`、夜診 `19:00`）自動倒數，倒數提示以中文可讀格式顯示剩餘時間（例如 `1 小時 28 分 17 秒`）；開放前預設提前 `180` 秒啟動瀏覽器預熱。
- **合規人機協作（HITL）**：自動導航、配對科別／醫師／日期午別與代填非驗證碼欄位。遇 Cloudflare Managed Challenge **一律暫停並提示使用者在可見瀏覽器視窗手動完成**；遇站內圖形驗證碼（`captcha.jpg`）時由 Gemini API 辨識並代填驗證碼欄，**由使用者核對後親自按 Enter 送出，工具永遠不替使用者送出含驗證碼的表單**；辨識做不到時自動退回手動輸入（零反偵測繞過；連線實院時嚴禁 `--headless`）。見 [驗證碼代填](#驗證碼代填) 與 [ADR 0001](docs/adr/0001-captcha-assist-human-submit.md)。
- **結果通知與回覆取消閉環**：透過 Console 清楚通知掛號成功（看診號碼、診間、日期午別、醫師）或失敗原因（額滿、停診、請假、逾時、驗證碼錯誤、重複掛號等）；掛號成功後若使用者輸入 `取消` / `cancel` / `y` / `yes`，優先於掛號結果頁（`queryResultReturn.do`）原位定位並點選取消掛號，僅在無法原位定位該筆預約時才回退至 `qryRes.do` 協助完成取消。
- **敏感個資記憶體保護與即時中斷**：身分證字號／新式居留證號、西元或民國出生年月日與選用網路掛號密碼於執行期間僅存放於記憶體（`SecretValue` `bytearray` 歸零），handler 層日誌全面遮罩，結束或等待／掛號期間按 `Ctrl+C` 即時中斷即清除（TTY 監聽支援 Kitty CSI-u 協定與注音輸入法狀態下的 `Ctrl+C`）。若使用選用 `.env` 預填設定，本機 `.env` 檔案由使用者自行保管（程式會檢查 POSIX 權限並在過寬時提示 `chmod 600`）。

## 環境需求

- Python `>= 3.12`
- [`uv`](https://docs.astral.sh/uv/)
- 本機已安裝 Google Chrome（預設 `channel="chrome"`），或已安裝 Playwright Chromium（`--browser-channel chromium`）

## 安裝與啟動

```bash
cd vghtpe-booking
uv sync
```

### 使用 Makefile（推薦）

專案根目錄提供 [`Makefile`](Makefile)，可簡化日常檢查與啟動：

```bash
make                  # 或 make help：顯示可用指令與 ENV_FILE 範例
make dry-run          # 僅驗證 .env／輸入與計算排程（不開瀏覽器）
make run              # 正式啟動掛號排程（macOS 自動加 caffeinate -i 防睡眠）
make test             # 執行完整測試套件
make lint             # 執行 ruff 與 mypy 檢查

# 選用參數：指定自訂環境檔
make dry-run ENV_FILE=.env.mom
make run ENV_FILE=.env.mom
```

### 1. Dry-Run（僅驗證輸入與查看排程時刻，不開瀏覽器）

```bash
uv run vghtpe-booking --dry-run
```

### 2. 實際排程與掛號

```bash
uv run vghtpe-booking
# 或以模組啟動：
uv run python -m vghtpe_booking
```

依互動提示輸入：
1. 身分證字號或新式居留證號
2. 出生年月日（支援西元如 `1990-05-20`／`19900520` 或民國如 `79/05/20`／`0790520`）
3. 掛號科別（名稱或代碼，如 `心臟內科`）
4. 複診日期（西元或民國）
5. 看診醫師姓名
6. 看診午別（`上午` / `下午` / `夜診` / `不限`）
7. 網路掛號密碼（若曾設定則不回顯輸入；未設定直接按 Enter 略過）

### 使用 `.env` 自動帶入設定（選用）

可複製範本 `.env.example` 為 `.env` 預先填寫固定欄位，減少重複人工輸入：

```bash
cp .env.example .env
chmod 600 .env
```

- **自動載入與優先序**：程式啟動時會自動讀取工作目錄 `./.env`（僅支援標準單行 `KEY=VALUE`、註解與 `export` 前綴；檔案不存在時靜默略過）。優先序為 **`CLI 旗標 > 環境變數（os.environ / shell export / uv --env-file）> .env 檔案 > 程式預設值`**。
- **部分／全部帶入**：支援 7 個掛號欄位（`VGHTPE_NATIONAL_ID`、`VGHTPE_BIRTH_DATE`、`VGHTPE_DEPARTMENT`、`VGHTPE_VISIT_DATE`、`VGHTPE_DOCTOR_NAME`、`VGHTPE_SESSION`、`VGHTPE_WEB_PASSWORD`）與常用設定（`VGHTPE_PREWARM_SECONDS`、`VGHTPE_BROWSER_CHANNEL`、`VGHTPE_BASE_URL`、`VGHTPE_OPEN_RETRY_ATTEMPTS`、`VGHTPE_OPEN_RETRY_INTERVAL`、`GEMINI_MODEL`、`GEMINI_API_KEY`）。`--headless` 與 `--dry-run` 僅限 CLI 旗標。
- **密碼空值語意**：未定義 `VGHTPE_WEB_PASSWORD` 時會於終端機互動詢問；若在 `.env` 明確寫 `VGHTPE_WEB_PASSWORD=`（空值）則視為「明確無密碼」並跳過詢問。
- **安全與 Fail-fast**：
  - `.env` 帶入值格式不合法或排程檢查未通過時，直接報錯退出（exit code `2` 或 `1`），不退回互動重問，且錯誤訊息不回顯敏感值。
  - 帶入後會先印出**遮罩設定摘要**（身分證／生日／密碼一律遮罩，科別／日期／醫師／午別明文顯示），不需額外按 Enter 即進入排程或 `--dry-run`。
  - 若 `.env` 的 POSIX 權限對同群組或其他人可讀（`mode & 0o077 != 0`），啟動時會發出 `chmod 600` 警告。

### 驗證碼代填

圖形驗證碼出現時，工具只對驗證碼圖做元素截圖（僅在記憶體，不落盤），連同固定提示詞送 Google Gemini API 辨識，把結果填進驗證碼欄並全選，終端機印出 `[人機協作] 已代填圖形驗證碼，請核對後按 Enter 送出`。請核對後自行在瀏覽器按 Enter 送出；**工具不會自己送出**。

- **前置**：在工作目錄 `.env` 放一行 `GEMINI_API_KEY=你的金鑰`（或透過環境變數提供；`.env` 已被 `.gitignore` 排除，建議 `chmod 600 .env`）。程式啟動時會自動載入 `./.env`（亦可使用 `--env-file` 指定路徑，或透過 `uv run --env-file .env` / shell `export` 覆蓋）。不要把金鑰寫在命令列。模型預設 `gemini-4-hydrogen`，可透過 `GEMINI_MODEL` 或 `VghtpeConfig.gemini_model` 調整。
- **隱私**：驗證碼圖會送到 Google Gemini API；只送圖與固定提示詞，不含網址、cookie、階段名或任何個資。**免費層級的內容會被 Google 用於改進產品**，付費層級不會（見 [ADR 0001](docs/adr/0001-captcha-assist-human-submit.md)）。Google 那端的留存本工具管不到。
- **退回手動**：沒設金鑰（預熱時就會先預告一次）、逾時（預設 10 秒）、服務錯誤、模型回的不是 3 到 8 個英數字元（含模型拒絕作答）、截圖失敗、驗證碼欄已有內容時，會先印 `[驗證碼代填] 無法自動辨識（原因），請手動輸入。`，再回到原本的手動提示，掛號結果不受影響。每張驗證碼至多一個請求，不重試。
- **邊界（請知悉）**：代填時工具設定驗證碼欄的值，並對該欄發出一個 `input` 事件，讓頁面知道值變了；工具本身不點送出、不按 Enter、不呼叫送出。但院方頁面若自己寫了「驗證碼欄一變動就送出表單」的腳本，代填當下頁面會自行送出，你來不及核對。本機假站驗過會如此；實站是否有這類腳本沒有驗過。你可以用瀏覽器開發者工具檢查 `inputCode` 欄的事件監聽器。維持現狀是 Jonas 2026-12-10 的決定（見 [ADR 0001](docs/adr/0001-captcha-assist-human-submit.md)）。
- **不做的事**：不自動送出、不處理 Cloudflare 驗證、被站方退回後不自動重辨（取消階段你選擇重試時才會對新圖再代填一次）。

### CLI 參數一覽

| 參數 | 預設值 | 說明 |
| --- | --- | --- |
| `--prewarm-seconds` | `180.0` | 開搶前提前預熱喚醒秒數（須 `>= 0` 有限數） |
| `--base-url` | `https://www6.vghtpe.gov.tw/reg` | 站台基底 URL（限 `http://` 或 `https://` 且含有效主機名） |
| `--browser-channel` | `chrome` | 瀏覽器通道（`chrome` 或 `chromium`） |
| `--headless` | `False` | 無頭模式（僅限本地測試伺服器；連線實院時會拒絕並退出 `2`） |
| `--open-retry-attempts` | `3` | 剛開放查無時段（`SLOT_NOT_FOUND`）之最大重試次數（`>= 1`） |
| `--open-retry-interval` | `1.5` | 重試間隔秒數（須 `>= 1.2` 秒以遵守節流） |
| `--dry-run` | `False` | 僅檢查輸入與計算排程計畫，不開啟瀏覽器 |
| `--env-file` | `None` | 指定 `.env` 設定檔路徑（與 `--no-env` 互斥；未指定時自動讀取 `./.env`） |
| `--no-env` | `False` | 略過讀取 `.env` 檔案，僅使用環境變數與互動輸入（與 `--env-file` 互斥） |

## 開發與測試

所有自動化測試皆使用本地 HTML Fixtures 與零外部流量的本地 `FakeVghtpeServer`（`127.0.0.1:0`），不會對真實醫院發送請求。

```bash
make test             # 等同 uv run pytest -v
make lint             # 等同下列 ruff 與 mypy 檢查
# 或直接執行：
uv run pytest -v
uv run ruff check src tests
uv run mypy
```

## 專案結構

```text
├── Makefile              # 常用啟動（run / dry-run，含 macOS caffeinate -i）、test 與 lint 指令
└── src/vghtpe_booking/
    ├── __main__.py       # `python -m vghtpe_booking` 入口
    ├── cli.py            # CLI 參數驗證、互動輸入、訊號／即時中斷處理與常駐入口
    ├── orchestrator.py   # 排程、預熱、開搶重試、通知與取消閉環編排
    ├── scheduler.py      # Asia/Taipei 27 天/00:00 開放與截止排程計算
    ├── browser.py        # BookingClient Protocol 與 Playwright HITL 引擎
    ├── captcha_assist.py # 圖形驗證碼辨識器（Gemini API，標準函式庫 HTTP，只辨識不送出）
    ├── parser.py         # 北榮頁面（科別／時段表／結果頁／查詢取消）純函式解析
    ├── vghtpe_config.py  # `.env` 載入與權限檢查、集中式站台 URL、DOM Selector 與實院安全防護
    ├── console.py        # Console 通知、中文倒數格式、TTY 即時中斷監聽與取消確認／重試互動
    ├── models.py         # 領域模型與結果狀態
    ├── validation.py     # 身分證／居留證與西元／民國日期驗證
    └── security.py       # 記憶體秘密歸零與 handler 層日誌遮罩
```
