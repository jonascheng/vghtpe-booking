status: draft

# 任務卡 20261216-002-reviewer-readme-sync

- 交出人：team-lead
- 接手人：reviewer
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/brief.md
- 目標：獨立審查 `/Users/jonas/Git/personal/vghtpe-booking/README.md` 本次更新內容是否與程式碼、Makefile、`.env.example` 及 ADR 0001 一致，且無超範圍異動或遺漏。
- 材料：
  - /Users/jonas/Git/personal/vghtpe-booking/README.md
  - /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/evidence.md
  - /Users/jonas/Git/personal/vghtpe-booking/Makefile
  - /Users/jonas/Git/personal/vghtpe-booking/.env.example
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py
  - /Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/vghtpe_config.py
  - /Users/jonas/Git/personal/vghtpe-booking/docs/adr/0001-captcha-assist-human-submit.md
- 規矩：遵守 /Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md；只寫審查意見至 `review.md`，不可修改 `README.md`、業務碼或測試檔。
- 請特別檢查（審查卡用）：
  1. `git diff` 僅改動 `README.md`，且涵蓋 `brief.md` 所列全部 6 項修改（Makefile、原位取消／qryRes.do 回退、中文倒數與 Kitty CSI-u Ctrl+C、移除本機絕對路徑、ruff/mypy 指令對齊、專案結構說明）。
  2. `README.md` 描述的細節（`Makefile` 目標名、變數 `ENV_FILE`、`caffeinate -i`、取消行為、`format_duration_zh`、14 個環境變數、CLI 旗標與預設值、ADR 0001 邊界）是否完全忠實於實作，無誇大或過時之處。
  3. 無新增不存在的檔案或路徑，且無洩漏任何個人資料或敏感字面值。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/review.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261216-readme-sync/work/review.md」
