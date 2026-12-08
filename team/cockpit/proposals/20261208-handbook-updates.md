status: draft

# 手冊修改建議彙整（20261208-vghtpe-auto-booking）

- 來源：本案四份收尾 worklog（`team-lead`、`coder`、`reviewer`、`qa`）
- 狀態：已獲老闆核准並套用（原話：「可以」，2026-12-09 07:04 +08:00）

## 建議修改項目（共 4 項）

### 1. `team/AGENTS.md`（協作規矩 6 與 7）
- **來源**：`team-lead` worklog
- **現狀**：僅寫「`prompt --wait` 逾時才用 `herdr agent wait`」與「完成以產出檔為準」。
- **建議補充**：
  ```diff
  + - 若 `agy` 於工作途中提早回報 `agent_status: "done"` 但產出檔尚未生成或更新，先以 `herdr agent read <名>` 確認畫面仍在執行，改用 `schedule` 計時器等候，**絕不重發 prompt**。
  ```
- **理由**：本次實測 `agy 1.5.26` 多次在工具呼叫間短暫回報 `done`，補註可防止誤判完成或重複下單造成檔案互踩。

### 2. `team/roles/reviewer/AGENTS.md`（`## 職責` 第 2、4 點）
- **來源**：`team-lead` & `reviewer` worklog
- **現狀**：僅要求唯讀 `git` 命令使用 `git --no-optional-locks`。
- **建議補充**：
  ```diff
  + - 執行 Python 唯讀測試與靜態檢查時，須帶 `PYTHONDONTWRITEBYTECODE=1` 並將快取導向 `/tmp`（`UV_CACHE_DIR=/tmp/uv-cache`、`pytest -p no:cacheprovider`、`ruff check --no-cache`、`mypy --cache-dir=/tmp/mypy-cache`），避免於 `<REPO>` 留下快取檔觸發越界檢查。
  + - 同一案卷多里程碑累計追加 `review.md` 時，編輯錨點須包含前輪唯一測試數據行，並於完稿後自檢 `/usr/bin/find` 越界結果。
  ```
- **理由**：M1–M3 六輪審查皆反覆於任務卡提醒此慣例；另曾因模板結尾行重複造成 `edit_file` 命中 2 處，寫入手冊可防呆。

### 3. `team/roles/coder/AGENTS.md`（`## 職責`）
- **來源**：`coder` worklog
- **現狀**：未提及本地 `127.0.0.1` 測試伺服器或 `uv add` 遭遇沙盒網路封鎖之標準做法。
- **建議補充**：
  ```diff
  + - 執行 `uv add` 或本地 `127.0.0.1` 整合測試時先以沙盒驗證，遇迴環連線／網路封鎖再依最小化原則於允許環境重跑，並於 `evidence.md` 如實註記。
  ```
- **理由**：M2/M3 皆遭遇相同沙盒邊界，先寫明可減少重複排查。

### 4. `team/roles/qa/AGENTS.md`（`## 職責`）
- **來源**：`qa` worklog
- **現狀**：未載明沙盒快取導向與本地迴環整合／E2E 測試環境慣例。
- **建議補充**：
  ```diff
  + - 沙盒內執行工具鏈時將快取導向 `/tmp`（如 `UV_CACHE_DIR=/tmp/uv-cache`）；遇本地 `127.0.0.1` 測試伺服器整合／E2E 測試遭沙盒阻擋時，依最小化原則申請於允許迴環連線環境重跑並留存完整 log。
  ```
- **理由**：與 `coder`、`reviewer` 保持一致，降低後續實機整合測試試錯成本。
