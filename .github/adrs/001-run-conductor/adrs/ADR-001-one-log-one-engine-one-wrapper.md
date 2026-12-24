# ADR-001: One log, one engine, one wrapper

Status: accepted

## The log is the truth

Everything that is decided is a line of JSON in `log.jsonl`: a piece added or removed, an approval, a setting, a start, an end, hold, stop and go. The state is what you get by reading it from the top. Every writer takes one lock, appends one line and syncs it. A last line without its end is a write that never finished: it is ignored, and cut off before the next append. Any other line that cannot be read means the list is broken: the engine then starts nothing and says so.

## The engine

A process of its own without a terminal, one for each folder of data, held by a lock. About once a second it reads what is new in the log, looks at the attempts and at `ph ls`, and starts what may start. What may start is one function of the list and the facts, `rules.py`, that touches nothing, so make can judge it. While approved work is left it keeps the Mac awake with `caffeinate -i -w`. It does so also while the last piece runs. If ph does not answer, it starts nothing and tries again.

Deciding and starting are one step: the engine takes the log's lock, reads to the end, asks `rules.py`, appends the start and lets go. Only then it opens the pane. It opens the pane of a check in the same way, after a look at the mode.

ph owns the clock. To begin at a set time, or to come back after a reboot, `ph auto` runs `conductor start`.

## The wrapper

An attempt is a folder with up to two jobs in it, the agent and the check. The engine writes the start to the log, then opens a pane that runs the wrapper on the job's folder.

- The wrapper takes the lock of the job. If it cannot have it, or `started` or `exit`, or `stop` in the attempt's folder, is there, it ends at once. So a job runs at most once, whoever starts it.
- It runs the program in a process group of its own and writes that group to `started`. It passes a hangup on. When it finds the file `stop` in the attempt's folder, or `over` in the job's, it ends the group. When the program has ended, it ends what is left of the group, saves the last screen of its pane as `output`, and writes `exit` by rename: the status, and why it ended, which is `itself`, `hangup`, `done`, `time` or `stopped`. The engine writes `over`, with `done` or `time` in it.
- If the wrapper is gone and the lock is still held, the engine or `conductor stop` kills the group.
- Its command always has `--session-id`, because ph then runs the wrapper again after a restart and does not type a resume command into a shell.

After any crash the files are read in this order: `exit`, it ended, cut off if by a hangup; lock held, it runs; `started`, it was cut off; else it never started. The same pane command is then given again only if the mode is go, no pause is on, and the agents are on if it has one. Else the attempt ends as `stopped`. An attempt gets its end in the log only when its files say that it is over.

## Done

An agent's `done` in ph, its end, or its time limit only tell the engine to look. It ends the agent and then runs the check in a pane of its own. The exit status of the check is the only thing that makes a piece pass. A check that was cut off runs again in a new job folder, twice at most. An agent that was cut off is judged by the check too, and if that fails it is begun again as a new attempt, which does not count as a try, at most three times.

## Limits of this design

A process that has left the agent's group, such as a server that detaches itself, is not followed and may run on beside the check. ph shows `idle` in place of `done` once the owner has looked, so the engine notes in the job's folder that it saw the agent at work.
