# What the conductor does, seen from outside

The checks are written against this page and not against the code. When the two differ, one of them has a bug.

## The program

`bin/conductor` is started by its path. It needs macOS, Python 3.11 and ph. On another system every command says so in one line and exits with 1. Its data is in `CONDUCTOR_DIR`, else `~/.conductor`, with mode 0700. It finds ph at `PH_SOCK`, else `~/.ph/ph.sock`, and calls `ph` from the `PATH`. `CONDUCTOR_TICK` is the time between two looks in seconds, else 1. Long options also take the form `--check=CMD`, `-c` also `-cDIR`, and options may stand before or after the id. A value may begin with a dash: `--args --yolo`. A command that fails exits with 1 and says why in one line on stderr. A wrong use exits with 2: an unknown command or option, a value or an id that is missing, one word too many. What a value may not be, for example a bad id or a piece without a check, is a failure and exits with 1. A command that fails leaves the log as it was, except where this page says otherwise.

| Command | What it does | Who |
|---|---|---|
| `conductor` | the screen | a person |
| `add ID [options]` | puts one piece at the end of the list | anyone |
| `add FILE.json`, `add -` | puts many, all or none: a JSON list of pieces, `-` from stdin | anyone |
| `rm ID...` | takes pieces out, all or none. It refuses one that runs, and one that another piece waits for unless both are named | anyone |
| `approve [ID...]` | shows every field of the proposed pieces (all, or those named), control characters and those that hide or turn text as escapes, each line of a brief on a row of its own behind `| `, and any value that is wider than the terminal wrapped, each of its rows behind `| ` (80 columns if the terminal does not know its width), and wants `yes`. Any other answer, also `YES` or the end of the input, approves nothing and exits with 1. What was typed before the question does not count. It approves the hashes of what it has shown. It fails if there is nothing to approve or a named piece is approved already. A piece that changed while the question was open is not approved: the others are, it names the changed ones and exits with 1 | a person at a terminal |
| `set KEY=VALUE...` | changes settings. Without arguments it prints them | a person at a terminal; printing: anyone |
| `start` | starts the engine without a terminal and returns when it is up. If one runs already it says so and exits with 0 | anyone |
| `run` | the engine in the foreground, until SIGTERM or SIGINT. The pieces that run go on in their panes | anyone |
| `hold` | what runs finishes, nothing more starts | anyone |
| `stop` | ends everything that runs, now, and starts nothing more. It returns when nothing runs, or fails after 30 s. It works without an engine and with a broken list too: it looks in `runs/` and puts a file `stop` in every attempt that is not over, which holds for its agent and its check. It writes their ends if the list can be read. If another program holds the lock of the log, or nothing can be written, as on a full disk, it still ends what runs, and then fails | anyone |
| `go` | after hold or stop: start again | a person at a terminal |
| `status [--json]` | the list and what each piece waits for | anyone |
| `report [--since 12h] [--json]` | what ran, how it ended, and when nothing ran. Without `--since`: from the last approval | anyone |

"A person at a terminal" means that stdin and stdout are a terminal and `CONDUCTOR_PIECE` is not set, not even to an empty text. The wrapper sets it for all that it runs. Otherwise the command exits with 1 and writes nothing.

## A piece

| Key | Option | Meaning |
|---|---|---|
| `id` | first argument | small letters, digits and `-`, a letter first, 40 at most, not like `p7` |
| `folder` | `-c DIR` | where it runs, made absolute with links resolved, in the letters that the disk has, must exist. Default: here |
| `agent` | `--agent` | `claude`, `codex` or `copilot`. Without it there is only a check, for a long test for example |
| `model` | `--model` | full name, needed with an agent. A name without a digit is refused |
| `args` | `--args "..."` | more arguments for the agent, as a list in a file |
| `brief` | `--brief TEXT`, `--brief-file FILE` | what the agent is asked, needed with an agent |
| `check` | `--check CMD` | a line for `/bin/sh -c`, run in the folder. A piece without one is refused |
| `after` | `--after A,B` | waits until these have passed. It may only name pieces that stand above it in the list |
| `project` | `--project NAME` | for the limit. Default: the name of the main folder of the git repository, else of the folder |
| `filler` | `--filler` | starts only when no other approved piece can start |
| `timeout` | `--timeout 2h` | for the agent and for the check, each: `90s`, `30m`, `2h`. In a file a number of seconds. More than 0 and at most a year. Default 2h |

An unknown key is refused, and so are a `model`, `args` or a `brief` without an agent: a forgotten `--agent` would else pass by its check alone. Without an agent `agent`, `model` and `brief` are null. An id may stand in one file only once. Adding an id again replaces the piece in its place, not approved and not begun, unless it runs.

The agent is started as `NAME --model MODEL ARGS... BRIEF`, found on the `PATH` that ph's panes have. It is the foreground group of its terminal, so what is typed into the pane reaches it. A brief that begins with - is passed with a line break before it, so that the agent reads all of it as text. The wrapper gets all paths in its command, since the panes of ph do not have `CONDUCTOR_DIR`. The check gets the same environment, and nothing to read on its stdin: nobody is there at night to type.

## What may start

In the order of the list, a piece starts when all of this holds: it is approved as it stands; the mode is go; no pause is on; the agents are on, if it has one; all it waits for has passed; no other piece runs in the same folder; the limits `all` and `project` leave room; and the limit on starts is not reached, if it has an agent. A piece runs while it is `running`, `asking` or `checking`. A piece that cannot start does not hold back the ones after it. Fillers come last.

A piece that asks something does not count for the limits, but no more than one above each limit ever run, those that ask included.

The check runs when the agent is done, has ended, or is over its time. An agent is done when ph has shown `done` or `error`, or `idle` after it was seen at work in this attempt, for 2 s. The time in which it asks does not count, for an agent and for a check also not the time in which the Mac sleeps, and a jump of the clock changes nothing. The agent and all that is left of its process group have ended before its check begins. A process that has left the group is not followed. On hold a piece still gets its check, but no new attempt. A check over its time has failed. Exit 0 passes the piece. A piece whose folder is gone or may not be entered fails as any other, and the list goes on. A check that ends by a signal while its wrapper lives has said no. An agent that ends by a signal is judged by its check, and that counts as a try. Else it is tried again as a new attempt, with the end of the check's output after the brief, until `tries` are used; then it has failed. A piece without an agent is not tried again by itself. A piece that has failed stays failed, also when `tries` is raised later; add it again to have it run again. What waits for a failed piece is left out, and all else goes on.

An agent that is cut off, because ph or its wrapper died, is judged by its check too. If that fails, it begins again, and this does not count as a try, at most three times: the fourth time it has failed. A check that was cut off runs again, as `check-2` and then `check-3`. Cut off a third time, it has failed. `stop` ends a piece, and after `go` it begins again from its start, still approved, without a try counted.

The plan's limit: if an agent asks, or its check has failed, and its message or last screen says `hit your ... limit` or `limit reached`, the agent is ended, the attempt does not count as a try, at most six times for each piece (the seventh time it has failed), nothing starts for an hour, and the status says so. The pause begins in the look that sees the words, before anything else starts, and a question with these words gets no check. Words that the brief itself has, also the output of a check in a second try, do not count. A check that passes counts, whatever the screen says.

## Settings

| Key | Default | Meaning |
|---|---|---|
| `all` | 3 | how many run at once |
| `project` | 1 | how many of one project |
| `tries` | 2 | how often an agent may try a piece |
| `starts` | 40 | most starts of agents in any 24 hours |
| `low` | 3 | fewer approved pieces left than this is low |
| `agents` | off | whether pieces with an agent may start at all |

`all`, `project`, `starts` and `low` are whole numbers from 0, `tries` from 1, `agents` is `on` or `off`. A pause ends by its time and not by `go`. Of two pauses the later end holds.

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

`mode` is `go`, `hold` or `stop`. `pid` is null when no engine runs. `pane` is null unless the piece runs. `attempt`, `started` and `ended` are null until it has begun. A problem does not make `status` fail: it exits with 0. With a broken list the pieces are as they stood before the wrong line, and `mode` still follows the good mode lines after it. `problem` says why nothing can start, for example a broken log or no answer from ph. `left` is the number of pieces that are `waiting`. `low` is true only while a piece runs or waits. Without a `mode` line in the log the mode is `go`. The pieces are in the order of the list. `why` says why a piece waits, what it asks or how it failed, and is empty only for one that runs or has passed. For a piece that asks it is `KIND: MESSAGE` as ph has them. For one that waits for others or is left out it names them.

| State | Means |
|---|---|
| `proposed` | not approved as it stands, also if what it waits for has failed |
| `waiting` | approved, not started, or waiting for its next try |
| `running`, `asking`, `checking` | the agent works; it asks something; the check runs |
| `passed`, `failed` | as the check said |
| `left-out` | something it waits for has failed or is left out |

## `report --json`

```json
{"since": 1790000000.0, "until": 1790030000.0, "busy": 20000.0, "idle_with_work": 9000.0, "idle_empty": 1000.0,
 "runs": [{"id": "a", "attempt": 1, "start": 1790000000.0, "end": 1790000100.0, "result": "passed", "why": ""}]}
```

The three numbers are seconds and add up to the whole time. `idle_with_work` is time in which nothing ran although an approved piece was left, `idle_empty` in which none was. `result` is `passed`, `failed` (the check said no or was over its time), `cut-off`, `stopped` or `limit` (the plan's limit), and null while it runs. The `t` of an `end` line, and so the end of a run, is the time at which its last job ended, also if the engine was dead then and writes the line later.

## Files

`log.jsonl` is the truth, as it stands now: the engine reads it again before each start and notices any edit, also when another program replaced it or kept its size. What is in `runs/` never makes a piece approved, started or passed that the log does not have as started. No log, or an empty one, is an empty list. Each line has `t`, the time, and `op`: `add` (`piece`), `rm` (`id`), `approve` (`pieces`: id to hash), `set` (`settings`: key to value), `mode` (`mode`), `start` (`id`, `attempt`, `hash`), `end` (`id`, `attempt`, `result`, `why`) or `pause` (`until`). The hash is the SHA-256 of the piece as JSON with sorted keys and no spaces, UTF-8 not escaped. The piece in the log has all the keys of the table above, with the defaults filled in, and no other. Who writes holds an `flock` on `log.jsonl` from reading to its end until the line is synced. A last line without a newline does not count. Any other line that is not one of these is a broken list, and so is one that makes no sense where it stands: an id that is not there, an approval of another hash, a start of a piece that is not approved, runs or is over, an attempt number used before, an end without its start, a change that a command would refuse. Then nothing starts, `problem` says so, and `add`, `rm`, `approve`, `set` and `go` refuse. An empty line is wrong too, and so is an approval of an id that is not there. A log that is no file or cannot be read is a problem too. `run` goes on with a broken list, names the problem in the status, and goes on by itself once the list is right again. Until then it leaves alone what runs, opens no check and writes no line. An `approve` line for a piece that is approved already changes nothing, and one without ids is wrong. `stop` and `hold` still work.

`runs/ID/ATTEMPT/agent/` and `.../check/` have the files of each job, among them `output`, the last screen of the agent or all output of the check. The panes are called `ID-ATTEMPT` and `ID-ATTEMPT-check`. The number of a new attempt is one above the highest in the log and in `runs/ID`, so none is used twice. If the folder of an attempt is taken away while it runs, its wrapper ends the job, the attempt ends as `cut-off` without a check, and the next begins only when the first is gone. A pane is closed when its job is over. If the name is taken by a pane that does not run this job, the attempt ends as `cut-off` without a check, since the agent never began, and that pane is never touched. While a job in `runs/` lives that the log does not have as running, for example since the log was put aside, nothing starts and `problem` names it; `stop` ends it.

## The screen

It looks as `docs/look.md` says. A rounded frame fills the pane at every size of at least 50x9; below that what fits is shown. The name row is the top line of the frame or the row under it. The bottom line or the row above it names the keys. The first row has the name `conductor`, the mode, `N run` and `N left`, for example `conductor · go · 2 run · 4 left`. `N run` counts running, asking and checking. `no engine` stands there too when none runs, `paused until 03:10` while a pause is on, and a problem has a row of its own under it. These words and `low` stand behind `N left`, and what does not fit is cut. A piece that runs or has passed has no why. In that place stands how long it has run, or how long it took.

Each piece has one row: its mark, id, state and why, cut at the edge with `…` and never wrapped. The groups come in this order, each in the order of the list: asking, failed, running and checking, waiting, proposed, left-out, passed. One row is selected, the first at the start, and has `▌` in the frame's left column or the one after it. The selection stays on its piece when rows move, and stops at both ends. If its piece is taken out, another row is selected. A list that is longer than the screen scrolls with the selection. It follows a change of the list or of the size of the pane within two looks, and lives through any size, however small.

| Key | What it does |
|---|---|
| `j` `k`, down, up | move the selection |
| Enter | goes to the pane of the piece with `ph focus`. Without a pane it shows the piece in full in place of the list, with the last output of its last attempt, until `q` or Escape. Of an output over 100 KB it has the end. `j` and `k` scroll there |
| `a` | leaves the screen, runs `conductor approve ID` for the piece, and comes back. What was typed before the question does not answer it. Nothing happens on a piece that is not proposed |
| `q`, `C-c` | leaves. The engine goes on |

The other commands are for the shell. Without a terminal, or with `TERM=dumb`, `conductor` prints what `status` prints. With `NO_COLOR` the screen draws without colour.

Text that comes from a piece, an agent or a check is shown here, in `status` and in `report` with its control and turning characters as escapes.

While a piece asks, the pane of the screen is `blocked` in ph, kind `question`, with the message `ID asks: QUESTION`, and `, N more ask` behind it if there are others. It is the first of them in the list, and QUESTION is its `why`. ph drops a message with a control character or a very long one, so it is cut at 200 letters. While approved work is low it is `blocked`, kind `question`, with `N left`. Asking goes before low. Else the pane says `none`. When the screen ends it sets its state to `none`, and the terminal is as it was before. In the full view of a piece long lines are wrapped, so nothing is lost.

## `status` and `report` for a person

`status` has the same first row and a row for each piece in the order of the list. `report` has a row for each run: when it began, how long it took, id, attempt, result, why; and before them one row that says how long work ran, how long nothing ran with work left, and how long the list was empty. A run that began before `--since` stays in the list with its real start, and only its part after it counts. `--since` is a number above 0 with `s`, `m` or `h`; anything else exits with 1. With a broken list `report` exits with 1 and names the line, since no sum of it can be right. Without an approval `since` is `until`. At a terminal both have the marks and colours of `docs/look.md`. Into a pipe they have no escape and no mark, the words of the first row stand with commas between them, `conductor, go, 2 run, 4 left`, and the columns stand under each other.
