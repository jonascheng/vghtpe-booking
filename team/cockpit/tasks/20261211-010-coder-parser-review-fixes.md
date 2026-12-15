status: draft

# 任務卡 20261211-010-coder-parser-review-fixes

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/brief.md
- 目標：依 `review.md` 修正 2 項 `major` 邊界缺陷（#1 `_strip_boilerplate` 由內而外拆解、#2 `病歷號：` 頁首不誤判 `PATIENT_NOT_FOUND`）並整理 `minor` #4b / #5，逐條填寫 `review.md`「處理」欄，更新 `evidence.md` 與全套驗證。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/review.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - 採納並修正 #1（`reversed(...)` 由內而外拆解且不誤刪外層容器失敗訊息）、#2（`病歷號：` 頁首不誤觸 `PATIENT_NOT_FOUND`，`代碼：E999` + 一般訊息應回傳 `UNKNOWN_ERROR`）、#4b（`parse_cancel_result` 補 `has_error_code` 檢查）、#5（整理重複關鍵字與 `_, best_rec`）。
  - #3（`target_*` 未命中回退最新列）與 #4a（selector 集中）請於 `review.md` 表格評估填寫「採納／不採納＋理由」。
  - 補齊 #1 與 #2 的測試案例（全數匿名化資料），並重跑 `uv run ruff check src tests`、`uv run mypy`、`uv run pytest -v` 更新 `evidence.md`。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/evidence.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/evidence.md」
