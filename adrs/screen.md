# Screen

Scope: `conductor/screen.py`, `conductor/look.py`, `conductor/report.py`, `docs/look.md`

This area is what a person reads: the screen in a pane, `status` and `report` at a terminal, and the same as JSON for scripts. It decides nothing about the work. `docs/look.md` has the colours, marks and motion, and `docs/contract.md` has what each row says.

## The screen shows what status says

`Screen` in `conductor/screen.py` is given one function, `view` in `conductor/cli.py`, which is also what `status --json` prints. It asks ph and the files each time and does not repeat what the engine saw last.

Why: the screen is right without an engine too, and a script and a person can never read two different truths. It costs one call of ph for each look.

## What needs a person stands at the top

Pieces are drawn in groups: those that ask, those that failed, those that run, those that wait, the proposed, the left out, the passed. Enter on a piece that has a pane goes to that pane through ph, else it shows the piece in full with the output of its last check.

Why: the screen is looked at in the morning or when ph calls, and the first row should be the thing to do.

## The pane calls through ph

When a piece asks, or fewer approved pieces are left than `low`, the screen tells ph that its own pane is blocked with a question, see `asks` in `conductor/screen.py`.

Why: ph already has the one place where a person sees what waits for them, so the conductor does not notify by itself.

## The screen writes its own rows

It writes rows in 24-bit colour inside synchronised output and does not use `curses`.

Why: `curses` sets such colours only by changing the palette, and ph keeps its numbers there for its shader. In a pane of ph the one colour that the shader finds is used for what glows.

## Foreign text is made safe before it is drawn

Names, briefs, questions and the output of checks come from agents and files. `visible` in `conductor/look.py` shows control characters and those that hide or turn text as escapes, and widths are counted in cells, so a piece cannot draw over the frame or hide a part of itself.

Why: `approve` is only worth something if what is shown is what will run.

## Plain output has no colour and no escape

Output to a pipe, `--json`, a terminal with `NO_COLOR` set and `TERM=dumb` get plain text, see `coloured` in `conductor/look.py`.

Why: agents and scripts read it.

## The report is made from the log alone

`night` in `conductor/report.py` reads the starts and ends of the log and gives one row for each attempt and three sums: busy, idle with work left, and idle with none. It refuses a broken list and names the line.

Why: the time in which nothing ran although approved work was left is the number that says whether the night was used, and sums over a broken list could not be right.
