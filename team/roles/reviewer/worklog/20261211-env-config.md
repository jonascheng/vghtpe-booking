status: draft

# reviewer worklog — 20261211-env-config

## 學到什麼

- **`.env` 優先序與預設值覆蓋偵測**：為確保「顯式傳入與預設值相同的 CLI 旗標」（如 `--base-url https://www6.vghtpe.gov.tw/reg`）仍能覆蓋 `.env`，`argparse` 須設 `default=None` 才能區分「未傳旗標」與「顯式指定」；同時 `VGHTPE_WEB_PASSWORD=`（明確無密碼）vs 未定義該鍵（互動詢問）須以 `"VGHTPE_WEB_PASSWORD" in source` 精確區分（`src/vghtpe_booking/cli.py:142,275-336`）。
- **雙軸獨立審查捕捉來源標籤錯置與重複邏輯**：實測 `ruff`、`mypy`（13 檔）與 231 項非網路單元／合規測試全過外，Standards + Spec 雙軸並行審查精準抓出「env 變數通過型別轉換但超出範圍時，錯誤訊息誤報 CLI 旗標名而非 `VGHTPE_*`」及 5 組參數重複解析等 6 項 `minor` 意見；`coder` 於本輪全數逐條回覆處理完畢（採納 4 項、不採納 1 項、交 `team-lead` 補記 1 項，見 `team/cockpit/questions/20261211-env-config/work/review.md:65-70`）。
- **既有合規測試對模組數量的硬性約束**：`tests/test_qa_m3_acceptance.py:354` 斷言 `len(py_files) == 13`，審查提出將通用 parser 拆出 `vghtpe_config.py` 的架構建議前，須同步考量是否牽動既有合規測試。

## 踩到什麼坑

- **Spec 審查 subagent 在沙盒內執行完整 `pytest` 卡等**：派發給 `research` subagent（Spec Reviewer）時未先告知沙盒會封鎖 `127.0.0.1` 迴環測試，導致 subagent 在背景跑完整 `pytest` 遇到大量沙盒失敗與等待；改由主 `reviewer` 執行 231 項非網路測試並透過 `send_message` 通知 subagent 略過重跑後才順利收斂。
- **敏感檔案隔離與無快取自檢**：本次 repo 根目錄存在真實 `.env`，需於本身與 subagent prompt 明令禁止讀取 `<REPO>/.env`；全程搭配 `PYTHONDONTWRITEBYTECODE=1` 與 `/tmp/*` 快取目錄執行檢查，回合結束 `/usr/bin/find ... -newer work/.reviewer-start` 嚴格僅出現 `review.md`。
- 臨時崗轉記：無（本次審查調用 2 個內建唯讀 `research` subagent，未調用 `scout` 臨時崗）。

## 建議改哪條手冊（只寫建議，改前先給老闆看）

- `team/roles/reviewer/AGENTS.md:5-6`（`## 職責` 第 2 點）：現在僅規定唯讀 Python 測試與靜態檢查須帶快取隔離環境變數 → 建議補充「在沙盒環境執行 `pytest` 或派發 `research` subagent 驗證時，應限定跑純單元／無網路測試（或明確通知 subagent 免重跑迴環瀏覽器測試），避免於受限沙盒跑完整套件而卡等」，理由：本次 Spec subagent 因重跑全套含迴環／Playwright 測試而在沙盒阻塞逾 1 分鐘。
- `team/AGENTS.md:36`（`## 閘門` 第 3 點）：現在規定修改 `<REPO>/README.md` 等正式文件前必先交請示單由老闆回「核准修改 `<檔名>`」 → 建議補充「若閘門 1 已核准之 `brief.md` 已明列修改 `<REPO>/README.md` 之範圍，得明定是否視同授權或仍須另補閘門 3 原話」，理由：本次 `brief.md:32` 已列更新 `README.md` 並獲閘門 1 核准，但因未見獨立閘門 3 原話，審查仍須列為流程註記。
