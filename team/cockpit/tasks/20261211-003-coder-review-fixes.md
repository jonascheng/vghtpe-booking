status: draft

# 任務卡 20261211-003-coder-review-fixes

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/brief.md
- 目標：依 `review.md` 回覆 6 項 `minor` 審查意見（填寫「採納／不採納＋理由」），採納並修正 #1、#2、#5，更新 `evidence.md` 與全套驗證。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/review.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_env_config.py`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - 審查意見 #1（env 超範圍錯誤訊息改顯示 `VGHTPE_*` 變數名並抽取共用解析 helper）、#2（`env_session` 去重）、#5（補相對路徑 `--env-file` 與 `EnvValidationError` 清除 `SecretValue` 測試）：採納並實作修正。
  - #3（`dataclass` 封裝）、#4（拆獨立模組）可視複雜度採納或填「不採納＋維持精簡理由」；#6（閘門 3 原話補記）由 `team-lead` 處理，請於 `review.md` 表格逐條填寫「處理」欄。
  - 修正後重跑 `uv run ruff check src tests`、`uv run mypy`、`uv run pytest -v`，並更新 `evidence.md`。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/evidence.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/evidence.md」
