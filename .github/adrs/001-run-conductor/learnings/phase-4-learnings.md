# Phase 4 learnings

- 2026-12-24. A pane that shrinks and grows back before the program looks has its old size again but has lost its text. Comparing sizes is not enough: every SIGWINCH must draw afresh. Random sizes found it, no thought-out case did.
- 2026-12-24. The time of an `end` line can be hours before the line above it, when a dead engine comes back. The report has to put the lines in the order of time, and keep the order of the log for all else, since a clock can be set back.
- 2026-12-24. An ignored signal is inherited by a child, one with a handler is not. With SIGINT ignored in the screen, C-c would not end the question of `approve`.
- 2026-12-24. Python 3.13 colours its own tracebacks at a terminal with palette numbers. A check that reads every escape has to turn that off with `PYTHON_COLORS=0`.
- 2026-12-24. The first row with middle dots and the check that plain output is ASCII could not both hold in a pipe. The contract changed after the check was written, and nobody ran the one against the other.
- 2026-12-24. The ground of the selection, 50,34,77, is within the distance at which the shader in ph's spikes takes a ground for its deep neon one (0.12 in green, we are 0.08 away). In ph the selected row may glow as a segment does. Only a look at a real window tells.
- 2026-12-24. A planted fault that leaves the program waiting costs a check its whole limit of 120 s. Ten of them take nine minutes, and a run that is cut off there leaves the fault in the file: look at `git diff` after it.
