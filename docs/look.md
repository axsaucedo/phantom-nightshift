# The look

The screen, and `status` and `report` at a terminal, follow the look of phactory: purple neon on very dark purple. Taken on 2026-12-24 from ph's `docs/look.md`, `adrs/client.md`, `src/draw.rs` and `src/look.rs`. Output to a pipe and `--json` have no colour and no escape at all, and neither has a terminal with `NO_COLOR` set or `TERM=dumb`.

| What | Colour (24 bits, never a palette number) |
|---|---|
| glows, in a pane of ph (`PH_PANE` is set) | 184,44,255. ph's shader finds exactly this and turns and lights it |
| ground of a segment that glows, in a pane of ph | 55,13,77 |
| the same without ph | the place decides: 168,112,255 to 0,176,255 to 255,94,135 and back, one turn in 56 cells of x + y |
| ground without ph | 55,13,77 |
| the selected row | ground 50,34,77 and a bar at its left that glows |
| text, names, dim, faint | 230,230,230; 176,176,186; 150,150,150; 112,112,120 |

Purple, blue and pink never say a state. Only these do, with ph's marks:

| State of a piece | Mark | Colour |
|---|---|---|
| running, checking | ◐ ◓ ◑ ◒, five steps a second | 79,163,255 |
| asking | ▲ | 251,183,41 |
| passed | ● | 41,201,121 |
| failed | ✕ | 255,92,92 |
| waiting, proposed | ○ | 138,138,138 |
| left-out | · | 108,108,108 |

In `report` a run that ended `cut-off`, `stopped` or `limit` has ○ in the grey of waiting. Without ph the colour between two stops is linear in the three numbers.

- **What glows:** the name of the program, the frame's line, the bar of the selection, the key letters. Not text that must be read.
- **Motion:** what moves goes from its old place to the new one in 200 ms, fast first and then settling: the selection, a row that changes its place, a number that counts. The state changes first and the drawing follows, so no key waits. With nothing going on nothing is drawn.
- **Space:** a rounded frame, one blank between a line and text, one blank row between groups. No boxes in boxes.
- The screen writes its rows itself, inside synchronised output (`ESC [ ? 2026`). It does not use `curses`, which can only set colours by changing the palette, and ph keeps its numbers for the shader there.
