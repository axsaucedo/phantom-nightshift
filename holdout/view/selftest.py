"""Shows for each judge of eye.py, with input made by hand, that it can say yes and that it can say no.

python3 holdout/view/selftest.py. It takes a second and starts nothing.
"""
import os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from eye import *

count = 0


def both(judge, good, *bad, **more):
    """good and each of bad are the arguments of the judge."""
    global count
    said = judge(*good, **more)
    assert not said, f"{judge.__name__} complains about what is right: {said}"
    for n, b in enumerate(bad):
        assert judge(*b, **more), f"{judge.__name__} does not see fault {n}"
        count += 1


def boxed(*inner, w=44):
    rows = ["╭" + "─" * (w - 2) + "╮"]
    rows += ["│" + (l if l.startswith("▌") else " " + l).ljust(w - 2) + "│" for l in inner]
    return rows + ["╰" + "─" * (w - 2) + "╯"]


def swap(rows, a, b):
    assert any(a in r for r in rows), a
    return [r.replace(a, b) for r in rows]


engine = dict(running=False, pid=None, mode="hold", paused_until=None, problem="")
now = time.time()
status = dict(engine=engine, left=1, low=False, pieces=[dict(id=i, state=s, why=y, started=now - 125, ended=now - 60 if s == "passed" else None) for i, s, y in (
    ("p", "passed", ""), ("w", "waiting", "on hold"), ("a", "asking", "question: which of the two colours shall it be"),
    ("r", "running", ""), ("c", "checking", ""))])
GOOD = boxed("conductor · hold · 3 run · 1 left · no engine", "", "▌▲ a asking question: which of the two col…", "", "◐ r running for 2m05s",
             "◓ c checking for 2m", "", "○ w waiting on hold", "", "● p passed took 1m05s", w=48)
GOOD = [r if "▲" not in r else "│▌▲ a asking question: which of the two colours"[:46] + "…│" for r in GOOD]

both(judge_head, (GOOD, status), (swap(GOOD, "hold ·", "go ·"), status), (swap(GOOD, "3 run", "2 run"), status),
     (swap(GOOD, "1 left", "2 left"), status), (swap(GOOD, " · no engine", ""), status), (swap(GOOD, "conductor", "director"), status),
     (swap(GOOD, "no engine", "paused until 03:10"), status))
both(judge_head, (swap(GOOD, "no engine", "no engine · paused until 03:10"), status), (GOOD, status), paused="03:10")
both(judge_head, (swap(GOOD, "no engine", "no engine · low"), dict(status, low=True)), (GOOD, dict(status, low=True)), (swap(GOOD, "no engine", "no engine · low"), status),
     (swap(GOOD, "3 run · 1 left · no engine", "no engine · 3 run · 1 left"), status))
both(judge_head, (["conductor, hold, 3 run, 1 left, no engine"], status), (["conductor · hold · 3 run · 1 left · no engine"], status), plain=True)
assert [time_of(t) for t in ("for 2h03m", "5s", "took 1h 03m", "at 22:41", "running", "")] == [(7380, 60), (5, 1), (3780, 60), None, None, None]
both(judge_rows, (GOOD, status), (swap(GOOD, "▌", " "), status), (swap(GOOD, "│ ○", "│▌○"), status), (swap(GOOD, "▲", "○"), status),
     (swap(GOOD, "r running", "r checking"), status), (swap(GOOD, "on hold", "on fire"), status), (swap(GOOD, "● p passed", ""), status), (swap(GOOD, "took 1m05s", ""), status),
     (swap(GOOD, "1m05s", "1m07s"), status), (swap(GOOD, "for 2m05s", "for 1m55s"), status), (swap(GOOD, "for 2m05s", "for 2m08s"), status),
     (swap(GOOD, "checking for 2m", "checking for 4m"), status), (swap(GOOD, "for 2m05s", "since late"), status),
     (swap(GOOD, "on hold", "on…"), status), (swap(GOOD, "…│", " │"), status), ([*GOOD[:5], GOOD[8], *GOOD[4:8], *GOOD[9:]], status),
     (GOOD[:4] + GOOD[5:], status), (GOOD[:6] + GOOD[2:3] + GOOD[6:], status))
both(judge_rows, (GOOD[:9], status), (GOOD, dict(status, pieces=status["pieces"][::-1][:4])), ([], status), whole=False)
both(judge_frame, (GOOD, 48, 12), (GOOD[:-1], 48, 12), (GOOD, 47, 12), (swap(GOOD, "╮", "┐"), 48, 12),
     ([*GOOD[:4], GOOD[4][:-2] + "│ ", *GOOD[5:]], 48, 12), (swap(GOOD, "which", "色色色"), 48, 12))
both(judge_frame, ([list("╭──╮"), ["│", "色", "", "│"], list("╰──╯")], 4, 3), ([list("╭──╮"), ["│", "色", "", "x", "│"], list("╰──╯")], 4, 3))
broken = boxed("conductor · go · no engine", "✕ line 3 of the log is no JS…", "", "○ w waiting", w=34)
both(judge_problem, (broken, "line 3 of the log is no JSON"), (GOOD, "line 3 of the log is no JSON"), (broken, "ph does not answer"))
both(judge_plain, (b"a  passed\nb  failed\n",), (b"\x1b[1ma\x1b[0m\n",), (b"a\tb\n",), ("a \x9b1m\n".encode(),), (b"a\rb\n",))
both(judge_no_colour, (b"\x1b[1mname\x1b[0m\x1b[3;4H",), (b"\x1b[31mred",), (b"\x1b[1;38;2;1;2;3mx",), (b"\x1b[48;5;7mx",), (b"\x1b[97mx",))
both(judge_columns, ("○ a     waiting\n● long  passed\n", [("a", "waiting"), ("long", "passed")]),
     ("○ a waiting\n● long passed\n", [("a", "waiting"), ("long", "passed")]), ("○ a     waiting\n", [("a", "waiting"), ("long", "passed")]))


# A picture in bytes, as a program would write it.

def rgb(c, ground=None):
    return "\x1b[38;2;%d;%d;%dm" % c + ("\x1b[48;2;%d;%d;%dm" % ground if ground else "\x1b[49m")


def place(n):
    n = n % 56 / 56 * 3
    a, b = TURN[int(n)], TURN[(int(n) + 1) % 3]
    return tuple(round(p + (q - p) * (n - int(n))) for p, q in zip(a, b))


def paint(lines, in_ph, turned=0, mark=None, lit=None, ground=CHOSEN):
    """mark: another colour for the marks, lit: another one for what glows."""
    out, words = ["\x1b[?1049h\x1b[?25l\x1b[?2026h"], (230, 230, 230)
    for y, l in enumerate(lines):
        out.append(f"\x1b[{y + 1};1H")
        name, on, seen, row = l.find("conductor"), "▌" in l, False, rows_of([l])
        for x, c in enumerate(l):
            under = ground if on and c not in "│" else None
            if c in "╭╮╰╯─│▌" or 0 <= name <= x < name + 9:
                out.append(rgb(lit or (GLOW if in_ph else place(x + y + turned)), under) + c)
            elif row and not seen and c == row[0]["mark"]:
                out.append(rgb(mark or MARKS[row[0]["state"]][1], under) + c)
                seen = True
            else:
                out.append(rgb(words, under) + c)
    return ("".join(out) + "\x1b[0m\x1b[?2026l").encode()


def see(data):
    return Vt(48, 12).feed(data)


assert see(paint(GOOD, True)).lines() == GOOD, "the terminal does not give back what was written"
for ph in (True, False):
    good = paint(GOOD, ph)
    both(judge_colours, (see(good), ph), (see(paint(GOOD, not ph)), ph), (see(paint(GOOD, ph, mark=(255, 92, 93))), ph),
         (see(paint(GOOD, ph, lit=(184, 44, 254))), ph), (see(paint(GOOD, ph, ground=(50, 34, 78))), ph),
         (see(good.replace(b"230;230;230", b"231;230;230")), ph), (see(paint(GOOD, ph, ground=None)), ph),
         (see(good.replace(rgb((230, 230, 230)).encode() + b"g", rgb(GLOW if ph else place(9)).encode() + b"g")), ph),
         (see(good.replace(rgb((230, 230, 230), CHOSEN).encode() + b"q", rgb(GLOW if ph else place(9), CHOSEN).encode() + b"q")), ph))
both(judge_colours, (see(paint(GOOD, False, turned=17)), False), (see(paint(GOOD, False, turned=17).replace(b"168;112;255", b"255;94;135")), False))
line = [(3, x, place(3 + x)) for x in range(40)]
both(judge_glow, (line, False), ([(y, x, place(x)) for y in (0, 9) for x in range(9)], False), ([(3, x, place(3)) for x in range(40)], False),
     ([(3, x, place(90 - x)) for x in range(40)], False), ([(0, 0, None)], False))
good = paint(GOOD, True)
both(judge_stream, (see(good),), (see(good + b"\x1b[31m"),), (see(good + b"\x1b[38;5;9m"),), (see(good + b"\x1b]4;1;rgb:00/00/00\x07"),),
     (see(good + b"late"),), (see(good.replace(b"\x1b[?2026h", b"").replace(b"\x1b[?2026l", b"")),), (see(good + b"\x1b[?2026h"),), (see(good + b"\x07"),))
foot = [*GOOD[:-1], "╰─ j k move ─ Enter open ─ a approve ─ q leave ".ljust(47, "─") + "╯"]
for ph in (True, False):
    def footed(keys, lit=None, f=foot):
        """Paints the bottom line anew, with these words of it as keys."""
        x, out = 0, [f"\x1b[12;1H"]
        for word in re.split("( )", f[-1]):
            c = lit or GLOW if ph else place(11 + x)
            out.append(rgb(c if word in keys or word and word[0] in "╰─" else (150, 150, 150)) + word)
            x += len(word)
        return see(paint(f, ph) + "".join(out).encode())
    keys = ("j", "k", "Enter", "a", "q")
    both(judge_keys, (footed(keys), ph), (footed(keys[1:]), ph), (footed(("j", "k", "a", "q")), ph), (footed(()), ph), (see(paint(GOOD, ph)), ph))
over = b"\x1b[?1049l\x1b[?25h"
both(judge_left, (see(good + over),), (see(good),), (see(good + b"\x1b[?1049l"),), (see(good + over + b"\x1b[?1000h"),),
     (see(good + over + b"\x1b[>1u"),), (see(good + over + b"\x1b[38;2;1;2;3m"),))
colon = Vt(4, 1).feed(b"\x1b[38:2::1:2:3ma\x1b[38:2:4:5:6mb\x1b[0;48;2;7;8;9mc")
assert [c[1:] for c in colon.grid[0][:3]] == [((1, 2, 3), None), ((4, 5, 6), None), (None, (7, 8, 9))], colon.grid
wide = Vt(8, 2).feed("色a\N{WOMAN}\N{ZERO WIDTH JOINER}\N{ROCKET}b\x1b[2;8Hc".encode())
assert [c[0] for c in wide.grid[0]][:6] == ["色", "", "a", "\N{WOMAN}\N{ZERO WIDTH JOINER}\N{ROCKET}", "", "b"], wide.grid[0]

a, b = see(good).grid, see(good + b"\x1b[6;3H" + rgb(BLUE).encode() + "◓".encode()).grid
both(judge_quiet, (a, a, b"", []), (a, b, "\x1b[6;3H◓".encode(), []), (a, a, b"\x1b[?25l", []))
both(judge_quiet, (a, b, "\x1b[6;3H◓".encode(), [(5, 2)]), (a, b, "\x1b[6;3H◓".encode(), [(6, 2)]), (a, a, b"\x1b[6;3Hr running", [(5, 2)]))
c = see(good + b"\x1b[6;19H" + rgb((150, 150, 150)).encode() + b"6").grid
both(judge_quiet, (a, c, b"\x1b[6;19H6", [], [(5, 18)]), (a, c, b"\x1b[6;19H6", [], [(5, 17)]), (a, c, b"\x1b[6;19HX", [], [(5, 18)]))

runs = [("a", 1, 100.0, 200.0, "passed"), ("b", 1, 300.0, None, None)]
report = dict(since=0.0, until=1000.0, busy=800.0, idle_with_work=150.0, idle_empty=50.0,
              runs=[dict(id=i, attempt=n, start=s, end=e, result=r, why="") for i, n, s, e, r in runs])
want = dict(busy=800, idle_with_work=150, idle_empty=50, runs=runs)
both(judge_report, (report, want), (dict(report, busy=790.0), want), (dict(report, idle_empty=60.0, idle_with_work=140.0), want),
     (dict(report, until=1001.0), want), (dict(report, runs=report["runs"][:1]), want), (dict(report, runs=report["runs"] * 2), want),
     (dict(report, runs=[dict(r, result="passed", end=1000.0) for r in report["runs"]]), want),
     (dict(report, runs=[dict(r, start=r["start"] + 2) for r in report["runs"]]), want))
both(judge_shape, (report, REPORT), (dict(report, more=1), REPORT), ({k: v for k, v in report.items() if k != "busy"}, REPORT),
     (dict(report, busy="800"), REPORT), (dict(report, busy=True), REPORT), (dict(report, runs={}), REPORT),
     (dict(report, runs=[dict(report["runs"][0], attempt="1")]), REPORT))
print(f"every judge says yes to what is right, and no to {count} faults")
