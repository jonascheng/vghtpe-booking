status: draft

# coder worklog — 20261208-vghtpe-auto-booking

## 學到什麼
1. **Handler 層日誌過濾才是子 logger 安全邊界**：Python `logging` 中子 logger（如 `vghtpe_booking.browser`）紀錄向上傳播時不會執行父 logger 上的 filter，必須透過 `safe_logging_scope()` 將 `SensitiveDataFilter` 掛載於 handler 層並設 `propagate=False` 才可全面防漏。
2. **Playwright 例外階層與跳轉瞬間競態**：`playwright.sync_api.TimeoutError` 並非內建 `TimeoutError` 子類，`TargetClosedError` 亦非標準例外；同時 HITL 輪詢期間人工送出表單常在頁面跳轉瞬間觸發 `page.content()` 暫態 `navigating` 例外，需透過 `_call_resilient_nav()` 安全重試。
3. **實院防呆與 URL 正規化**：驗證實院網域阻擋 `--headless` 時，必須先檢核 `scheme in {"http", "https"}` 與非空 `hostname` 並將 `hostname.lower().rstrip(".")` 正規化，才能避免無 scheme 或尾點 FQDN（`www6.vghtpe.gov.tw.`）繞過安全檢查。
4. **北榮表單細節**：`regResultRuturn.do` 保留站方原拼字 `Ruturn`、`opdTimetable.do` 的 `regRoomNo`/`regDate` 夾帶 `<br/>` 且隱藏欄位可能位於格內或 form 層級平行陣列，需於解析器雙重支援。

## 踩到什麼坑
1. **PyPI 網路與 `127.0.0.1` 迴環連線受沙盒限制**：沙盒環境禁止 PyPI 存取及 `127.0.0.1` TCP 迴環連線（`urllib` 回報 `Operation not permitted`，Playwright Chrome 回報 `net::ERR_ACCESS_DENIED`）；需以系統 Chrome（`channel="chrome"`）搭配非網路 unit double（`_FakePage`）與允許迴環環境之實測雙軌驗證。
2. **Red 階段無窮迴圈測試樁**：撰寫預檢失敗之 Red 測試時，若傳入永遠回傳空字串的 `lambda _: ""` 作為 `input_fn` 會使 `_prompt_until_valid` 無窮重試；改用 `raise AssertionError(...)` 的 fail-fast stub 即可立即曝露未阻擋的錯誤。
3. **Ruff 預設檢查團隊工具與中文標點**：`ruff check .` 預設掃描 `team/bin/check.py` 且 `RUF001` 會誤報繁中字串之全形冒號／括號，於 `pyproject.toml` 設定 `extend-exclude = ["team"]` 與 `ignore = ["RUF001"]` 解決。

- 臨時崗轉記：無（`scout` 前置考證已獨立紀錄於 `work/scout-vghtpe-flow.md`）。

## 建議改哪條手冊（只寫建議，改前先給老闆看）
- `team/roles/coder/AGENTS.md:職責`：目前寫「開發與測試使用本地環境與 `tdd` skill」→ 建議補充「涉及本地 HTTP 整合測試（`127.0.0.1`）或 `uv add` 時，先以沙盒測試，遇迴環連線／網路封鎖再依規則最小範圍改於沙盒外重跑，並於 `evidence.md` 註記」，理由：本案 M2/M3 皆遇到相同沙盒迴環邊界，先寫明可減少重複排查時間。
