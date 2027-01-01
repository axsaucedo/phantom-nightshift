# Engine

Scope: `conductor/log.py`, `conductor/pieces.py`, `conductor/rules.py`, `conductor/engine.py`, `conductor/wrapper.py`, `conductor/ph.py`, `conductor/cli.py`, `bin/conductor`

This area decides what starts and writes down how it ended. It has to hold through a night in which nobody watches: any of its processes can be killed at any moment, and afterwards nothing may be lost, done twice, or started that nobody approved. `docs/contract.md` has the exact rules, and this file has why the parts are cut this way.

## The log is the truth

Every decision is one line of JSON in `log.jsonl`: a piece added or removed, an approval, a setting, a start, an end, hold, stop and go. The state is what `replay` in `conductor/log.py` gives when it reads the file from the top. Every writer goes through `change`, which takes one lock, reads to the end, appends and syncs. A last line without its end is a write that never finished and is ignored. Any other line that cannot be read means that the list is broken: nothing starts, and `status` names the line.

Why: one file that is only added to can be read after any crash, by a person too, and needs no database.

## An approval names the exact text

An approval is a line with the SHA-256 of each piece as it was shown, from `digest` in `conductor/pieces.py`. The hash covers every field. A piece may start only if an approval after its last change names exactly its hash, so a piece that changes is proposed again. The engine starts what is in the log and reads no other file for it. A brief from a file is copied in when the piece is added.

Why: the rule that nothing unapproved starts can do the most harm when it fails, and a hash leaves no room for "almost the same piece".

## Only a person approves

`approve`, `set` and `go` go through `person` in `conductor/cli.py`: stdin and stdout must be a terminal and `CONDUCTOR_PIECE` must not be set, which the wrapper sets for all that it runs. `approve` shows every field with control characters as escapes, throws away what was typed before its question, and wants the word `yes`. Agents may add, remove, read, hold and stop.

Why: `set` and `go` can loosen a limit, so they are held like an approval. This keeps out mistakes and eager agents. It does not keep out an attacker, since an agent runs with the rights of its user and could write a line into the log by hand.

## What may start is one function that touches nothing

`look` in `conductor/rules.py` takes the list, the facts and the time and says the state of each piece and which may begin. It reads no file, no clock and no process.

Why: so the checks can call it with made-up lists and compare its order with what GNU make does with the same jobs.

## One engine for each folder of data

`run` in `conductor/engine.py` holds a lock in the folder, and about once a second `look` reads what is new in the log, the files of the attempts and `ph ls`. Its memory is the log and these files and nothing else, so an engine that was killed is followed by one that reads where things stand. Deciding and starting are one step under the log's lock: read to the end, ask the rules, make the folder of the attempt, append the start, and only then open the pane.

Why: the folder comes before the line, so `conductor stop` finds every attempt that was ever started, also when the list is broken. The line comes before the pane, so a crash between them leaves an attempt that is seen as never started and not one that runs unknown.

## A wrapper in each pane runs one job once

An attempt is a folder under `runs/` with up to two jobs, the agent and the check. The pane runs `conductor/wrapper.py` on the job's folder. It takes the lock `wrapper`, and ends at once if it cannot have it or if `started`, `exit`, `over` or the attempt's `stop` is there. It runs the program in a process group of its own, writes the group to `started` before the program begins, and writes `exit` by rename when it has ended. A second lock, `alive`, is held by the program and its children. Who wants to end a job writes its file first and asks for the lock after it. `stop` also closes the pane of a job whose wrapper has not begun, if the command of that pane ends in the job's folder, and waits for its process.

Why: whoever starts a job a second time, ph after a restart included, finds the files and does nothing. Two locks tell a dead wrapper with a living agent from a living wrapper. After any crash the files are read in one order: lock held, it runs; `exit`, it ended; `started`, it was cut off; else it never started. A wrapper that has not begun holds no lock, so only ph's list of panes shows that a slow python3 is still on its way.

## Only the check makes a piece pass

An agent's `done` in ph, its end or its time limit only tell the engine to look. It ends the agent's group and then runs the check in a pane of its own, with nothing on its stdin. Exit 0 passes the piece. A failed check gives a new agent one more try with the end of the check's output after the brief, see `brief` in `conductor/engine.py`. A job that was cut off does not count as a try.

Why: what an agent says about its own work is the thing the program exists to not believe. A new agent for the second try is one way to start work in place of two, and safe against a crash, at the cost of the first agent's memory.

## ph is the hands and the clock

All calls of ph go through `conductor/ph.py`, each with a time limit. The engine opens panes with `--no-focus`, so that ph does not move the focus of the person. It sets `PH_PANE` to a word that is no pane: it has left the pane that it was started in, and ph refuses one that still names it. The wrapper's command always has `--session-id`, so that after a restart ph runs the wrapper again and does not type a resume command into a shell. If ph does not answer, nothing starts. The conductor has no clock of its own: `ph auto` runs `conductor start` at a set time or after a reboot.

Why: ph already owns panes, states and schedules, and `FORBIDDEN.md` keeps other schedulers out so that this part stays small.

## Time limits count seconds that the Mac is awake

The wrapper counts the time of an agent and of a check itself, with the clock that stands still in sleep, and writes the seconds into its lock, where the engine reads them. See `born` in `main` of `conductor/wrapper.py`.

Why: else a healthy agent is ended after a lid was closed, and a try is lost.

## Agents are off until a person turns them on

The setting `agents` is `off` in a new list, and `starts` limits the starts of agents in any 24 hours. The arguments of an agent are passed on as they are written and are shown before approval. The conductor never adds or changes one, and never merges or pushes.

Why: the first night with real agents should be a decision, and a loop that starts agents without end should stop by itself.

## What this design does not follow

A process that has left the agent's group is not followed and may run on beside the check. The hash does not cover files that a check calls, such as a Makefile in the folder, because the work itself may change them.
