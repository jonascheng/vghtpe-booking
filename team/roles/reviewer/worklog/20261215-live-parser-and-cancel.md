status: draft

# reviewer worklog — 20261215-live-parser-and-cancel

## 學到什麼

- **DOM 由外而內拆解會誤刪共包失敗訊息（`20261211-live-result-parser`）**：BeautifulSoup `find_all` 依文件順序先掃外層祖先節點；當共用外層 `<div>` 同時包住含「醫師請假公告」的 `<ul>` 選單與不含 `_MAIN_CONTENT_MARKERS` 的失敗訊息（如「此門診名額已額滿」、「驗證碼錯誤」）時，由外而內 `decompose()` 會將整塊失敗訊息清空並退化成 `UNKNOWN_ERROR`。以 Python 實測重現並標為 `major` 後，`coder` 採納改為先移除導覽 `<a>`/`<li>` 葉節點並以 `reversed(...)` 由內而外拆解（見 `team/cockpit/questions/20261211-live-result-parser/work/review.md:55`）。
- **頁首標籤字根撞詞會劫持未知錯誤碼分類（`20261211-live-result-parser`）**：實站頁首「`病歷號：****0000`」含 `"病歷"` 字根，導致頁面出現非 `OK00` 錯誤碼（如 `代碼：E999` +「系統維護中」）時，被 `_FAILURE_RULES` 誤歸為 `PATIENT_NOT_FOUND`。實測重現後標為 `major`，`coder` 改為明確錯誤片語並於 `parse_cancel_result` 補齊 `_has_non_ok_code` 檢查（見 `team/cockpit/questions/20261211-live-result-parser/work/review.md:56,58`）。
- **寬鬆 `cancel_action` selector 與側邊欄連結衝突（`20261212-live-cancel-in-place`）**：`VghtpeSelectors.cancel_action` 含 `a:has-text("取消")`，會命中北榮側邊欄固定連結 `<a href="qryRes.do">查詢及取消掛號</a>`；當頁面僅 1 筆 `已掛號` 列且該列無取消按鈕時，若落入整頁 `total_reservations == 1` fallback 會誤點側邊欄連結。標為 `major` 後，`coder` 限縮僅於 `row_count == 0` 時才保留整頁 fallback，並補齊 `match_reservation(..., queue_number=...)` 提示（見 `team/cockpit/questions/20261212-live-cancel-in-place/work/review.md:61-62`）。
- **雙軸審查 subagent 事前限制執行範圍奏效**：吸取前案卡等教訓，兩案派發 `research` subagent 時均明令不跑迴環／瀏覽器全套 `pytest`（僅跑純單元或靜態檢查），兩案四個 subagent 皆快速收斂無阻塞。

## 踩到什麼坑

- **測試樁（`_FakePage`）未模擬側邊欄 `<a>` 命中寬鬆 selector**：`tests/test_browser.py` 原 `_FakePage._refresh_selectors()` 未自動對 `<a href="qryRes.do">查詢及取消掛號</a>` 計算 `cancel_action` 命中數，遮蔽了整頁 fallback 誤點側邊欄的實戰風險；透過比對 `VghtpeSelectors` 與實站側邊欄 HTML 並以 Python 實測才揪出問題，並推動 `coder` 一併強化 `_FakePage`（`team/cockpit/questions/20261212-live-cancel-in-place/work/review.md:61`）。
- **沙盒內環境工具限制**：沙盒內執行 `rg` 回報 `Operation not permitted`，須改用 `/usr/bin/grep`；瀏覽器與迴環測試需用 `-k "not against_fake_vghtpe_server and not test_real_"` 過濾後與 `work/test.log` 交叉核對。
- 臨時崗轉記：無（兩案共調用 4 個內建唯讀 `research` subagent，未調用 `scout` 臨時崗）。

## 建議改哪條手冊（只寫建議，改前先給老闆看）

- `team/roles/reviewer/AGENTS.md:5-6`（`## 職責` 第 2 點）：延續前次針對沙盒執行範圍之建議，建議再補充「審查 Playwright 互動定位邏輯時，須比對頁面共用導覽／側邊欄 DOM 是否會命中寬鬆 selector，並檢查測試 double（如 `_FakePage`）是否真實模擬該類全局 selector 計數」，理由：本次 `_find_cancel_locator` 誤點側邊欄連結之 `major` 缺陷即因測試樁未模擬 `a:has-text("取消")` 而被掩蓋。
- `team/knowledge/vghtpe-booking-domain.md:29`（`## 3. 驗證與合規架構（HITL）`）：現在寫「URL 與 DOM Selector 集中於 `src/vghtpe_booking/vghtpe_config.py`」 → 建議改為「Playwright 瀏覽器互動表單與操作元素之 DOM Selector 集中於 `src/vghtpe_booking/vghtpe_config.py`（`VghtpeSelectors`）；純 BeautifulSoup 解析／樣板剝離用結構 selector 得內聚保留於 `parser.py`」，理由：連兩案審查均因此原則引發重複討論，`coder` 兩度採取保留純解析 selector 於 `parser.py` 之設計（`20261211-live-result-parser/work/review.md:58`、`20261212-live-cancel-in-place/work/review.md:64`），明確界線可減少無效往返。
