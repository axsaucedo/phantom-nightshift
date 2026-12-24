# Spike: ph-hands

Run on 2026-12-24 with the installed ph, Darwin 27.3, Python 3.13. Question: can ph start our pieces so that none is lost and none runs twice, whatever is killed?

**Answer: the lock holds. The rest of the proposed wrapper does not, and four small changes repair it.** In 300 kill rounds no agent ever began beside a living one. But the proposed wrapper ran a piece a second time after it was cut off, could not tell "cut off" from "not started", and left an agent alive without a pane. ph also started an agent by itself, outside of the wrapper.

## Run it
```sh
cd .github/adrs/001-run-conductor/research/spikes/ph-hands
python3 states.py          # questions 1 and 5, about 1 minute
python3 kills.py 10        # question 2, about 10 minutes; kills.py 10 "ph close" runs one case
python3 restarts.py 3      # question 3, about 5 minutes
python3 detached.py 3      # question 4, about 2 minutes
```

Each starts one daemon of its own in `~/.ph-conductor-<pid>` and removes it at the end. `ph.py` is the only way to ph. `wrapper.py` without options is the proposal; `--once --catch-hup` are the changes. The agents are `standin.py` and `claude.c`, a program whose process name is claude. No real agent was started. The load was 100 to 250 on 10 cores. The kill cases ran 10 rounds and not 20, on the coordinator's word, because the machine was overloaded. Counts of runs were the same in every round of a case.

## 1. States, endings, names
- `working`, `blocked` with kind and message, and `done` were all seen in `ph ls --json`, 20 of 20. Median 0.04 to 0.05 s after the print, at most 0.17 s, the call of ph included.
- `ph close` ended wrapper and stand-in, 20 of 20, at most 0.19 s. An agent that ignores the hangup is another matter, see 2.
- Ended with 0: the pane is gone. Ended with 3 or by a signal: the pane stays, state `error`. `ph ls` does not say which; the raw state request does (`exit` is `3` or `sig9`).
- Names with dots, dashes, slashes, spaces and 200 letters work. A name that is only a number is taken by `ph new` but not found again: `ph close 7` looks for `p7`.
- A taken name is refused with exit 1, "a pane named X exists", also when the program in that pane has ended.

## 2. Kill each part, then start the same attempt again blindly
"Began" is how often the agent began in all. The witness for two at once is a second lock that only the agent holds.

| Killed | Proposed: began, files say | Changed: began, files say |
|---|---|---|
| engine before ph new | 1, not started | 1, not started |
| engine after ph new, before the lock | 1, second wrapper refused | 1, the same |
| engine at a random moment | 1; the name was taken 10 of 10 | 1, the same |
| wrapper | **2, "not started"** | 1, cut off |
| wrapper, agent ignores the hangup | **2, one after the other**; it lived on under the lock | 1, runs, later cut off |
| agent | 1, exit file says -9 | 1, the same |
| ph by SIGKILL | **2, "not started"** | 1, exit file says ended by a signal |
| the same, agent ignores the hangup | 1, **agent lives on after ph is back, without a pane** | 1, runs until ph is back, then cut off |
| ph kill-server | **2, "not started"** | 1, exit file |
| the same, agent ignores the hangup | 1, **agent lives on without a pane** | 1, cut off |
| ph close | **2, "not started"** | 1, exit file |
| the same, agent ignores the hangup | 1, **agent lives on without a pane** | 1, cut off |
| two starts at once, two names | 1, one refused by the lock | 1, the same |
| two starts at once, one name | 1, one refused by ph | 1, the same |
| nothing, but the agent leaves a child | 1, exit file there, **lock still held** | 1, the same |

- ph sends the hangup to the group and kills it a second later only if the first process, our wrapper, still lives. A wrapper that dies of the hangup saves a stubborn agent. When ph itself dies only the wrapper gets the hangup.
- The random kills all fell after `ph new` was on its way. The moment before it is covered by the first case.

## 3. ph comes back with restore
3 rounds each, ph ended by SIGKILL and by SIGTERM, the same results.

| | Proposed, no id | Proposed, `--session-id X` | Changed, no id | Changed, `--session-id X` |
|---|---|---|---|---|
| Ran, plain agent | an idle shell under the piece's name | **ph starts it again** | idle shell | wrapper refuses, pane gone |
| Failed or stopped | idle shell | exit file stops it, pane gone | idle shell | exit file stops it, pane gone |
| claude ran | **ph types `claude --resume` into the shell** | ph starts it again in the wrapper | **ph types `claude --resume`** | wrapper refuses, pane gone |
| claude had failed | **ph types `claude --resume`** | exit file stops it | **ph types `claude --resume`** | exit file stops it |

- Without the id a restart of ph starts a real agent outside of the wrapper: no lock, no log, no limit, also for a piece that had ended. The wrapper can't prevent it, since it is not run.
- With the id ph runs the wrapper again and types nothing. So the id goes into the wrapper's command always, also for agents that have none.

## 4. A process started by ph auto
It outlived the run, ph by SIGKILL, `kill-server` and the restore, 6 of 6 with `setsid`. Without `setsid` also 6 of 6, so this does not show that `setsid` is needed; keep it, it costs nothing. ph counted the run as `ok`, exit 0. The process inherits `PH_PANE`, `PH_SOCK` and `PH_RUN_ID` of a run that is over.

## 5. Place, focus, environment, cost
- `ph new` opens a tab of its own; `--right P` or `--below P` a pane beside P.
- **Without `PH_PANE` it moves the owner's focus to the new pane.** With `PH_PANE` set to anything, also a pane that does not exist, the focus stays.
- The program gets the daemon's environment and not the caller's, with `PH_PANE` its own name.
- Load 150, 50 calls each: `ph ls --json` median 39 ms, p90 75, max 389. `ph new` median 177 ms, p90 460, max 847. `/usr/bin/true` took 4 ms. (The script makes 20 calls now.)

## What the design must do
1. Under the lock and before the agent starts, the wrapper writes `started`. If `started` is there and `exit` is not, it ends at once. An attempt runs at most once; trying again is a new attempt with a new folder, and the engine's decision.
2. The wrapper catches the hangup, passes it to the agent and stays to write `exit`.
3. The wrapper's command always has `--session-id X`. It may end at once when it sees `--resume X`, which only ph writes (not tried).
4. After any restart the engine reads the files, in this order: `exit` there, ended (a negative status is cut off, not done); lock held, runs; `started` there, cut off; else not started. It asks for the lock with `F_GETLK` (`held` in `ph.py`) and never takes it, because a wrapper that starts at that moment would give up.
5. `exit` comes before the lock, because a child of the agent can hold the lock for ever. If the wrapper was killed too, such a piece looks as if it runs: the time limit must end it.
6. The engine sets `PH_PANE` on each call, names each attempt anew (never only a number), takes "exists" as "look at the files", and puts all the agent needs in the attempt's folder and not in its own environment.

Not known: whether a real claude, codex or copilot ends on a hangup, and whether it hands the lock on to its children. No real agent may be started here.
