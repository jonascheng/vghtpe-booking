status: draft

# 任務卡 20261211-002-reviewer-env-config

- 交出人：team-lead
- 接手人：reviewer
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/brief.md
- 目標：對 `coder` 完成的 `.env` 自動設定與帶入實作進行雙軸審查（Standards + Spec），將意見寫入 `review.md`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/vghtpe_config.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_env_config.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_cli.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/.env.example`
  - `/Users/jonas/Git/personal/vghtpe-booking/.gitignore`
  - `/Users/jonas/Git/personal/vghtpe-booking/README.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/docs/adr/0001-captcha-assist-human-submit.md`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - **只寫 `review.md`，嚴禁修改任何業務程式碼、測試、設定或正式文件**（回合後會執行 `-newer .reviewer-start` 越界檢查）。
  - 嚴禁讀取 repo 根目錄的 `.env` 檔案。
- 請特別檢查（審查卡用）：
  1. 優先序是否嚴格遵守 `CLI 旗標 > os.environ > .env > 程式預設值`，以及 `--env-file` / `--no-env` 互斥與缺檔 fail-fast。
  2. `VGHTPE_WEB_PASSWORD` 未定義（詢問）vs 空值 `=`（無密碼不問）是否準確區分。
  3. 敏感個資保護：fail-fast 錯誤訊息與 log 是否完全不洩漏身分證／生日／密碼，例外路徑是否確實 `clear()`，遮罩摘要是否確實遮罩，權限過寬是否發出 `chmod 600` 警告。
  4. `GEMINI_API_KEY` 與 `GEMINI_MODEL` 是否正確從合併後環境傳入 `GeminiCaptchaRecognizer` 與 `VghtpeConfig`。
  5. 程式碼品質（函式切分、無重複邏輯、型別標註、與既有 `cli.py` 介面相容性）及文件一致性（`.env.example`、`README.md`、`ADR 0001`）。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/review.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/review.md」
