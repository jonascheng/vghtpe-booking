status: draft

# 任務卡 20261208-002-coder-m1-core-cli

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking
- 目標：完成 Milestone 1（`uv` Python 專案骨架、領域模型與敏感個資保護、北榮 27 天／00:00 排程計算器、CLI 互動輸入與 Console 通知／回覆取消介面），以 TDD 開發並通過單元／整合測試、ruff 與 mypy，撰寫 `evidence.md` 與 `work/m1-test.log`。
- 材料：
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/brief.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/scout-vghtpe-flow.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/roles/coder/AGENTS.md
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **嚴格 TDD**：先寫失敗測試再寫實作（Red-Green-Refactor）。
  - **專案結構與套件管理**：使用 `uv` 建立於 `/Users/jonas/Git/personal/vghtpe-booking`（`pyproject.toml`、`uv.lock`、`src/vghtpe_booking/`、`tests/`），設定 `pytest`、`ruff`、`mypy`（strict 或嚴格型別檢查）。本階段僅安裝 M1 所需依賴即可（勿修改正式文件 `<REPO>/AGENTS.md`、`<REPO>/CLAUDE.md`、`<REPO>/README.md`、`<ROOT>/AGENTS.md`）。
  - **核心規格（M1）**：
    1. **領域模型與輸入驗證**（`models.py` / `validation.py`）：
       - 身分證字號（台灣國民身分證字號格式與官方檢核碼驗證，並支援新式居留證號 `[A-Z][89]\d{8}` 檢核；自動轉大寫去空白）。
       - 出生年月日（同時支援西元 `YYYY-MM-DD` / `YYYY/MM/DD` / `YYYYMMDD` 與民國 `YYY-MM-DD` / `YYY/MM/DD` / `YYYMMDD` 解析，驗證合理日期且不可晚於今日；提供格式化輸出 `pbirth_mm`、`pbirth_dd`、西元／民國字串）。
       - 科別（名稱或代碼）、複診日期（合法日期驗證）、看診醫師姓名、看診午別（上午 `MORNING` / 下午 `AFTERNOON` / 夜診 `EVENING` / 不限 `ANY`）、選用網路掛號密碼（若提供須為 5–10 碼英數）。
       - **敏感個資零落盤與遮罩**：身分證字號、出生年月日、網路掛號密碼不得以明文出現在 `__repr__`、`__str__`、例外訊息或任何 log（提供 logging redaction filter）；提供 `clear()` / context manager 在流程結束或中斷時清除記憶體中的敏感資料；嚴禁寫入磁碟。
    2. **北榮排程計算器**（`scheduler.py`）：
       - 使用 `zoneinfo.ZoneInfo("Asia/Taipei")`。
       - 依北榮規則：可預約 27 天內（含當日）門診，每日 `00:00:00` 開放第 27 天後之門診（即 `open_at = datetime(visit_date - 27 days, 00:00:00, tzinfo=Asia/Taipei)`）。
       - 依北榮當日截止規則：上午診 `10:00`、下午診 `15:00`、夜診 `19:00`（若午別不限則取最晚 `19:00`）；過去日期或已過當日截止時間須回報明確錯誤狀態（不可靜默排程）。
       - 支援提前預熱喚醒（`prewarm_seconds`，例如開搶前 180 秒喚醒以開啟瀏覽器通過 Cloudflare）、可注入 `Clock` 與 `sleep` 函式（供單元測試無真實等待精準驗證）、支援 `threading.Event` / `KeyboardInterrupt` 優雅中斷。
    3. **CLI 互動輸入與 Console 通知／取消介面**（`cli.py` / `console.py`）：
       - 提供互動式輸入流（透過可注入 `input_fn` / `secret_input_fn` / `output_fn` 方便單元測試），驗證失敗時提示重填。
       - 定義結構化掛號結果模型（`BookingResult`：成功／失敗、看診號、診間、日期午別、醫師、失敗原因分類 `FailureReason` 與詳細說明）與取消結果模型（`CancelResult`）。
       - 提供 Console 結果通知函式與掛號成功後之取消確認互動（接受 `取消` / `cancel` / `y` / `yes` 觸發取消，其餘保留退出）。
  - **交接流程**：本卡完成實作、測試與 `evidence.md` 後回報 `team-lead`，由 `team-lead` 執行 `touch work/.reviewer-start` 並派卡給 `reviewer` 審查（勿於本卡執行 `git push` 或 `gh pr create`）。
- 產出位置：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m1-test.log`
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md」
