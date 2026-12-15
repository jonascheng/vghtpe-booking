.DEFAULT_GOAL := help
.PHONY: help run dry-run test lint

ENV_FLAG = $(if $(ENV_FILE),--env-file "$(ENV_FILE)",)
CAFFEINATE = $(shell command -v caffeinate 2>/dev/null)
RUN_PREFIX = $(if $(CAFFEINATE),$(CAFFEINATE) -i,)

help: ## 顯示可用指令說明
	@echo "可用指令："
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  make %-10s %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo ""
	@echo "選用參數：ENV_FILE=<路徑>（例：make dry-run ENV_FILE=.env.mom）"

dry-run: ## 僅驗證 .env／輸入與計算排程（不開瀏覽器）
	uv run vghtpe-booking --dry-run $(ENV_FLAG)

run: ## 正式啟動掛號排程（macOS 自動加 caffeinate -i 防睡眠）
	$(RUN_PREFIX) uv run vghtpe-booking $(ENV_FLAG)

test: ## 執行完整測試套件
	uv run pytest -v

lint: ## 執行 ruff 與 mypy 檢查
	uv run ruff check src tests
	uv run mypy
