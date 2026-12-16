status: draft

# 任務卡 20261211-001-coder-env-config

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/brief.md
- 目標：在 `feat/captcha-assist` 分支實作 `.env` 自動載入、7 個掛號欄位與常用 CLI／模型設定自動帶入、安全權限檢查與遮罩摘要，並更新 `.env.example`、`README.md` 與 ADR 0001 修訂註記，通過全部單元／整合測試、`ruff` 與 `mypy`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/brief.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/cli.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/vghtpe_config.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/captcha_assist.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/security.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/README.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/docs/adr/0001-captcha-assist-human-submit.md`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  - 採 TDD 開發：先寫測試再寫實作，不可破壞既有測試（若 `tests/` 需對 CWD `.env` 做隔離請妥善注入 `env` 或使用 `tmp_path`）。
  - 嚴禁讀取或修改 repo 根目錄既有的 `.env` 檔案，也不可把任何真實個資或金鑰寫進測試、範例或文件。
  - 不新增外部 runtime 依賴（內建輕量 `.env` parser）。
  - 必須保留 `cli.py` 現有函式與 `main(...)` 介面相容性（可增加選用參數如 `env: Mapping[str, str] | None = None`、`cwd: Path | None = None` 供測試注入）。
  - 完成後務必執行 `uv run pytest`、`uv run ruff check src tests`、`uv run mypy`，並將實測指令與結果寫入 `evidence.md`。
  - 不可執行 `git push` 或 `gh pr create`（須經閘門 2）。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/evidence.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261211-env-config/work/evidence.md」
