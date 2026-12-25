# ADR-001: One log, one engine, one wrapper

Status: accepted

## The log is the truth

Everything that is decided is a line of JSON in `log.jsonl`: a piece added or removed, an approval, a setting, a start, an end, hold, stop and go. The state is what you get by reading it from the top. Every writer takes one lock, appends one line and syncs it. A last line without its end is a write that never finished: it is ignored, and cut off before the next append. Any other line that cannot be read means the list is broken: the engine then starts nothing and says so.

## The engine

A process of its own without a terminal, one for each folder of data, held by a lock. About once a second it reads what is new in the log, looks at the attempts and at `ph ls`, and starts what may start. What may start is one function of the list and the facts, `rules.py`, that touches nothing, so make can judge it. While approved work is left it keeps the Mac awake with `caffeinate -i -w`. It does so also while the last piece runs. If ph does not answer, it starts nothing and tries again.

Deciding and starting are one step: the engine takes the log's lock, reads to the end, asks `rules.py`, makes the folder of the attempt, appends the start and lets go. The folder comes before the line, so `conductor stop` finds every attempt that was ever started, also in a list that is broken. Only then it opens the pane. It opens the pane of a check in the same way, after a look at the mode.

ph owns the clock. To begin at a set time, or to come back after a reboot, `ph auto` runs `conductor start`.

## The wrapper

An attempt is a folder with up to two jobs in it, the agent and the check. The engine writes the start to the log, then opens a pane that runs the wrapper on the job's folder.

- The wrapper takes the lock of the job, the file `wrapper`. If it cannot have it, or `started`, `exit` or `over`, or `stop` in the attempt's folder, is there, it ends at once. So a job runs at most once, whoever starts it. It looks at these files with the lock in hand, and who wants to end a job writes its file first and asks for the lock after it, so one of the two always sees the other.
- A second lock, `alive`, is held by the program and its children and not by the wrapper alone. With one lock for both nobody could tell a wrapper from an agent that lives on without it.
- It runs the program in a process group of its own and writes that group to `started` before the program begins: until then the child waits, and it ends if the wrapper dies. It passes a hangup on. When it finds the file `stop` in the attempt's folder, or `over` in the job's, it ends the group. When the program has ended, it ends what is left of the group, saves the last screen of its pane as `output`, and writes `exit` by rename: the status, and why it ended, which is `itself`, `hangup`, `done`, `time` or `stopped`. The engine writes `over`, with `done`, `time` or `limit` in it, or `stopped` or `taken` for a job that is not to begin any more. After a hangup ph kills the wrapper within a second, so the group gets less than half a second then. If nobody writes `exit`, the job counts as cut off.
- The output of a check goes straight into its file, and the wrapper copies it to the pane. A pipe would lose it with the wrapper.
- If the wrapper is gone, `alive` is held and the group has a process, the engine or `conductor stop` kills the group.
- The wrapper always exits with 0, so ph closes its pane. Only the pane of a killed wrapper is left; the engine closes it after it has seen in ph's raw state that the pane was opened with this job.
- Its command always has `--session-id`, because ph then runs the wrapper again after a restart and does not type a resume command into a shell. ph writes `--resume` in its place then, and the wrapper ends at once when it sees that: whether a job may still begin is for the engine to say.

After any crash the files are read in this order: lock held, it runs; `exit`, it ended, cut off if by a hangup; `started`, it was cut off; else it never started. Without the attempt's folder there is nothing to read, and it does not count as new: the wrapper ends its program when its files go away, and the engine waits until ph has no pane of the attempt any more. `started` is read before the lock is asked for, or a wrapper that begins in between would look dead. The same pane command is then given again only if the mode is go, no pause is on, and the agents are on if it has one. Else the attempt ends as `stopped`. An attempt gets its end in the log only when its files say that it is over.

## Done

An agent's `done` in ph, its end, or its time limit only tell the engine to look. It ends the agent and then runs the check in a pane of its own. The exit status of the check is the only thing that makes a piece pass. A check that was cut off runs again in a new job folder, twice at most. An agent that was cut off is judged by the check too, and if that fails it is begun again as a new attempt, which does not count as a try, at most three times.

## Limits of this design

A process that has left the agent's group, such as a server that detaches itself, is not followed and may run on beside the check. ph shows `idle` in place of `done` once the owner has looked, so the engine notes in the job's folder that it saw the agent at work.
