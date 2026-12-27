.DEFAULT_GOAL := help
.PHONY: help setup run try look test own holdout night lint count clean install start serve tests

install: setup
start serve: run
tests: test

help: ## list the targets
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

setup: ## check that python3 (3.11 or newer), ph and make are there; installs nothing
	@python3 -c 'import sys; sys.exit(sys.version_info < (3, 11) and "python3 is older than 3.11")'
	@command -v ph >/dev/null || { echo "ph is not on the PATH" >&2; exit 1; }
	@test -x /usr/bin/make || { echo "/usr/bin/make is missing" >&2; exit 1; }
	@echo "all is there"

run: ## open the screen
	@bin/conductor

try: ## open the playground: a second ph with stand-in agents; WALKTHROUGH.md leads through it
	@python3 tests/playground.py

night: ## a night of about an hour with stand-ins and kills, or a small one: make night T="14 6"
	@python3 tests/hour.py $(T)

look: ## open the screen over a made-up list with a piece in every state, in ./tmp and without an engine
	@python3 tests/shot.py --live

test: ## all checks: own and then holdout
	@$(MAKE) -k own holdout T=

own: ## the checks of tests/, or some of them: make own T="rules bench"
	@python3 tests/run.py --own $(T)

holdout: ## the checks that no builder may read, or some of them: make holdout T="night/ view/"
	@python3 holdout/run.py $(T)

lint: ## forbidden dependencies, dashes and quotes, files that do not compile
	@python3 tests/lint.py

count: ## commits and lines of the product, its checks and the records
	@python3 tests/count.py

clean: ## end the playground and remove what make look, make try and Python left in the clone
	@test ! -e tmp/try || python3 tests/playground.py end
	@rm -rf tmp/look tmp/shot.svg
	@find . -name __pycache__ -prune -exec rm -rf {} +
