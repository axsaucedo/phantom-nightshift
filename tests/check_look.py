"""Checks of the look in what the commands print. The expected colours are typed from docs/look.md and not taken from the product."""
import json, os, re

import bench
from check_list import do, plant, status
from check_list import approve as say_yes
from terminal import Terminal

GREY, BLUE = (138, 138, 138), (79, 163, 255)
STATES = {"running": ("◐◓◑◒", BLUE), "checking": ("◐◓◑◒", BLUE), "asking": ("▲", (251, 183, 41)), "passed": ("●", (41, 201, 121)), "failed": ("✕", (255, 92, 92)),
          "waiting": ("○", GREY), "proposed": ("○", GREY), "left-out": ("·", (108, 108, 108))}
WORDS = {(230, 230, 230), (176, 176, 186), (150, 150, 150), (112, 112, 120)}
NEON, DEEP, CHOSEN = (184, 44, 255), (55, 13, 77), (50, 34, 77)
LONG = "--since", "300000h"  # the planted runs are of 2001
# Joined emoji, a heart with a variation selector, a skin tone, text that turns around or cannot be seen, and what a terminal acts on.
HOSTILE = "\x1b[31mred\x1b]0;t\x07 \r\x9b2J \u202eback \u200b \U0001f468\u200d\U0001f469 \u2764\ufe0f \U0001f44d\U0001f3fd e\u0301 漢字 end"


def places():
    """Every colour that a place can have, worked out from the words of docs/look.md."""
    stops, found = [(168, 112, 255), (0, 176, 255), (255, 94, 135)], {}
    for n in range(56):
        part = n * 3 / 56
        a, b, far = stops[int(part)], stops[(int(part) + 1) % 3], part - int(part)
        found[n] = tuple(a[i] + (b[i] - a[i]) * far for i in range(3))
    return found


def is_place(ink, x, y):
    # A step to the side is allowed: the page does not say whether the first cell is 0 or 1.
    return ink is not None and any(all(abs(p - q) <= 1 for p, q in zip(ink, places()[(x + y + d) % 56])) for d in (0, 1, 2))


def night(here):
    """A list with a piece in each state that a log alone can give, and a log of what ran."""
    do(here, "add", "-", stdin=json.dumps([{"id": x, "check": "true", "project": x} for x in ("done", "bad", "runs", "next", "new")] + [{"id": "lost", "check": "true", "after": ["bad"]}]))
    say_yes(here, "done", "bad", "runs", "next", "lost")
    hashes = json.loads(open(here + "/data/log.jsonl").read().splitlines()[-1])["pieces"]
    start = lambda id, t: {"op": "start", "id": id, "attempt": 1, "hash": hashes[id], "t": t}
    end = lambda id, t, result, why="": {"op": "end", "id": id, "attempt": 1, "result": result, "why": why, "t": t}
    plant(here, start("done", 1e9), end("done", 1e9 + 65, "passed"), start("bad", 1e9 + 100), end("bad", 1e9 + 200, "failed", "exit " + HOSTILE), start("runs", 1e9 + 300))


def at(here, *args, w=140, h=30, **more):
    """What a command leaves on a terminal."""
    t = Terminal([bench.CONDUCTOR, *args], bench.conductor_env(here, **more), here, w, h)
    try:
        assert t.end() == 0, t.text()
        return t
    finally:
        t.close()


def check_brief_rows():
    """Intent 4. Source: own rule. approve shows each line of a brief on a row of its own behind '| ', so a brief cannot pass for a field or for another piece."""
    here = bench.place()
    brief = "fix it\n  check    true\n\nb\n  folder   /\r| x\n"
    do(here, "add", "-", stdin=json.dumps([{"id": "a", "check": "false", "agent": "claude", "model": "m-1", "brief": brief}]))
    for more in {}, {"NO_COLOR": "1"}, {"TERM": "dumb"}:
        r = bench.at_terminal(here, "no", "approve", **more)
        assert ("\x1b" in r.stdout) == (not more), r.stdout
        rows = re.sub("\x1b\\[[0-9;]*m", "", r.stdout).split("\n")
        first = rows.index("  brief    | fix it")
        assert rows[first + 1:first + 7] == ["           | " + l for l in ("  check    true", "", "b", r"  folder   /\r| x", "")] + ["  check    false"], rows
        assert rows.count("a") == 1 and "b" not in rows and "  check    true" not in rows, rows


def check_plain_output():
    """Intent 9. Source: own rule. No escape in a pipe, with NO_COLOR, with TERM=dumb and with --json, and what a piece says cannot send one or turn the text around."""
    here = bench.place()
    night(here)
    plain = do(here, "status"), do(here, "report", *LONG), do(here, "status", "--json"), do(here, "report", *LONG, "--json")
    assert plain[0].splitlines()[0] == "conductor, go, 1 run, 1 left, no engine, low", plain[0]
    for more in {"NO_COLOR": "1"}, {"TERM": "dumb"}:
        for args in ("status",), ("report", *LONG), ("status", "--json"), ("report", *LONG, "--json"):
            t = bench.at_terminal(here, "", *args, **more)
            assert t.returncode == 0 and "\x1b" not in t.stdout, t
            assert args != ("status",) or plain[0] in t.stdout, t
    for text in plain[:2]:
        assert not re.search("[\x00-\x09\x0b-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\ufe0f\U0001f3fd]", text), text
        assert r"exit \x1b[31mred\x1b]0;t\x07 \r\x9b2J \u202eback \u200b" in text and "漢字 end" in text, text
    # An empty NO_COLOR is not one, says no-color.org.
    assert "\x1b[0" in bench.at_terminal(here, "", "status", NO_COLOR="").stdout


def check_colours():
    """Intent 9. Source: own rule. At a terminal each cell of status and report has exactly a colour of docs/look.md: the mark and word of a state its own, the name neon in a pane of ph and the colour of its place elsewhere."""
    here = bench.place()
    night(here)
    for more in {}, {"PH_PANE": "p1"}:
        t = at(here, "status", w=300, **more)
        assert t.rows()[0] == " conductor · go · 1 run · 1 left · no engine · low", t.text()
        ink = lambda x, y: t.cells[y][x].ink
        assert {c.ground for c in t.cells[0][:11]} == {DEEP}
        assert all(ink(x, 0) == NEON if more else is_place(ink(x, 0), x, 0) for x in range(1, 10)), t.cells[0][:11]
        for id, state in {"done": "passed", "bad": "failed", "runs": "running", "next": "waiting", "new": "proposed", "lost": "left-out"}.items():
            x, y = t.at(id + " ")
            sign, colour = STATES[state]
            assert t.cells[y][0].text in sign and t.cells[y][0].ink == colour and t.look(f"  {state}  ")[0] == (colour, None), (id, t.text())
        inks = {c.ink for row in t.cells for c in row if c.text.strip() and c.ink not in WORDS and c.ink not in [s[1] for s in STATES.values()]}
        assert inks == {NEON} if more else all(any(is_place(i, x, 0) for x in range(56)) for i in inks), inks
    t = at(here, "report", *LONG, w=300)
    assert [t.cells[t.at(f" {id} ")[1]][0][:2] for id in ("done", "bad", "runs")] == [("●", STATES["passed"][1]), ("✕", STATES["failed"][1]), ("◐", BLUE)], t.text()
