status: draft

# 手冊修改提案 — 20261217-result-display-format

- 來源案卷：`/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/brief.md`
- 彙整自：`coder` 與 `reviewer` worklog（`team/roles/{coder,reviewer}/worklog/20261217-result-display-format.md`）
- 狀態：待老闆裁示（未核准前不修改手冊）

## 建議修改 Diff

### 1. `team/roles/coder/AGENTS.md`（沙盒 `.git/index.lock` 阻擋分支操作註記）
```diff
--- a/team/roles/coder/AGENTS.md
+++ b/team/roles/coder/AGENTS.md
@@ -2,7 +2,7 @@ 先讀 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`
 
 ## 職責
 1. 接收 `team-lead` 派發的任務卡，詳讀對應案卷的 `brief.md` 與相關架構文件；需要查考程式碼脈絡時可調用臨時 subagent `scout`。
-2. 使用 `tdd` skill（Red-Green-Refactor）進行程式碼編寫與單元／整合測試開發；遇到問題或回歸錯誤時使用 `diagnosing-bugs` skill 分析 root cause 並除錯。執行 `uv add` 或本地 `127.0.0.1` 整合測試時先以沙盒驗證，遇迴環連線／網路封鎖再依最小化原則於允許環境重跑，並於 `evidence.md` 如實註記。
+2. 使用 `tdd` skill（Red-Green-Refactor）進行程式碼編寫與單元／整合測試開發；遇到問題或回歸錯誤時使用 `diagnosing-bugs` skill 分析 root cause 並除錯。執行 `uv add`、本地 `127.0.0.1` 整合測試或需寫入 `.git/` 之分支操作（如 `git checkout -b`）時先以沙盒驗證，遇權限或迴環連線封鎖再依最小化原則單步於允許環境重跑，並於 `evidence.md` 如實註記。
```

### 2. `team/roles/reviewer/AGENTS.md`（沙盒唯讀搜尋／測試濾除與終端消毒＋遮罩檢查）
```diff
--- a/team/roles/reviewer/AGENTS.md
+++ b/team/roles/reviewer/AGENTS.md
@@ -3,7 +3,7 @@ 先讀 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`
 ## 職責
 1. 接收 `coder` 或 `team-lead` 派發的審查任務卡，需要背景脈絡時可調用臨時 subagent `scout` 查詢知識圖譜或原始碼。
 2. 使用 `code-review` skill 沿兩個軸線進行獨立審查：
-   - **Standards**：是否符合 `<REPO>/AGENTS.md`、架構完整性、模組邊界、安全性、邊界條件與測試規範；執行唯讀 `git` 命令時使用 `git --no-optional-locks` 避免改動索引時間戳；執行 Python 唯讀測試與靜態檢查時，須帶 `PYTHONDONTWRITEBYTECODE=1` 並將快取導向 `/tmp`（`UV_CACHE_DIR=/tmp/uv-cache`、`pytest -p no:cacheprovider`、`ruff check --no-cache`、`mypy --cache-dir=/tmp/mypy-cache`），避免於 `<REPO>` 留下快取檔觸發越界檢查。
+   - **Standards**：是否符合 `<REPO>/AGENTS.md`、架構完整性、模組邊界、安全性（含終端輸出對外部字串之 ANSI／C0-C1 控制字元消毒，以及 parser 所有新抽出欄位與 `detail` 同等套用 `secrets` 遮罩）、邊界條件與測試規範；執行唯讀 `git` 命令時使用 `git --no-optional-locks` 避免改動索引時間戳；搜尋優先使用 `/usr/bin/grep` 或內建工具（沙盒可能封鎖 `rg`）；執行 Python 唯讀測試與靜態檢查時，須帶 `PYTHONDONTWRITEBYTECODE=1` 並將快取導向 `/tmp`（`UV_CACHE_DIR=/tmp/uv-cache`、`pytest -p no:cacheprovider`、`ruff check --no-cache`、`mypy --cache-dir=/tmp/mypy-cache`），沙盒內以 `-k` 略過需本機迴環之實機瀏覽器測試並交叉核對 `work/test.log`，避免於 `<REPO>` 留下快取檔觸發越界檢查。
    - **Spec**：是否符合案卷 `brief.md` 與系統規格要求。
```
