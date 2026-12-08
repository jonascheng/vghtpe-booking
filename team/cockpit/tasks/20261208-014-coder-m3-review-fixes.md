status: draft

# 任務卡 20261208-014-coder-m3-review-fixes

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking
- 目標：針對 `review.md` Milestone 3 第 1 輪審查意見（M3-1 至 M3-5，含 2 項 major、3 項 minor）以 TDD 逐條修正程式碼與測試、填寫 `review.md` 每一條的「處理」欄，並更新 `evidence.md` 與 `work/m3-test.log`。
- 材料：
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/review.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/
  - /Users/jonas/Git/personal/vghtpe-booking/tests/
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **2 項 `major`（M3-1、M3-2）必採納並先補失敗測試再修正（TDD）**：
    - M3-1：`VghtpeConfig` 與 `cli.py` 驗證 `base_url` 不可含前後空白（或正規化驗證）、`urlparse(base_url)` 必須為 `http` / `https` scheme 且具非空 `hostname`；`is_live_hospital_url()` 對 `hostname.lower().rstrip(".")` 檢查，確保 `https://www6.vghtpe.gov.tw./reg --headless`、`www6.vghtpe.gov.tw/reg --headless`、`ftp://127.0.0.1/reg` 於互動輸入前一律拒絕並回傳 exit code `2`。
    - M3-2：`orchestrator.py` `_book_with_retry()` 改以 `not current_plan.is_schedulable` 涵蓋 `PAST_CUTOFF` 與跨日 `PAST_DATE`，避免跨午夜後仍發起第二次 `book()`。
  - **建議全數採納 `minor`（M3-3 至 M3-5）**：
    - M3-3：`scheduler.py` `poll_interval_seconds` 與 `wait_tick_interval_seconds` 補 `math.isfinite()` 檢核。
    - M3-4：`prompt_cancel_retry()` 讓 `KeyboardInterrupt` / `EOFError` 正確傳遞（或由 `orchestrator.py` 轉為 `ABORTED` / `exit_code=130`）；`orchestrator.py` `finally` 採內層 `try ... finally: request.clear()` 確保即使 `client.close()` 遇 `BaseException` 仍清除個資；`cli.py` 以 `contextlib.closing(client)` 雙重保護資源關閉。
    - M3-5：抽出公開 `BookingRequest.collect_secrets()`（取代 `orchestrator.py` 跨模組匯入 `browser._collect_request_secrets`）、補齊無效 `--base-url`／尾點實院 URL／`SLOT_NOT_FOUND` 重試耗盡／`cancel()` `USER_ABORTED`（exit 130）測試，並校正 `evidence.md:90` 行號（同時順手修 `evidence.md:79` 的 `177` 舊字樣為 `185`）。
  - 填寫 `review.md` M3-1 至 M3-5 所有「處理」欄，重跑全套 `pytest -v`（含全部 localhost / Chrome E2E 測試）、`ruff check .`、`mypy src`，更新 `work/m3-test.log` 與 `evidence.md`。
  - 勿修改正式文件、勿執行 `git push` 或 `gh pr create`。完成後回報 `team-lead` 安排第 2 輪複查。
- 產出位置：
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/review.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m3-test.log
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/review.md」
