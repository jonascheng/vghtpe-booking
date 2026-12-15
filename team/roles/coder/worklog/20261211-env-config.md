status: draft

# coder worklog — 20261211-env-config

## 學到什麼
1. **CLI 旗標 `default=None` 是實作 `CLI > os.environ > .env > default` 優先序的關鍵**：若 `argparse` 直接設成程式預設值（如 `DEFAULT_VGHTPE_BASE_URL`），無法區分使用者是顯式傳入與預設同值的旗標還是未傳入旗標；改設 `default=None` 並由 `_resolve_param` 追蹤來源標籤（`cli_flag` vs `env_key`），不僅能讓 CLI 旗標確實覆蓋 `.env`，也能在 env 值超出範圍時精確回報 `VGHTPE_*` 變數名稱而非 `--*` 旗標（`src/vghtpe_booking/cli.py:270-480`）。
2. **`VGHTPE_WEB_PASSWORD=` 空值與未定義語意區分**：`VGHTPE_WEB_PASSWORD` 在 `os.environ`/`.env` 中以 key 存在且為空字串代表「明確無密碼（跳過 `secret_input_fn`）」，未定義該 key 才互動詢問；其餘 6 個掛號欄位與執行參數則以空字串／純空白視為未設定（回退互動輸入或程式預設值），讓使用者複製 `.env.example` 後只填部分欄位也不會誤觸 fail-fast（`src/vghtpe_booking/cli.py:124-155`）。
3. **不依賴全域 `os.environ` 變異與 `from None` 例外鏈隔離**：`main` 透過局部 `{**dotenv_values, **os_env}` 傳給 `prompt_booking_request(..., env=...)` 與 `GeminiCaptchaRecognizer(..., env=...)`，搭配 `raise EnvValidationError(...) from None`，既避免測試間環境污染，也防止 traceback frame locals 攜帶敏感輸入字串（`src/vghtpe_booking/cli.py:76-87,510-566`）。

## 踩到什麼坑
1. **`.gitignore` 的 `.env.*` 規則會誤排除 `.env.example`**：既有 `.gitignore:24` 含 `.env.*`，導致新增 `.env.example` 被 `git check-ignore` 判定為 ignored；需補上 `!.env.example` 例外才能追蹤範本檔（`.gitignore:25`）。
2. **既有 CLI 測試未隔離 CWD `.env` 與宿主 `VGHTPE_*` 環境變數**：`tests/test_cli.py` 部分測試直接呼叫 `main()` 而未 `chdir(tmp_path)`，若工作目錄存在 `.env` 或環境已有 `VGHTPE_*` 會跳過預期的互動輸入／`KeyboardInterrupt` 測試；於 `tests/test_cli.py:12-34` 加入局部 `autouse` 隔離 fixture（`monkeypatch.chdir(tmp_path)` + `delenv`）解決。
3. **合規測試寫死 `src/vghtpe_booking/*.py` 模組數為 13**：`tests/test_qa_m3_acceptance.py:354` 斷言 `len(py_files) == 13`，且 `uv` 在沙盒預設寫 `~/.cache/uv` 會報 `Operation not permitted`（需設 `UV_CACHE_DIR=/tmp/uv-cache`）；將 `.env` parser 置於 `vghtpe_config.py` 維持 13 檔，並依「先沙盒驗證、127.0.0.1 迴環測試改允許環境重跑」原則完成 428 項全數驗證。

- 臨時崗轉記：無

## 建議改哪條手冊（只寫建議，改前先給老闆看）
- `team/AGENTS.md:閘門`（`:36`）：目前寫「要修改 `<ROOT>/AGENTS.md`、`<REPO>/README.md`、`<REPO>/AGENTS.md`、`<REPO>/CLAUDE.md` 前，必先交請示單由老闆回「核准修改 <檔名>」。」→ 建議補充「若閘門 1 已核准之 `brief.md` 明列須修改該正式文件，由 `team-lead` 於閘門 1 請示時一併取得或補記『核准修改 <檔名>』原話，再派卡給 `coder`」，理由：本案 `brief.md` 閘門 1 已明載更新 `README.md` 並獲「`ok`」，但形式上仍被 `reviewer` 標記缺閘門 3 原話（`review.md` #6），先釐清可避免審查重工。
