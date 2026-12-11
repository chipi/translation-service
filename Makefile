# translation-service: Makefile
#
#   make help                  every target
#   make ci                    what CI runs: lint, format check, tests, strict docs build
#   make docs-serve            the docs site at http://127.0.0.1:8765
#
# Every target ends with an unambiguous exit; unattended: `make <target>; echo "MAKE_EXIT=$?"`.

SHELL         := /usr/bin/env bash
.SHELLFLAGS   := -eu -o pipefail -c
.DEFAULT_GOAL := help

UV            ?= uv
DOCS_PORT     ?= 8765
DOCS_BIND     ?= 127.0.0.1
BAKEOFF_DATA  ?= $(abspath ../translation-bakeoff)
GATEWAY_ENV   ?= $(HOME)/.config/translation-service/gateway.env

.PHONY: help
help: ## Show this help
	@awk 'BEGIN {FS = ":.*##"; printf "Targets:\n"} /^[a-zA-Z0-9_.-]+:.*##/ {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# ---- Develop ------------------------------------------------------------------

.PHONY: install
install: ## Install the service, dev and docs dependencies into .venv
	$(UV) sync --frozen --group docs

.PHONY: format
format: ## Apply ruff format and fixes
	$(UV) run ruff format .
	$(UV) run ruff check --fix .

.PHONY: lint
lint: ## Ruff lint and format check
	$(UV) run ruff check .
	$(UV) run ruff format --check .

.PHONY: test
test: ## Unit tests (no network)
	$(UV) run pytest -q

.PHONY: run
run: ## Run the service locally on :8090 against the gateway in GATEWAY_ENV
	set -a; . $(GATEWAY_ENV); set +a; GATEWAY_BASE=$${GATEWAY_BASE:-https://litellm.tail6d0ed4.ts.net/v1} \
	  $(UV) run uvicorn translation_service.app:app --host 127.0.0.1 --port 8090

# ---- Live checks (real gateway, $0 on the DGX) --------------------------------

.PHONY: live-check
live-check: ## Translate the sample document into de, ja, sr through the real gateway
	set -a; . $(GATEWAY_ENV); set +a; $(UV) run python scripts/live_check.py tests/data/sample.md en de ja sr

.PHONY: glossary-check
glossary-check: ## Eight glossary sentences through the real engine and editor
	set -a; . $(GATEWAY_ENV); set +a; $(UV) run python scripts/glossary_check.py

# ---- Composite gates ----------------------------------------------------------

.PHONY: ci
ci: lint test docs-build ## Everything CI runs
	@echo "ci PASS"

# ---- Docs site (MkDocs Material) ----------------------------------------------

.PHONY: docs-build
docs-build: ## Build the docs site into ./site (strict: fails on broken links)
	$(UV) run --group docs mkdocs build --strict --clean
	@echo "docs built -> ./site"

.PHONY: docs-serve
docs-serve: ## Serve the docs site with live reload
	$(UV) run --group docs mkdocs serve --dev-addr $(DOCS_BIND):$(DOCS_PORT)

.PHONY: docs-clean
docs-clean: ## Remove the built site
	rm -rf site/

# ---- Deploy (on the homelab mini) ---------------------------------------------

.PHONY: deploy
deploy: ## On the mini: pull, rebuild and restart the service, then check health
	git pull --ff-only
	docker compose up -d --build
	sleep 5; curl -fsS https://translate.tail6d0ed4.ts.net/health; echo

# ---- The bake-off (code here, data in the private chipi/translation-bakeoff) ---

.PHONY: bakeoff-link
bakeoff-link: ## Link the private data checkout (BAKEOFF_DATA) into bakeoff/, and the adapter into it
	test -d $(BAKEOFF_DATA)/data || { echo "no data checkout at $(BAKEOFF_DATA)"; exit 1; }
	ln -sfn $(BAKEOFF_DATA)/data bakeoff/data
	ln -sfn $(abspath bakeoff/adapter.py) $(BAKEOFF_DATA)/adapter.py
	@echo "linked: bakeoff/data -> $(BAKEOFF_DATA)/data; $(BAKEOFF_DATA)/adapter.py -> bakeoff/adapter.py"

.PHONY: bakeoff-validate
bakeoff-validate: ## evh validate over the bake-off's data
	BAKEOFF_DATA=$(BAKEOFF_DATA) bakeoff/scripts/validate.sh

.PHONY: bakeoff-test
bakeoff-test: ## The bake-off adapter's unit tests (the data checkout's .venv)
	cd bakeoff && $(BAKEOFF_DATA)/.venv/bin/python -m unittest discover -s tests

# ---- Housekeeping -------------------------------------------------------------

.PHONY: clean
clean: docs-clean ## Remove build artifacts
	rm -rf .pytest_cache .ruff_cache
