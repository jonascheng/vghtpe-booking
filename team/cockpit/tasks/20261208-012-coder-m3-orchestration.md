status: draft

# 任務卡 20261208-012-coder-m3-orchestration

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking
- 目標：完成 Milestone 3（端對端常駐 CLI 主流程編排 `orchestrator.py`、回覆取消閉環、跨午夜重試與邊界異常處理、完整單元／整合／E2E 測試），更新 `evidence.md` 與 `work/m3-test.log`。
- 材料：
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/brief.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/review.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/qa-report.md
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/
  - /Users/jonas/Git/personal/vghtpe-booking/tests/
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **嚴格合規（零破解／零繞過／零實院自動測試）**：維持零 CAPTCHA／Cloudflare 破解實作，自動化測試全程僅連線本地 `127.0.0.1` `FakeVghtpeServer`。
  - **嚴格 TDD**：先寫失敗測試再寫實作（Red-Green-Refactor）；勿修改任何正式文件（`<REPO>/AGENTS.md`、`<REPO>/CLAUDE.md`、`<REPO>/README.md`、`<ROOT>/AGENTS.md`），勿執行 `git push` 或 `gh pr create`。
  - **核心規格（M3）**：
    1. **主流程編排器**（`src/vghtpe_booking/orchestrator.py`）：
       - 定義結構化執行結果 `OrchestratorOutcome`（狀態：`BOOKED_KEPT`、`BOOKED_AND_CANCELLED`、`BOOKING_FAILED`、`CANCEL_FAILED`、`NOT_SCHEDULABLE`、`PREWARM_FAILED`、`ABORTED`、對應 `exit_code`、`booking_result`、`cancel_result`、`detail`）。
       - 串接完整使用者旅程：
         1. 依 `BookingScheduler.plan()` 計算並通知排程計畫；若不可排程（`PAST_DATE` / `PAST_CUTOFF`）則通知後回傳 `NOT_SCHEDULABLE`（exit code `1`），不啟動瀏覽器。
         2. 呼叫 `scheduler.wait_for_window(plan, on_prewarm=...)`：
            - 於等待期間支援可配置的倒數狀態提示（避免洗版，例如可注入 `on_status` 或於 `scheduler.py` 支援選用 `on_wait_tick` 回呼顯示剩餘等待時間），不印出任何個資。
            - `on_prewarm` 觸發時呼叫 `client.prewarm()` 開啟可見瀏覽器並讓使用者於開放前先手動完成 Cloudflare 驗證；若 `prewarm()` 拋出 `TimeoutError` / `InterruptedError` / `RuntimeError`，妥善轉為 `PREWARM_FAILED` / `ABORTED`（exit code `1` / `130`）並安全結束。
            - 若等待期間按 Ctrl+C（`WaitOutcome.CANCELLED`）回傳 `ABORTED`（exit code `130`）；若超過截止時間（`ScheduleError(PAST_CUTOFF)`）回傳 `BOOKING_FAILED`（exit code `1`）並清楚通知原因。
         3. 進入開放時窗（`WaitOutcome.OPENED`）後執行 `client.book(request)`：
            - 實作 `brief.md` 假設 H3 緩解設計：若回傳 `FailureReason.SLOT_NOT_FOUND`（例如剛過 `00:00:00` 站台資料尚未刷新）且尚在截止時間前，依可配置之 `open_retry_attempts`（預設 `3`）與 `open_retry_interval_seconds`（強制 `>= 1.2` 秒，遵守節流）自動重試查詢；對 `FULL`、`CLOSED_OR_LEAVE`、`PAST_CUTOFF`、`DUPLICATE_BOOKING`、`CAPTCHA_INVALID`、`PATIENT_NOT_FOUND`、`SUSPENDED`、`USER_ABORTED` 等結果則立即停止重試。
            - 透過 `console.notify_booking_result()` 清楚通知掛號成功詳情（看診號碼、診間、日期午別、醫師）或失敗原因（經完整個資遮罩）。
         4. **掛號成功後之回覆取消閉環**：
            - 若 `booking_result.success is True`，呼叫 `prompt_cancel_confirmation()` 詢問使用者是否取消掛號。
            - 若使用者回覆取消（`取消` / `cancel` / `y` / `yes`）：呼叫 `client.cancel(request, booking_result)` 執行 HITL 取消流程，並以 `notify_cancel_result()` 回報取消結果（若因 `CAPTCHA_INVALID` 或 `TIMEOUT` 取消失敗，詢問使用者是否重試取消一次，避免使用者想取消卻因打錯驗證碼卡死）；取消成功回傳 `BOOKED_AND_CANCELLED`（exit code `0`），最終取消失敗回傳 `CANCEL_FAILED`（exit code `1`）。
            - 若使用者選擇保留掛號（按 Enter 或其他回覆）：顯示保留確認並回傳 `BOOKED_KEPT`（exit code `0`）。
         5. **資源與敏感個資清理保證（`finally`）**：無論成功、失敗、例外、瀏覽器關閉或 `KeyboardInterrupt`，一律保證呼叫 `client.close()`（容錯不覆蓋主結果）並清除記憶體敏感個資（`request.clear()` 與 `SecretRegistry.clear()`），工作目錄零寫檔。
    2. **CLI 整合**（`src/vghtpe_booking/cli.py`）：
       - 擴充 CLI 參數（驗證所有數值參數有限且符合下限，錯誤於互動輸入前即回傳 exit code `2`）：
         - `--prewarm-seconds`（預設 `180.0`，`>= 0`）
         - `--base-url`（預設 `https://www6.vghtpe.gov.tw/reg`）
         - `--browser-channel`（預設 `chrome`，支援 `chrome` / `chromium`）
         - `--headless`（預設 `False`；**嚴格安全防護**：若同時使用實院 URL `is_live_hospital_url()` 且指定 `--headless`，於互動輸入前明確拒絕並回傳 exit code `2`，確保實機必為可見瀏覽器 HITL）
         - `--open-retry-attempts`（預設 `3`，須 `>= 1`）
         - `--open-retry-interval`（預設 `1.5`，須有限且 `>= 1.2`）
         - `--dry-run`（預設 `False`；僅輸入驗證與計算排程計畫，不開啟瀏覽器）
       - `cli.main()` 支援可注入 `client_factory`、`sleep_fn`、`stop_event` 供單元／整合測試；正式執行時（非 `--dry-run`）建立 `PlaywrightHitlBookingClient`（綁定 console 提示回呼 `on_cloudflare_challenge` / `on_captcha_required`）並交由 `BookingOrchestrator` 執行完整端對端流程。
       - 針對 M1 舊有子行程測試（`tests/test_cli.py` 與 `tests/test_qa_m1_acceptance.py` 中僅測試 M1 排程計算後即結束的案例）：加上 `--dry-run` 保持對排程／個資／PTY 行為的回歸保護，並於 `evidence.md` 明確說明。
    3. **完整 E2E 測試**（`tests/test_orchestrator.py` 與 `tests/test_e2e_cli.py`）：
       - 使用 `BookingOrchestrator` 與 `cli.main()` 完整覆蓋：
         - 排程等待 → 預熱喚醒 → 開放掛號成功 → 使用者回覆「取消」→ HITL 取消成功閉環（含使用本地 `FakeVghtpeServer` + 真實本機 Chrome 的端對端閉環測試！）。
         - 掛號成功 → 使用者選擇保留不取消。
         - 剛開放 `SLOT_NOT_FOUND` 重試後成功（H3 驗證）。
         - 各類失敗通知（額滿、停診、驗證碼錯、重複掛號、逾時、預熱失敗、超過截止時間）。
         - 取消失敗（驗證碼錯誤）→ 使用者選擇重試取消 → 取消成功。
         - Ctrl+C（`KeyboardInterrupt`）與瀏覽器提前關閉時，保證清除個資、關閉瀏覽器、工作目錄零寫檔、日誌與輸出零明文個資。
  - **交接流程**：完成實作、全套 `pytest -v`、`ruff check .`、`mypy src` 並追加 M3 證據至 `evidence.md` 與 `work/m3-test.log` 後回報 `team-lead`，由 `team-lead` 安排 `reviewer` 審查。
- 產出位置：
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m3-test.log
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md」
