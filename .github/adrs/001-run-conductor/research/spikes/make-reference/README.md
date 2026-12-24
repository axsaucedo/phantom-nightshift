# Spike: is make a reference for the order of work?

**Yes for which pieces run, fail and are left out, for the limit and for what waits for what. Yes for the exact order with one at a time, if every piece stands after what it waits for. No for the exact order with more than one.**

Run on 2026-12-24 with GNU Make 3.81 (`/usr/bin/make`, macOS) and Python 3.13, at a load average of 100 to 200. The script behind the claim on the research page is not in this repository, so all of this is new.

```sh
cd .github/adrs/001-run-conductor/research/spikes/make-reference
python3 hand.py && python3 edges.py && python3 random_lists.py && python3 order.py
```

All four take about 15 minutes on the loaded machine. `random_lists.py 20` and `order.py 5` are short versions. Both take a seed as the second argument.

Each job is a small `/bin/sh` script that appends a start and an end mark to one file. The place in the file is the time, so there is no clock and no threshold. The marks are the truth about what ran.

## What held

- **By hand** (`hand.py`): 10 lists, N = 1 to 4, 40 runs, 0 wrong. The answers are worked out from `man make` and what a makefile means. The full manual is not on this machine.
- **Limit:** jobs that hold until N have started show that make reaches N and does not pass it, for N = 1 to 4. A run with N + 1 judged as N is noticed for N = 1 to 3.
- **Random lists** (`random_lists.py`, seed 1): 300 lists, 3,548 jobs, 508 failed, 968 left out, in 200 lists. 398 of the left out stand only behind other left out pieces. 0 disagreements with the scheduler in 660 runs. Because the machine is shared, N = 1 and N = 2 had 300 lists each, N = 3 and N = 4 only 30 each.
- **The comparison can fail:** a scheduler that lets work go on behind a failure is caught in 436 of 660 runs, one that stops at the first failure in 437.
- **Order, N = 1** (`order.py`): 40 of 40 lists start exactly as the rule 'the first piece in the order of the list that may start' says. This needs goals in the order of the list and every dependency listed earlier. One goal `all` with the list behind it does the same. The order of the rules in the file does not matter.

## What broke

- **Dependencies listed later, N = 1:** only 8 of 40 lists follow the rule. make goes depth first (40 of 40): it takes the first goal and makes what that one needs, not the first piece that is free. With the goals reversed it is 1 of 40.
- **Exact order, N > 1:** make walks on through the list and does not go back when a slot frees. With N = 2 and the list a, b, c (waits for a), d, where a ends first, the rule says c is next. make took d in 20 of 20 runs. This is another rule and not a race.
- **Start marks, N > 1:** in 22 of 90 runs they are in another order than make launched the jobs. Take the launch order from make's echo.
- **What still holds for N > 1:** a piece that waits for nothing is launched before all that stand later in the list, 90 of 90 runs, with dependencies listed earlier.
- **make's words:** 'not remade because of errors' names only goals it had not met before as a dependency. 294 left out pieces got no word. Read the marks and not the words.

## Where make says nothing or misleads (`edges.py`, 13 cases)

- Exit code 0 although not all is well: a circle is cut and all of it runs, a doubled name runs only the last, a name with `=` is read as a variable, a file with the name of a piece hides it when there is no `.PHONY`.
- Flags of an outer make come in through `MAKEFLAGS`. Under `make -n` nothing runs and the exit code is 0. Take out `MAKEFLAGS`, `MFLAGS`, `MAKELEVEL` and `MAKEFILES`, or `make test` can lie.
- The exit code is 2 for any failure. A job killed by a signal counts as failed. An unknown dependency leaves its piece out.
- `-j` does not look at the load. `-l` does and falls to one at a time here, so never use it.
- make has no limit for each project, no second try, no questions, no approval, and no memory after it dies. These need another judge. This is known from what make is, not measured.

## Where to use it

| Statement | make judges it |
|---|---|
| Ran, failed, left out, each once, never more than N, dependency ends first | Yes, any N, any order of the list |
| Exact order | Only N = 1 with dependencies listed earlier |
| Exact order with N > 1, or dependencies listed later | No. Our own rule, and the check must say so |

**For the design:** let a piece wait only for pieces that are already in the list. Then the list is always in an order that make can judge, and a circle cannot be written.
