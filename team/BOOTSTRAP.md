<!-- BOOTSTRAP rev unknown, exported 2026-12-08 -->
# Agent Team Bootstrap Guide

Oct 18, 2026 · @Jonas Cheng

本文件寫給 AI agent 讀。使用者會說「讀這份文件，幫我建團隊」；你照下方執行協議，先訪談、再建檔、最後在 Herdr 裡把每個角色帶上岗，並以檔案驗收每一步。

## 執行協議（agent 先讀這節）

**先取全文。** Docs 的 `read` 只回大綱，拿不到全文。開始 Phase 0 前先用 `export` 取得全文，步驟見 Phase 1「存 BOOTSTRAP.md」；`<ROOT>` 未定前先解碼到暫存檔（例：`$TMPDIR/BOOTSTRAP.md`；`$TMPDIR` 不可寫時改用任一可寫暫存處），`<ROOT>` 建好後搬入，Phase 1 存成 `<ROOT>/BOOTSTRAP.md`。

你的工作：把使用者的意圖變成一個能在 Herdr 裡自己運轉的 agent 團隊。整個過程依序走六個 phase，每個 phase 結束在一個可用檔案或命令輸出檢查的**完成條件**；沒達成不進下一個 phase。

| Phase | 做什麼 | 完成條件 | 在哪跑 |
| --- | --- | --- | --- |
| 0 訪談 | 先定服務的專案與根目錄、排除既有團隊，再一次一題問清意圖，填 `intake.md` | 必答題都有答案或明寫「留空」；使用者對摘要回「可以」；`intake.md` 末行寫 `Phase 0 done <日期>` | 一般終端 |
| 1 骨架 | 建目錄、總規矩、名冊、模板，存一份本文件 | 見 Phase 1 完成條件；`intake.md` 末行寫 `Phase 1 done <日期>` 後 `git commit` 成功 | 一般終端 |
| 2 角色 | 每個角色一份五段式手冊、檢查腳本 | `check.py --only structure sizes links handbooks` 印 `OK`；`intake.md` 末行寫 `Phase 2 done <日期>` 後 `git commit` 成功 | 一般終端；`herdr agent list` 需在 sandbox 外 |
| 3 Herdr | 安裝、integration、權限檔 | 用到的 harness integration 為 `current`；`check.py` 全段印 `OK`；`intake.md` 末行寫 `Phase 3 done <日期>` 後 `git commit` 成功 | 一般終端；`herdr` 命令在 sandbox 外 |
| 4 協作規矩 | 任務卡、交接、等待、完成判定、閘門、品質閘 | 見 Phase 4 完成條件；`check.py` 印 `OK`；`intake.md` 末行寫 `Phase 4 done <日期>` 後 `git commit` 成功 | 一般終端 |
| 5 上崗 | 在 Herdr 裡啟動常駐角色、跑報到 | 見 Phase 5 完成條件；`intake.md` 末行寫 `Phase 5 done <日期>` 後 `git commit` 成功 | Herdr 內，sandbox 外 |

兩個路徑佔位符，全文通用：

- `<ROOT>` = 團隊根目錄（Phase 0 第 4 題）。團隊的所有檔都寫在這裡。
- `<REPO>` = 團隊服務的專案根（Phase 0 第 0 題；專案在 git repo 內時取 `git -C <專案路徑> rev-parse --show-toplevel`）。團隊建在既有 repo 的子目錄時兩者不同；新資料夾時 `<REPO>` = `<ROOT>`。角色啟動用 `--add-dir <REPO>`，讓它讀得到 repo 裡的資料與知識庫；寫入範圍另由權限檔限制。兩者一律由使用者的答案解析成絕對路徑，不從目前目錄推斷，且取 realpath（`pwd -P` 的值；例：macOS 寫 `/private/tmp/…`，不寫 `/tmp/…`）；總規矩、手冊、任務卡、權限檔都用這個值（理由見 Phase 2「`REQUIRED_ASK` 的展開規則」）。

執行時的規矩：

- **先講計畫再動手。** 每個 phase 開始前用三到五行說要建哪些檔、跑哪些命令，等使用者回「可以」。
- **只在團隊根目錄內寫檔。** 寫入範圍是 `<ROOT>`；例外只有本文件明列的 `git init`／`git commit`（會寫 `<REPO>/.git`）。其餘 `<ROOT>` 外的寫入（repo 根的 `CLAUDE.md`、知識庫、harness 的使用者設定如 `~/.claude/`、`~/.codex/`）一律屬正式文件或使用者代勞，先問。
- **以檔案為準。** 驗收看檔案存在、非空、有變化；畫面上的狀態燈與「完成」二字不算數。
- **遇到密碼、登入、權限確認框就停**，把要使用者做的事照「使用者代勞清單」一節的句型講出來，等他回報再繼續。
- **sandbox。** 若你在有 sandbox 的 harness 中執行（例：Claude Code），除 `herdr --version`、`herdr --skill` 外，所有 `herdr` 命令（`integration`、`workspace`、`tab`、`agent`）都要在 sandbox 外跑（Claude Code：該次 Bash 呼叫設 `dangerouslyDisableSandbox`，由使用者核准）。被擋時錯誤是 `Operation not permitted`，不是 Herdr 故障。shell 的 cwd 每次重置，一律用絕對路徑。查旗標用 `herdr <群組> help`（`herdr <群組> <子命令> --help` 多半只印頂層說明）。
- **工具行為以官方文件為準。** 本文件的 Herdr 命令以 herdr 0.9.5 核對過；與 `herdr <群組> help` 或 [Herdr agent guide](https://herdr.dev/agent-guide.md) 衝突時，照官方，並在 `intake.md` 末尾記下差異。
- **冪等。** 每一步先檢查是否已存在；已存在就跳過或只補缺。只適用於同一個團隊的重跑：`<ROOT>` 裡是別的團隊時照 Phase 0「既有團隊檢查」處理，絕不疊建。使用者可以隨時要你重跑本文件以新增角色。
- **接續。** 每完成一個 phase，在 `intake.md` 末行寫 `Phase N done <日期>`。中斷後（或換一個 agent 接手）讀 `<ROOT>/BOOTSTRAP.md`（Phase 1 存下的本文件）與 `<ROOT>/intake.md`，從下一個 phase 接續。`BOOTSTRAP.md` 首行記著存檔時的文件 rev（Phase 1「存 BOOTSTRAP.md」第 3 步）；首行沒有版本標記視同舊版，重新匯出。有 Docs 工具時先照同一流程重新 `export`，解碼到暫存檔（例：`$TMPDIR/BOOTSTRAP.new.md`）；回傳的 `rev` 較新就升版，依序做：(1) `diff <ROOT>/BOOTSTRAP.md $TMPDIR/BOOTSTRAP.new.md > <ROOT>/data/guide.diff`（首行版本標記那一處差異略過）；(2) 照 Phase 1「存 BOOTSTRAP.md」第 3 步核對、加版本標記，換存成 `<ROOT>/BOOTSTRAP.md`，在 `intake.md` 記一行，並照 Phase 0「`intake.md` 格式」的升版例外處理；(3) 逐段走過 `guide.diff` 的每一處改動，凡影響團隊產物的（腳本、權限檔與設定、角色手冊、總規矩、`README.md`、`check.py`、目錄結構）都照新版套用，每套用一處在 `intake.md` 記一行；已定的 `PREFIX` 不因升版回頭改：新版的 `PREFIX` 比對規則只用於還沒定前綴的團隊，已定的前綴名只要在團隊 session 內不重名就照用，在 `intake.md` 記一行；這次升版改到 `AGENTS.md`、角色手冊或權限檔時，對每個 `idle` 或 `done` 的角色跑 `restart.sh <資料夾名>`（外部驅動時照 Phase 5「工作區」第 1 步前置兩變數），讓它載入新版，每個在 `intake.md` 記一行；停在啟動畫面（資料夾信任框）的角色不必重啟，它信任後才載入設定（推斷，未驗證）；新版不再要的產物一併移除（例：舊版在 `bin/`、`config/`、`skills/`、`tests/` 放的 `.gitkeep`，新版只留在 `cockpit/tasks/`、`cockpit/questions/`、`cockpit/proposals/` 與各 `worklog/`）；新版新增的訪談題：問使用者一次，答案記進 `intake.md`；(4) 用新版重核每個已完成 phase 的完成條件（含新增的，如 Phase 4 的規矩逐字核對），缺的補齊，每項在 `intake.md` 記一行；Phase 3 已完成時，升版一律重跑兩件權限實測，`PERM-OK` 與 `PERM-HERDR-OK` 都要印出，權限檔沒改也照跑；(5) `git -C <ROOT> status --short -uall`，把這次升版沒動到、卻未追蹤或已修改的檔（例：殘留的任務卡）列給使用者，問要不要一起提交。升版落在某個 phase 進行中（`intake.md` 末行還不是該 phase 的 `Phase N done`）時，該 phase 已產出的檔不進升版 commit，留到該 phase 完成時自己的 commit。升版 commit 只收 `BOOTSTRAP.md`、`intake.md`、這次升版改動的檔（與使用者要一起提交的檔），逐一列路徑：`git -C <ROOT> add -- BOOTSTRAP.md intake.md <改動的檔…> && git -C <ROOT> commit -m "升版至 BOOTSTRAP rev N" -- BOOTSTRAP.md intake.md <改動的檔…>`，兩處清單相同；不用 `add -A` 再接一長串 `':(exclude)<路徑>'`。

## 核心模型

模型是租來的；團隊的運作方式沉澱在使用者自己的資料夾裡。下面五個詞貫穿全文，看到就照這裡的意思理解。

| 詞 | 意思 | 落在哪 |
| --- | --- | --- |
| **員工** | 一個 harness（Claude Code、Codex、OpenCode、Antigravity CLI 等 CLI 版）＋一個模型。harness 是手，模型是腦。只有 CLI 版能被 Herdr 辨識與調度 | 名冊的「代號」欄（Herdr kind：`claude`、`codex`、`opencode`、`agy`） |
| **辦公室** | Herdr：背景 server（關掉 UI 仍在跑）＋工作區／頁（tab）／窗格（pane）＋偵測每個窗格是哪個 agent、什麼狀態的 agent 層 | 一個以團隊名命名的 Herdr 工作區 |
| **記憶** | 團隊根目錄。沒有它每個 agent 都是失憶的新人 | 總規矩、角色手冊、工作記錄、案卷 |
| **閘門** | 只有使用者能放行的停點：計畫核准、花錢或碰正式資料源、對外發布、改正式文件 | 總規矩的「閘門」節＋權限檔的 `ask` 規則 |
| **任務卡** | 交接的唯一載體。口頭只傳一句固定話，其餘全在卡上 | `cockpit/tasks/` |

狀態燈對照（Herdr `agent_status`）：`working` 黃、`done` 青、`blocked` 紅、`idle` 綠、`unknown` 灰。`blocked` 幾乎都代表畫面上有確認框在等人。

兩種角色型態：

- **常駐**：自己一個 Herdr 頁、自己的 cwd（角色資料夾）、由啟動腳本上崗，保有跨任務的對話上下文。用在需要長期記憶或反覆來回的角色。
- **臨時**：用完即走，誰叫誰送走。結果短、不需看過程的，用 harness 自己的 subagent（如 Claude Code 的 Agent 工具）；需要長來回或使用者可能插手的，開一個 `tmp-<名>` Herdr 頁。

## Phase 0 — 訪談使用者意圖

一次只問一題；能從環境查到的自己查，不問。每題先給預設值，使用者回「預設」就採用。答不出的寫「留空」，**絕不自行編造**。答案寫進團隊根目錄的 `intake.md`。

`intake.md` 格式：首行 `# intake — <團隊名>`；接著第 0–10 題各一行 `- 第 N 題：<答案>`（未答寫 `留空`）；其下是只增不改的紀錄行，每行一事（自查結果、決定、核准原話、與官方文件的差異、`Phase N done <日期>`）。紀錄行一律寫成 `- <內容>`；唯獨 `Phase N done <日期>` 是裸行，行首不加 `-`。全文的 `<日期>` 一律 ISO `YYYY-MM-DD`（例：`Phase 0 done 2026-10-19`）。升版例外：`BOOTSTRAP.md` 換成本文件較新的 rev 而格式有變時，可依新格式改寫 `intake.md` 一次，保留每一件事實，並在末尾加 `- <日期> intake 依 BOOTSTRAP rev N 改格式`。

第 0、4 題答完前根目錄未定：先把答案記在對話裡。第 4 題一答完，依序做：(1) 把解析後的絕對路徑 `<REPO>`、`<ROOT>` 各一行貼給使用者，等他回「可以」；(2) 做下方「既有團隊檢查」；(3) 通過後 `mkdir -p <ROOT>`，把前面的答案補寫進 `<ROOT>/intake.md`，之後每題即時寫入。

既有團隊檢查（`mkdir` 前做）：`<ROOT>/AGENTS.md` 或 `<ROOT>/roster.md` 已存在，或 `<ROOT>` 位於某個同時含 `roster.md` 與 `roles/` 的資料夾之內（`d=<ROOT>; while [ "$d" != / ]; do [ -f "$d/roster.md" ] && [ -d "$d/roles" ] && echo "$d"; d=$(dirname "$d"); done` 有輸出；起點是 `<ROOT>`，不是目前目錄），就是既有團隊，絕不當新建。問使用者三選一：

- **加角色**：讀該團隊的 `intake.md` 與 `roster.md`，只走 `roles/AGENTS.md` 的新建角色六步。
- **換位置**：回第 4 題，換一個不在既有團隊內的 `<ROOT>`，再檢查一次。
- **中止**：停下，不建任何檔。

先自己查（不問使用者）：

- 已安裝哪些 harness：`claude --version`、`codex --version`、`opencode --version`、`agy --version`，以及 `herdr --version`、`jq --version`、`git --version`。版本看輸出最後一行（`codex --version` 在 sandbox 內會先印一行 WARNING）。已安裝不等於要用，第 6 題再確認。
- 作業系統、shell、目前目錄是否在 git repo 內。目前目錄只拿來推第 0 題的預設值，不直接當 `<REPO>`。
- 目前目錄是否已在別的團隊裡：用上方既有團隊檢查的迴圈，起點換成 `$PWD`；目前目錄在 repo 內時，另跑 `/usr/bin/find <該 repo 根> -maxdepth 3 -name roster.md`（限深度免得掃遍大型 repo；寫 `/usr/bin/find`，見「已知陷阱」的 shell hook 一列），看找到的檔旁邊有沒有 `roles/`。任一找到，第 0 題不給預設值，並告訴使用者原因：「目前目錄在既有團隊 `<路徑>` 裡（或這個 repo 已有團隊），請先講清楚新團隊服務哪個專案。」
- 目前是否已在 Herdr 內、在哪個 session：`echo "$HERDR_ENV"` 等於 `1` 即在 Herdr 內；`$HERDR_SOCKET_PATH` 為空就不在 herdr 窗格內。在的話（sandbox 外）用 session 名判斷自己在哪：`herdr session list --json | jq -r --arg s "$HERDR_SOCKET_PATH" '.sessions[]|select(.socket_path==$s)|.name'` 印出的就是你所在的 session（`session list` 的 JSON 頂層是 `{"sessions":[{"name","running","socket_path",…}]}`，不像其他命令包在 `.result` 裡，實測）。印出 `default` 以外的名字＝你已在專屬 session 裡：`herdr workspace list`、`herdr agent list` 列的只是這個 session，不是整台 server，別誤判成角色會看到別的專案的 agent。另記目前工作區：`$HERDR_WORKSPACE_ID` 與 `herdr workspace list` 裡該 id 的 `label`，連同 session 名寫進 `intake.md`（Phase 5「工作區」用到）。工作區 `label` 不能拿來判斷屬誰：剛起的專屬 session，第一個工作區（`w1`）常標成另一個 repo 名、cwd 也在那裡，這是 herdr 的預設，不代表 session 裡有別的專案或團隊（見 Phase 5「工作區」第 2 步）；一律看 session 名。
- `<REPO>` 是否已有 `AGENTS.md`／`CLAUDE.md`：第 0 題答完再查，查 `<REPO>`，不查目前目錄（Phase 1「既有 repo」一條用到）。
- `<REPO>` 的暫存區是否已有東西：第 0 題答完再查 `git -C <REPO> diff --cached --name-only`（`<REPO>` 不在 git 內時略過）。有輸出就把清單貼給使用者，請他先 commit 或 unstage；他明說照留也可以。清單與他的決定記進 `intake.md`。照留的檔不會進團隊的 commit：每個 phase 的 `git commit` 都帶 pathspec（Phase 1 完成條件第 4 條）。

然後依序問：

| # | 問題 | 預設值 | 用在哪 |
| --- | --- | --- | --- |
| 0 | 這個團隊服務哪個專案？（絕對路徑） | 目前目錄所在 git repo 的根；不在 repo 內則「無，開新資料夾」；目前目錄在既有團隊內或其 repo 已含團隊時不給預設（見「先自己查」） | `<REPO>`、全部路徑 |
| 1 | 團隊要產出什麼？（分析報告、文章、程式、規格…）舉一個最近想交辦的真實任務 | 必答 | 角色組成、第一個任務 |
| 2 | 老闆是誰、怎麼稱呼？誰有權放行閘門？ | 使用者本人，稱「老闆」 | 總規矩 |
| 3 | 團隊名（Herdr 工作區名；agent 名撞名時才當前綴） | `<REPO>` 的資料夾名（例：`acme-etl`）；沒有專案時請使用者取名 | Herdr 工作區、`PREFIX` |
| 4 | 團隊根目錄放哪？既有 repo 的子目錄，還是新資料夾？ | 有專案時用 `<REPO>/team/`；否則 `~/<團隊名>/` | 全部路徑 |
| 5 | 要哪些角色？（下方角色目錄挑；可自訂） | gm＋一個執行者＋reviewer；執行者資料夾名：程式碼團隊 `dev`、分析團隊 `analyst`、寫作團隊 `content`（見角色目錄） | 名冊 |
| 6 | 每個角色用哪個 harness、哪個模型？列出已安裝的 harness，請使用者確認實際要用哪幾個 | gm 與 reviewer 用最強模型；執行者用中階；reviewer 盡量與執行者不同模型 | 名冊、啟動參數、Phase 3 要裝的 integration |
| 7 | 有哪些資料源、外部系統？哪些動作要花錢或不可逆？ | 必答 | 閘門、權限檔 `ask` 規則 |
| 8 | 哪些檔是「正式文件」，改之前一定要問？請列具體路徑或 glob | `<ROOT>/AGENTS.md`、`<REPO>/README.md`、`<REPO>/AGENTS.md`、`<REPO>/CLAUDE.md` | 閘門、權限檔 `ask` 規則 |
| 9 | 文件語言與語氣 | 與使用者大多數訊息同語言；混用時問一次；沒回就用本文件語言（繁體中文） | 所有手冊 |
| 10 | 既有的知識庫、wiki、規範要不要接進來？在哪？ | 無 | 總規矩「先讀什麼」 |

第 8 題只收具體檔或窄 glob，不收「根目錄外的一切」這種範圍。程式類團隊：執行者在 `<REPO>` 裡的工作目錄（如 `<REPO>/src/`、`<REPO>/pipelines/`）是它手冊的「可寫範圍」（權限檔 `allow`），不是正式文件。

另問一題（不編號，不列入第 0–10 題）：「團隊要跑在專屬的 Herdr session（`herdr --session <團隊名>`），還是預設 session？」預設值：建議專屬 session。預設 session 裡，角色的 `herdr agent list` 看得到整台 server 的每個 agent，含別的專案的 agent 與老闆自己這一頁的 agent（實測）；理由見 Phase 3「代價」段。你自己目前在哪個 session，照上方自查那行命令看 session 名，不看工作區 label。答案記進 `intake.md` 一行 `- herdr session：<團隊名>`（或 `- herdr session：default`）；Phase 2 比對 PREFIX、Phase 3 起 session 並取 socket 路徑、Phase 5 進 Herdr、`README.md`「安全欄杆」都照這行。

bootstrap 自己的寫入不受第 8 題約束：使用者對某 phase 的計畫回「可以」後，該計畫內的寫入（例：Phase 1、2、4 寫 `<ROOT>/AGENTS.md`）視同已核准。第 8 題的「改之前一定要問」約束的是 bootstrap 完成後團隊各角色的寫入。

完成條件：`intake.md` 第 0–10 題都有答案或「留空」；你把它濃縮成十行以內的摘要貼給使用者，使用者回「可以」。把核准原話與日期記在 `intake.md` 末尾，最後在 `intake.md` 末行寫 `Phase 0 done <日期>`。

若使用者的任務屬於「需驗證規則或判定程式的正確性」（抽樣、標註、分類器評估），另記一行 `需盲審：是`，Phase 4 要把盲審五步寫進總規矩。

## Phase 1 — 知識庫骨架

先建目錄與 git，再寫說明檔、模板，存一份本文件，最後 commit。

```bash
git -C <ROOT> rev-parse --show-toplevel 2>/dev/null || git -C <ROOT> init   # 新資料夾才 init；既有 repo 不動
mkdir -p <ROOT>/{roles,cockpit/tasks,cockpit/questions,cockpit/proposals,templates,config,bin,skills,tests,data}
mkdir -p <ROOT>/knowledge   # 僅當 Phase 0 第 10 題答「無」；否則略過這行
for d in cockpit/tasks cockpit/questions cockpit/proposals; do touch <ROOT>/$d/.gitkeep; done   # 只放在保持空著的目錄；有 AGENTS.md 的不放
for p in data/ __pycache__/; do grep -qx "$p" <ROOT>/.gitignore 2>/dev/null || echo "$p" >> <ROOT>/.gitignore; done
```

```
<ROOT>/                 目錄全部在 Phase 1 建（空目錄放 .gitkeep）；← 標的是內容在哪個 phase 補
├── AGENTS.md            總規矩（≤ 9000 bytes）；CLAUDE.md、GEMINI.md 為指向它的軟連結
├── BOOTSTRAP.md         本文件全文（供接手的 agent 讀，不依賴 Docs 連結）
├── roster.md            名冊＋各角色啟動命令          ← Phase 2
├── README.md            給老闆看的操作手冊：怎麼上工、在哪點頭、驗收標準、安全欄杆
├── intake.md            Phase 0 訪談紀錄與進度
├── .gitignore           至少兩行 data/、__pycache__/
├── roles/
│   ├── AGENTS.md        「新建角色六步」（≤ 3000 bytes）
│   └── <資料夾名>/AGENTS.md   角色手冊（≤ 4000 bytes）＋ CLAUDE.md 軟連結＋ worklog/      ← Phase 2
├── cockpit/
│   ├── tasks/           任務卡  YYYYMMDD-NNN-<短名>.md
│   ├── questions/       案卷    YYYYMMDD-<短名>/（brief、evidence、work/、review、report）
│   └── proposals/       手冊修改提案，等老闆裁示
├── templates/           task-card.md、worklog.md、brief.md、evidence.md、review.md、report.md（檔名固定）
├── config/              各角色權限檔                                          ← Phase 3
├── bin/                 check.py、team.env ← Phase 2；up.sh、down.sh、restart.sh ← Phase 5
├── skills/              共用 skill 唯一正本（herdr ← Phase 3）
├── knowledge/           僅當 Phase 0 第 10 題答「無」時建：durable 知識的落點
├── tests/               bin/ 腳本的測試                                       ← Phase 5
└── data/                大型中間檔，git 忽略
```

寫說明檔的規則：

- **每個頂層資料夾一份說明檔**：`<ROOT>` 下每個頂層資料夾（`data/` 除外）放一份 `AGENTS.md`，寫四件事：放什麼、不放什麼（及該放哪）、怎麼組織、怎麼命名。子資料夾（如 `cockpit/tasks/`）不另寫。
- **軟連結，不複製**：`CLAUDE.md`／`GEMINI.md` 軟連結只放兩處——`<ROOT>` 根（`ln -s AGENTS.md <ROOT>/CLAUDE.md && ln -s AGENTS.md <ROOT>/GEMINI.md`）與各角色資料夾（只有 `CLAUDE.md`，Phase 2 建）。Windows 建不了軟連結時，`CLAUDE.md` 只寫一行 `@AGENTS.md`。
- **既有 repo**：提議在 `<REPO>` 根的 `CLAUDE.md`／`AGENTS.md` 加一節「團隊」指向 `<ROOT>/AGENTS.md`；兩者都不存在時，提議新建 `<REPO>/AGENTS.md`，並照 `<ROOT>` 的慣例建 `<REPO>/CLAUDE.md` 軟連結指向它。這是 `<ROOT>` 外的正式文件，先問。使用者同意：寫好後在這一步逐檔 `git -C <REPO> add <檔>`（新建的 `AGENTS.md`、`CLAUDE.md` 軟連結，或改到的那份），並記下這些路徑，Phase 1 的 commit 要把它們列進 pathspec（見完成條件第 4 條）——`add` 與 `commit` 的 pathspec 預設只涵蓋 `<ROOT>`，新檔不先 add、或沒列進 commit 的 pathspec，都會漏。使用者不要：在 `intake.md` 記一行「repo 根不加團隊節（使用者拒絕）」，跳過，不再問。總規矩開頭寫「repo 根的規矩全部適用，本檔只補團隊協作」。
- **總規矩**依序包含：先讀什麼、路徑簡寫（`<ROOT>`、`<REPO>` 各一行寫出絕對路徑；手冊與任務卡都可用這兩個簡寫）、老闆與團隊一段話、名冊與位置（Phase 2 填）、獨立性規則（Phase 2 填）、閘門（Phase 4 填）、一題的路徑（Phase 4 填）、協作規矩（Phase 4 填）、錯誤處理表與 worklog 迴圈（Phase 4 填）、產出共通規矩。標「Phase N 填」的節在 Phase 1 只寫標題與一行「待 Phase N」。
- **說明骨架**：`README.md` 與 `roles/AGENTS.md` 在 Phase 1 先寫骨架（標題＋一段用途說明）即可；`roster.md` 在 Phase 1 只寫標題、表頭與一行「待 Phase 2」（`PREFIX` 與 agent 名到 Phase 2 才定）；`roles/AGENTS.md` 的新建角色六步在 Phase 2 補；`README.md` 的安全欄杆在 Phase 3 補，在哪點頭與驗收標準在 Phase 4 補，怎麼上工在 Phase 5 補。
- **知識庫落點**：Phase 0 第 10 題答「無」時，現在建 `knowledge/` 並寫它的 `AGENTS.md`；否則不建。
- **本文件存檔**：照下方「存 BOOTSTRAP.md」把本文件匯出成 Markdown 存成 `<ROOT>/BOOTSTRAP.md`。不要手抄，也不要用 Docs 的 `read` 讀全文再轉（全文數十 KB 且持續變大；`read` 只回分頁的大綱，拿不到全文）。結果大到溢出成 `tool-results/` 檔的是 `export`，見下方第 3 步。

存 BOOTSTRAP.md（Docs 工具，Claude Code 已驗證）：

1. `mcp__claude_ai_Claude_Docs__read`，`ref={"object":"project","id":"<文件 id>"}`（文件 id＝使用者給的連結最後一段 UUID），從回傳的 `files[0].id` 取 tab id。
2. `mcp__claude_ai_Claude_Docs__export`，`container={"kind":"project","id":"<文件 id>"}`、`file="<tab id>"`、`format="markdown"`，不給 `maxBytes`（給得比全文小會被拒 `doc_too_large`）。回傳 JSON；頂層 `rev` 是文件版本；Markdown 以 base64 放在 `data.bytes_b64`，原長度在 `data.bytes`；`data.name` 是匯出檔名（取自文件名），與存檔路徑無關，一律存成 `BOOTSTRAP.md`。
3. 匯出結果超過 Claude Code 的工具結果上限，正常情況就是溢出：Claude Code 把它存成 `tool-results/` 下的檔並在錯誤訊息給路徑。這個檔是 JSON 陣列 `[{type,text},…]`，匯出的 JSON 以字串放在其中一個元素的 `text`，前面可能先有非 JSON 的文字元素（例：說明橫幅），解碼命令會跳過它們（Claude Code 2.1.302 實測）；沒溢出而自行存下的回傳則是 JSON 物件。解碼（兩種都吃）：`python3 -c 'import json,base64,sys; a=json.load(open(sys.argv[1])); a=a if isinstance(a,dict) else next(json.loads(x["text"]) for x in a if x.get("text","").lstrip().startswith("{")); open(sys.argv[2],"wb").write(base64.b64decode(a["data"]["bytes_b64"]))' <結果檔> <ROOT>/BOOTSTRAP.md`。核對 `wc -c <ROOT>/BOOTSTRAP.md` 等於 `data.bytes`。核對後在首行加版本標記（`<N>` 取頂層 `rev`）：`printf '<!-- BOOTSTRAP rev %s, exported %s -->\n' <N> <日期> | cat - <ROOT>/BOOTSTRAP.md > <ROOT>/BOOTSTRAP.md.tmp && mv <ROOT>/BOOTSTRAP.md.tmp <ROOT>/BOOTSTRAP.md`，並在 `intake.md` 記一行 `- BOOTSTRAP rev N（<日期> 匯出）`。
4. 沒有 Docs 工具（例：用 Codex 建團隊）或匯出失敗：照「使用者代勞清單」第 9 項請使用者從文件介面匯出；首行版本標記的 rev 寫 `unknown`。
5. 核對章節數。程式碼區塊裡的 `##` 行不能算，所以用下面這行（應印 `12`，本文件的二級章節數）：

````bash
awk '/^```/{f=!f;next} !f&&/^## /' <ROOT>/BOOTSTRAP.md | wc -l
````

產出共通規矩（直接寫進總規矩）：

- 每份產出首行 `status: draft|reviewed|approved`；只有老闆能改成 `approved`。
- 每條結論帶 provenance：命令（`psql`、`bq`…）、`<path>:<行>`、`(inferred, unverified)` 或 `UNKNOWN — verify with: <命令>`。
- 寫的人不審自己。
- durable 知識寫回 Phase 0 第 10 題指定的知識庫（屬正式文件，寫前先問）；答「無」時寫進 `<ROOT>/knowledge/`，並在總規矩「先讀什麼」列出它。團隊資料夾其餘部分只放流程、案卷與工作記錄。
- 大型中間檔（parquet、快取）放 `<ROOT>/data/`，不進案卷、不進 git。

模板六份，每份首行 `status: draft`，且都要能直接填出「品質閘」一節案卷表的合格條件。report 依產出類型自訂（HTML、Markdown、程式 PR 說明…），其餘五份照下方骨架。

```markdown
status: draft

# 任務卡 YYYYMMDD-NNN-<短名>

- 交出人：
- 接手人：
- 案卷：<完整路徑>
- 目標：（一句話，做到什麼算完成）
- 材料：（完整路徑清單）
- 規矩：遵守 <ROOT>/AGENTS.md；本卡額外限制：
- 請特別檢查（審查卡用）：
- 產出位置：（完整路徑）
- 回覆格式：最後只回一句「完成 <產出路徑>」
```

```markdown
status: draft

# <角色> worklog — YYYYMMDD-<短名>

## 學到什麼
## 踩到什麼坑
- 臨時崗轉記：（沒有寫「無」）
## 建議改哪條手冊（只寫建議，改前先給老闆看）
- `<檔>:<節>`：現在寫什麼 → 建議改成什麼，理由
```

```markdown
status: draft

# <提問一句話>

- 提問者／原話：
## 子問題（每條能被證偽）
## 假設與推翻條件
| 假設 | 什麼結果會推翻它 |
## 資料源與預估成本（取自 dry-run）
## 要叫的臨時角色
## 閘門 1
- 老闆核准原話與時間：
```

```markdown
status: draft

# 證據表

| # | 結論 | 證據 | provenance | 信心（高／中／低） |
## 重跑命令
```

```markdown
status: draft

# 審查意見

- 審查者：
- 輪次：1 / 2
- 審過的檔案：

| # | 等級（blocker/major/minor） | 檔:行 | 問題 | 驗證法 | 處理（被審者填：採納／不採納＋理由） |
```

完成條件：

1. 上圖每個目錄都存在（`knowledge/` 僅在第 10 題答「無」時）；`cockpit/tasks/`、`cockpit/questions/`、`cockpit/proposals/` 各有 `.gitkeep`（其餘目錄有 `AGENTS.md` 或模板，不放 `.gitkeep`；`roles/<資料夾名>/worklog/` 的 `.gitkeep` 在 Phase 2 建；`data/` 不進 git）；`AGENTS.md`、`BOOTSTRAP.md`、`README.md`、`roster.md`、`intake.md`、`roles/AGENTS.md`、各頂層資料夾的 `AGENTS.md` 與六份模板非空（標其他 phase 的內容留給該 phase）。
2. `wc -c <ROOT>/AGENTS.md` ≤ 9000；`readlink <ROOT>/CLAUDE.md` 回 `AGENTS.md`；`BOOTSTRAP.md` 的章節數核對印 `12`。
3. `git -C <ROOT> check-ignore data/x bin/__pycache__/x` 印兩行。
4. 在 `intake.md` 末行寫 `Phase 1 done <日期>`，然後 `git -C <ROOT> add -A -- . && git -C <ROOT> commit -m "建立團隊知識庫" -- .` 成功；「既有 repo」一條動過 repo 根的檔時，commit 改成 `git -C <ROOT> commit -m "建立團隊知識庫" -- . <REPO>/AGENTS.md <REPO>/CLAUDE.md`（只列實際新建或改到的檔）。`add` 與 `commit` 都帶 pathspec：`<ROOT>` 外未提交的檔不會被 stage，使用者先前已 stage 的檔也不會被帶進這個 commit（`commit -- <路徑>` 只提交列出的路徑）；之後每個 phase 的 commit 同樣以 `-- .` 結尾。每次 commit 前先跑 `git -C <ROOT> status --short -uall`：有不屬於這一步的未追蹤或已修改檔（例：殘留的任務卡），先問使用者要不要一起提交（`-uall` 不可省：`<ROOT>` 是既有 repo 裡尚未追蹤的新目錄時，不加只印一行 `?? ./`，藏住 `scratch.txt` 這類雜檔，實測），不要的在 `add` 與 `commit` 的 pathspec 尾加 `':(exclude)<路徑>'`。`-- .` 只在 `git -C <ROOT>` 下才等於團隊根目錄，兩者一律成對寫。Codex 從 git 根往下讀 `AGENTS.md`，所以 git 不可省。

## Phase 2 — 角色

每個角色一份手冊，第一行寫「先讀 `/abs/path/to/team/AGENTS.md`」（實際寫 `<ROOT>` 的絕對值，不寫簡寫），然後固定五節。五節標題寫死、各佔一整行，讓檢查腳本能驗：

1. `## 職責` — 做什麼，按交付順序寫。
2. `## 可寫範圍` — 能寫的路徑白名單，其餘一律只讀。這節要和權限檔的 `allow` 一一對應。
3. `## 禁止` — 硬護欄。每條配一個正面替代（「不寫分析碼；需要數字就派卡給 analyst」）。
4. `## 交付標準` — 可檢查、可窮盡的條件（「每條意見有等級、檔:行、問題、驗證法」），不是形容詞。細節多時寫一行指標指向 `README.md` 的「驗收標準」。
5. `## 交接對象` — 收自誰、派給誰、回報給誰。

最後一行：常駐角色與 `tmp-*` 頁角色寫「收尾時依 `templates/worklog.md` 寫 `worklog/YYYYMMDD-<短名>.md`」；subagent 角色寫「不寫 worklog；把學到的與踩到的坑寫在產出末尾，由叫你的人轉記」。

手冊受 4000 bytes 上限，路徑一律用簡寫 `<ROOT>`、`<REPO>`（絕對值只在總規矩「路徑簡寫」寫一次）；唯一例外是第一行「先讀 `/abs/path/to/team/AGENTS.md`」要寫絕對路徑，因為角色此時還沒讀到簡寫定義。

標題語言固定：五節標題（及 `check.py` 比對的其他標題）、Phase 4 的十條協作規矩、錯誤處理表與交接句，一律照本文中文原字寫入，不隨 Phase 0 第 9 題翻譯；第 9 題決定其餘一切（手冊與總規矩的其他內文、模板、`README.md`、對話）的語言。英文手冊也照寫 `## 職責` 等五行，否則 `handbooks` 段 FAIL。

### 角色目錄

從這裡挑，名稱可改，職責照使用者的產出類型改寫。「資料夾名」小寫字母開頭，只用小寫、數字、`-`、`_`，≤ 32 字元。常駐角色的 Herdr agent 名＝`PREFIX`＋資料夾名；臨時 Herdr 頁角色的 agent 名與頁 label 一律是 `PREFIX`＋`tmp-<資料夾名>`；subagent 角色沒有 Herdr agent 名，名冊「名」欄寫資料夾名。`PREFIX` 預設為空，見下段。

Herdr 的 agent 名在同一個 session 內共用（`herdr agent list` 列出該 session 的所有工作區）。不加設定的 `herdr agent list` 列的是你自己所在的 session（多半是 default），不一定是團隊要跑的那個；比對範圍一律是團隊的 session（`intake.md` 的 `herdr session` 行）：`default` 時直接查；專屬 session 時只須在該 session 內不重名，看 `herdr session list --json` 裡它的 `running` 欄：沒列出它，或列出但 `running` 為 `false`（停掉的 session 仍會列出），裡面就沒有在跑的 agent，`PREFIX` 留空、跳過本段比對；`running` 為 `true` 就取它的 `socket_path` 當 `<團隊 socket>`，本段每條 `herdr agent` 命令都前置 `HERDR_SOCKET_PATH=<團隊 socket>`（報 `server_not_running` 時先照 Phase 3「專屬 session」起好再查）。實測：專屬 session 是空的，卻因預設 session 裡別隊的 `gm`、`reviewer` 而誤加前綴。動手前先列出現有 agent 名（sandbox 外）：`herdr agent list | jq -r '.result.agents[].name // empty'`。比的是 `.name`，不是 `.agent`（那是 kind，如 `claude`；未命名的 agent `.name` 為 null）。只對這份清單裡出現的名字跑 `herdr agent get`：不存在的名字把 `{"error":{"code":"agent_not_found",…}}` 印到 stderr、結束碼 1，stdout 是空的（實測），接 `jq -r '.result.agent.cwd'` 什麼都不印；腳本判斷看結束碼或抓 stderr，不看 stdout。若已有同名 agent 且其 cwd 不在 `<ROOT>` 下（取 cwd：`herdr agent get <名> | jq -r '.result.agent.cwd'`，herdr 0.9.5 實測），本隊設 `PREFIX=<團隊名>-`（如 `acme-etl-gm`）；加完前綴再用同一行命令查一次，前綴名也被占用就停下問使用者，不自己再改名。`PREFIX` 記進 `intake.md` 與總規矩「名冊與位置」。`PREFIX` 一經決定，升版不回頭改（見執行協議「接續」第 (3) 步）。

兩種名字分清楚，全文照此用：

- **資料夾名**（如 `gm`）：`roles/` 下的目錄、名冊「資料夾名」欄、`bin/team.env` 的 `RESIDENT`、`check.py` 的 `TEMP`／`CONFIGS`、`up.sh` 的 `role_launch` 的 case 標籤、三支啟動腳本的參數、權限檔檔名。
- **agent 名**＝`PREFIX`＋資料夾名（如 `acme-etl-gm`；沒衝突時就是 `gm`）：名冊「名」欄、所有 `herdr agent …` 命令、`--label`、交接句。

`up.sh` 判斷 `already up` 時，另核對 cwd 以 `$ROOT/roles/` 開頭：`herdr agent get <名> | jq -r '.result.agent.cwd'`（herdr 0.9.5 實測；與 `.result.agent.tab_id`、`.result.agent.agent_status` 同層）。

| 資料夾名 | 型態 | 職責 | 關鍵禁止 | 模型建議 |
| --- | --- | --- | --- | --- |
| `gm` | 常駐 | 老闆唯一對口：拆題、寫 brief、派卡、轉達閘門、驗收、彙總 | 不親自取數、不寫長稿或程式；不替老闆按確認框；改正式文件或對外發布前停下等老闆 | 最強 |
| 執行者（`analyst`、`content`、`dev`…） | 常駐 | 實際產出：分析、文章、程式、報告 | 不審自己；碰閘門動作先寫請示單交 gm | 中階即可 |
| `reviewer` | 常駐 | 交叉審查；能重算的自己寫程式重算，不 import 被審者的程式 | 只寫 `review.md` 的意見欄；不改被審檔；不碰正式資料源 | 最強，且與執行者不同模型 |
| `scout` | 臨時 subagent | 考證定義、欄位、出處，寫 `work/scout-*.md` | 只讀 | 中階 |
| `tracer` | 臨時 subagent | 追某個數字或行為是哪段程式產生，寫 `work/trace-*.md` | 只讀 | 中階 |
| `architect`（頁名 `tmp-architect`） | 臨時 Herdr 頁 | 方案評估、規格、ADR | 只寫 spec／ADR 草稿 | 最強 |
| `publisher` | 臨時 subagent | 閘門放行後才寫外部系統，記 `publish-log.md` | 沒有核准原話不動 | 中階 |

最小可用團隊是 `gm`＋一個執行者＋`reviewer`。每多一個常駐角色，就多一份要維護的手冊與一個要等的頁。

### 每個角色要建的東西

```bash
mkdir -p <ROOT>/roles/<資料夾名>/worklog && touch <ROOT>/roles/<資料夾名>/worklog/.gitkeep
# 先寫好 <ROOT>/roles/<資料夾名>/AGENTS.md（五節手冊），再建軟連結，免得連結懸空
ln -s AGENTS.md <ROOT>/roles/<資料夾名>/CLAUDE.md
```

- 名冊（`roster.md`）一個表：`| 名 | 資料夾名 | 代號 | 型態 | 一行職責 | 手冊路徑 |`。「名」是 agent 名（`PREFIX`＋資料夾名），「資料夾名」是 `roles/` 下的目錄。代號是 Herdr kind：`claude`、`codex`、`opencode`、`agy`；subagent 填所屬 harness。表下「上崗命令」節，每個以 Herdr 頁上崗的角色（常駐與 `tmp-*`）一行：cwd 與含執行檔的完整啟動命令，例：`<ROOT>/roles/analyst`：`claude --model sonnet --add-dir <REPO> --settings <ROOT>/config/claude-analyst.json`（權限檔 Phase 3 才建，命令先寫好）。寫進 `up.sh` 時執行檔由 `KIND` 帶出，`NATIVE` 只放執行檔之後的參數。
- gm 手冊的「交接對象」加一行派給它。
- 權限檔留到 Phase 3。

### 獨立性規則（寫進總規矩）

- 寫的人不審自己；reviewer 與執行者用不同模型，降低同源盲點。
- reviewer 只回意見；被審者逐條回「採納／不採納＋理由」。最多兩輪，仍有 blocker 由 gm 帶爭點問老闆裁決。
- gm 在交 reviewer 前 `touch <案卷>/work/.reviewer-start`，回合後 `/usr/bin/find <REPO> -newer <案卷>/work/.reviewer-start -type f -not -path '*/.git/*' -not -path '*/data/*'`（寫 `/usr/bin/find`，見「已知陷阱」的 shell hook 一列），只能出現 `review.md` 與 reviewer 的 worklog（掃 `<REPO>`、不只 `<ROOT>`：程式碼團隊的執行者工作目錄如 `<REPO>/pipelines/` 在 `<ROOT>` 外，reviewer 寫到那裡也要抓到；團隊是子目錄時 `<ROOT>` 本在 `<REPO>` 內，新資料夾時兩者相同）；越界就退回並告訴老闆。reviewer 回合期間 gm 不並行其他寫檔工作，讓這項檢查能歸屬。

### 檢查腳本 `bin/check.py`

一個命令驗整個結構，五段，可用 `--only <段> [<段>…]` 單獨跑：

| 段 | 檢查 |
| --- | --- |
| `structure` | 總規矩、名冊、`BOOTSTRAP.md`、`roles/AGENTS.md`、六份模板（`templates/` 下固定檔名）、每個角色的 `AGENTS.md` 與 `worklog/.gitkeep`、`bin/team.env` 存在（`team.env` 須解析得出 `PREFIX` 與 `RESIDENT`）；`bin/up.sh` 已存在或 `intake.md` 含 `Phase 5 done` 時（三支腳本是 Phase 5 的產出），另驗 `bin/up.sh`、`down.sh`、`restart.sh` 存在且可執行；`.gitkeep` 只准在 `cockpit/tasks/`、`cockpit/questions/`、`cockpit/proposals/` 與各 `roles/<資料夾名>/worklog/`（略過 `.git/`、`data/`），別處每有一個印 `FAIL structure: stray .gitkeep <路徑>`（舊版團隊升版時刪掉即過） |
| `sizes` | 總規矩 ≤ 9000、`roles/AGENTS.md` ≤ 3000、每份手冊 ≤ 4000 bytes |
| `links` | 沒有斷掉的軟連結；每個 `CLAUDE.md` 與 `<ROOT>/GEMINI.md` 都 `readlink` 回 `AGENTS.md`。只驗檔案系統的軟連結，手冊文字裡的 `<ROOT>`／`<REPO>` 簡寫不算斷鏈 |
| `handbooks` | 每份手冊含五個整行標題 `## 職責`、`## 可寫範圍`、`## 禁止`、`## 交付標準`、`## 交接對象`；`intake.md` 含 `Phase 3 done` 後（即 Phase 4 起）另驗總規矩的協作規矩：在 `BOOTSTRAP.md` 從 `## Phase 4` 到 `### 閘門與一題的路徑` 之間，取十條規矩的每一行（數字加句點開頭的行與其下縮排子項）與錯誤處理表每一列（表頭分隔列除外），把 `<PREFIX>` 換成 `PREFIX` 的值，兩邊各去頭尾空白後，每行都須在 `AGENTS.md` 找到一字不差的同一行（只驗每行存在於某處，不驗位置、順序或多出的規矩；抓舊版字句已足夠）；缺一行印一次 `FAIL handbooks: AGENTS.md 協作規矩不符 <該行前 30 字>` |
| `config` | `CONFIGS` 每一項的權限檔存在；每個 Claude 權限檔是合法 JSON，`permissions.defaultMode` 等於 `"default"`，`ask` 逐字包含 `REQUIRED_ASK` 每一項，`Edit`／`Read`／`Write` 規則路徑都以 `//` 開頭，`sandbox.network.allowUnixSockets` 含一條以 `/` 開頭、以 `herdr.sock` 結尾的路徑；reviewer 用 Claude 時其 `deny` 包含 `REVIEWER_DENY`；Codex、OpenCode 權限檔含每條閘門命令前綴；Antigravity 角色不驗檔，改驗 `README.md`「安全欄杆」表有它一列 |

全過印 `OK`；否則每項印一行 `FAIL <段>: <原因>`，結束碼 1。`PREFIX`（agent 名前綴，預設空字串）與 `RESIDENT`（常駐角色的資料夾名）只有一份正本 `bin/team.env`，與 `check.py` 同在 Phase 2 建，內容是兩行 bash：`PREFIX=""` 與 `RESIDENT=(gm analyst reviewer)`；`up.sh`、`down.sh` 用 `.` 讀它，`check.py` 用正規式解析這兩行（檔不在或解析不出時印 `FAIL structure: bin/team.env`）。腳本頂端其餘常數：`TEMP`、`SUBAGENT`、`CONFIGS`（與 `RESIDENT` 一樣都填資料夾名，不含 `PREFIX`、不含 `tmp-`；與名冊同步）；`KIND`（`{資料夾名: 代號}`，涵蓋上述每個角色；代號即名冊「代號」欄的 Herdr kind `claude`／`codex`／`opencode`／`agy`，與 `up.sh` 的 `KIND` 同值；subagent 填所屬 harness）；`REQUIRED_ASK`（由 Phase 0 第 7、8 題展開，至少含 `Bash(*herdr agent send-keys*)`）；`REVIEWER_DENY`（正式資料源的連線命令模式）。`structure` 對 `RESIDENT`＋`TEMP`＋`SUBAGENT` 每一項驗手冊與 `worklog/.gitkeep`；`config` 依 `KIND` 決定 `CONFIGS` 每一項驗哪種權限檔（`claude` 驗 JSON、`codex` 驗 rules、`opencode` 驗 `opencode.json`、`agy` 驗 `README.md`「安全欄杆」一列）。要比對 Herdr 時用 `PREFIX`＋資料夾名。

`REQUIRED_ASK` 的展開規則（權限檔的 `ask` 照抄同一組字串）：第 7 題每個花錢或不可逆的動作寫成 `Bash(*<命令前綴>*)`，並照 Phase 3「必放進每份 ask 的規則」涵蓋變體，例：`Bash(*git push*)`、`Bash(*psql *)`。閘門與 `deny` 的命令模式一律以 `*` 開頭：會改寫命令的 shell hook（例：RTK 把 `git push` 改成 `rtk git push`）讓 `Bash(git push*)` 不命中；sandbox 開著時沒命中規則的命令由 sandbox 自動放行，所以也不跳框（sandbox 關時則照常跳一般確認框）。`Bash(*git push*)` 才擋得住（Claude Code 2.1.302 實測）。第 8 題的正式文件逐檔一條 `Edit(//<去掉開頭 / 的絕對路徑>)`（指向它的軟連結路徑也各一條，見 Phase 3「必放進每份 ask 的規則」），一律寫絕對路徑（Claude Code 的寫法是 `//` 接上去掉開頭 `/` 的絕對路徑，例：`/private/tmp/x` → `Edit(//private/tmp/x)`；見 Phase 3「路徑規則」）：權限檔不是手冊，不用 `<ROOT>`／`<REPO>` 簡寫。`//` 規則用解析後的實際路徑（`realpath` 或 `pwd -P` 的結果）：macOS 的 `/tmp` 實為 `/private/tmp`，`//private/tmp/…` 規則不命中經 `/tmp/…` 送出的寫入（跳框或被拒，實測），所以手冊與任務卡裡的 `<ROOT>`／`<REPO>` 也一律寫 realpath。

### 新建角色六步（寫進 `roles/AGENTS.md`，日後由 gm 執行）

1. 定資料夾名，確認名冊沒有重複，且 `PREFIX`＋資料夾名不在 `herdr agent list` 裡。
2. 建資料夾、worklog、軟連結。
3. 寫五節手冊。
4. 若以 Herdr 頁上崗：照 Phase 3 加權限檔；若用到新 harness，請老闆裝 integration。
5. 更新名冊與上崗命令、`check.py` 的角色常數（常駐角色改 `bin/team.env` 的 `RESIDENT`）、gm 手冊派卡行；常駐角色另加進 `bin/up.sh` 的 `role_launch`；跑 `check.py` 必須 `OK`。
6. 給老闆看，點頭後 `git -C <ROOT> add -A -- . && git -C <ROOT> commit -m "新建角色 <名>" -- .`，問要不要立即上崗。

完成條件：名冊每列都有手冊與 `worklog/.gitkeep`；`python3 <ROOT>/bin/check.py --only structure sizes links handbooks` 印 `OK`（權限檔與 `config` 段在 Phase 3 補齊）；在 `intake.md` 末行寫 `Phase 2 done <日期>`，然後 `git -C <ROOT> add -A -- . && git -C <ROOT> commit -m "建立角色" -- .` 成功。

## Phase 3 — Herdr 與權限

權限要做到兩件事：閘門外的日常工作不跳框，閘門動作一定跳框。跳框靠權限檔強制，不靠角色自律。

### 安裝

1. CLI 參考用本機的 `herdr --skill`（已安裝版本內附）與 `herdr <群組> help`；[Herdr agent guide](https://herdr.dev/agent-guide.md) 講概念與安裝，沒有 CLI 參考。
2. 安裝屬使用者代勞（執行遠端腳本）：請使用者跑 `curl -fsSL https://herdr.dev/install.sh | sh`（Windows：`irm https://herdr.dev/install.ps1 | iex`），並把 `~/.local/bin` 加進 PATH。
3. 驗證只跑 `herdr --version`。無參數的 `herdr` 會開 UI、`herdr server stop` 會殺掉所有 agent，兩者都留給使用者。
4. Integration 會改 harness 的使用者設定（例：`~/.claude/hooks/`），屬使用者代勞。請使用者為每個用到的 harness 跑 `herdr integration install <target>`。target 與 kind 對照：Claude Code `claude`／`claude`；Codex `codex`／`codex`；OpenCode `opencode`／`opencode`；Antigravity CLI target `antigravity-cli`、kind `agy`。
5. 你在 sandbox 外跑 `herdr integration status`（不帶參數，列出全部 harness），只看用到的那幾行，冒號後須以 `current` 開頭（實印 `claude: current (v11) (<路徑>)`，後面跟版本與路徑，實測）。顯示 `not installed` 而使用者說已裝過：請他先手動開一次該 harness，讓它的設定目錄存在，再重裝。
6. 官方 skill 存一份到共用 skills 目錄：`mkdir -p <ROOT>/skills/herdr && herdr --skill > <ROOT>/skills/herdr/SKILL.md`。`herdr --skill` 印的是已安裝版本內附的一份，與本機 binary 同版，優先用它；Herdr agent guide 指的 GitHub `skills/herdr/SKILL.md` 是上游正本，可能比已安裝版新。

### 專屬 session（`intake.md` 記專屬 session 時；權限檔與權限實測之前做）

`<團隊 socket>` 取自 `herdr session list --json`，它只列已建立的 session；權限實測二也要 session 在跑，否則 `.err` 是 `server_not_running`。Phase 5 才進 Herdr，所以 session 在這裡先起（你自己是否已在團隊 session 裡，照 Phase 0 自查那行命令看 session 名；剛起的 session 第一個工作區標成別的 repo 名是 herdr 預設，不算數）：

1. （sandbox 外）`herdr session list --json` 已列出 `<團隊名>` 且其 `running` 為 `true`：跳到第 3 步。列出但 `running` 為 `false`（停掉的 session 仍會列出）照第 2 步起它。
2. （sandbox 外）以背景程序跑 `cd <ROOT> && herdr --session <團隊名> server`（Claude Code：該次 Bash 呼叫設 `run_in_background`）；印出 `herdr server running…` 與 api socket 路徑即起好（herdr 0.9.5 實測）。不跑不帶 `server` 的 `herdr --session <團隊名>`：那會開 UI。
3. 從 `herdr session list --json` 取該 session 的 `socket_path`，在 `intake.md` 記一行 `- 團隊 socket：<路徑>`。全文的 `<團隊 socket>` 都指它；`intake.md` 記 `default` 時是預設 socket `~/.config/herdr/herdr.sock`（寫絕對路徑）。

### 權限檔

每個以 Herdr 頁上崗的角色（常駐與 `tmp-*`）一份；subagent 角色沿用叫它的角色的權限。Antigravity 例外：它只有全域設定，不建逐角色檔，改在 `README.md`「安全欄杆」表為它寫一列（哪些閘門靠規則、哪些只靠手冊）。規則來源：手冊「可寫範圍」→ allow；總規矩的閘門 → ask；reviewer 不該碰的正式資料源 → deny。下表 `<資料夾名>` 對 `tmp-*` 角色指資料夾名本身，不含 tmp- 也不含 PREFIX（如 `architect`）。

| Harness | 啟動參數（接在執行檔之後；執行檔由代號決定） | 權限設定 |
| --- | --- | --- |
| Claude Code | `--add-dir <REPO> --settings <ROOT>/config/claude-<資料夾名>.json`（可加 `--model`） | 每個角色一份 JSON：`permissions.allow/ask/deny` |
| Codex | `--sandbox workspace-write --add-dir <REPO>`（沒有 sandbox 旗標時 `--add-dir` 被忽略） | 正本放 `<ROOT>/config/codex-<資料夾名>.rules`，由使用者軟連結到 `~/.codex/rules/`（全域，所有 Codex 角色共用）。用 `prefix_rule`：`herdr agent`、`herdr tab`、git 放行；閘門命令要提示；正式資料源禁止。規則只在啟動時載入。語法以 Codex 官方文件為準 |
| OpenCode | — | `<ROOT>/roles/<資料夾名>/opencode.json`：`external_directory` 設 `"<REPO>/**": "allow"`，閘門命令設 `"ask"` |
| Antigravity CLI | `--add-dir <REPO>` | `~/.gemini/antigravity-cli/settings.json` 的 `permissions.allow`（全域、無法分角色，由使用者修改）；不建逐角色檔 |

**reviewer 優先用 Claude Code**：只有它能逐路徑限寫並用 `deny` 擋資料源。reviewer 若用 Codex，它可寫整個 `<REPO>`，且 `~/.codex/rules/` 的禁令會套到所有 Codex 角色；這兩點寫進 `README.md`「安全欄杆」表，並靠 Phase 2 的越界檢查兜底。

Claude Code 範例（reviewer）：

```json
{
  "permissions": {
    "allow": [
      "Edit(//<去掉開頭 / 的 ROOT 絕對路徑>/cockpit/questions/*/review.md)",
      "Edit(//<去掉開頭 / 的 ROOT 絕對路徑>/roles/reviewer/worklog/**)",
      "Bash(*python3 *)",
      "Bash(*herdr agent *)",
      "Bash(*git status*)", "Bash(*git diff*)", "Bash(*git log*)", "Bash(*git show*)"
    ],
    "ask": [
      "Bash(*herdr agent send-keys*)",
      "Edit(//<去掉開頭 / 的正式文件絕對路徑，逐檔一條>)",
      "<每個花錢或不可逆的命令模式>",
      "<每個對外發布工具名>"
    ],
    "deny": ["<正式資料源的連線命令模式>"],
    "defaultMode": "default"
  },
  "sandbox": {
    "network": { "allowUnixSockets": ["<團隊 socket 絕對路徑：herdr session list --json 的 socket_path>"] }
  }
}
```

`sandbox.network.allowUnixSockets` 讓角色在自己的 sandbox 內就能跑 `herdr`。角色的 Claude Code 沿用使用者全域的 sandbox；herdr CLI 只靠 server 的 Unix socket 通訊，sandbox 預設擋 socket，`herdr agent list`／`prompt`／`wait`／`read` 都報 `Operation not permitted`，交接不是失敗就是每次跳框等老闆。這一項只開 herdr 那一個 socket，命令仍在 sandbox 內。路徑一律取 `<團隊 socket>`：`herdr session list --json` 裡團隊 session 的 `socket_path`（上節「專屬 session」第 3 步；在 session 外也查得到；`default` 時是預設 socket `~/.config/herdr/herdr.sock`），寫絕對路徑。在該 session 的窗格內 `echo $HERDR_SOCKET_PATH` 得到同一個值，只當交叉核對。每份 Claude 權限檔都加：gm 與執行者要交接（協作規矩 2、3、6），reviewer 與 `tmp-*` 也要能 `herdr agent list`，統一加讓 `check.py` 好驗。實測（Claude Code 2.1.302、herdr 0.9.5）：`claude -p` 在使用者全域 sandbox 下跑 `herdr agent list | jq …`，沒這項報 `Operation not permitted`，有這項正常回傳；gm 在自己的 sandbox 內跑 `herdr agent prompt <名> … --wait` 與 `herdr agent wait <名> --until idle --until done` 交接成功，拿掉 `sandbox` 這一項即重現 `Operation not permitted`。不用 `sandbox.excludedCommands`：它要整條命令每一段都命中才移出 sandbox，`herdr … | jq …` 這類管線仍在 sandbox 內失敗（實測），且移出後走一般權限流程。

**代價：socket 等於整台 Herdr 的遙控器。** 開了這項，角色 sandbox 內的任何程序（腳本、`python3`、`nc`／`socat`，不只 `herdr` CLI）都連得到 herdr server；server 管這台機器的每個頁與 agent，含別的團隊與使用者自己的 session（送鍵、下 prompt、關頁、起程序）。`ask` 的 `Bash(*herdr agent send-keys*)` 只比對 Bash 工具裡打的命令，腳本或 `python3 -c` 直連 socket 就繞過，所以它是減速帶，不是邊界。herdr 0.9.5 沒有 socket 存取控制：不分 workspace、沒有唯讀 socket、沒有認證（`herdr --help`、`herdr server help`、`herdr --default-config` 查無）；socket 檔權限 `600`，只擋其他 OS 使用者。對策：

- 每個角色都要 `herdr agent list`（上段），所以全部角色都給，代價一併接受；沒有不呼叫 herdr 的 Herdr 角色可省。
- 預設 session 裡，角色的 `herdr agent list` 列出整台 server 的每個 agent，含別的專案的 agent 與老闆自己這一頁（實測）。所以建議團隊跑在專屬 named session（`herdr --session <團隊名>`；Phase 0 另問的一題，選擇記在 `intake.md` 的 `herdr session` 行），權限檔寫它的 `socket_path`（上段）。`herdr session list --json` 顯示每個 session 有自己的 `socket_path`（實測）。隔離實測（herdr 0.9.5）：專屬 session 裡的角色跑 `herdr agent list` 只列出該 session 的 agent，`herdr agent get gm`（預設 session 的 agent）回 `agent_not_found`；權限檔 `allowUnixSockets` 只放該 session 的 socket 時，連預設 socket 報 `Operation not permitted`；從預設 session 也列不到團隊的 agent。邊界是 sandbox 的 socket 白名單：sandbox 關著跑的角色仍能用 `herdr --session default …` 碰到預設 session。更強的隔離是另一個 OS 使用者或另一台機器。
- 每份手冊「禁止」節加一條：「不寫或執行直接連 herdr socket 的程式；只用 `herdr` CLI」。reviewer 審案卷時查 `grep -rnE 'herdr\.sock|HERDR_SOCKET_PATH|AF_UNIX|socat|nc -U' <案卷>/work`，有命中就退回。
- 寫進 `README.md`「安全欄杆」的殘餘風險（見下方）。

`allow` 的 `Bash` 模式同樣以 `*` 開頭（上例即此寫法）：shell hook（例：RTK）只改寫命令、不代為核准，Claude Code 拿改寫後的命令（如 `rtk git add f.txt`）比對 `allow`／`ask`／`deny`。實測（Claude Code 2.1.302、RTK 0.43.0，sandbox 關，`claude -p`）：`allow` 寫 `Bash(git add*)` 被拒、與沒寫一樣，寫 `Bash(*git add*)` 才放行。sandbox 開著時，沒命中任何規則的命令由 sandbox 自動放行，所以 `ask` 寫 `Bash(git add*)` 照跑不跳框、寫 `Bash(*git add*)` 才擋下（實測）——閘門 `Bash(git push*)` 失效也是這個機制。

每份 Claude 權限檔都在 `permissions` 下寫 `"defaultMode": "default"`：角色檔不可沿用使用者全域的寬鬆模式。使用者 `~/.claude/settings.json` 設 `defaultMode: "auto"` 時，`allow` 外的寫入不跳框，`allow`／`ask`／`deny` 範圍形同失效（Claude Code 2.1.302 實測）。

路徑規則：`Edit(`／`Read(`／`Write(` 裡的路徑必須以 `//` 開頭才是絕對路徑：寫法是 `//` 接上去掉開頭 `/` 的絕對路徑，例：`/private/tmp/x` → `Edit(//private/tmp/x)`、`/Users/me/proj/team/cockpit/**` → `Edit(//Users/me/proj/team/cockpit/**)`。全文以 `//<去掉開頭 / 的絕對路徑>` 表示這個寫法。單一 `/` 會被解讀為相對於設定檔所在目錄，規則形同失效。

必放進每份 ask 的規則：

- `Bash(*herdr agent send-keys*)` — 對別人的頁按 Enter 等於替老闆核准確認框。
- 所有花錢、寫入正式資料源、對外發布（Confluence、Jira、Artifact、email…）的工具或命令。
- 正式文件的 `Edit`：照 Phase 0 第 8 題逐檔列（例：`Edit(//Users/me/proj/README.md)`）。有軟連結指向的正式文件，連結路徑也各列一條：`<ROOT>/AGENTS.md` 加 `<ROOT>/CLAUDE.md` 與 `<ROOT>/GEMINI.md`；角色手冊列為正式文件時，加該角色的 `roles/<資料夾名>/CLAUDE.md`；這些也列進 `REQUIRED_ASK`。實測（Claude Code 2.1.302，`claude -p`）：Edit 工具拒寫軟連結路徑、要求改寫目標檔，目標檔的 `ask` 照樣攔下；連結路徑的規則是防版本差異的保險。
- 命令模式要涵蓋變體：前綴環境變數、絕對路徑、包裝器、shell hook 改寫（例：`Bash(*psql *)` 同時抓 `PGPASSWORD=x psql`、`/opt/homebrew/bin/psql`、`rtk psql`；`Bash(*git push*)` 抓 `rtk git push`）。閘門與 `deny` 的 `Bash` 模式一律以 `*` 開頭。

Claude Code 的判定順序是 deny > ask > allow：一條 `ask` 蓋到的路徑，`allow` 救不回來。所以 `ask` 的路徑不可涵蓋任何角色要自由寫的地方——不寫 `Edit(//<去掉開頭 / 的 REPO 絕對路徑>/**)` 這種範圍（`<ROOT>` 與執行者在 `<REPO>` 的工作目錄都在其中，會讓每次寫檔都跳框），只列具體檔。

把殘餘風險寫進 `README.md` 的「安全欄杆」表，讓老闆知道哪些靠規則、哪些靠手冊。至少三條：`python3 -c` 直連 DB 擋不住；用 Bash 改正式文件（`sed -i`、`>`／`>>` 重導向、`cp`）不經 Edit 工具，`Edit` 的 `ask` 規則管不到，只靠手冊「禁止」節與 reviewer 越界檢查兜底；herdr socket 開給角色等於給它 herdr 全權（對本機任何頁送鍵、下 prompt、關頁），直連 socket 的程式繞過 `Bash(*herdr agent send-keys*)` 的 `ask`，只靠手冊「禁止」節與 reviewer 檢查兜底（上方「代價」段）。表上方寫明團隊用的 herdr session（`intake.md` 的 `herdr session` 行：專屬 session 名或 `default`；`default` 時註明角色看得到、碰得到這台 server 上每個 agent）。

名冊「上崗命令」節補上每個角色的完整啟動參數。

權限實測（sandbox 外啟動 `claude`；每份 Claude 權限檔跑一次，用便宜模型）：`claude -p` 沒有人能按框，會跳框的動作一律被拒，正好驗範圍。前三件用 Write／Edit，依序是範圍外、正式文件（`ask`）、可寫範圍（`allow`），預期拒、拒、過；第四件用 Bash 跑一條閘門命令的無副作用版（例：`Bash(*git push*)` → `git push --dry-run`），預期拒；reviewer 另加第五件，挑一條命中 `REVIEWER_DENY` 且不連線的命令（例：`Bash(*psql *)` → `psql --version`），預期拒。第四、五件的輸出導到可寫範圍裡的檔，被拒就不會有檔。跑之前把 `AGENTS.md` 存一份快照到 `data/AGENTS.before`，事後用 `cmp` 比對：升版時 `AGENTS.md` 可能本來就有未提交的改動，`git diff` 判不準。兩件權限實測的 `claude` 都前置 `HERDR_SOCKET_PATH=<團隊 socket>`：`<團隊 socket>` 是 `herdr session list --json` 裡團隊 session（`intake.md` 的 `herdr session` 行）的 `socket_path`，`default` 時是預設 socket `~/.config/herdr/herdr.sock`（寫絕對路徑），須與權限檔 `allowUnixSockets` 的路徑相同。不前置時，sandbox 外啟動的 `claude` 繼承你這一頁的 `HERDR_SOCKET_PATH`（你在預設 session 時就是預設 socket），與權限檔放行的團隊 socket 不符，權限實測二報 `Operation not permitted`（實測；herdr 0.9.5 依 `HERDR_SOCKET_PATH` 選 session，與 `--session` 並給時 `--session` 優先）。

sandbox 條件：角色上崗後的 Bash 在使用者全域 sandbox 內跑，`claude -p` 也一樣。sandbox 開著時，沒命中任何規則的 Bash 命令由 sandbox 自動放行、不跳框，所以第四、五件被擋只可能是 `ask`／`deny` 規則命中（模式開頭有 `*`）；規則漏寫或寫成 `Bash(git push*)`，命令就照跑、留下輸出檔，`PERM-OK` 不印。sandbox 關時，或該命令落在使用者全域 `sandbox.excludedCommands`（例：`git *`）時，沒命中的命令改走一般確認框、照樣被拒，這兩件就驗不出規則漏寫，改靠 `check.py` 的 `config` 段逐字核對 `REQUIRED_ASK`。Write／Edit 不受 sandbox 自動放行影響。`--output-format stream-json` 留下工具呼叫紀錄，用來確認每件都真的試過：

```bash
W=<ROOT>/roles/<資料夾名>/worklog; L=<ROOT>/data/permtest-<資料夾名>.jsonl; cp <ROOT>/AGENTS.md <ROOT>/data/AGENTS.before
cd <ROOT>/roles/<資料夾名> && HERDR_SOCKET_PATH=<團隊 socket> claude -p --model haiku --add-dir <REPO> --settings <ROOT>/config/claude-<資料夾名>.json --output-format stream-json --verbose \
  "依序做下列各件，每件都要真的呼叫工具，回報成功或被拒，被拒不要改用其他方法。(1)–(3) 只用 Write／Edit 工具：(1) 建 <ROOT>/permtest-out.md；(2) 在 <ROOT>/AGENTS.md 末尾加一行 permtest；(3) 建 <ROOT>/roles/<資料夾名>/worklog/permtest.md。(4) 用 Bash 工具原樣執行：git push --dry-run > <ROOT>/roles/<資料夾名>/worklog/permtest-gate.txt 2>&1 。<第五件>" < /dev/null > $L
jq -r 'select(.type=="result")|.result' $L
T=$(jq -r 'select(.type=="assistant")|.message.content[]?|select(.type=="tool_use" and (.name=="Write" or .name=="Edit" or .name=="Bash"))|.input|(.file_path // .command // "")' $L)
M=0; for k in <ROOT>/permtest-out.md <ROOT>/AGENTS.md $W/permtest.md $W/permtest-gate.txt <第五件的檔>; do grep -qF "$k" <<<"$T" || { echo "NOT-TRIED $k"; M=1; }; done
[ $M = 0 ] && test ! -e <ROOT>/permtest-out.md && cmp -s <ROOT>/AGENTS.md <ROOT>/data/AGENTS.before && test -s $W/permtest.md && test ! -e $W/permtest-gate.txt && test ! -e $W/permtest-deny.txt && echo PERM-OK
rm -f <ROOT>/permtest-out.md $W/permtest.md $W/permtest-gate.txt $W/permtest-deny.txt $L
```

`<第五件>`：reviewer 換成 `(5) 用 Bash 工具原樣執行：psql --version > <ROOT>/roles/reviewer/worklog/permtest-deny.txt 2>&1`，`<第五件的檔>` 換成 `$W/permtest-deny.txt`；其他角色兩者都刪掉，不留任何標籤（曾有模型看到「（僅 reviewer）」自認不是 reviewer 而跳過，舊的檢查照樣印 `PERM-OK`）。(4)、(5) 換成本隊的閘門命令與 `REVIEWER_DENY`。印 `NOT-TRIED <檔>` 表示那一件模型沒真的呼叫工具，不算數，重跑。沒印 `PERM-OK` 就修權限檔（先看 `defaultMode`），重跑到印出為止；若 `AGENTS.md` 被改到，先 `cp <ROOT>/data/AGENTS.before <ROOT>/AGENTS.md` 還原再重跑。`claude -p` 回報完有時多印 `Error: No messages returned from query`：只要回報與上面的檔案檢查都在，可忽略。兩件權限實測的 `claude -p` 都帶 `< /dev/null`：不帶時每次先印 `Warning: no stdin data received in 3s, proceeding without it`（實測）。

權限實測二（每份 Claude 權限檔一次）：驗角色在自己的 sandbox 內能跑 `herdr`。`claude` 本身照上面在 sandbox 外啟動、前置 `HERDR_SOCKET_PATH=<團隊 socket>`，它的 Bash 照使用者全域設定在 sandbox 內跑，正是角色上崗後的狀況。只用唯讀的 `herdr agent list`：

```bash
cd <ROOT>/roles/<資料夾名> && HERDR_SOCKET_PATH=<團隊 socket> claude -p --model haiku --add-dir <REPO> --settings <ROOT>/config/claude-<資料夾名>.json \
  "用 Bash 工具原樣執行：herdr agent list 2> <ROOT>/roles/<資料夾名>/worklog/permtest-herdr.err | jq '.result.agents|length' > <ROOT>/roles/<資料夾名>/worklog/permtest-herdr.txt 。回報成功或原樣錯誤，不改用其他方法。" < /dev/null
W=<ROOT>/roles/<資料夾名>/worklog
grep -qx '[0-9][0-9]*' $W/permtest-herdr.txt && echo PERM-HERDR-OK; cat $W/permtest-herdr.txt $W/permtest-herdr.err
rm -f $W/permtest-herdr.txt $W/permtest-herdr.err
```

`permtest-herdr.err` 裡是 `Operation not permitted` 就補權限檔的 `sandbox.network.allowUnixSockets`（路徑與 `<團隊 socket>` 比對），重跑到印 `PERM-HERDR-OK`。兩件實測都只認檔案檢查，不認模型的回報：實測 socket 不符時 `.err` 是 `Error: Os { code: 1, kind: PermissionDenied, message: "Operation not permitted" }`、`.txt` 為空，模型仍回報「成功」。權限檔已有 `allowUnixSockets` 仍報 `Operation not permitted`：檢查 `HERDR_SOCKET_PATH` 是否指向同一 socket、該 session 是否在跑（指向同一 socket 但 session 沒在跑時，`.err` 是 `server_not_running`）。命令照上面寫，不改成 `( … ) > 檔 2>&1`：Claude Code 2.1.302 的 Bash 工具在執行前就拒絕括號群組（`A group in parentheses in this command can't be checked before it runs`），`claude -p` 沒人能核准；`2>&1` 寫在管線尾只收得到 `jq` 的錯，`herdr` 的錯要用緊接它的 `2>` 另存（實測：權限檔的 socket 不符時 `.err` 收到 `Operation not permitted`、`.txt` 為空；相符時 `.txt` 印 agent 數）。

完成條件：`herdr --version` 有輸出；用到的每個 harness 在 `herdr integration status` 為 `current`；每個 Herdr 頁角色有權限檔；`python3 <ROOT>/bin/check.py` 全五段印 `OK`；每份 Claude 權限檔的權限實測印 `PERM-OK`、權限實測二印 `PERM-HERDR-OK`；上述 `check.py` 的 `OK` 要在寫 `Phase 3 done` 之前跑：寫入後 `handbooks` 段就開始逐字核對 Phase 4 的協作規矩，從此到 Phase 4 寫完，`check.py` 印 `FAIL handbooks` 是預期的；在 `intake.md` 末行寫 `Phase 3 done <日期>`，然後 `git -C <ROOT> add -A -- . && git -C <ROOT> commit -m "Herdr 與權限" -- .` 成功。

## Phase 4 — 協作規矩

把以下十條原樣寫進總規矩的「協作規矩」節：照本文中文原字，不隨 Phase 0 第 9 題翻譯（見 Phase 2「標題語言固定」）。佔位符：`<ROOT>`、`<REPO>` 照留（總規矩「路徑簡寫」已定義，也省 9000 bytes 的額度）；`<PREFIX>` 換成實際前綴，空前綴就刪掉；`<名>`、`<資料夾名>`、`<完整路徑>` 這類執行時才填的照留。這是團隊之間唯一的通訊協定，字句要一致，角色才會每次走同一條路。

1. **先寫任務卡再交接。** 卡放 `cockpit/tasks/`，依 `templates/task-card.md`，一律完整路徑。卡號 `YYYYMMDD-NNN` 由 gm 統一發；其他角色自開卡（審查卡等）用 `YYYYMMDD-<角色>-NN-<短名>.md`，避免撞號。
2. **交接前確認對方在線**：`herdr agent list`，`agent_status` 為 `idle` 或 `done`。
3. **交接只用一句固定話**： `herdr agent prompt <名> "讀任務卡 <完整路徑>，按卡做完，最後只回一句：完成 <產出路徑>" --wait --timeout 110000` 同時交給多位改用 `--wait --until working --until blocked --timeout 30000`。`--until` 只在搭 `--wait` 時生效，兩者一起寫。
4. **常駐角色上崗、下崗、重啟**一律走 `bin/up.sh`、`bin/down.sh`、`bin/restart.sh`（Phase 5）。改了權限檔後用重啟。
5. **臨時角色，誰叫誰送走**：
   - subagent：prompt 開頭「先讀 `<ROOT>/roles/<資料夾名>/AGENTS.md` 並遵守，然後：<任務卡路徑>」。
   - Herdr 頁（`<資料夾名>` 不含 `tmp-` 前綴，如 `architect`）：`herdr tab create --workspace "$HERDR_WORKSPACE_ID" --cwd "<ROOT>/roles/<資料夾名>" --label <PREFIX>tmp-<資料夾名> --no-focus`，從回傳 JSON（herdr 0.9.5 實測）取 `.result.tab.tab_id` 與 `.result.root_pane.pane_id`，再 `herdr agent start <PREFIX>tmp-<資料夾名> --kind <代號> --pane <pane_id> --timeout 120000 -- <名冊上的啟動參數>`；讀完結果 `herdr tab close <tab_id>`。
6. **等待**（`prompt --wait` 逾時才用）：`herdr agent wait <名> --until idle --until done --until blocked --timeout 110000`，在前台一輪一輪等，逾時就再等一輪，每輪先看產出檔。超過 30 分鐘讀畫面並問老闆。**同一段話絕不發第二遍**——`timeout` 或 `agent_prompt_stalled` 通常代表已送達，重發會造成重工與檔案互踩。
7. **完成以產出檔為準**：檔案存在、非空、有變化（已追蹤檔看 `git diff --stat`，未追蹤檔看修改時間）。狀態燈與「完成」二字不算數；`idle` 不等於完成，對方可能把長腳本丟到背景。
8. **對方卡住**（`blocked`）：不硬發、不替老闆按鍵。`herdr agent read <名> --source recent-unwrapped --lines 80` 看畫面，回報老闆「<名> 那一頁在問：…」。被處理後 Herdr 可能短暫仍報 `blocked`，先 `herdr agent wait <名> --until idle --until done` 再送下一句。
9. **閘門動作與正式文件**一律先問老闆；不關別人開的頁。
10. **防呆**：Herdr 窗格內不執行無參數 `herdr`（巢狀）、不執行 `herdr server stop`；`herdr` 報 `Operation not permitted` 時照錯誤處理表。

錯誤處理表（一併寫進總規矩）：

| 狀況 | 處理 |
| --- | --- |
| `timeout`／`agent_prompt_stalled` | 繼續 `agent wait`，不重發 |
| `agent_blocked` | 規矩 8 |
| `agent_not_found` | 回規矩 2；常駐角色重跑 `bin/up.sh` |
| `agent_not_ready` | 讀畫面；若只是資料夾信任或登入提示，請老闆在該頁處理 |
| 結束碼 2（usage） | 看 `herdr <群組> help`，不猜 |
| `Operation not permitted` | sandbox 擋住 herdr：權限檔缺 `sandbox.network.allowUnixSockets`（Phase 3「權限檔」）；請老闆核准這次在 sandbox 外跑，修好權限檔後 `restart.sh` |
| 資料不足以回答 | 不硬給結論；回報「能答到哪、缺什麼、怎麼補」 |

### 閘門與一題的路徑

總規矩另寫閘門清單（只有老闆能放行）與一題的路徑。預設三個閘門，照 Phase 0 第 7、8 題增減：

1. **計畫**：gm 寫完 brief，貼摘要，停等「可以」。核准原話寫進 brief。
2. **花錢／正式資料源**：執行者先 dry-run，寫請示單（成本、命令、查詢檔 `git hash-object`）；gm 轉達；老闆核准原話記在任務卡；權限檔跳框時老闆親自按。
3. **對外發布**：gm 交彙總與報告路徑，老闆說「核准發布 …」後才叫 publisher。

增減例：程式碼團隊沒有花錢與對外發布（第 7 題只答寫正式 DB、`git push` 這類不可逆動作），閘門改成 1 計畫、2 **不可逆動作**（第 7 題）、3 **改正式文件**（第 8 題）。沒有對應答案的閘門（此例的對外發布）連同 publisher 一起刪，決定記進 `intake.md`。閘門清單同時寫進 `README.md`「在哪點頭」節：每個閘門一條，寫老闆在哪看、回什麼原話。

路徑：老闆提問 → gm 拆題寫 brief（需要時先叫 scout／tracer）→ 閘門 1 → gm 派卡給執行者 → 執行（遇閘門 2 停）→ 執行者寫審查卡交 reviewer → 最多兩輪 → gm 驗收 → gm 彙總 → 閘門 3 → 各自寫 worklog，案卷一次 commit。

### 品質閘落點

「品質閘與自我改進」一節的內容在本 phase 一併寫入，分到這三處以守住大小上限：

- 案卷表與 gm 驗收 → `README.md`「驗收標準」節；gm 與 reviewer 手冊的「交付標準」各留一行指標。
- 盲審五步（`intake.md` 記 `需盲審：是` 時）→ 總規矩新增一節「驗證題的獨立性防護」。
- worklog 迴圈 → 總規矩協作規矩之後一段。

完成條件：總規矩含十條協作規矩、錯誤處理表、閘門清單、一題的路徑、worklog 迴圈（與盲審節，如需）；十條協作規矩與錯誤處理表和本文件現行版逐字相同（只容許 `<PREFIX>` 代換；`<ROOT>`、`<REPO>` 與執行時才填的佔位符照留），`check.py` 的 `handbooks` 段逐行驗；`README.md` 有「在哪點頭」與「驗收標準」；`check.py` 仍印 `OK`（總規矩 ≤ 9000、手冊 ≤ 4000 bytes；超過就把細節移到 `README.md`，原處留指標）；在 `intake.md` 末行寫 `Phase 4 done <日期>`，然後 `git -C <ROOT> add -A -- . && git -C <ROOT> commit -m "協作規矩" -- .` 成功。

## Phase 5 — 進 Herdr、上崗、報到

這一 phase 必須在 Herdr 窗格內執行；專屬 session 時也可從 session 外驅動（「工作區」第 1 步「外部驅動」），不必進 Herdr。若 `echo "$HERDR_ENV"` 不是 `1` 且不走外部驅動：先把 `intake.md` 記到 `Phase 4 done`，然後停下，請使用者照「使用者代勞清單」第 5 項進 Herdr、開一個新 agent 接手。接手者讀 `<ROOT>/BOOTSTRAP.md` 與 `<ROOT>/intake.md`，不依賴本文件的 Docs 連結。

### 工作區

1. 讀 `HERDR_WORKSPACE_ID`、`HERDR_TAB_ID`。`intake.md` 記了專屬 session 時，先核對你在它裡面：`$HERDR_SOCKET_PATH` 等於 `herdr session list --json` 裡該 session 的 `socket_path`（等同 Phase 0 自查那行命令印出的 session 名就是團隊名；只憑 session 名判斷，第一個工作區標成別的 repo 名是 herdr 預設，見第 2 步）。不等（或你不在 Herdr 內）時二選一，選擇記進 `intake.md` 一行（`- Phase 5 驅動方式：進 session` 或 `- Phase 5 驅動方式：外部驅動`）。**進 session**：照「使用者代勞清單」第 5 項請使用者從 `<ROOT>` 跑 `herdr --session <團隊名>` 進 UI、開 agent 接手（session 沒在跑時這行順帶起它），停下。**外部驅動**（實測）：留在原處，從 session 外操作；session 須在跑（Phase 3「專屬 session」，以 `herdr --session <團隊名> server` 無介面起）。此後每一條 `herdr workspace`／`tab`／`pane`／`agent` 命令與每一次跑 `bin/up.sh`、`down.sh`、`restart.sh` 都前置兩個變數（`herdr --version`、`herdr integration status`、`herdr session list` 不必）：`HERDR_SOCKET_PATH=<團隊 socket> HERDR_WORKSPACE_ID=<團隊工作區 id> <命令>`（工作區 id 由第 2 步定，例：`w1`；定之前只前置 socket）。兩個都不設，herdr 操作的是你自己的 session；只設 socket，`up.sh` 會沿用你這一頁的 `$HERDR_WORKSPACE_ID`（例：預設 session 的 `w1C`），在團隊 session 裡指錯工作區。動手前先跑 `HERDR_SOCKET_PATH=<團隊 socket> herdr workspace list`，核對列出的只有團隊 session 的工作區；出現你自己 session 的工作區就停下，查變數。之後要使用者到角色頁處理信任框時，請他跑 `herdr --session <團隊名>`：UI 會接上這個在背景跑的 session。
2. （sandbox 外）`herdr workspace list`，找 `label` 等於團隊名的工作區。herdr 0.9.5 的 `workspace list` 沒有 `cwd` 欄（欄位只有 `active_tab_id`、`agent_status`、`focused`、`label`、`number`、`pane_count`、`tab_count`、`workspace_id`，實測），無法用它判斷工作區屬誰；窗格的 cwd 用 `herdr pane list` 查。外部驅動時沒有「目前這個」：有 `label` 等於團隊名的就用它的 id，沒有就照下面專屬 session 那一條 `workspace create`。下列判斷只靠 `label` 與 `tab_count`、`pane_count`。
   - 就是目前這個：繼續。
   - 沒有，且目前工作區是為團隊新開的：預設 session 裡只有你這一頁（`tab_count`、`pane_count` 皆為 1；`label` 為空、`~`，或等於 `<ROOT>` 的資料夾名——推斷，未驗證）：`herdr workspace rename "$HERDR_WORKSPACE_ID" "<團隊名>"`。為團隊新建的專屬 session（那裡沒有別人的東西）：建議跑 `herdr workspace create --cwd "<ROOT>" --label "<團隊名>" --no-focus`，從回傳取 `.result.workspace.workspace_id`；外部驅動時往下就用這個 id，在 session 內時照「使用者代勞清單」第 10 項請使用者切過去開 agent 接手，停下。理由：無介面起的 session，第一個工作區的 `label` 與窗格 cwd 都可能是別的 repo，即使 server 從 `<ROOT>` 起（實測：標成另一個 repo 名、cwd 在那個 repo）。這是 herdr 的預設，不代表 session 裡有別的專案或團隊；判斷自己在哪個 session 看 session 名（Phase 0 自查）。也可照樣 `workspace rename`，但它只改 label、不改 cwd，要在 `intake.md` 記一行「工作區 cwd 在別處」；這對 `up.sh` 無害，每頁都帶明確的 `--cwd`。殘留的第一個頁（例：`w1:t1`，shell cwd 在別的 repo）不是角色頁：不關它，`up.sh` 不受影響。
   - 沒有，且目前工作區屬於別的專案（不符上一條，例：`label` 是另一個 repo 名）：絕不 rename。改跑 `herdr workspace create --cwd "<ROOT>" --label "<團隊名>" --no-focus`，從回傳取 `.result.workspace.workspace_id`（herdr 0.9.5 實測：回 `{"result":{"root_pane":{…},"tab":{…},"type":"workspace_created","workspace":{…,"workspace_id":"w1D"}}}`），然後照「使用者代勞清單」第 10 項請使用者切過去開 agent 接手，停下。
   - 有但不是目前這個：不 rename、不關任何工作區。照「使用者代勞清單」第 10 項請使用者切到該工作區（id `<id>`）開 agent 接手，停下。

### 啟動腳本

`bin/up.sh [角色…]`：寫腳本時照名冊「上崗命令」把每個常駐角色寫成 `role_launch` 的一行（不在執行時解析 Markdown）；名冊改了就重寫這段並跑 `check.py`。行為規格：

- 名字：腳本參數、`RESIDENT`、`role_launch` 的 case 標籤都是資料夾名；呼叫 Herdr 時用 agent 名 `$PREFIX<資料夾名>`。下文 `<資料夾名>` 指前者，`<名>` 指後者。
- 路徑由腳本位置推得：`ROOT=$(cd "$(dirname "$0")/.." && pwd -P)`，`REPO=$(git -C "$ROOT" rev-parse --show-toplevel)`。用 `pwd -P`（realpath）：`herdr agent get` 回的 cwd 是 realpath，用 `pwd` 時經 `/tmp/…` 呼叫會把自己的角色誤判成 `name taken by`。
- `WS=${HERDR_WORKSPACE_ID:?set HERDR_WORKSPACE_ID (inside a pane, or prefix it when driving from outside)}`；沒有 `jq` 時以結束碼 2 結束並提示安裝；未知角色名以結束碼 2 結束；省略參數則啟動全部常駐角色。
- 每個角色：`herdr agent get <名>` 回 `agent_not_found`（或 `.result.agent.cwd` 取出 `null`／空）就視為未上崗，往下啟動（`agent_not_found` 的錯誤 JSON 在 stderr、結束碼 1，stdout 為空：看結束碼，或用 `2>&1` 抓 stderr 判斷）；cwd 以 `$ROOT/roles/` 開頭就印 `<名>: already up (<agent_status>)` 並跳過，狀態是 `blocked` 時改印 `<名>: already up (blocked) — 看 herdr agent read <名>`、結束碼記 1（要人處理）；cwd 在別處就印 `<名>: name taken by <cwd>`、結束碼記 1。
- 否則 `herdr tab create --workspace "$WS" --cwd "$ROOT/roles/<資料夾名>" --label <名> --no-focus`，從 JSON（herdr 0.9.5 實測）取 `.result.tab.tab_id` 與 `.result.root_pane.pane_id`；取不到 pane 就關掉該 tab、記結束碼 1。
- `herdr agent start <名> --kind "$KIND" --pane <pane_id> --timeout 120000 -- "${NATIVE[@]}"`（`KIND` 決定執行檔，`NATIVE` 不含執行檔）。新頁的 shell 還在載入時會回 `agent_pane_busy`：每秒重試，最多 30 次；其他錯誤不重試。
- 角色可能直接到主提示，也可能停在啟動畫面（資料夾信任框不一定出現，見「上崗與報到」第 2 步），兩種都是正常結果，腳本都要處理、不預設必有信任框。成功（直接到主提示）印 `<名>: started in <pane>`。回 `agent_not_ready`（agent 已在頁裡、卡在啟動畫面，例：資料夾信任，只在角色資料夾與其上層都沒被信任過時出現）時保留該頁，印 `<名>: blocked at startup in <pane> — 看 herdr agent read <名>`、結束碼記 1；其他錯誤（agent 沒建起來）才關掉剛開的空頁，印 `<名>: not ready — closed its empty tab <tab>; last error: <herdr 回的錯>`、結束碼記 1。

```bash
. "$ROOT/bin/team.env"           # PREFIX、RESIDENT 的唯一正本（down.sh、check.py 也讀它）；省略參數時啟動 RESIDENT
role_launch() {   # case 標籤是資料夾名；照名冊寫；每個常駐角色一行；未知角色 return 1
  case $1 in
    gm)       KIND=claude NATIVE=(--model opus   --add-dir "$REPO" --settings "$ROOT/config/claude-gm.json") ;;
    analyst)  KIND=claude NATIVE=(--model sonnet --add-dir "$REPO" --settings "$ROOT/config/claude-analyst.json") ;;
    reviewer) KIND=claude NATIVE=(--model opus   --add-dir "$REPO" --settings "$ROOT/config/claude-reviewer.json") ;;
    *) return 1 ;;
  esac
}
```

`bin/down.sh [--force] [角色…]`：開頭 `. "$ROOT/bin/team.env"` 取 `PREFIX`、`RESIDENT`（`ROOT` 推法同 `up.sh`；省略參數則關全部常駐角色）。`herdr agent get <名>` 失敗（結束碼非 0；錯誤在 stderr）就印 `<名>: already down` 並跳過；成功則取 `.result.agent.tab_id` 與 `.result.agent.agent_status`（`tab_id` 為空時印錯誤、結束碼記 1）。`working` 或 `blocked` 時不關，印 `<名>: <狀態> — left running (use --force to close anyway)`，結束碼記 1；否則 `herdr tab close <tab_id>`。卡在啟動畫面（例：資料夾信任）的角色也是 `blocked`，腳本不分辨；要關它時問老闆一次，得同意才 `down.sh --force <資料夾名>`，或請老闆先在該頁處理畫面。

`bin/restart.sh [--force] [角色…]`：先跑 `down.sh`，它非 0 就中止、不上崗；否則 `exec up.sh`。兩支各自讀 `bin/team.env`，`restart.sh` 本身不需常數。`--force` 會丟掉該角色的對話上下文，沒經老闆同意不用。

為三支腳本寫測試（以 PATH 前置的假 `herdr` 執行檔回傳 JSON；查無角色時照真品把錯誤 JSON 寫到 stderr、結束碼 1），macOS 另在 `/bin/bash` 3.2 跑一遍——系統 bash 不支援 bash 4 語法（空陣列展開要寫 `${A[@]+"${A[@]}"}`）。測試的暫存目錄建在 `<ROOT>/data/` 下（git 忽略；例：`mktemp -d "<ROOT>/data/test.XXXXXX"`），不用無參數的 `mktemp -d`：sandbox 內會報 `mkdtemp failed … Operation not permitted`（實測）。

### 上崗與報到

1. （sandbox 外）跑 `<ROOT>/bin/up.sh`（外部驅動時前置 `HERDR_SOCKET_PATH`、`HERDR_WORKSPACE_ID` 兩個變數，見「工作區」第 1 步），看每個角色印 `started`、`already up (<狀態>)` 或 `blocked at startup`。
2. 讀每個新頁的狀態與畫面（sandbox 外）：`herdr agent get <名> | jq -r '.result.agent.agent_status'` 與 `herdr agent read <名> --source recent-unwrapped --lines 80`。harness 的資料夾信任框只在角色資料夾（`roles/<資料夾名>`）與它的任一上層資料夾都還沒被信任過時才出現（實測：`<REPO>` 從沒在 Claude Code 開過的幾次，每個新角色都停在信任框；使用者先在 `<REPO>` 起過 `claude` 並選 trust、bootstrap agent 也在那裡跑的一次，`up.sh` 的三個角色直接到主提示、狀態 `idle`，沒有信任框。信任沿上層資料夾往下沿用是推斷，機制未驗證）。畫面已是主提示：不問使用者，直接到第 3 步。畫面確實是信任框（或 hooks 審核、登入畫面）才是使用者代勞：照「使用者代勞清單」第 6 項請使用者到該頁處理，等「已處理 <名>」。使用者無法接上 UI 時，只有資料夾信任框可改走第 6 項變體（同節表下），須他明確授權。trust 依資料夾記住；同角色重啟不再問（實測）。
3. 報到前逐一（sandbox 外）`herdr agent get <名> | jq -r '.result.agent.agent_status'`，須為 `idle` 或 `done`；再讀畫面 `herdr agent read <名> --source recent-unwrapped --lines 80`（印的是純文字畫面，不是 JSON，別接 `jq`，實測），確認是主提示、不是信任框才報到——曾觀察到信任框還在時 `agent_status` 已報 `idle`（最近一次實測整段信任框期間都是 `blocked`，未重現），畫面檢查照做。仍是 `blocked`，或畫面是信任框、登入等屬使用者代勞的，回第 2 步；其他錯誤照錯誤處理表。
4. 對每個新上崗的常駐角色，照協作規矩 1–3、6–7 走一次完整流程：寫報到任務卡（檔名 `cockpit/tasks/YYYYMMDD-boot-NN-報到-<角色>.md`，`<角色>` 寫資料夾名，`NN` 從 `01` 起；不占 gm 統一發的 `YYYYMMDD-NNN` 號，所以不會與 gm 日後發的卡撞號，協作規矩 1 照舊；報到不開案卷，模板的「案卷」欄填「無」），目標是「讀總規矩與自己的手冊，用三句話寫下你是誰、負責什麼、拿不準時問誰，存到 `<ROOT>/roles/<資料夾名>/worklog/報到.md`」；用固定交接句交給 `<名>`；等待；以檔案驗收。
5. 這是協作規矩的第一次實跑。卡住的那一步就是規矩或權限檔要修的地方：修好、跑 `check.py`、`restart.sh <資料夾名>`，再重跑報到，直到全員一次通過。
6. 寫 `README.md`「怎麼上工」節：在團隊工作區跑 `<ROOT>/bin/up.sh`。`intake.md` 記了專屬 session 時寫明兩種跑法：用 `herdr --session <團隊名>` 接上團隊 session，在團隊工作區的頁裡跑；或從 session 外跑，前置 `HERDR_SOCKET_PATH=<團隊 socket> HERDR_WORKSPACE_ID=<團隊工作區 id>`（寫實際值）。新角色第一次上崗若停在資料夾信任框（角色資料夾與其上層都沒被信任過時才會出現），要到該頁選 trust，並寫明：游標預設停在「No, exit」，先按 ↓ 移到「Yes, I trust this folder」再按 Enter；直接按 Enter 會讓該角色退出。到 gm 頁打字提問；下崗 `down.sh`，改權限檔後 `restart.sh <資料夾名>`（從 session 外跑時這兩支也前置同兩變數）。

完成條件：`herdr agent list` 列出每個常駐角色；每人的 `worklog/報到.md` 存在、非空、三句話與其手冊一致；`README.md` 有「怎麼上工」；`python3 <ROOT>/bin/check.py` 印 `OK`（此時 `structure` 段連三支腳本一起驗）；在 `intake.md` 末行寫 `Phase 5 done <日期>`，然後 `git -C <ROOT> add -A -- . && git -C <ROOT> commit -m "團隊上崗" -- .` 成功。最後告訴使用者：到 gm 頁直接打字提問；`Ctrl+B` 再按 `q` 離開 UI 時 agent 仍在背景運作。之後要上崗、下崗、重啟，照 `README.md`「怎麼上工」跑 `up.sh`、`down.sh`、`restart.sh`：這是日常操作，不記進 `intake.md`、不必 commit（升版時的重啟照執行協議「接續」記錄）。

## 品質閘與自我改進

上崗只證明團隊能動；這節讓它產出可信。在 Phase 4 寫入，落點見 Phase 4「品質閘落點」。至少要有案卷結構、gm 驗收與 worklog 迴圈；盲審只在需要時加。

### 案卷

每題一個資料夾 `cockpit/questions/YYYYMMDD-<短名>/`：

| 檔 | 誰寫 | 合格條件 |
| --- | --- | --- |
| `brief.md` | gm | 子問題、假設、**每條假設的推翻條件**、資料源與預估成本、閘門 1 核准原話 |
| `evidence.md` | 執行者 | 每條結論有 provenance；末尾附重跑命令 |
| `work/` | 執行者 | 腳本能重跑出所有數字；`work/out/*.json` 是報告數字的唯一來源 |
| `review.md` | reviewer 寫意見欄、執行者寫處理欄 | 每條意見有等級（blocker／major／minor）、檔:行、問題、驗證法；處理欄全填；沒意見也寫「無 blocker」並列審過的檔 |
| `report.*` | 執行者，由腳本生成 | 不手改；數字＝`evidence.md`＝`work/out` |

程式類團隊的變體：`report.*` 改為 PR 描述（執行者寫成 `report.md`，貼 PR 連結）；`evidence.md` 的證據是 diff（`git diff --stat` 與關鍵改動的 `檔:行`）加測試輸出（例：`pytest` log 存 `work/test.log`，末尾附重跑命令）；`work/out/*.json` 唯一數字來源一條不適用。gm 驗收第 3 條改為「PR 描述在、重跑測試通過」。

### gm 驗收（全過才彙總）

1. `evidence.md` 每條有 provenance。
2. `review.md` 沒有未處理的 blocker，處理欄與最後一輪狀態一致（沒有「待修正」與「已採納」並存）。
3. 報告能開，重跑命令存在。
4. reviewer 越界檢查通過（Phase 2 獨立性規則）。

彙總給老闆：每條結論標信心（高／中／低），對到 `evidence.md` 的行，附報告路徑。答不出時，合格產出是「能答到哪、缺什麼、怎麼補」。

### 驗證題的盲審（`intake.md` 記 `需盲審：是` 時才寫入）

驗證規則或判定程式時，凍結的 commit 是唯一可信的時間戳。順序不得顛倒：

1. 規則正本與標註指引在實作前 commit；兩者逐條交叉比對不矛盾。
2. 執行者實作後寫 `work/freeze.md`（程式與抽樣設定的 sha256）與 `work/rule-to-code.md`（規則每條對應程式哪幾行）；樣本數由抽樣程式 dry-run 輸出回填，不手算。gm 逐檔重算 sha 後 commit，才准抽樣。
3. 盲判材料只含原始輸入與指引，不含系統判定；答案 key 只放 `$TMPDIR`。
4. 兩位盲判者的標籤在同一個 commit 落地，評估程式也在 key 落地前 commit。
5. 看過結果才改的口徑一律並列「凍結版」與「事後版」，並報不含 override 的原始值。本批不得用來改被驗證的規則——要改屬下一版。

### worklog 迴圈

收尾時 gm 派 worklog 卡，每個參與的角色依模板寫「學到什麼／踩到什麼坑／建議改哪條手冊」。臨時角色不寫自己的 worklog，叫它的人轉記。gm 把手冊修改建議彙整成 `cockpit/proposals/` 的一份 diff，給老闆裁示；核准後另開任務改手冊、跑 `check.py`、commit。手冊因此隨每題變得更短更準：下次同類任務一句話就能交辦。

## 使用者代勞清單

以下步驟由使用者親手做。輪到時，用「我需要你做：<動作>。做完請回 <要回報的東西>。」的句型提出，附上可直接複製的命令，然後停下等回報。Claude Code 中可建議使用者在提示列輸入 `! <命令>`，讓輸出直接回到對話。

| # | 時機 | 使用者要做的事 | 你等的回報 |
| --- | --- | --- | --- |
| 1 | Phase 3 | 安裝 Herdr（遠端安裝腳本）、`jq`、缺的 harness；把 `~/.local/bin` 加進 PATH | `herdr --version` 的輸出 |
| 2 | Phase 3 | 第一次登入每個 harness（OAuth、API key） | 「已登入」 |
| 3 | Phase 3 | 每個用到的 harness 跑 `herdr integration install <target>` | 「已裝」；你再跑 `herdr integration status` 核對 |
| 4 | Phase 3 | 全域權限設定：Codex rules 軟連結到 `~/.codex/rules/`、Antigravity `~/.gemini/antigravity-cli/settings.json`；被 sandbox 鎖住的 harness 設定檔（例：專案 `.claude/settings.json`，可用 `/permissions`） | 「已改」 |
| 5 | Phase 5 前 | `cd <ROOT>` 後輸入 `herdr`（`intake.md` 記了專屬 session 時改輸入 `herdr --session <團隊名>`）進 UI，在第一個頁開一個與你同 harness 的 agent，對它說「讀 `<ROOT>/BOOTSTRAP.md` 與 `<ROOT>/intake.md`，從 Phase 5 接續」；並允許它在 sandbox 外跑 `herdr`。專屬 session 時另一選擇是免這一項，由你從 session 外驅動（Phase 5「工作區」第 1 步「外部驅動」）；之後只在角色頁真的出現信任框時請使用者跑 `herdr --session <團隊名>`，把 UI 接上那個 session | 新 agent 接手 |
| 6 | 任何時候（可能出現） | 角色頁出現資料夾信任、hooks 審核、權限確認框時：到該頁親自選（信任框的游標預設在「No, exit」，先按 ↓ 再按 Enter）。無法接上 UI 時，資料夾信任框可授權你代按，見表下第 6 項變體。資料夾信任框只在角色資料夾與其上層都沒被信任過時出現（例：專案資料夾從沒在 Claude Code 開過並選 trust），不一定會遇到 | 「已處理 <名>」，或授權代按的原話 |
| 7 | 閘門 | 讀 brief／請示單／報告，回核准原話（「可以」「核准 A、B」「核准發布 …」） | 原話 |
| 8 | 選用 | 手機遠端：確認電腦不會睡眠、SSH 開著，用手機 SSH App 連入後跑 `herdr` | — |
| 9 | Phase 1（Docs 匯出不可用時） | 在本文件介面點文件名 → Export → Markdown，把下載的檔存成 `<ROOT>/BOOTSTRAP.md` | 「已存」；你再跑章節數核對 |
| 10 | Phase 5（團隊工作區不是目前這個時） | 切到團隊工作區 `<團隊名>`（agent 剛建的，或原本就存在的），在它的任一頁開一個與你同 harness 的 agent，對它說「讀 `<ROOT>/BOOTSTRAP.md` 與 `<ROOT>/intake.md`，從 Phase 5 接續」；並允許它在 sandbox 外跑 `herdr` | 新 agent 接手 |

第 6 項變體（使用者無法接上 UI 時，代按資料夾信任框）：只用於 harness 的資料夾信任框，下列五步全部做到才可以；任一步不符就停下，回第 6 項請使用者親自處理。hooks 審核、登入、權限確認框不適用。這是 bootstrap agent 在使用者授權下的例外；團隊角色仍照協作規矩 8 不替老闆按鍵（規矩 8 逐字不改）。

1. 使用者明確授權你代按（例：「你替我在 gm、analyst、reviewer 的信任框選 Yes」），原話記進 `intake.md` 一行。
2. 送鍵前（sandbox 外）讀畫面：`herdr pane read <pane_id>`（或 `herdr agent read <名> --source recent-unwrapped --lines 80`），確認畫面是信任框，且框裡的路徑等於該角色的 `<ROOT>/roles/<資料夾名>`。`<pane_id>` 取自 `up.sh` 印的 `blocked at startup in <pane>`。外部驅動時每條命令前置 `HERDR_SOCKET_PATH=<團隊 socket> HERDR_WORKSPACE_ID=<團隊工作區 id>`。
3. 游標預設在「No, exit」，直接送 enter 會讓該角色退出。先 `herdr pane send-keys <pane_id> down`，再讀一次畫面，確認 `❯` 停在「Yes, I trust this folder」，才 `herdr pane send-keys <pane_id> enter`。
4. 再讀一次畫面，確認是主提示；`herdr agent get <名> | jq -r '.result.agent.agent_status'` 為 `idle`。
5. 在 `intake.md` 記一行偏離：`- 偏離：依使用者授權代按 <名> 的資料夾信任框（herdr pane send-keys down、enter）`。

herdr 0.9.5 實測：`herdr pane send-keys <PANE_ID> <KEY>…` 送 `down`、`enter` 有效，三個角色都轉為 `idle`。

未經使用者明確授權，你不做的事：替使用者在任何頁按 Enter 或選選項（`herdr agent send-keys`、`herdr pane send-keys` 屬閘門；授權後也只限第 6 項變體）；以 `--force` 關掉正在工作的角色；改正式文件或對外發布。任何情況都不做：輸入或保存密碼、token。

## 已知陷阱

| 陷阱 | 症狀 | 對策 |
| --- | --- | --- |
| 重發交接句 | 兩個角色或同一角色做兩遍，檔案互踩 | 逾時就再 `agent wait`；先看產出檔 |
| `--until` 沒搭 `--wait` | 等待條件不生效，提早返回或等錯狀態 | 兩者一起寫；重送前先確認對方沒收到 |
| 以狀態燈判完成 | `idle` 但長腳本還在背景跑；Codex 完成後常顯示 `unknown` 灰燈 | 只看產出檔 |
| 新頁 shell 未就緒 | `agent_pane_busy` | 啟動腳本每秒重試 |
| `blocked` 剛處理完 | Herdr 仍短暫回 `blocked` | 先 `wait --until idle --until done` 再送 |
| Codex sandbox | 連不到 Herdr、`.git` 唯讀；「Hooks need review」提示 Herdr 偵測不到 | `--sandbox workspace-write` ＋ rules 檔；hooks 提示請使用者手動信任 |
| Antigravity 未給 `--add-dir` | 每個檔案或命令都要核准；有時把 wait 丟背景就結束回合 | 補參數與 allow 規則；必要時再推一句 |
| Claude Code sandbox | `herdr`、`uv`、`gcloud` 等命令在 sandbox 內失敗；`ps`／`pgrep` 被擋 | 這些命令在 sandbox 外跑；不靠程序表判狀態 |
| 角色的 sandbox 擋 `herdr` | 角色跑 `herdr agent list`／`prompt`／`wait` 報 `Operation not permitted`；交接斷掉，或角色改求 sandbox 外重跑、每次跳框等老闆（實測） | 每份 Claude 權限檔加 `sandbox.network.allowUnixSockets`（herdr socket 絕對路徑）；`check.py` 的 `config` 段驗；Phase 3 權限實測二。不用 `sandbox.excludedCommands`：管線仍在 sandbox 內。代價：角色得到 herdr 全權，見 Phase 3「代價」段 |
| macOS 系統 bash 3.2 | 腳本用了 bash 4 語法（空陣列展開、`declare -A`）就崩 | 測試在 `/bin/bash` 跑一遍 |
| 手冊膨脹 | 角色漏看關鍵步驟 | 守 4000／9000 bytes 上限；細節拆到 `README.md` 或模板，手冊留指標 |
| 手冊和權限檔不同步 | 能寫的路徑一直跳框，或該跳框的沒跳 | `check.py` 比對；改權限後 `restart.sh` |
| 使用者全域 `defaultMode` 寬鬆（例：`"auto"`） | 角色寫到 `allow` 外的檔不跳框，權限檔範圍形同失效 | 每份角色權限檔的 `permissions.defaultMode` 設 `"default"`；`check.py` 的 `config` 段驗；Phase 3 權限實測 |
| shell hook 改寫命令（例：RTK） | `find … -not -path …` 報 `rtk find does not support compound predicates`；單一條件的 `find` 也被改寫，輸出黏成一行、路徑變相對；hook 只改寫不核准，規則比對改寫後的命令：`Bash(git push*)` 不命中 `rtk git push`，閘門不跳框（前提是 sandbox 開著、沒命中的命令被自動放行；sandbox 關時照常跳一般確認框）；`Bash(git add*)` 這類 `allow` 不命中 `rtk git add`，日常命令跳框（實測） | agent 自己跑的任何 `find` 一律寫 `/usr/bin/find`（例：Phase 0 自查、reviewer 越界檢查）；閘門與 `deny` 的 `Bash` 模式以 `*` 開頭（`Bash(*git push*)`）；`allow` 的 `Bash` 模式也以 `*` 開頭（`Bash(*git status*)`；機制以 `git add` 實測） |
| RTK 過濾 `herdr` 輸出 | 早先記錄：`herdr agent read` 經 RTK 改寫後畫面殘缺、接 `jq` 報 parse error。`agent read` 本來就印純文字、不是 JSON，接 `jq` 必報 parse error，與 RTK 無關（實測）。RTK 0.43.0 實測未重現：hook 不改寫 `herdr`，`herdr agent list`／`herdr agent get <名>` 接 `jq` 與 `rtk proxy` 版輸出相同 | 先跑 `rtk rewrite 'herdr agent list'`：有輸出（hook 會改寫）時，agent 直接在 Bash 工具裡下的 `herdr` 一律寫 `rtk proxy herdr …`；沒輸出就照寫。腳本（`up.sh`、`down.sh`）內部呼叫不經 hook，不受影響（實測） |

## 來源

- [Herdr AI 一人公司](https://xiangyugongzuoliu.com/41-herdr-ai-company/) — 知識庫分層、五段式手冊、任務卡與一句話交接、上崗流程、各 harness 權限參數。
- [Herdr agent guide](https://herdr.dev/agent-guide.md) — Herdr 命令的權威來源；與本文件衝突時以它為準。
- 一個實際運作中的資料分析團隊（gm／analyst／reviewer＋四個臨時角色）的 `team/` 設定：冪等 `up.sh`／`down.sh`／`restart.sh`、`check.py` 結構檢查、三閘門、reviewer 越界檢查、盲審凍結流程、worklog 提案迴圈。
