# Bin 團隊腳本目錄說明

- **放什麼**：團隊結構檢查腳本 `check.py`、常駐角色環境設定 `team.env`、以及常駐角色上崗／下崗／重啟腳本 `up.sh`、`down.sh`、`restart.sh`。
- **不放什麼**：不放單一任務的業務分析或測試腳本（放該案卷 `<ROOT>/cockpit/questions/YYYYMMDD-<短名>/work/`）、不放腳本測試（放 `<ROOT>/tests/`）。
- **怎麼組織**：單層放置可執行腳本與 `team.env`。
- **怎麼命名**：固定命名為 `check.py`、`team.env`、`up.sh`、`down.sh`、`restart.sh`。
