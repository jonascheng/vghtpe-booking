status: draft

# 任務卡 20261217-005-qa-result-display-format

- 交出人：team-lead
- 接手人：qa
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/brief.md
- 目標：對 `feat/result-display-format` 分支執行獨立驗收與完整單元／整合／E2E 回歸測試，逐項驗證 `brief.md` Q1-Q4 及實際色碼區塊渲染效果，產出 `work/qa-report.md`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/review.md`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - 不修改任何業務實作碼（`src/`）；僅可檢視、執行驗證與撰寫測試報告。
  - 獨立重跑：
    - `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests`
    - `UV_CACHE_DIR=/tmp/uv-cache uv run mypy`
    - 完整 `UV_CACHE_DIR=/tmp/uv-cache uv run pytest -v`（於允許本機 `127.0.0.1` 迴環連線環境，涵蓋單元、整合、E2E 與 `test_qa_m3_acceptance.py`），完整輸出存至 `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/work/qa-pytest.log`。
  - 逐項實測驗證 `brief.md` Q1–Q4：
    1. 實站風格 10 欄結果頁（多筆 `已取消` + 目標 `已掛號`／取消後全變 `已取消`，含匿名化資料與空病歷號）解析與渲染（確認不再出現「跳到主要內容」或單行整頁傾印）。
    2. `color=True` 色碼區分（掛號成功綠、取消成功青＋本次黃、失敗紅、歷史已取消灰）與 `color=False` / `NO_COLOR=1` / 非 TTY 零 `\x1b[` 逃脫碼。
    3. 外部控制字元（`\x1b[31m`、`\x07`）剝除與 `status_code` 秘密遮罩。
    4. `src/vghtpe_booking/*.py` 維持 13 支檔案、`pyproject.toml` 與正式文件未變更。
  - **嚴禁執行 `git commit`、`git push` 或 `gh pr create`**。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/work/qa-report.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/work/qa-report.md」
