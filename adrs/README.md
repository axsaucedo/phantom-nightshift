# Architecture

These files are the architecture as it is now, one per area, and the single source of truth. A change that alters a decision edits its file in the same change, and git history is the log. Where a file and the code disagree, the code wins and the file is fixed. The design record of version 1, with its research, its two numbered ADRs and its plan, is in `.github/adrs/001-run-conductor/` and stays as it was written.

| File | Covers |
|---|---|
| [engine.md](engine.md) | The list, the approval, the engine, the wrapper in each pane, and how ph is used. |
| [screen.md](screen.md) | What a person sees: the screen, `status`, `report` and the look. |
| [checks.md](checks.md) | How the program is checked: the bench, the sources of truth, the holdouts, the long night, the pictures. |

## What it is

A program in a pane of phactory (`ph`) that holds a list of work a person has approved, starts each piece in a pane of its own, and starts the next piece only after it has run the check of the one before. `docs/contract.md` says what each command does, seen from outside.

## What runs

- `bin/conductor`, a command that is started by its path. Most of its commands read or append to the list and end.
- One engine for each folder of data: a process without a terminal that `conductor start` leaves behind. It holds a lock in that folder.
- One wrapper in each pane that the engine opens, for one agent or one check.
- No server, no port, no database. The store is the folder `~/.conductor`, or where `CONDUCTOR_DIR` points: the file `log.jsonl` and the folder `runs/`.
- ph itself, which is not part of this repository: it owns the panes, says what each agent does, and has the clock.

## How to run it

`make` alone lists the targets. Nothing is installed: `make setup` only looks whether Python 3.11, ph and make are there.

| | |
|---|---|
| `make run` | the screen, over your own list |
| `make look` | the screen over a made-up list, without an engine |
| `make try` | the playground: a second ph with stand-ins for the agents |
| `make lint` | forbidden dependencies and the rules of writing |
| `make own`, `make holdout`, `make test` | the checks |
| `make night` | an hour with stand-ins and kills |
| `make clean` | ends the playground and removes what the targets left in the clone |

## Map

| Folder | Holds |
|---|---|
| `bin/` | `conductor`, which starts the program |
| `conductor/` | the program, about 1,900 lines of Python with no dependency |
| `tests/` | the bench, the stand-in, the checks of those who build, the playground and the long night |
| `holdout/` | checks written from the contract without a look at the code |
| `docs/` | the contract, the look, the walkthrough's pictures and lists, the film, and the records of version 1 |
| `.github/adrs/001-run-conductor/` | the design record of version 1 |
