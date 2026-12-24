# Proposed research

Written 2026-12-24 by the orchestrator. The research page (the research page) is the desk research. This says which of its claims the build would rest on, and the spike that checks each.

## The question

What is the simplest program that keeps an approved list of work going through the night in ph, starts nothing that was not approved, and starts nothing twice, whatever is killed?

## What exists already

- `make -k -jN` is most of a night queue. It cannot ask, wait for an answer, survive its own death, or tell approved from proposed.
- `ph auto` starts one thing at a set time and is installed now (the research page says it was not). It has no order, no limits across runs and no check. We use it as the clock and do not rebuild it.
- pueue is not installed, and nothing here installs it. We read its tests as a list of cases if we need one.

## Shape to test

The spikes test this shape and not a neutral list of options, because each part is the smallest we can think of.

- One append-only log file is the whole truth: pieces, approvals, starts, ends. The state is what you get by reading it from the top.
- An approval names the hash of the piece as it was shown. A changed piece is not approved.
- The engine is a process of its own without a terminal. The screen is a second program that only reads and writes the log.
- Every agent and every check runs in a pane, under a small wrapper that holds a file lock while it lives and writes the exit status when it ends. After any crash the lock and the exit file say what is true.

## Spikes

| Spike | Hypothesis | What would change the design |
|---|---|---|
| `make-reference` | The installed GNU Make 3.81 is right about which jobs run, fail and are left out, about never exceeding N, and about order with one job at a time, in the cases we use | It is wrong or unclear in a case we need: that case is judged another way |
| `ph-hands` | In a daemon of our own, a wrapper started with `ph new` keeps its name, its state is seen in `ph ls --json`, and after a kill or a restart of ph the lock and exit file tell finished, cut off and never started apart. A pane whose command has `--session-id X` comes back as `--resume X`. A detached engine started by `ph auto` outlives the run that started it | Work is lost or runs twice in a way the lock cannot see |
| `screen` | A `curses` program in a pane can be read back row by row, resized, can say it needs the owner with `ESC ] 7501`, and can bring another pane to the front | The text read back is not what was drawn |

Each spike is the smallest script that can answer, kept under `research/spikes/<name>/` with a `README.md` that says what was run and what came out. No spike starts a real agent or talks to the owner's daemon.

## Done when

`round-1-findings.md` says for each hypothesis whether it held, and the reference has a list of the cases where it may be used and where it may not.
