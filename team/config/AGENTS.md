# Config 權限設定目錄說明

- **放什麼**：各角色上崗時載入的 harness 權限與環境設定檔。
- **不放什麼**：不放含有機密憑證或 API Key 的檔案（機密放環境變數或 `.env`）、不放啟動腳本（放 `<ROOT>/bin/`）。
- **怎麼組織**：單層放置各角色的設定檔。
- **怎麼命名**：依 `<harness>-<資料夾名>.<ext>` 命名（例：`claude-reviewer.json`、`codex-coder.rules`；Antigravity CLI 採全域設定，記錄於 `README.md` 安全欄杆表）。
