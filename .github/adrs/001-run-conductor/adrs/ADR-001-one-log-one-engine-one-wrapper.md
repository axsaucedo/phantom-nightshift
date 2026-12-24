# ADR-001: One log, one engine, one wrapper

Status: proposed

## The log is the truth

Everything that is decided is a line of JSON in `log.jsonl`: a piece added or removed, an approval, a setting, a start, an end, hold, stop and go. The state is what you get by reading it from the top. Every writer takes one lock, appends one line and syncs it. A last line without its end is a write that never finished: it is ignored, and cut off before the next append. Any other line that cannot be read means the list is broken: the engine then starts nothing and says so.

## The engine

A process of its own without a terminal, one for each folder of data, held by a lock. About once a second it reads what is new in the log, looks at the attempts and at `ph ls`, and starts what may start. What may start is one function of the list and the facts, `rules.py`, that touches nothing, so make can judge it. While approved work is left it keeps the Mac awake with `caffeinate -i -w`. If ph does not answer, it starts nothing and tries again.

ph owns the clock. To begin at a set time, or to come back after a reboot, `ph auto` runs `conductor start`.

## The wrapper

An attempt is a folder with up to two jobs in it, the agent and the check. The engine writes the start to the log, then opens a pane that runs the wrapper on the job's folder.

- The wrapper takes the lock of the job. If it cannot have it, or `started` or `exit` is there, it ends at once. So a job runs at most once, whoever starts it.
- It writes `started`, runs the program, passes a hangup on, ends the program and all it started when it finds a file `stop`, and writes `exit` by rename.
- Its command always has `--session-id`, because ph then runs the wrapper again after a restart and does not type a resume command into a shell.

After any crash the files are read in this order: `exit`, it ended; lock held, it runs; `started`, it was cut off; else it never started, and the same pane command may be given again.

## Done

An agent's `done` in `ph ls`, its end, or its time limit only tell the engine to look. It ends the agent and then runs the check in a pane of its own. The exit status of the check is the only thing that makes a piece pass. A check that was cut off runs again. An agent that was cut off is judged by the check too, and if that fails it is begun again as a new attempt, which does not count as a try, at most three times.

## Limits of this design

A leftover process of an agent can hold the lock after its wrapper is killed. Then the piece looks as if it runs until its time limit ends it.
