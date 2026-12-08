status: draft

# team-lead worklog — 20261208-vghtpe-auto-booking

## 學到什麼
1. **前置 `scout` + 實機瀏覽器驗證的價值**：先由 `scout` 考證公開資料，再以實機 Chrome 檢查 `www6.vghtpe.gov.tw/reg/home.do`，於閘門 1 前即發現 Cloudflare Managed Challenge 與站內 `captcha.jpg` 雙重驗證關卡，讓老闆及早拍板合規的可見瀏覽器人機協作（HITL）CLI 設計，避免走冤枉路。
2. **三階段迭代（TDD → Reviewer 雙輪 → QA 獨立驗收）成效極高**：M1/M2/M3 三階段合計經 `reviewer` 攔下 11 項實質 major 缺陷（含子 logger 略過個資遮罩、`playwright.sync_api.TimeoutError` 非內建 `TimeoutError` 子類、多筆取消退回 `.first` 誤刪風險、尾點實院 FQDN `www6.vghtpe.gov.tw.` 繞過 `--headless` 防護等），經 `coder` 全數 TDD 修正並由 `qa` 以 227 項測試（含真實本機 Chrome + `FakeVghtpeServer`）驗收通過。
3. **Reviewer 越界防呆**：在審查任務卡明確要求 `PYTHONDONTWRITEBYTECODE=1`、快取導向 `/tmp` 與 `git --no-optional-locks`，讓 6 次 `reviewer` 回合全數 100% 通過 `/usr/bin/find -newer work/.reviewer-start` 越界檢查（零誤報快取檔）。

## 踩到什麼坑
1. **`herdr agent prompt --wait` / `wait` 在 `agy 1.5.26` 偶發提早回報 `done`**：對方仍在執行工具或背景測試時，herdr 偶爾短暫回報 `agent_status: "done"`；靠嚴守規矩 7（檢查產出檔 + `herdr agent read` 確認畫面）並搭配 `schedule` 計時器成功避開誤判與重發。
2. **Sandbox 封鎖 `127.0.0.1` 迴環連線與 Unix socket**：`herdr` CLI 與本地 `FakeVghtpeServer` + Chrome 整合測試在預設沙盒下均會遭 `Operation not permitted` / `net::ERR_ACCESS_DENIED`，需明確區分沙盒內外執行範圍。
3. **跨里程碑 CLI 行為演進影響舊子行程測試**：M1 子行程測試預期 CLI 印完排程即退出，M3 接入真實編排器後需以 `--dry-run` 保護舊排程／PTY 回歸測試；提早盤點 `tests/test_qa_m1_acceptance.py` 避免了無謂打回。
- 臨時崗轉記（`scout` — `work/scout-vghtpe-flow.md`）：
  1. 北榮複診送出端點站方拼字為 `regResultRuturn.do`（`Ruturn`），實作不可誤改為 `Return`。
  2. `opdTimetable.do` 的 `oregForm` 以平行隱藏欄位 `regDocName`/`regDate`/`regRoomNo` 對應 `regKey` radio，且內容可能夾帶 `<br/>`。
  3. 複診表單主要用 `pbirth_mm`/`pbirth_dd`，但查詢頁與特定情境可能需完整西元生日與選用「網路掛號密碼（5–10 碼）」。
  4. `search_web` 摘要常含 Grounding redirect URL，搭配 `github-mcp-server` 交叉查證近期公開專案能補齊精準 `.do` 端點與表單欄位。

## 建議改哪條手冊（只寫建議，改前先給老闆看）
- `team/AGENTS.md`（協作規矩 6 與 7）：現在寫「`prompt --wait` 逾時才用 `herdr agent wait`」→ 建議補充「若 `agy` 在回合中提早回報 `done` 但產出檔尚未生成／更新，先以 `herdr agent read` 確認畫面仍在執行，再以 `schedule` 計時器等待，絕不重發 prompt」，理由：本次實測 `agy 1.5.26` 多次出現提早 `done`，補註可防止其他角色誤判已完成或重發。
- `team/roles/reviewer/AGENTS.md`（職責 2）：現在寫「執行唯讀 `git` 命令時使用 `git --no-optional-locks`」→ 建議補充 Python 專案唯讀驗證須帶 `PYTHONDONTWRITEBYTECODE=1` 並將 `pytest`/`ruff`/`mypy`/`uv` 快取導向 `/tmp`，理由：避免在 `<REPO>` 留下 `__pycache__` 或 `.pytest_cache` 導致越界檢查誤報。
