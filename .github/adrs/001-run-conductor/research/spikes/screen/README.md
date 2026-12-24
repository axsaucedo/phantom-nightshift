# Spike: the screen

Question: can a curses program from the standard library be the conductor's screen, and can a test check it from outside? Yes to both. Run on 2026-12-24 against the installed ph, in a daemon of our own.

## What was run

- `ownph.py` starts and stops our daemon, with an environment built from nothing. It refuses any other socket.
- `app.py` is the trial screen: 40 rows from a JSON file, a selection, a scroll, a status line.
- `probe.py` drives it with `ph send` and compares whole screens from `ph read --json` with a model that knows only the keys and the size. The model shares the two functions that cut a line and choose the first row with the app, so those two are not tested here.
- `extra.py` looks at characters made of several code points, and at reads in the middle of a draw.

Rerun from this folder: `python3 probe.py` (about 2 minutes) and `python3 extra.py`. Both use one daemon and one short process at a time.

State of the runs: the first full run had 2 failures. Both were wrong expectations of ours, about how ph writes a colour and about SIGHUP coming once. After the fix every check in questions 1 to 5 passed. That second run was stopped by hand near the end of the TERM table, because the machine was overloaded. The first run did complete that table, and its clean-up check passed. So there is no single green run from start to end yet.

## What held

1. **Text.** `ph read` gives back the rows that were drawn: Chinese and Japanese, a combining accent, single emoji, box lines, lines cut at the edge. The whole screen was right after each of 120 random keys. It has no colours. The socket request `redraw` has them, and the reversed row too.
2. **TERM and Python.** ph sets `xterm-256color`, and that works, arrows included, with all three Pythons here: pyenv 3.13.6 (the first `python3` on the path), `/usr/bin/python3` 3.9.6 and Homebrew 3.14.8. `tmux-256color` and `screen-256color` work as well. curses needs nothing that ph lacks.
3. **Size.** 40x10, 200x60 and five sizes between are right after a `ui-size` request, and so is a split moved with `ph resize`. It lives through 10x3, 4x2 and 3x1.
4. **Asking.** The `ESC ] 7501` line, written straight to the terminal after a refresh, leaves the screen whole. `ph ls --json` shows blocked, question and the words, with an umlaut. `clear` gives `none`, `idle` gives `idle`, and both take the words away. Ending the program takes the pane and its question away.
5. **Going to a pane.** `ph focus` from inside moves the focus, and `ph ls --json` shows it. The app goes on drawing behind the other tab and is right when it comes back, also in an attached client's window. For a pane that is gone ph says `no such pane` and nothing moves.
6. **The data file.** Gone, cut in half, empty, shorter or in another order: the app goes on, keeps the last good list and says so. The selection stays on its piece.

## What broke

- **Joined emoji.** Python's curses and ph count their width differently: a joined family, a heart with a variation selector, a thumb with a skin tone. The first draw is right. When only a later word on the row changes, it lands in the wrong column and garbles the row. Flags, accents and Korean are fine.
- **SIGHUP comes twice** on `ph close`. A handler that exits each time can cut its own clean-up short.
- **SIGHUP without a handler** leaves the pane there as an error (`sig1`). With a handler that exits with 0 the pane goes.
- `TERM=xterm-ghostty` does not start: the Pythons do not find that terminal. `vt100` and `dumb` stop at `curs_set`. Neither happens inside ph.
- No torn screen was seen in 150 redraws, but every read came after the draw was over. That says little, so tests must not rely on it.

## What the design should do

- Use curses, with `/usr/bin/python3` (3.9) as the oldest Python to support.
- Cut lines by cells and not by characters. curses does not do it.
- Take joiners, variation selectors and skin tones out of text before it is drawn. This is the proposed cure and is not tested yet.
- Write the state line only after `refresh()`. Handle SIGHUP once and exit with 0. Wrap `curs_set`.
- Replace the data file with a rename, keep the last good list, and hold the selection by piece id.
- Put a revision number in the status line. A test waits until the whole screen equals what it expects, with a generous limit, and never reads once after a sleep.

## The .wf runner

ph's runner is a Rust program in ph's repository that speaks ph's internal requests and starts its own fake agents, and its `expect` compares single keys of the snapshot, so we would have to build or copy it. Our checks should use plain `ph send`, `ph wait` and `ph read --json` from Python, with a direct socket request only for the window size and for colours.
