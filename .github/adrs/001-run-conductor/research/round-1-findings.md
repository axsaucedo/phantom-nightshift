# Round 1: what held and what broke

2026-12-24. Three spikes, each with its own README under `spikes/`. The orchestrator reran `hand.py` and `states.py`; the rest is the workers' word, with scripts to run again.

| Hypothesis | Result |
|---|---|
| make is right about what runs, fails and is left out, and about the limit | **Held.** 40 of 40 runs by hand, 660 runs of 300 random lists without a disagreement, planted faults noticed |
| make is right about order with one at a time | **Held in part.** Only if every piece stands after what it waits for. With more than one at a time make follows another rule, so exact order there is our own rule |
| States of a pane are seen from outside | **Held.** 20 of 20 for each state, within half a second at a load over 90 |
| The lock and the exit file tell the truth after any kill | **Broke, and is repaired.** No agent ever ran beside a living one in 300 kills, but cut-off work ran again unasked. A `started` file and a wrapper that catches the hangup repair it |
| A restarted ph starts nothing by itself | **Broke, and is repaired.** ph types `claude --resume` into a shell. With `--session-id` in the wrapper's command it runs our wrapper, which refuses |
| A detached engine outlives `ph auto` | **Held,** 6 of 6 |
| curses can be read back and can ask for the owner | **Held,** except for joined emoji, which are taken out of text before it is drawn |

## Wrong on the research page

- `ph auto` is installed. The page says it is not.
- The order claim is too broad, as above.
- The number of repeats was cut from 20 to 10 in the kill cases, and N = 3 and 4 had 30 lists each, because the machine is shared.

## Still not known

How a real agent behaves: whether it ends on a hangup, whether its children keep the lock, how it says that the plan's limit is reached. No real agent may be started in this run. This waits for the owner. No second round is needed to decide the design.
