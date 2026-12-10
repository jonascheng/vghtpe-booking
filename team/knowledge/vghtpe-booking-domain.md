status: draft

# VGHTPE（臺北榮總）網路掛號領域知識

- 來源案卷：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking`
- 考證紀錄：`work/scout-vghtpe-flow.md` 與 2026-12-08 實機無頭 Chrome 檢測（`https://www6.vghtpe.gov.tw/reg/home.do`）

## 1. 站台端點與拼字注意事項
- 根路徑：`https://www6.vghtpe.gov.tw/reg/`（Java EE / Struts `.do` + `JSESSIONID`）
- 關鍵端點：
  - 首頁：`home.do`
  - 科別列表（複診）：`sectList.do?type=return`
  - 門診時段表：`opdTimetable.do?page=<1|2>&type=return&sec=<科別代碼>`（`page=1` 約前 2 週，`page=2` 至第 27 天）
  - 複診掛號送出：**`regResultRuturn.do`**（注意站方原字拼為 `Ruturn` 而非 `Return`）
  - 圖形驗證碼：`captcha.jpg?time=<epoch_ms>&type=reg`、`validateCaptcha.do`
  - 查詢與取消：`qryRes.do`

## 2. 開放與截止規則（`Asia/Taipei`）
- 可預約範圍：**27 天內（含當日）** 門診；每日 **`00:00:00`** 釋出第 27 天後新門診名額（`open_at = visit_date - 27 days @ 00:00:00 Asia/Taipei`）。
- 當日網路掛號截止：上午診 `10:00`、下午診 `15:00`、夜診 `19:00`。
- 爽約停權規則：28 天內門診缺診達 3 天（含）以上，暫停網路預約權限 28 天。
- 節流建議：請求間隔維持 `>= 1.2s` 以避免觸發 HTTP `429`。

## 3. 驗證與合規架構（HITL）
- **雙重驗證關卡**：
  1. **Cloudflare Managed Challenge**（2026-12-08 實測 `home.do` 啟用 `cType: 'managed'`, `cZone: 'www6.vghtpe.gov.tw'`）。
  2. **圖形驗證碼**（`captcha.jpg` + `inputCode`，綁定同一個 `JSESSIONID`，出現於 `opdTimetable.do` 與 `qryRes.do`）。
- **團隊合規準則**：禁止自動送出含圖形驗證碼的表單、禁止繞過或自動化 Cloudflare 驗證、禁止 stealth 偽裝；允許驗證碼代填＋人工送出（辨識後只填欄位，由使用者在可見瀏覽器核對並親自送出，失敗退回手動；辨識服務是外部第三方，驗證碼圖會離開本機，見 `docs/adr/0001-captcha-assist-human-submit.md`）。Cloudflare 驗證一律由使用者在可見瀏覽器（預設系統 Chrome `channel="chrome"`）手動完成。自動化其餘部分僅負責排程、預熱喚醒、頁面解析與非驗證碼表單代填。決策與理由見 `docs/adr/0001-captcha-assist-human-submit.md`。
- **表單與選擇器容錯**：由於實機表單可能依站方更新或個人「網路掛號密碼」設定調整，URL 與 DOM Selector 集中於 `src/vghtpe_booking/vghtpe_config.py`。
