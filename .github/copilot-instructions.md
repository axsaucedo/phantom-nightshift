# Working in the conductor

A program in a pane of phactory (`ph`) that holds a list of approved work for coding agents and starts the next piece only after it has run the check of the one before. `conductor/` is the program, `bin/conductor` starts it, `tests/` and `holdout/` are the checks, `docs/walkthrough/` has the playground's lists and the script that draws the pictures and the film.

- **Keep it simple.** The simplest thing that works: no frameworks, no abstractions for a future nobody asked for. Fewer files and fewer lines win.
- **The contract decides.** `docs/contract.md` says what the program does, seen from outside. The checks are written against it and not against the code. Change it first when the behaviour changes.
- **One log, one engine, one wrapper.** Every decision is a line in `log.jsonl`, one engine reads it, and a wrapper in each pane writes down how its job ended. Nothing starts that a person has not approved by its exact text.
- **Checks come before features.** A feature arrives with checks that fail before it and pass after. A check drives the real program from outside and looks at what it does across several steps. The first checks of a feature have the real event in them: a real kill, a real `ph close`, a real failing command.
- **Say where each expected answer comes from.** The first line of a check names its source: `make`, `ph`, `processes`, `exit status`, `spec` or `own rule`. Prefer the first five. The runner counts them.
- **Never weaken, skip or delete a check to make it pass.** If you think one is wrong, say so in the commit or the pull request and leave it.
- **Holdouts.** `holdout/` holds checks that were written from the contract by somebody who did not build the feature. Who builds one does not read or edit them, and runs `make own`.
- **Dependencies.** `FORBIDDEN.md` lists what may not be used: nothing outside Python's standard library, and no scheduler of others in the product. `make lint` enforces it.
- **No real agent and no ph but our own in a check.** Checks use the stand-ins of `tests/standin.py` and a ph daemon of their own under `~/.ph-conductor-*`, which the bench starts and removes. They never touch the ph that you work in.
- **Stop only what you started,** by its process id. Never `pkill` or `killall` by a pattern. Never change directory in a script that others share.
- **A slow machine.** A timeout in a check under load is suspect before it is a failure. `check_motion` measures steps of 200 ms and fails at low priority.
- **The look.** Everything drawn for a person follows `docs/look.md`. Output to a pipe and `--json` have no colour and no escape.
- **Commits.** Small, one logical change each, with a conventional subject and a body that says why and how it was verified.
- **Writing.** Short plain sentences, present tense, straight quotes, no hard-wrapped Markdown. Code comments say why, not what.

## Architecture

- `adrs/` is the current architecture and the single source of truth. Read `adrs/README.md` first.
- A change that alters a decision updates its file in `adrs/` in the same pull request, and the description names the file and decision.
- If `adrs/` disagrees with the code, the code wins: fix the file in the same change.
- `.github/adrs/001-run-conductor/` is the design record of version 1. Leave it as it was written.

## Commands

`make` alone lists the targets. You need macOS, Python 3.11 or newer and `ph` on the `PATH`.

| | |
|---|---|
| `make setup` | looks whether all is there, installs nothing |
| `make lint` | forbidden dependencies, dashes and quotes, files that do not compile |
| `make own` | the checks of `tests/`, or some: `make own T="rules screen"` |
| `make holdout` | the checks of `holdout/`, or some: `make holdout T="night/"` |
| `make test` | both |
| `make night` | an hour with stand-ins and kills. `make night T="14 6"` is a minute |
| `make run`, `make look`, `make try` | the screen, the screen over a made-up list, and the playground of `WALKTHROUGH.md` |
| `make clean` | ends the playground and removes what the targets left in the clone |
| `python3 docs/walkthrough/render.py` | draws the pictures and the film again, from the real program |

Run `make lint` and the checks of what you touched before a commit, and `make test` after a change to `conductor/`.

## Agent instruction files

`.github/copilot-instructions.md` is the one real file. `CLAUDE.md` and `AGENTS.md` at the root are symlinks to it. Only ever edit the real file. There are no path-scoped files.
