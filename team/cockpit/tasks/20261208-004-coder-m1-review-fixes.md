status: draft

# 任務卡 20261208-004-coder-m1-review-fixes

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking
- 目標：針對 `review.md` 第 1 輪審查意見（3 項 major、8 項 minor）逐條修正程式碼與測試、填寫 `review.md` 每一條的「處理」欄（採納／不採納＋理由），並更新 `evidence.md` 與 `work/m1-test.log`。
- 材料：
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/review.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/brief.md
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - 所有 3 項 `major`（#1、#2、#3）必採納並先補失敗測試再修正（TDD）。
  - 其餘 `minor`（#4–#11）建議全數採納修正（特別是 #4 `OPEN_NOW` Ctrl+C、#5 `--prewarm-seconds` 非負與有限浮點數檢查、#6 跨截止非 0 exit code、#7 naive datetime 檢查、#9 混用分隔符與密碼空白檢查、#10 正則邊界與 `stack_info`、#11 `evidence.md` provenance 行號與測試覆蓋缺口）；若有任一不採納須詳寫技術理由。
  - 在 `review.md` 逐條完整填寫「處理」欄（每條明確寫「採納：…」或「不採納：…」＋對應檔案與行號／驗證結果）。
  - 重跑 `uv run --no-sync pytest -v`、`uv run --no-sync ruff check .`、`uv run --no-sync mypy src`，更新 `work/m1-test.log` 與 `evidence.md`。
  - 完成後回報 `team-lead`，由 `team-lead` 安排 `reviewer` 第 2 輪複查。
- 產出位置：
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/review.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/work/m1-test.log
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261208-vghtpe-auto-booking/review.md」
