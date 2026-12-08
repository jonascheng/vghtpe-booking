# VGHTPE Booking — 臺北榮總自動排程與人機協作掛號 CLI

以 Python（`uv` 管理）實作的臺北榮民總醫院（VGHTPE）複診自動排程、人機協作（HITL）可見瀏覽器掛號與取消 CLI 工具。

## 核心特色

- **自動排程與預熱喚醒**：依北榮「可預約 27 天內（含當日）門診、每日 `00:00`（`Asia/Taipei`）開放新名額」與當日截止時間（上午 `10:00`、下午 `15:00`、夜診 `19:00`）自動倒數；開放前預設提前 `180` 秒啟動瀏覽器預熱。
- **合規人機協作（HITL）**：自動導航、配對科別／醫師／日期午別與代填非驗證碼欄位；遇 Cloudflare Managed Challenge 或站內圖形驗證碼（`captcha.jpg`）時**一律暫停並提示使用者在可見瀏覽器視窗手動完成**（零破解、零 OCR、零反偵測繞過；連線實院時嚴禁 `--headless`）。
- **結果通知與回覆取消閉環**：透過 Console 清楚通知掛號成功（看診號碼、診間、日期午別、醫師）或失敗原因（額滿、停診、請假、逾時、驗證碼錯誤、重複掛號等）；掛號成功後若使用者輸入 `取消` / `cancel` / `y` / `yes`，即自動開啟 `qryRes.do` 協助完成取消掛號。
- **敏感個資零落盤**：身分證字號／新式居留證號、西元或民國出生年月日與選用網路掛號密碼僅透過 CLI 互動輸入並存放於記憶體（`SecretValue` `bytearray` 歸零），handler 層日誌全面遮罩，結束或 `Ctrl+C` 中斷即清除，不寫入磁碟。

## 環境需求

- Python `>= 3.12`
- [`uv`](https://docs.astral.sh/uv/)
- 本機已安裝 Google Chrome（預設 `channel="chrome"`），或已安裝 Playwright Chromium（`--browser-channel chromium`）

## 安裝與啟動

```bash
cd /Users/jonas/Git/personal/vghtpe-booking
uv sync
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

## 開發與測試

所有自動化測試皆使用本地 HTML Fixtures 與零外部流量的本地 `FakeVghtpeServer`（`127.0.0.1:0`），不會對真實醫院發送請求。

```bash
uv run pytest -v
uv run ruff check .
uv run mypy src
```

## 專案結構

```text
src/vghtpe_booking/
├── __main__.py       # `python -m vghtpe_booking` 入口
├── cli.py            # CLI 參數驗證、互動輸入與常駐入口
├── orchestrator.py   # 排程、預熱、開搶重試、通知與取消閉環編排
├── scheduler.py      # Asia/Taipei 27 天/00:00 開放與截止排程計算
├── browser.py        # BookingClient Protocol 與 Playwright HITL 引擎
├── parser.py         # 北榮頁面（科別／時段表／結果頁／查詢取消）純函式解析
├── vghtpe_config.py  # 集中式站台 URL、DOM Selector 與實院安全防護
├── console.py        # Console 通知與取消確認／重試互動
├── models.py         # 領域模型與結果狀態
├── validation.py     # 身分證／居留證與西元／民國日期驗證
└── security.py       # 記憶體秘密歸零與 handler 層日誌遮罩
```
