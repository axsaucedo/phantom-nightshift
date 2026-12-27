# Proposed research

Written 2026-12-24 by the orchestrator. The research page is the desk research that came before and is not in this repository. This says which of its claims the build would rest on, and the spike that checks each.

## The question

What is the simplest program that keeps an approved list of work going through the night in ph, starts nothing that was not approved, and starts nothing twice, whatever is killed?

## What exists already

- `make -k -jN` is most of a night queue. It cannot ask, wait for an answer, survive its own death, or tell approved from proposed.
- `ph auto` starts one thing at a set time and is installed now (the research page says it was not). It has no order, no limits across runs and no check. We use it as the clock and do not rebuild it.

## Shape to test

The spikes test this shape and not a neutral list of options, because each part is the smallest we can think of.

- One append-only log file is the whole truth: pieces, approvals, starts, ends. The state is what you get by reading it from the top.
- An approval names the hash of the piece as it was shown: folder, text of the brief, agent, full model name, permissions, check command and what it waits for. A brief that comes from a file is copied into the piece. A changed piece is not approved. What the engine starts is the approved text and not a file read again. Only a person at a terminal approves, and the other commands and JSON can only propose. An agent with the owner's user rights could still forge a line in the log, and we say so.
- The engine is a process of its own without a terminal. It holds one lock, so a second one ends at once, and it keeps the Mac awake while approved work is left. The screen is a second program that only reads and writes the log.
- Every agent and every check runs in a pane, under a small wrapper that holds a file lock while it lives and writes the exit status when it ends. After any crash the lock and the exit file say what is true. The wrapper starts nothing once an exit file is there, whoever runs it.
- An agent's `done` state, its exit or its time limit tells the engine to run the check. Only the exit status of the check counts.

## Spikes

| Spike | Hypothesis | What would change the design |
|---|---|---|
| `make-reference` | The installed GNU Make 3.81 is right about which jobs run, fail and are left out, about never exceeding N, and about order with one job at a time, on random lists with failures, shared dependencies and independent branches, N = 1 to 4 | It is wrong or unclear in a case we need: that case is judged another way |
| `ph-hands` | A stand-in that prints `working`, `blocked` and `done` and stays open is seen in each state, and its pane can be closed. Killing in turn the starter (before `ph new`, and after it but before the lock), the wrapper alone, and ph, the lock and exit file tell finished, cut off and never started apart, so a new starter runs the piece exactly once and never beside its living agent. After a restart of ph nothing runs that we did not start: tried with a piece that runs, one that failed and one that was stopped, with the session id in the wrapper's command and without it. A detached process started by `ph auto` outlives the run that started it | Work is lost or runs twice in a way the lock cannot see |
| `screen` | A `curses` program in a pane can be read back row by row, resized, can say it needs the owner with `ESC ] 7501`, and can bring another pane to the front | The text read back is not what was drawn |

Each spike is the smallest script that can answer, kept under `research/spikes/<name>/` with a `README.md` that says what was run and what came out. No spike starts a real agent or talks to the owner's daemon.

Every call to ph goes through one helper. It sets `PH_SOCK` and `PH_DIR` to a folder of ours, `~/.ph-conductor-<pid>`, takes `PH_PANE` out, and refuses any other socket. Our daemon gets `PH_DEFAULT_CMD=/bin/sh`, `SHELL=/bin/sh`, a `PATH` with stand-ins and system tools only, `HOME`, `CLAUDE_CONFIG_DIR`, `CODEX_HOME` and `PH_STORES` in our folder, and `PH_AWAKE_DRY`. A restored pane is a login shell, and the owner's shell files could otherwise put a real agent back on the path.

## Not checked

- make does not judge the limit for each project, the second try, questions or fillers. The process list or our own rule does.
- How a real agent says that the plan's limit is reached. Version 1 pauses all starts on a sign that a stand-in can give, with a limit on starts for each night behind it. The real sign waits for the owner.

## Done when

`round-1-findings.md` says for each hypothesis whether it held, and the reference has a list of the cases where it may be used and where it may not.
