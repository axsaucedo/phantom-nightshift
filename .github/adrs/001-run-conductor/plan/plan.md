# Plan

Five phases on branches of their own, merged one by one. `docs/contract.md` says what the program does from outside; builders and holdout writers both work from it. At most two workers at once: one that builds, one that writes holdouts.

| Phase | What works at the end | Verified by |
|---|---|---|
| 1. The rule first | `make setup, test, lint, count`; the test bench with a ph daemon of its own and stand-in agents; in `holdout/approval` the checks that nothing unapproved starts, by a separate worker, all failing because there is no program | the bench runs a stand-in in its own ph; each holdout is shown to fail for the right reason |
| 2. The list | `add`, `rm`, `approve`, `set`, `status`, the log, and `rules.py` | `rules.py` against `make -k -jN` on random lists; the commands driven from outside; torn and broken logs |
| 3. The night | `run`, `start`, the wrapper, checks, tries, questions, `hold`, `stop`, `go`, the plan's limit | random lists through the real program and a real ph against make; the process list sampled; kills of engine, wrapper, check and ph at random moments and in each gap between two steps, `stop` in the same gaps with and without an engine, marks against make; the approval holdouts pass |
| 4. The view | the screen in the look of `docs/look.md`, `report`, low work, asking for the owner through ph | `ph read` against `ph ls` and the log; the report against the marks; the exact colours in the bytes that are written, and none in plain output |
| 5. The outside view | holdouts for the other intents by the separate worker, what they find is fixed, README, `REPORT.md` | every version 1 intent has a passing check; a night of an hour with stand-ins and kills |

The holdouts of a phase are written before its builder starts, by the worker who wrote the first ones, from the intents and the contract, without reading the code. Open questions go back into the contract first. Phase 2 had begun when this rule came, so only its approval holdouts were first; those for its commands follow at once. Another run lost time by writing them side by side.

Each phase begins with the real event: phase 3 with a real SIGKILL of ph, wrapper and engine, a pane closed by `ph close`, a check that is a real failing `make`, and `conductor start` run by a real `ph auto`; phase 4 with a night that really ran.

## Rules for the checks

- Each check says in its first line which intent it covers and its source of truth: `make`, `ph`, `processes`, `exit status`, `spec` or `own rule`. `make test` prints the count of each.
- Exact order is judged by make only with one at a time. All other order is marked as our own rule.
- Runs of make take `MAKEFLAGS`, `MFLAGS`, `MAKELEVEL` and `MAKEFILES` out.
- One ph daemon for a whole test run, except where ph is what is killed. Two jobs at most at once, except where the limit itself is tested with jobs that only sleep. Whole runs through the real program: about 20 random lists. The thousands go to `rules.py`.
- Waits are for a condition with a generous limit, never a short sleep.
- No real agent can be found: the environment is built from nothing, as in the spikes.

## Steer triggers

A check of phase 3 that shows a piece begun twice or begun unapproved stops the phase. A reference that turns out wrong goes back to research. Anything that needs a second engine, a database or a package goes back to the ADRs.
