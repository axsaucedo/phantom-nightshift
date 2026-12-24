# What the conductor does, seen from outside

The checks are written against this page and not against the code. When the two differ, one of them has a bug.

## The program

`bin/conductor` is started by its path. It needs Python 3.11 and ph. Its data is in `CONDUCTOR_DIR`, else `~/.conductor`, with mode 0700. It finds ph at `PH_SOCK`, else `~/.ph/ph.sock`, and calls `ph` from the `PATH`. `CONDUCTOR_TICK` is the time between two looks in seconds, else 1. A command that fails exits with 1 and says why in one line on stderr. A wrong use exits with 2.

| Command | What it does | Who |
|---|---|---|
| `conductor` | the screen | a person |
| `add ID [options]` | puts one piece at the end of the list | anyone |
| `add FILE.toml`, `add FILE.json`, `add -` | puts many, all or none. `-` is JSON on stdin. The file has a list `piece` | anyone |
| `rm ID...` | takes pieces out, unless they run | anyone |
| `approve [ID...]` | shows the proposed pieces (all, or those named) and wants `yes` | a person at a terminal |
| `set KEY=VALUE...` | changes settings. Without arguments it prints them | a person at a terminal; printing: anyone |
| `start` | starts the engine without a terminal and returns when it is up. If one runs already it says so and exits with 0 | anyone |
| `run` | the engine in the foreground, until SIGTERM or SIGINT. The pieces that run go on in their panes | anyone |
| `hold` | what runs finishes, nothing more starts | anyone |
| `stop` | ends everything that runs, now, and starts nothing more. It returns when nothing runs, or fails after 30 s. It works without an engine too | anyone |
| `go` | after hold or stop: start again | a person at a terminal |
| `status [--json]` | the list and what each piece waits for | anyone |
| `report [--since 12h] [--json]` | what ran, how it ended, and when nothing ran. Without `--since`: from the last approval | anyone |

"A person at a terminal" means that stdin and stdout are a terminal and `CONDUCTOR_PIECE` is not set. The wrapper sets it for all that it runs. Otherwise the command exits with 1 and writes nothing.

## A piece

| Key | Option | Meaning |
|---|---|---|
| `id` | first argument | small letters, digits and `-`, a letter first, 40 at most, not like `p7` |
| `folder` | `-c DIR` | where it runs, made absolute, must exist. Default: here |
| `agent` | `--agent` | `claude`, `codex` or `copilot`. Without it there is only a check, for a long test for example |
| `model` | `--model` | full name, needed with an agent. A name without a digit is refused |
| `args` | `--args "..."` | more arguments for the agent, as a list in a file |
| `brief` | `--brief TEXT`, `--brief-file FILE` | what the agent is asked, needed with an agent |
| `check` | `--check CMD` | a line for `/bin/sh -c`, run in the folder. A piece without one is refused |
| `after` | `--after A,B` | waits until these have passed. Each must be in the list already, or stand earlier in the same file |
| `project` | `--project NAME` | for the limit. Default: the name of the main folder of the git repository, else of the folder |
| `filler` | `--filler` | starts only when no other approved piece can start |
| `timeout` | `--timeout 2h` | for the agent and for the check, each. In a file a number of seconds or the same words. Default 2h |

An unknown key is refused. Adding an id again replaces the piece, at the end of the list and not approved, unless it runs. An `after` on a piece that is taken out later waits for it.

The agent is started as `NAME --model MODEL ARGS... BRIEF`, found on the `PATH` that ph's panes have. The check gets the same environment.

## What may start

In the order of the list, a piece starts when all of this holds: it is approved as it stands; the mode is go; no pause is on; the agents are on, if it has one; all it waits for has passed; no other piece runs in the same folder; the limits `all` and `project` leave room; and the limit on starts is not reached. A piece that cannot start does not hold back the ones after it. Fillers come last.

A piece that asks something does not count for the limits, but no more than one above each limit ever run, those that ask included.

The check runs when the agent is done, has ended, or is over its time. The time in which it asks does not count. The agent has ended before its check begins. Exit 0 passes the piece. Else it is tried again as a new attempt, with the end of the check's output after the brief, until `tries` are used; then it has failed. A piece without an agent is not tried again by itself. What waits for a failed piece is left out, and all else goes on.

An agent that is cut off, because ph or its wrapper died, is judged by its check too. If that fails, it begins again, and this does not count as a try, at most three times. A check that was cut off runs again. `stop` ends a piece, and after `go` it begins again from its start, still approved, without a try counted.

If an agent asks, fails or ends and its message or last screen says that the plan's limit is reached (`hit your ... limit`, `limit reached`), its attempt does not count, nothing starts for an hour, or until the time it names, and the status says so.

## Settings

| Key | Default | Meaning |
|---|---|---|
| `all` | 3 | how many run at once |
| `project` | 1 | how many of one project |
| `tries` | 2 | how often an agent may try a piece |
| `starts` | 40 | most starts of agents in any 24 hours |
| `low` | 3 | fewer approved pieces left than this is low |
| `agents` | off | whether pieces with an agent may start at all |

## `status --json`

```json
{"engine": {"running": true, "pid": 1, "mode": "go", "paused_until": null, "problem": ""},
 "settings": {"all": 3, "project": 1, "tries": 2, "starts": 40, "low": 3, "agents": "off"},
 "left": 4, "low": false,
 "pieces": [{"id": "a", "state": "asking", "why": "permission: Bash: make", "approved": true, "pane": "a-1",
             "attempt": 1, "started": 1790000000.0, "ended": null,
             "project": "x", "folder": "/x", "agent": "claude", "model": "m-1", "args": [], "brief": "...", "check": "make test",
             "after": [], "filler": false, "timeout": 7200}]}
```

`mode` is `go`, `hold` or `stop`. `problem` says why nothing can start, for example a broken log or no answer from ph. `left` is how many approved pieces have not started and are not left out. The pieces are in the order of the list. `why` says why a piece waits, what it asks or how it failed, and is empty only for one that runs or has passed.

| State | Means |
|---|---|
| `proposed` | not approved as it stands |
| `waiting` | approved, not started, or waiting for its next try |
| `running`, `asking`, `checking` | the agent works; it asks something; the check runs |
| `passed`, `failed` | as the check said |
| `left-out` | something it waits for has failed or is left out |

## `report --json`

```json
{"since": 1790000000.0, "until": 1790030000.0, "busy": 20000.0, "idle_with_work": 9000.0, "idle_empty": 1000.0,
 "runs": [{"id": "a", "attempt": 1, "start": 1790000000.0, "end": 1790000100.0, "result": "passed", "why": ""}]}
```

The three numbers are seconds and add up to the whole time. `idle_with_work` is time in which nothing ran although an approved piece was left, `idle_empty` in which none was. `result` is `passed`, `failed` (the check said no), `cut-off`, `stopped` or `limit`, and null while it runs.

## Files

`log.jsonl` is the truth. Each line has `t`, the time, and `op`: `add` (`piece`), `rm` (`id`), `approve` (`pieces`: id to hash), `set`, `mode`, `start` (`id`, `attempt`, `hash`), `end` (`id`, `attempt`, `result`, `why`) or `pause` (`until`). The hash is the SHA-256 of the piece as JSON with sorted keys and no spaces, UTF-8 not escaped. A last line without a newline does not count. Any other line that is not one of these is a broken list: nothing starts, `problem` says so, and `add`, `approve`, `set` and `go` refuse. `stop` and `hold` still work.

`runs/ID/ATTEMPT/agent/` and `.../check/` have the files of each job, among them `output`, the last screen of the agent or all output of the check. The panes are called `ID-ATTEMPT` and `ID-ATTEMPT-check`. An attempt number is never used twice for an id, also when the piece is added again. A pane is closed when its job is over.

## The screen

The first row says the mode, how many run and how much is left. Each piece has a row with its state, id and why, in the order: asks, failed, runs, next, the rest. `j`, `k` and the arrows move. Enter goes to the pane of a piece, or shows its output if it has none. `a` approves, `h` holds, `S` stops, `g` goes on, each after a `y`. `q` leaves and changes nothing. While a piece asks or approved work is low, the pane of the screen is `blocked` in ph with a message that says which, and else it is `none`.
