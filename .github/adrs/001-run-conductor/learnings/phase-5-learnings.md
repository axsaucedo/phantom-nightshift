# Phase 5 learnings

- 2026-12-25. A merge message is written after the checks, never before. One said that checks had been run which had not, and was stopped. The order is now: merge without a commit, run the checks, commit with what came out.
- 2026-12-25. A run of checks that finds nothing to run must fail. An older copy of the holdout runner said "0 checks, 0 failed" and ended with 0, and that looks like a pass to anyone who reads only the exit status.
- 2026-12-25. Two holdout branches changed the same stand-in in different ways. Git merged them without a conflict, and 12 checks failed. Checks that share a bench belong on one branch, or the bench is frozen first.
- 2026-12-25. A failure that comes back in 0 of 38 tries is not explained by that. Sampling for the one thing that the check could have seen found it in 1 of 1839 looks: the bench counted its own helper.
- 2026-12-25. The judge can be the one that is wrong. The long night called four at once a breach with a limit of three; the contract allows it beside a piece that asks. The log said so at once, and guessing at a slow process would have hidden it.
- 2026-12-25. The holdouts of the view found a real bug that 49 checks of our own could not: our bench typed its yes before the question, just like the hasty person the bug is about. A bench that does what users must not do hides the fault.
- 2026-12-25. After the fix one of our checks hung. It waited for the words of the question, and those of the question before were still on the screen. A check that waits for a text must wait for the new one.
- 2026-12-25. A fresh reviewer found eight bugs that 58 of our checks and all holdouts missed. Most were about files that go away, fill up or make no sense, and about time. The checks killed programs in every gap and never touched the files under them.
- 2026-12-25. The first check for the pause passed on the broken engine: the next look was faster than the wrapper and stopped it before it began. Only when the opened pane was held until the agent had begun did the check fail. A check that is not seen to fail proves nothing.
- 2026-12-25. The first fix for big outputs cut every file that the same function reads, also the one with the brief. The check now has a brief of 150 KB too.
- 2026-12-25. Python's monotonic clock on a Mac is `mach_absolute_time`, which stands still in sleep. The system's own CLOCK_MONOTONIC goes on in sleep. The same word means two things.
- 2026-12-25. check_random_kills failed once with a timeout under load, and it was no timeout: about 1 in 100 SIGTERMs did not end the engine. On a Mac a signal to a group of ended processes gives EPERM, and that error took the place of the exit. A suspect timeout is worth a loop of its own before it is run again.
