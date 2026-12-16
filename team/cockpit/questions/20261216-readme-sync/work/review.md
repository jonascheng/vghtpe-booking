status: draft

# 審查意見

- 審查者：reviewer
- 輪次：1 / 2
- 結論：**無 blocker、無 major**（共 3 項 `minor` 文字／紀錄建議；`README.md` 已與現行程式碼、`Makefile`、`.env.example` 及 ADR 0001 完全對齊，可進入收尾／交付）。
- 審過的檔案：
  - `/Users/jonas/Git/personal/vghtpe-booking/README.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/Makefile`
  - `/Users/jonas/Git/personal/vghtpe-booking/.env.example`
  - `/Users/jonas/Git/personal/vghtpe-booking/docs/adr/0001-captcha-assist-human-submit.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/vghtpe_config.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/evidence.md`
- 唯讀驗證結果：
  - `git --no-optional-locks diff --stat`（對追蹤檔）：僅 `README.md` 有異動（`1 file changed, 39 insertions(+), 19 deletions(-)`）。
  - `make help`、`make -n dry-run ENV_FILE=.env.mom`、`make -n run`：與 `README.md:25-39` 記載完全一致（macOS 自動加 `/usr/bin/caffeinate -i`）。
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run ruff check --no-cache src tests`：`All checks passed!`
  - `PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache uv run mypy --cache-dir=/tmp/mypy-cache`：`Success: no issues found in 13 source files`
  - 相對路徑／個人資料檢查（`/usr/bin/grep -rnE '/Users/|/home/|C:\\\\' README.md`）：無命中，原本機絕對路徑已移除；所列路徑 `Makefile`、`docs/adr/0001-captcha-assist-human-submit.md`、`.env.example` 與 `src/vghtpe_booking/*.py` 全數存在。
  - Herdr socket 合規檢查（`grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' team/cockpit/questions/20261216-readme-sync/work`）：無違規命中。

## Standards

- **專案規範、閘門與 ADR 0001**（`AGENTS.md`、`GLOSSARY.md`、`team/AGENTS.md`、`docs/adr/0001-captcha-assist-human-submit.md`）：
  - **閘門 3**：`brief.md:26` 已載明老闆於 `2026-12-16 07:29` 核准（原話「`核准`」），屬正式授權修改 `README.md`（備註：`team/AGENTS.md:36` 建議原話格式為「核准修改 `README.md`」）。
  - **ADR 0001 與合規邊界**：`README.md:8,83-89,128` 完整保留圖形驗證碼「只辨識不送出＋人工送出」、Cloudflare 手動完成與 `inputCode` 欄 `input` 事件邊界說明，無任何誇大或違規。
  - **隱私與路徑規範**：已移除 `README.md:21` 個人本機絕對路徑（改為 `cd vghtpe-booking`），無任何真實個資或金鑰；`README.md:37-38` 的 `ENV_FILE=.env.mom` 僅沿用 `Makefile:12` 之通用範例名。
  - **既有用語與領域同步附記（non-blocking）**：`README.md:8,87` 原文既有用詞「手動輸入／退回手動」相較 `GLOSSARY.md:9`（「手動流程」）略異；`README.md:9` 新增的實測端點 `queryResultReturn.do`（對應 `browser.py:743`）尚未同步補記於 `team/knowledge/vghtpe-booking-domain.md:10-16`。
- **排版與表達可讀性（Judgement Calls）**：
  1. `README.md:10`：「`即時中斷即清除`」連續出現兩個「即」字，可順修為「`按 Ctrl+C 即時中斷並清除`」。
  2. `README.md:121-135`：`## 專案結構` 樹狀圖直接以 `├── Makefile` 起頭而無根目錄標頭（例如 `vghtpe-booking/`）。

## Spec

- **`brief.md:10-15` 六項變更全數到位**：
  1. **`Makefile` 用法**：`README.md:25-39,110-111` 完整涵蓋 `make` / `make help`、`make dry-run`、`make run`（含 macOS `caffeinate -i`）、`make test`、`make lint` 與 `ENV_FILE=.env.mom` 範例，與 `Makefile:1-25` 一致。
  2. **取消閉環描述**：`README.md:9` 更新為優先於 `queryResultReturn.do` 原位定位並點選取消掛號，無法原位定位時才回退 `qryRes.do`，與 `src/vghtpe_booking/browser.py:743-760` 一致。
  3. **中文倒數與 Kitty CSI-u `Ctrl+C`**：`README.md:7,10,124,131` 補充中文可讀倒數範例（`1 小時 28 分 17 秒`，對應 `console.py:137-154`）與等待／掛號期間 `Ctrl+C` 即時中斷（含 Kitty CSI-u 與注音輸入法，對應 `console.py:191-275`、`orchestrator.py:283-327`、`cli.py:546-675`）。
  4. **移除本機絕對路徑**：`README.md:21` 改為 `cd vghtpe-booking`。
  5. **檢查指令對齊**：`README.md:109-116` 對齊 `Makefile:20-25`（`make test`、`make lint`、`uv run pytest -v`、`uv run ruff check src tests`、`uv run mypy`）。
  6. **專案結構更新**：`README.md:121-135` 補列 `Makefile`，並更新 `cli.py`、`vghtpe_config.py`、`console.py` 職責說明；樹狀圖所列 12 支 `src/vghtpe_booking/*.py` 與 `Makefile` 皆實際存在。
- **跨檔事實核對**：
  - 14 個環境變數清單（`README.md:74`）與 `.env.example:13-57`、`cli.py:128-145,424-484`、`captcha_assist.py:46` 完全一致。
  - 9 個 CLI 旗標與預設值（`README.md:95-103`）與 `cli.py:270-332,421-500` 完全一致。
- **範圍外異動**：無（`git diff` 僅改動 `README.md`）。

## 軸線摘要

- Standards：3 項 `minor`（`README.md:10` 用字微瑕、`README.md:121` 樹狀圖缺根節點、`vghtpe-booking-domain.md` 待補記 `queryResultReturn.do`；無 `blocker`／`major`）。
- Spec：0 項缺失或錯誤（`brief.md` 6 項變更與程式事實 100% 一致，無範圍外改動）。

## 審查意見清單

| # | 等級（blocker/major/minor） | 檔:行 | 問題 | 驗證法 | 處理（被審者填：採納／不採納＋理由） |
| --- | --- | --- | --- | --- | --- |
| 1 | minor | `README.md:10` | 「`即時中斷即清除`」連用兩個「即」字，語氣略重複，可微調為「`按 Ctrl+C 即時中斷並清除`」。 | 目視檢視 `README.md:10` 文句。 | |
| 2 | minor | `README.md:121-135` | `## 專案結構` 樹狀圖直接從 `├── Makefile` 開始而無根目錄名稱（如 `vghtpe-booking/`）。 | 目視檢視 `README.md:121-135` 區塊排版。 | |
| 3 | minor | `team/knowledge/vghtpe-booking-domain.md:10-16` | `README.md:9` 新增的實站端點 `queryResultReturn.do` 尚未同步紀錄於團隊領域知識檔（交由 `team-lead` 後續補記即可，不需改動 `README.md`）。 | 比對 `README.md:9`、`browser.py:743` 與 `vghtpe-booking-domain.md:10-16`。 | |
