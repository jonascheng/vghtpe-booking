status: draft

# 任務卡 20261217-003-coder-review-fixes

- 交出人：team-lead
- 接手人：coder
- 案卷：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/brief.md
- 目標：逐條處理 `review.md` 第 1 輪審查意見（3 項 `major` + 3 項 `minor`），補寫對應 TDD 測試、更新 `review.md` 處理欄與 `evidence.md`，並通過 `ruff`、`mypy` 與全套 `pytest`。
- 材料：
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/review.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/evidence.md`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/browser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/src/vghtpe_booking/console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_parser.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_console.py`
  - `/Users/jonas/Git/personal/vghtpe-booking/tests/test_browser.py`
- 規矩：遵守 `/Users/jonas/Git/personal/vghtpe-booking/team/AGENTS.md`；本卡額外限制：
  1. **逐條處理 `review.md` 6 項意見**（建議全數採納；若不採納須給具體理由並填寫 `處理` 欄）：
     - **#1（major，終端控制字元注入防護）**：在 `console.py` 對來自外部結果／紀錄的字串先剝除 ANSI CSI/OSC 序列與 C0/C1 非換行控制字元（如 `\x1b`、`\x00-\x08`、`\x0b-\x1f`、`\x7f-\x9f`），再進行寬度計算與色碼包覆；補寫測試驗證含 `\x1b[31m` / `\x07` 之欄位在 `color=False` 時不含 `\x1b` 與控制字元。
     - **#2（major，`status_code` 秘密遮罩）**：在 `parser.py` 的 `parse_booking_result()` 與 `parse_cancel_result()` 對 `status_code` 套用 `_mask_optional(..., secret_list)`；補寫測試驗證 `代碼：Pass1234` 搭配 `secrets=["Pass1234"]` 時不洩漏明文。
     - **#3（major，`_find_matching_record_index` 缺欄誤匹配）**：當主結果指定某欄位（如 `queue_number="088"`、`doctor_name`、`session`、`department`、`room_number`）時，若候選列對應欄位為 `None`/空字串不可放行略過（應視為不匹配）；補寫對應回歸測試。
     - **#4（minor，`_display_width` 組合字元寬度）**：對 `unicodedata.category(ch) in ("Mn", "Me", "Cf")` 計寬度 `0`；補寫含 `"Cafe\u0301"` 之對齊測試。
     - **#5（minor，無提示 `parse_cancel_result` 回退策略）**：在 `require_hint_match=True` 且無 `target_*` 提示時，若僅單筆紀錄才回退填寫，多筆歷史 `已取消` 列不誤選較晚列；同時統一同名醫師匹配選擇順序（偏好最新列一致化），補寫測試。
     - **#6（minor，小幅去重與空行修正）**：抽取 `console.py` 失敗區塊與 `browser.py` 取消提示共用 helper，並修正 `console.py` 在 `BookingResult(success=True, records=(rec,))` 無摘要欄位時標頭與 `[掛號紀錄]` 間多餘空行，補寫測試。
  2. **更新 `review.md` 處理欄**：將 6 列「處理（被審者填：採納／不採納＋理由）」全部填齊（標明已實作之 `檔:行` 與測試名稱，確保無殘留「待修正」）。
  3. **更新 `evidence.md` 與 `work/test.log`**：重跑 `ruff`、`mypy` 與完整 `pytest -v`（寫入 `work/test.log`），並更新 `evidence.md` 的 `git diff --stat`、關鍵改動行號與測試結果。
  4. **嚴禁執行 `git commit`、`git push` 或 `gh pr create`**。
- 產出位置：/Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/evidence.md
- 回覆格式：最後只回一句「完成 /Users/jonas/Git/personal/vghtpe-booking/team/cockpit/questions/20261217-result-display-format/evidence.md」
