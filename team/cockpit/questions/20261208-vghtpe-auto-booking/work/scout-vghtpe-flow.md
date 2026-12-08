status: draft

# VGHTPE 臺北榮民總醫院網路掛號系統公開資訊考證報告

- **任務卡**：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/tasks/20261208-001-scout-vghtpe-flow.md`
- **調查方式**：`search_web` 公開網路搜尋 + `github-mcp-server` 公開開源專案交叉比對（嚴格唯讀、無任何實際送單、無任何繞過驗證碼實作）
- **本地 Repo 檢視**：`ls /Users/jonas/Git/personal/vghtpe-booking` 與 `/Users/jonas/Git/personal/vghtpe-booking/team/knowledge` 目前僅含專案規範文件，尚無業務程式碼或 `graphify-out/graph.json`。

---

## 1. 官方網路掛號與查詢／取消掛號入口 URL

| 功能 | URL | 備註 / Provenance |
| --- | --- | --- |
| 網路掛號總首頁（中文） | `https://www6.vghtpe.gov.tw/reg/home.do`（或 `https://www6.vghtpe.gov.tw/reg/`） | `search_web`（官網 `vghtpe.gov.tw`）及 `OpenOnco-Breast-Finder` `schema/adapters/vghtpe.py:48` |
| 網路掛號首頁（英文） | `https://www6.vghtpe.gov.tw/reg/homeEN.do` | `search_web`（官網 `vghtpe.gov.tw`） |
| 科別列表（初診／複診） | `https://www6.vghtpe.gov.tw/reg/sectList.do`（`?type=first` / `?type=return`） | `search_web`（`vghtpe.gov.tw` / `marfan.org.tw`） |
| 科別門診時段表暨掛號表單 | `https://www6.vghtpe.gov.tw/reg/opdTimetable.do?page=<N>&type=return&sec=<科別代碼>` | `OpenOnco-Breast-Finder` `schema/adapters/vghtpe.py:5,145-148`（`page=1` 約前 2 週，`page=2` 至第 27 天） |
| 醫師個人門診時段表 | `https://www6.vghtpe.gov.tw/reg/docTimetable.do?docid=<DOC代碼>` | `OpenOnco-Breast-Finder` `schema/adapters/vghtpe.py:151-152`（例：`DOC2287J`） |
| 複診掛號查詢及取消 | `https://www6.vghtpe.gov.tw/reg/qryRes.do` | `search_web`（官網 `vghtpe.gov.tw`） |
| 圖形驗證碼圖片 | `https://www6.vghtpe.gov.tw/reg/captcha.jpg?time=<epoch_ms>&type=reg` | `OpenOnco-Breast-Finder` `schema/registration/vghtpe.py:278` |
| 驗證碼預檢端點（AJAX） | `https://www6.vghtpe.gov.tw/reg/validateCaptcha.do` | `OpenOnco-Breast-Finder` `schema/registration/vghtpe.py:421` |
| 複診掛號送出端點 | `https://www6.vghtpe.gov.tw/reg/regResultRuturn.do` | `OpenOnco-Breast-Finder` `schema/registration/vghtpe.py:46-47`（**注意站方拼字為 `Ruturn` 而非 `Return`**） |
| 當日看診進度查詢 | `https://www6.vghtpe.gov.tw/reg/realTime.do?type=realtime` | `OpenOnco-Breast-Finder` `schema/adapters/vghtpe.py:49`；舊版另見 `https://www6.vghtpe.gov.tw/opd/opd_inter/roomsta.htm`（`MrMYHuang/thcs` `hospitals/vghtpe.js:3`） |
| 行動會員網路申請 | `https://www6.vghtpe.gov.tw/PTSEV/mebApply.do` | `search_web`（官網 `vghtpe.gov.tw`，需自然人憑證與晶片讀卡機） |
| 新版院網導流／手機版 | 院網主站 `https://www.vghtpe.gov.tw/` 仍導向 `www6.vghtpe.gov.tw/reg/`；手機端另提供「臺北榮總行動就醫服務」APP（iOS / Android） | `search_web`（官網 `vghtpe.gov.tw`、`vac.gov.tw`、`OpenOnco-Breast-Finder` `hospitals_inventory.md:38-40`） |

- **尚未確認項目**：
  - `UNKNOWN — verify with: 實機瀏覽器檢視 www6.vghtpe.gov.tw/reg/home.do 與 qryRes.do 的連結與表單 action，確認取消掛號送出的確切 .do URL 及手機版/RWD 是否另有獨立路徑。`

---

## 2. 開放掛號時間規則

| 規則項目 | 考證結果 | Provenance |
| --- | --- | --- |
| 系統服務時段 | 網路掛號與 APP 提供 **24 小時（00:00–24:00）全年無休**服務 | `search_web`（`vghtpe.gov.tw`） |
| 可預約天數範圍 | 可預約 **27 天內（含當日）** 門診（例：8/1 可掛至 8/28 含） | `search_web`（`vghtpe.gov.tw`）；與 `opdTimetable.do` `page=1,2` 涵蓋範圍一致（`schema/adapters/vghtpe.py:553-558`） |
| 每日新名額開放時刻 | 網路與 APP 於 **每日凌晨 `00:00`** 釋放第 27 天後的新門診名額 | `search_web`（`vghtpe.gov.tw`、`vghtpe-reg.tw`） |
| 當日門診網路掛號截止時間 | 上午診 **`10:00`**、下午診 **`15:00`**、夜間診 **`19:00`**（現場臨櫃分別為 `10:30`、`15:30`、`19:30`） | `search_web`（`vghtpe.gov.tw`） |
| 額滿當日現場加號規則 | 顯示「額滿」（非「額滿關診」或「請假休診」）時，可於前一日 `21:30` 後確認未請假關診，看診當日 `06:00` 至第三門診 1 樓抽號碼牌、`07:40–08:30` 臨櫃加號 | `search_web`（`vghtpe.gov.tw`） |
| 固定系統維護時段 | 官方公開說明標示 24 小時服務，未見每日例行維護關閉時段公告（僅偶發不定時維護） | `search_web`（`vghtpe.gov.tw`） |

- **尚未確認項目**：
  - `UNKNOWN — verify with: 於台灣時間 23:55–00:05 實機觀察 www6.vghtpe.gov.tw/reg/opdTimetable.do，確認 00:00 切換新一日名額時是否有短暫資料更新鎖定或維護頁。`

---

## 3. 複診掛號完整步驟與表單欄位

根據 `OpenOnco-Breast-Finder`（`schema/registration/vghtpe.py:4-8,74-110,213-343,417-433` 及 `schema/adapters/vghtpe.py:86-152,281-313`，實測於 2026-10）與 `vghtpe.gov.tw` 公開說明交叉比對：

### 流程步驟
1. **選擇科別或醫師**：從 `home.do` / `sectList.do?type=return` 選擇科別代碼 `sec`（多代碼以 `-` 串接，如 `046-146-246-0XQ-1XQ-2XQ-0XS-1XS-2XS`），開啟 `opdTimetable.do?page=N&type=return&sec=<sec>`；亦可由 `docTimetable.do?docid=<DOC...>` 檢視單一醫師時段。
2. **選取看診時段（`regKey`）**：頁面內 `table.tt-schedule-table` 依「早上／上午」、「下午」、「晚／夜」分表顯示。可預約單元格在 `<form name="oregForm">` 內含 `<input type="radio" name="regKey">`（值為日期＋科/診間碼，如 `2026100604601`），並依序對應平行欄位 `regDocName`、`regDate`、`regRoomNo`。
3. **填寫病人身分與驗證碼**：於同一 `<form name="oregForm">` 填入證號、生日與圖形驗證碼。
4. **驗證碼檢查與送出掛號**：前端 AJAX 送出 `POST /reg/validateCaptcha.do`，再由表單 `POST /reg/regResultRuturn.do` 完成掛號並取得結果頁。

### 表單欄位（`oregForm` → `POST /reg/regResultRuturn.do`）

| 欄位名稱 (`name`) | 用途 / 格式 | 來源 |
| --- | --- | --- |
| `type` | 掛號類型，複診固定 `"return"` | `schema/registration/vghtpe.py:325` |
| `regKey` | 所選門診 radio 值（如 `YYYYMMDD` + 科別/診間碼 `2026100604601`） | `schema/registration/vghtpe.py:80,97,333` |
| `checkedDocName` | 對應 `regDocName`（醫師姓名） | `schema/registration/vghtpe.py:85,326` |
| `checkedDate` | 對應 `regDate`（看診日期與午別字串，去除 `<br/>`） | `schema/registration/vghtpe.py:86,327` |
| `checkedRoomNo` | 對應 `regRoomNo`（診間代碼，去除 `<br/>`） | `schema/registration/vghtpe.py:87,322-328` |
| `pid` | 身分證字號、居留證號或本院病歷號（擇一必填） | `schema/registration/vghtpe.py:334`；`search_web`（`vghtpe.gov.tw`） |
| `pbirth_mm` | 出生**月**（2 碼補零字串，如 `"01"`–`"12"`） | `schema/registration/vghtpe.py:335` |
| `pbirth_dd` | 出生**日**（2 碼補零字串，如 `"01"`–`"31"`） | `schema/registration/vghtpe.py:336` |
| `inputCode` | 圖形驗證碼輸入值 | `schema/registration/vghtpe.py:337` |
| `psex` / `qans` / `qans2` / `lang` | 其他表單欄位（`OpenOnco-Breast-Finder` 複診送空字串 `""`） | `schema/registration/vghtpe.py:329-332` |
| `btn` | 送出按鈕值 `"掛號"` | `schema/registration/vghtpe.py:338` |

- **出生年月日格式與網路密碼特別注意**：
  - `OpenOnco-Breast-Finder` 實作之複診 `oregForm` **僅傳送 `pbirth_mm` 與 `pbirth_dd`（出生月日，不含年份）**。
  - 然而官方 `vghtpe.gov.tw` 說明頁指出：部分頁面（尤其初診或查詢頁）可能要求完整西元出生年月日（4 位西元年/月/日），且**若病人曾設定「網路掛號密碼」（5–10 碼英數），身分驗證時須額外輸入該密碼**。
  - `UNKNOWN — verify with: 實機瀏覽器檢視 opdTimetable.do 內 oregForm 完整 DOM，確認是否存在出生年欄位、網路掛號密碼欄位，以及 psex/qans/qans2/lang 的實際用途與觸發條件。`

---

## 4. 驗證機制與反機器人防護

| 項目 | 考證結果 | Provenance |
| --- | --- | --- |
| 圖形驗證碼（Image CAPTCHA） | **有**。`https://www6.vghtpe.gov.tw/reg/captcha.jpg?time=<ms>&type=reg`，並附「重新產生」與「語音播放」輔助。出現在 `opdTimetable.do` 複診表單送出前（及 `qryRes.do` 查詢/取消登入步驟）。 | `OpenOnco-Breast-Finder` `schema/registration/vghtpe.py:278`；`search_web`（`vghtpe.gov.tw`） |
| 前端驗證碼 AJAX 檢核 | `POST /reg/validateCaptcha.do`（參數：`inputCode`、`type=reg`） | `OpenOnco-Breast-Finder` `schema/registration/vghtpe.py:418-424` |
| Google reCAPTCHA (v2/v3) | 2026-10 公開資料顯示**無**（`has_recaptcha_v3: False`） | `OpenOnco-Breast-Finder` `schema/registration/vghtpe.py:282` & `docs/REG_MULTIHOSP.md:32` |
| Cloudflare / WAF 挑戰 | 公開實作以 Python `requests.Session` 直接 GET/POST 即通過，未見 Cloudflare Turnstile / JS challenge 阻擋 | `OpenOnco-Breast-Finder` `schema/registration/vghtpe.py:162,218,428` |
| 簡訊 OTP | 一般複診網路掛號流程**未見**強制簡訊 OTP；簡訊主要用於掛號成功或看診提醒通知（或特定行動服務申請） | `search_web`（`vghtpe.gov.tw`） |
| 網路掛號密碼（選用） | 病患若主動申請設定過「網路掛號密碼」（5–10 碼英數），於掛號、查詢、取消時需額外驗證此密碼 | `search_web`（`vghtpe.gov.tw`） |

- **尚未確認項目**：
  - `UNKNOWN — verify with: 實機瀏覽器開啟 opdTimetable.do 與 qryRes.do 檢查 Network 封包，確認目前線上環境是否新增 reCAPTCHA、Cloudflare 或頻率限制（HTTP 429）。`

---

## 5. 查詢與取消掛號完整步驟、URL、欄位與驗證機制

- **入口 URL**：`https://www6.vghtpe.gov.tw/reg/qryRes.do`（亦可由 `home.do` 點選「掛號紀錄查詢及取消」→「複診掛號查詢及取消」或「初診掛號查詢及取消」）。（Provenance：`search_web` `vghtpe.gov.tw`）
- **操作步驟**：
  1. 進入 `qryRes.do` 身分驗證頁。
  2. 填寫證號（身分證字號／居留證號／本院病歷號）、生日（出生月日或依頁面顯示之年月日格式）、圖形驗證碼（若已設定網路掛號密碼則併同輸入），點選「確認」送出。
  3. 頁面列出已預約掛號紀錄；於欲取消之門診旁點選「取消掛號」，送出後顯示異動／取消成功。（Provenance：`search_web` `vghtpe.gov.tw`、`scribd.com` 操作截圖/說明）
- **取消期限**：建議最遲於看診前完成線上取消，以免計入「28 天內缺診達 3 天（含）以上」之爽約停權計算。（Provenance：`search_web` `vghtpe.gov.tw`）
- **尚未確認項目**：
  - `UNKNOWN — verify with: 實機瀏覽器開啟 qryRes.do 並檢視 DOM，確認查詢表單 input name（是否同為 pid / pbirth_mm / pbirth_dd / inputCode）、密碼欄位名稱、以及點擊「取消掛號」觸發的 POST action URL 與 confirm dialog。`

---

## 6. 常見成功／失敗訊息與錯誤情境

| 情境 | 已知狀態字樣 / 規則 | Provenance |
| --- | --- | --- |
| 掛號成功 | 結果頁常見字樣：`掛號成功`、`您的掛號`、`看診號碼`、`預約成功`、`完成掛號` | `OpenOnco-Breast-Finder` `schema/registration/vghtpe.py:440` |
| 門診可掛號 | 儲存格具 `input[name="regKey"]` radio 或「可掛」 | `OpenOnco-Breast-Finder` `schema/adapters/vghtpe.py:213-216` |
| 額滿 | 顯示「額滿」（不具 `regKey` radio）；可改掛同科其他醫師或當日現場加號 | `schema/adapters/vghtpe.py:209-210`；`search_web`（`vghtpe.gov.tw`） |
| 額滿關診 / 停診 / 請假 | 顯示「額滿關診」、「停診」、「請假」或「請假休診」，完全不開放預約與現場加號 | `schema/adapters/vghtpe.py:205-208`；`search_web`（`vghtpe.gov.tw`） |
| 逾時（超過當日掛號截止） | 儲存格顯示「已逾」或「掛號時間」相關文字（上午 `10:00`、下午 `15:00`、夜診 `19:00` 後） | `schema/adapters/vghtpe.py:211-212,358-359`；`search_web`（`vghtpe.gov.tw`） |
| 驗證碼或資料錯誤 | 結果頁包含 `驗證碼`、`錯誤`、`失敗`、`重新` 等關鍵字 | `schema/registration/vghtpe.py:443` |
| 重複掛號／同時段限制 | 一般門診於同一就醫時段不可重複掛號；特定專案明確規定須先取消原預約始得再掛 | `search_web`（`vghtpe.gov.tw`） |
| 爽約停權 | **28 天內門診缺診達 3 天（含）以上**，暫停網路／APP／語音／電話預約權限 **28 天**，期間僅能臨櫃掛號 | `search_web`（`vghtpe.gov.tw`） |
| 頻率限制 | `VghtpeAdapter` 實作偵測 HTTP `429` 並保留至少 `1.2s` 請求間隔 | `OpenOnco-Breast-Finder` `schema/adapters/vghtpe.py:505,542-545` |

- **尚未確認項目**：
  - `UNKNOWN — verify with: 實機測試或觸發各種錯誤（如錯輸入驗證碼、錯生日、重複掛同科同時段、Session 逾時）以取得精準原文錯誤訊息與呈現方式（頁面文字 vs JS alert）。`

---

## 7. 相關公開技術資料（架構、Session/Cookie、HTML 結構）

1. **後端架構與 Session**：
   - 全站掛號功能使用 `.do` 路徑與 `JSESSIONID` Cookie，屬 **Java EE / Apache Struts** 架構（`search_web`；`schema/registration/vghtpe.py:248`）。
   - 驗證碼 `captcha.jpg` 綁定於同一 `JSESSIONID` Session 中，送出 `POST regResultRuturn.do` 需沿用取得表單與圖片時的同一 Session Cookie 及 `Referer` header（`schema/registration/vghtpe.py:286,423,432`）。
2. **HTML 表單結構特點**：
   - `opdTimetable.do` 回傳之 HTML 直接內嵌 `<form name="oregForm">`，頁內同時包含各時段可選的 `regKey` radio 與平行數組 `regDocName`、`regDate`、`regRoomNo`（`schema/registration/vghtpe.py:74-110`）。
   - `OpenOnco-Breast-Finder` 送出 payload 時未見額外 CSRF token 欄位，但此點仍需對照實機 HTML 的所有 `<input type="hidden">`（`UNKNOWN — verify with: 實機檢視 oregForm 所有 hidden inputs`）。
   - 醫院端 URL `regResultRuturn.do` 的 `Ruturn` 拼字錯誤在實作上必須原樣匹配，不可自行更正為 `Return`（`schema/registration/vghtpe.py:46-47`）。
3. **公開參考專案清單（僅供理解流程與資料結構）**：
   - `erichuang777777/OpenOnco-Breast-Finder`（`schema/adapters/vghtpe.py`, `schema/registration/vghtpe.py`, `docs/REG_MULTIHOSP.md`）— 2026-10 實測，涵蓋 `opdTimetable.do` 解析與複診表單結構。
   - `MrMYHuang/thcs`（`hospitals/vghtpe.js`）— 僅紀錄看診進度 URL `roomsta.htm`。
   - `max32002/vaccine-residue-bot`（`vghtpe.py`）— 2021 年 COVID-19 疫苗殘劑頁面 `c19vaccLine.do`，非一般門診複診流程。

---

## 學到的知識與踩到的坑

1. **北榮複診送出端點拼字為 `regResultRuturn.do`（`Ruturn`）**：若憑直覺寫成 `Return` 會直接 404 或失敗，實作與解析 HTML `<form action>` 時必須以頁面實際屬性為準。
2. **`opdTimetable.do` 複診表單與平行隱藏欄位**：表單 `oregForm` 將日期、醫師與診間資訊以平行 `regDocName`、`regDate`、`regRoomNo` 隱藏欄位依序對應 `regKey` radio，且 `regRoomNo` / `regDate` 可能夾帶 `<br/>` 標籤，組裝送出資料時需清理或由瀏覽器原生點擊 radio 帶入。
3. **出生欄位差異（`pbirth_mm`/`pbirth_dd` vs 完整西元生日＋網路掛號密碼）**：公開開源實作顯示複診 `oregForm` 僅傳出生月日（`pbirth_mm`, `pbirth_dd`），但官方說明提及部分頁面需西元年月日及選用的「網路掛號密碼（5–10 碼）」；設計自動化流程前必須於實機 DOM 確認各情境欄位。
4. **`search_web` 踩坑**：`search_web` 回傳摘要含 Google Grounding redirect URL，無法直接還原確切頁面 DOM 細節；搭配 `github-mcp-server` 的 `search_code` 查閱 2026-10 近期開源專案 `OpenOnco-Breast-Finder` 才取得確切的 `.do` 端點與表單欄位名稱。
