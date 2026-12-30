.DEFAULT_GOAL := help
.PHONY: help setup run try look test test-all own holdout night lint count clean install start serve tests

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

# test-all is every check of tests/ and holdout/, each file a part, JOBS at a time and each with a ph daemon of its own. With them go the two
# scripts that show that the judges of the holdouts can say no. The two files that measure steps of the screen come last and alone, and then a
# night of 14 pieces with kills: NIGHT= makes it the one of an hour. What a part printed is in tmp/all/PART.log. Not in it:
# - the planted faults, holdout/run.py --fault, --night-fault and holdout/view/try.py: they judge the checks and not the program
# - make look, make try and docs/walkthrough/render.py, which show or draw
JOBS ?= 4
NIGHT ?= 14 6
# The real program, looked up once: python3 can be a script that looks for its version at each start.
PY = $(shell python3 -c 'import sys; print(sys.executable)')
ALONE := tests-check_screen holdout-view-check_look night
FILES := $(patsubst tests/%.py,tests-%,$(wildcard tests/check_*.py)) $(subst /,-,$(patsubst %.py,%,$(wildcard holdout/*/check_*.py)))
BESIDE := $(filter-out $(ALONE),$(FILES)) judges-night judges-view
# How many there are, asked apart from the runs.
THERE = $$(( $$($(PY) -B -c 'import sys; sys.path.insert(0, "tests"); import run; print(len(list(run.checks([], ["tests"]))))') + $$($(PY) -B holdout/run.py -l | grep -c '^check_') ))

test-all: ## every check there is, a small night too, and how many passed: before a merge
	@for tool in ph make git; do command -v $$tool > /dev/null || { echo "make test-all needs $$tool, which is not on this machine"; exit 1; }; done
	@$(MAKE) --no-print-directory all-run PY="$(PY)"

all-run:
	@mkdir -p tmp/all && for p in $(BESIDE) $(ALONE); do echo none > tmp/all/$$p.code; : > tmp/all/$$p.log; done
	@$(MAKE) --no-print-directory -k -j $(JOBS) $(BESIDE:%=all-%) || true
	@$(MAKE) --no-print-directory -k -j 1 $(ALONE:%=all-%) || true
	@cat $(patsubst %,tmp/all/%.log,$(BESIDE) $(ALONE)) | awk -v all=$(THERE) -v bad="$$(cat $(patsubst %,tmp/all/%.code,$(BESIDE) $(ALONE)) | grep -vcx 0)" ' \
	  /^[0-9]+ passed, [0-9]+ failed$$/ { ok += $$1; red += $$3 } \
	  /^[0-9]+ checks, [0-9]+ failed, / { ok += $$1 - $$3; red += $$3 } \
	  END { none = all - ok - red; printf "test-all: %d of %d checks passed, %d failed, %d did not run, %d of $(words $(BESIDE) $(ALONE)) parts are red\n", ok, all, red, none, bad; \
	    exit bad != 0 || none != 0 || !all }'

all-tests-%: RUN = tests/run.py --own $(@:all-tests-%=%).
all-holdout-%: RUN = holdout/run.py $(subst -check_,/check_,$(@:all-holdout-%=%)).py
all-judges-%: RUN = $(if $(filter %night,$@),holdout/night/prove.py,holdout/view/selftest.py)
all-night: RUN = tests/hour.py $(NIGHT)
all-%:
	@begun=$$(date +%s); $(PY) $(RUN) > tmp/all/$*.log 2>&1; code=$$?; echo $$code > tmp/all/$*.code; echo "$*: exit code $$code, $$(($$(date +%s) - begun)) s"; \
	[ $$code = 0 ] || { grep -A4 -E '^(FAIL|--- |WRONG|Traceback)|WRONG' tmp/all/$*.log | head -40; false; }

# ruff reads the checks and docs/. Not holdout/, which somebody else writes, and not yet conductor/, which has 1 unused import.
lint: ## forbidden dependencies, dashes and quotes, unused names, files that do not compile
	@command -v ruff > /dev/null || { echo "make lint needs ruff, which reads the Python"; exit 1; }
	@ruff check --quiet --isolated --no-cache --select F,E9 tests docs
	@python3 tests/lint.py

count: ## commits and lines of the product, its checks and the records
	@python3 tests/count.py

clean: ## end the playground and remove what make look, make try and Python left in the clone
	@test ! -e tmp/try || python3 tests/playground.py end
	@rm -rf tmp/look tmp/shot.svg
	@find . -name __pycache__ -prune -exec rm -rf {} +
