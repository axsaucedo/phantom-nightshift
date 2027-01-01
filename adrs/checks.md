# Checks

Scope: `tests/`, `holdout/`, `docs/walkthrough/render.py`, `FORBIDDEN.md`, `Makefile`

This area shows that the program does what `docs/contract.md` says. No check starts a real agent or touches the ph of the person who runs it. The checks are slow on purpose, since they kill real processes and wait for real panes: `make test` takes about half an hour and more on a busy machine.

## A check drives the real program from outside

A check is a function `check_*` in a file `check_*.py`. It runs `bin/conductor` as a command, in a ph daemon of its own, and looks at what happens across several steps. `tests/run.py` finds and runs them, and fails when it finds none.

Why: the faults that matter here are between processes: a kill, a lost pane, a lock. A test of one function does not see them.

## Each check says where its answer comes from

The first line of a check is `Intent N. Source: S. What it checks.`, with S one of `make`, `ph`, `processes`, `exit status`, `spec` or `own rule`. The runner refuses a check without it and prints the count of each.

Why: a check whose expected answer is our own rule can agree with a wrong program. The count shows how much rests on something outside.

## GNU make is the judge of the order

`tests/make_reference.py` gives the same jobs to make, and the checks compare which pieces passed, failed and were left out. make may not be used in the product, see `FORBIDDEN.md`.

Why: make's rules for work that waits for other work are old and trusted, and the judge must not be the thing that is judged.

## The bench has a ph and a home of its own

`tests/bench.py` builds the environment of everything it starts from nothing, with a ph daemon under `~/.ph-conductor-PID`, and refuses a socket that is not its own and a `PATH` with a real agent on it. The agents are `tests/standin.py` under the names `claude`, `codex` and `copilot`: it does what the brief says, one step on a line. At its end the bench stops what it started, by process id: it notes each id with its start time, learns of others by their parent or from the files in which our programs write an id down, and looks at the start time again before each signal. What still names its folder after that makes the check fail and is not stopped. A check that leaves a process behind on purpose has it write down its id.

Why: a check that reached the real ph or a real agent could close a person's panes or spend their plan. A name in a command line is no proof either, since somebody's `tail` or `grep` on that folder has it too.

## Holdouts are written from the contract alone

`holdout/` has its own bench and checks, written from the contract by somebody who had not seen the code. Who builds a feature does not read or edit that folder, and runs `make own`.

Why: who builds a feature tests what they thought of. The holdouts of version 1 found a `yes` that was typed before the question and approved a piece nobody had read.

## Never weaken a check to make it pass

A check that seems wrong is named in the commit or the pull request and left. A check is changed only for a fault of its own, such as a race, and the commit says how that fault was shown.

Why: a check that bends to the program checks nothing.

## The long night is not part of make test

`tests/hour.py`, as `make night`, runs a hundred pieces with stand-ins for about an hour while it kills the engine, wrappers and ph itself at random, and compares the end with make. `make night T="14 6"` is a minute, and `make test-all` ends with it. That target runs each file of checks beside three others, with a daemon of its own, and alone the two files that measure steps of the screen. It counts the checks against the files.

Why: it finds what the short checks cannot, and at an hour it would set the pace of every change.

## Dependencies are checked by reading the syntax tree

`tests/lint.py` enforces `FORBIDDEN.md` on imports and on programs that are started, and the rules of writing on every file.

Why: a word in a comment is then never taken for a program.

## Pictures and the film are drawn from the real program

`docs/walkthrough/render.py` opens the playground of `tests/playground.py` in a pseudo terminal, types what `WALKTHROUGH.md` says, and draws the cells of that terminal. Nothing in a picture is written by hand.

Why: a picture then cannot show what the program does not do, and a walkthrough whose commands stopped working fails to render.

## Checks of motion need normal priority

`check_motion` in `tests/check_screen.py` measures steps of 200 ms. It fails when the checks run at low priority.

## The holdouts of the view read what ph draws

`cells` in `holdout/view/rig.py` asks ph for its frames, to see the screen as a person does and not as the conductor wrote it. It depends on the shape of that answer, which is not a documented command of ph: when ph changes it, `check_wide_text` fails in the rig and not in the program.
