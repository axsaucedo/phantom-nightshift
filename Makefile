.DEFAULT_GOAL := help
.PHONY: help setup run look test own lint count

help: ## list the targets
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

setup: ## check that python3 (3.11 or newer), ph and make are there; installs nothing
	@python3 -c 'import sys; sys.exit(sys.version_info < (3, 11) and "python3 is older than 3.11")'
	@command -v ph >/dev/null || { echo "ph is not on the PATH" >&2; exit 1; }
	@test -x /usr/bin/make || { echo "/usr/bin/make is missing" >&2; exit 1; }
	@echo "all is there"

run: ## open the screen
	@bin/conductor

look: ## open the screen over a made-up list with a piece in every state, in ./tmp and without an engine
	@python3 tests/shot.py --live

test: ## run the checks, or some: make test T="order bench"
	@python3 tests/run.py $(T)

own: ## the checks of tests/ only, without holdout/, for builders: make own T="rules"
	@python3 tests/run.py --own $(T)

lint: ## forbidden dependencies, dashes and quotes, files that do not compile
	@python3 tests/lint.py

count: ## commits and lines of the product, its checks and the records
	@python3 tests/count.py
