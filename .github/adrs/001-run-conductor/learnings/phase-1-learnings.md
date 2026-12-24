# Phase 1 learnings

- 2026-12-24. When a program at a terminal ends, everything in its session gets a hangup at once. A child that sets its trap only after it has started can be too late. The engine must be in a session of its own before `conductor start` returns.
- 2026-12-24. A background job in a shell, `cd / && program > /dev/null &`, keeps the caller's stdout open in the subshell around it. Whoever reads that pipe then waits until the program ends. `conductor start` must close or redirect all three, or a check that reads its output runs into its limit.
- 2026-12-24. An engine need not name our folder in its command line, so `ps` alone cannot clean up after a check. `lsof +D` on the folder finds it by its open log or lock. An engine that holds nothing open there would be missed.
- 2026-12-24. All checks share one ph, so the pane `a-1` of one check would block the same name in the next. The bench ends all processes and closes all panes after each check.
- 2026-12-24. The text that comes after a brief for a second try can look like a step of the stand-in, for example `wait for it`. A brief that gets a second try must end with `exit` or `stay`.
- 2026-12-24. `git log --format=commit:` is an error and not a format: a text without `%` needs `tformat:` before it.
