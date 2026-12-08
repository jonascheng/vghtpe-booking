status: draft

# reviewer worklog — 20261208-vghtpe-auto-booking

## 學到什麼

- **雙軸獨立審查（Standards + Spec）搭配實測覆核的穩定度**：M1–M3 共 6 輪審查皆先透過兩個獨立唯讀 `research` subagent 分別審查 Standards 與 Spec 軸（避免脈絡污染），再由 `reviewer` 主責逐行核對檔案、`ruff`/`mypy`/`pytest` 實跑與合規 `grep`。三階段第 1 輪共揪出 11 項 `major` 實質缺陷（M1: 3、M2: 6、M3: 2），第 2 輪全數複驗關閉（0 blocker、0 未解 major），見 [review.md](file:///Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/review.md)。
- **Python / Playwright 實務隱晦邊界（皆已實跑驗證）**：
  - `playwright.sync_api.TimeoutError` 繼承自 `playwright._impl._errors.Error` 而非內建 `TimeoutError`（實測 `issubclass == False`），須另寫 `_is_playwright_timeout()` 判斷（`src/vghtpe_booking/browser.py:97-107`）。
  - Python `logging` 掛載於父 logger（`vghtpe_booking`）的 `Filter` 不會攔截子 logger（`vghtpe_booking.*`）向上傳播之紀錄，須透過 `safe_logging_scope()` 掛載於 handler 層並設 `propagate = False`（`src/vghtpe_booking/security.py:121-154`）。
  - `urllib.parse.urlparse()` 不會正規化 FQDN 尾點（`www6.vghtpe.gov.tw.`）或拒絕無 scheme 字串，須檢查 `scheme in {"http", "https"}`、有效 `hostname` 並 `.lower().rstrip(".")` 才能守住 `--headless` 實院攔截（`src/vghtpe_booking/vghtpe_config.py:61-89`）。
  - `float("nan")` 會繞過單純 `< 0` / `<= 0` 檢查，數值參數防呆須搭配 `math.isfinite()`（`src/vghtpe_booking/scheduler.py:86,148,202`）。
- **零快取殘留的唯讀驗證習慣**：全程以 `PYTHONDONTWRITEBYTECODE=1`、`UV_CACHE_DIR=/tmp/uv-cache`、`pytest -p no:cacheprovider`、`ruff check --no-cache`、`mypy --cache-dir=/tmp/mypy-cache` 與 `git --no-optional-locks` 執行檢查，使 6 輪 `/usr/bin/find ... -newer work/.reviewer-start` 皆嚴格只出現 `review.md`。

## 踩到什麼坑

- **`edit_file` 重複結尾 Anchor 導致重複插入**：在 M2 第 1 輪於累計式 `review.md` 尾端追加內容時，選用的結尾文字同時存在於 M1 第 1 輪與第 2 輪紀錄末尾，造成 `edit_file` 命中 2 處（回報 `Made 2 replacements`）。發現後立即重讀該檔案並移除重複區塊；後續輪次改以包含前輪唯一測試數據行（如 `2 passed, 5 deselected in 2.04s`）作為 `Target` 才避免誤觸。
- **沙盒封鎖本機 `127.0.0.1` 迴環連線**：沙盒預設阻擋 `FakeVghtpeServer` 與 Playwright Chrome 連向 `127.0.0.1`（`Operation not permitted` / `net::ERR_ACCESS_DENIED`）。依執行規範拆分為兩段：沙盒內執行 211 項單元／Mock 測試，僅針對 7 項 localhost 整合／E2E／QA 測試以 `BypassSandbox: true` 單獨重跑並於 `review.md` 分開如實記錄。
- 臨時崗轉記：無（M1–M3 審查調用之 `research` subagent 均為內建唯讀代理，未額外調用 `scout` 臨時崗）。

## 建議改哪條手冊（只寫建議，改前先給老闆看）

- `team/roles/reviewer/AGENTS.md:2-3`（`## 職責`）：現在僅註明「執行唯讀 `git` 命令時使用 `git --no-optional-locks` 避免改動索引時間戳」 → 建議補充「執行 Python 測試與靜態檢查工具時務必加上 `PYTHONDONTWRITEBYTECODE=1`、`UV_CACHE_DIR=/tmp/uv-cache`、`pytest -p no:cacheprovider`、`ruff check --no-cache`、`mypy --cache-dir=/tmp/mypy-cache`」，理由：M1–M3 共 6 張審查任務卡皆重複提醒該快取隔離規範，寫入手冊可避免日後任務卡遺漏而誤觸 `team-lead` 越界檢查。
- `team/roles/reviewer/AGENTS.md:3-4`（`## 職責`）：現在寫「將審查意見寫入案卷 `review.md`」 → 建議補充「同一案卷多 Milestone 共用單一 `review.md` 追加編輯時，必須選取包含前輪唯一數據之上下文做編輯錨點並於完稿後自我確認 `/usr/bin/find` 越界檢查」，理由：各輪次末尾模板行高度重複，強制唯一錨點與自檢可防止誤重複插入。
