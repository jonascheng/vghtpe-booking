status: draft

# 任務卡 20261211-011-qa-live-result-parser

- 交出人：team-lead
- 接手人：qa
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/brief.md
- 目標：對實站 `queryResultReturn.do` 解析修正（含 R1 審查修正後版本）執行獨立驗收與完整回歸測試，將實測結果寫入 `qa-report.md`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/review.md`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - 獨立重跑 `uv run ruff check src tests`、`uv run mypy`、`uv run pytest -v`（於允許 `127.0.0.1` 迴環連線環境），確認包含 `test_parser.py`、`test_browser.py` 新增案例在內全數通過。
  - 確認測試資料全數匿名化，無任何真實個資。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/qa-report.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-live-result-parser/work/qa-report.md」
