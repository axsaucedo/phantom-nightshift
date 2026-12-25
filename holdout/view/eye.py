"""The eye of the view checks: a small terminal, and the judges.

A judge is a function from what was seen to a list of complaints. An empty list means that all is right, and selftest.py
shows for each that it can say both. Nothing here comes from the program: only from docs/contract.md and docs/look.md.
"""
import re, time, unicodedata

GLOW, GROUND, CHOSEN = (184, 44, 255), (55, 13, 77), (50, 34, 77)
TURN = [(168, 112, 255), (0, 176, 255), (255, 94, 135)]
TEXT = {(230, 230, 230), (176, 176, 186), (150, 150, 150), (112, 112, 120)}
BLUE, GREY = (79, 163, 255), (138, 138, 138)
MARKS = {"running": ("◐◓◑◒", BLUE), "checking": ("◐◓◑◒", BLUE), "asking": ("▲", (251, 183, 41)), "passed": ("●", (41, 201, 121)),
         "failed": ("✕", (255, 92, 92)), "waiting": ("○", GREY), "proposed": ("○", GREY), "left-out": ("·", (108, 108, 108))}
STATES = {rgb for _, rgb in MARKS.values()}
GROUPS = [["asking"], ["failed"], ["running", "checking"], ["waiting"], ["proposed"], ["left-out"], ["passed"]]
RUNS = ("running", "asking", "checking")
ROW = re.compile(r"^[│\s]*(▌?)\s*([◐◓◑◒▲●✕○·]?)\s*([a-z][a-z0-9-]*)\s+(" + "|".join(MARKS) + r")(?:\s+(.*?))?\s*│?\s*$")


# What is on the screen

def rows_of(lines):
    """The rows of pieces: place, whether it is selected, mark, id, state, why."""
    out = []
    for y, l in enumerate(lines):
        m = ROW.match(l)
        if m:
            out.append(dict(y=y, chosen=bool(m[1]), mark=m[2], id=m[3], state=m[4], why=(m[5] or "").strip()))
    return out


def head_of(lines, plain=False):
    """The parts of the first row, without the frame. The name is the first of them. plain: as it stands in a pipe."""
    for l in lines[:2]:
        if "conductor" in l:
            return [p.strip(" ─╭╮│▌") for p in l[l.index("conductor"):].split("," if plain else "·")]
    return []


def time_of(text):
    """A length of time such as 5s, 2m05s or 1h 03m, with at most a word before it: its seconds and its smallest unit, else None."""
    m = re.fullmatch(r"(?:[a-z]+ )?((?:\d+ ?[dhms] ?)+)", text)
    if not m:
        return None
    parts = [(int(n), dict(d=86400, h=3600, m=60, s=1)[u]) for n, u in re.findall(r"(\d+) ?([dhms])", m[1])]
    return sum(n * u for n, u in parts), min(u for _, u in parts)


def chosen(lines):
    ids = [r["id"] for r in rows_of(lines) if r["chosen"]]
    return ids[0] if len(ids) == 1 else None


def order(status):
    """The ids of a status in the order of the screen."""
    return [p["id"] for g in GROUPS for p in status["pieces"] if p["state"] in g]


def cells_of(text):
    """How many cells a text takes. Good for text without joined emoji."""
    return sum(0 if unicodedata.category(c) in ("Mn", "Me", "Cf") else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


# Judges of the text

def judge_head(lines, status, paused=None, plain=False):
    s, e = head_of(lines, plain), status["engine"]
    want = ["conductor", e["mode"], f"{sum(p['state'] in RUNS for p in status['pieces'])} run", f"{status['left']} left"]
    bad = [f"the first row does not begin with {want}: {s}"] if s[:4] != want else []
    if ("low" in s) != status["low"]:
        bad.append(f"low is {status['low']}, and the first row says {s}")
    if ("no engine" in s) == e["running"]:
        bad.append(f"the engine runs: {e['running']}, and the first row says {s}")
    if paused and f"paused until {paused}" not in s:
        bad.append(f"the first row does not say 'paused until {paused}': {s}")
    if not paused and any(p.startswith("paused") for p in s):
        bad.append(f"the first row names a pause and there is none: {s}")
    return bad


def judge_why(shown, why, room):
    """room: how many cells are free behind it. Only what has no room is cut."""
    flat, text = " ".join(why.split()), " ".join(shown.removesuffix("…").split())
    if " ".join(shown.split()) == flat or room <= 3 and shown.endswith("…") and flat.startswith(text):
        return []
    return [f"it shows {shown!r} and not {why!r}"]


def judge_time(shown, p, now, late=3):
    """In place of a why: how long a piece has run, or how long it took. late: how old the picture may be, in seconds."""
    got = time_of(shown)
    if not got:
        return [f"it is {p['state']} and shows {shown!r} and not a time"]
    seconds, unit = got
    want = (p["ended"] or now) - p["started"]
    ok = want - unit - (0 if p["ended"] else late) <= seconds <= want + unit
    return [] if ok else [f"it is {p['state']} for {want:.1f} s and shows {shown!r}"]


def judge_rows(lines, status, whole=True):
    """Every piece once, in its group, with its mark, state and why, and one of them selected. whole=False: a part of them
    without a gap, for a list that is longer than the screen."""
    got, want, bad = rows_of(lines), order(status), []
    ids = [r["id"] for r in got]
    first = want.index(ids[0]) if ids and ids[0] in want else 0
    if whole and ids != want or not whole and (not ids or ids != want[first:first + len(ids)]):
        bad.append(f"the rows are {ids} and not {'' if whole else 'a part of '}{want}")
    by = {p["id"]: p for p in status["pieces"]}
    group = {p["id"]: n for n, g in enumerate(GROUPS) for p in status["pieces"] if p["state"] in g}
    for r in got:
        p = by.get(r["id"])
        if not p:
            continue
        if r["state"] != p["state"]:
            bad.append(f"{r['id']} is {r['state']} and not {p['state']}")
        if not r["mark"] or r["mark"] not in MARKS[p["state"]][0]:
            bad.append(f"{r['id']} is {p['state']} and has the mark {r['mark']!r}")
        l = lines[r["y"]].rstrip().rstrip("│")
        said = judge_why(r["why"], p["why"], len(l) - len(l.rstrip())) if p["why"] else judge_time(r["why"], p, time.time())
        bad += [f"{r['id']}: {b}" for b in said]
    for a, b in zip(got, got[1:]):
        same, between = group.get(a["id"]) == group.get(b["id"]), lines[a["y"] + 1:b["y"]]
        if same and between:
            bad.append(f"{a['id']} and {b['id']} are of one group and {len(between)} rows are between them")
        if not same and not any(not l.strip(" │") for l in between):
            bad.append(f"no blank row between the groups of {a['id']} and {b['id']}")
    if want and sum(r["chosen"] for r in got) != 1:
        bad.append(f"{[r['id'] for r in got if r['chosen']]} are selected and not one")
    return bad


def judge_frame(rows, w, h):
    """rows: lists of cells, or texts without joined emoji. A round frame that fills the pane, its right line in one column."""
    if len(rows) != h:
        return [f"{len(rows)} rows and not {h}"]
    bad = []
    for y, r in enumerate(rows):
        wide = len(r) if isinstance(r, list) else cells_of(r)
        want = ("╭", "╮") if y == 0 else ("╰", "╯") if y == h - 1 else ("│▌", "│")
        if wide != w:
            bad.append(f"row {y} has {wide} cells and not {w}: {''.join(r)!r}")
        elif not r[0] or r[0] not in want[0] or r[-1] != want[1]:
            bad.append(f"row {y} begins with {r[0]!r} and ends with {r[-1]!r}: {''.join(r)!r}")
    return bad


def judge_problem(lines, problem):
    """The row under the first one says the problem, cut at the edge."""
    at = next((y for y, l in enumerate(lines[:2]) if "conductor" in l), len(lines))
    first = next((u for l in lines[at + 1:at + 4] if (u := l.strip(" │▌✕▲"))), "")
    text = " ".join(first.rstrip("…").split())
    ok = len(text) >= 8 and " ".join(problem.split()).startswith(text)
    return [] if ok else [f"under the first row stands {first!r} and not {problem!r}"]


# Judges of bytes

class Vt:
    """As much of a terminal as a program needs that draws its own rows. What it does not know is in unknown."""
    TOKEN = re.compile(r"\x1b\[([<-?]*)([0-9;:]*)([ -/]*)([@-~])|\x1b[\]PX^_].*?(?:\x07|\x1b\\)|\x1b[ -/]*[0-~]|.", re.S)

    def __init__(self, w, h):
        self.w, self.h, self.y, self.x, self.fg, self.bg = w, h, 0, 0, None, None
        self.modes, self.pushed, self.unknown, self.palette, self.saved, self.outside = {}, 0, set(), [], (0, 0), ""
        self.frames, self.styled = 0, False
        self.grid = [self.blank() for _ in range(h)]

    def blank(self):
        return [(" ", None, self.bg)] * self.w

    def feed(self, data):
        for m in self.TOKEN.finditer(data.decode(errors="replace")):
            t = m[0]
            if m[4]:
                self.csi(m[1], m[2], m[3], m[4])
            elif t[0] == "\x1b":
                if re.match(r"\x1b\](4|1[0-9]|104|11[0-9])[;\x07\x1b]", t):
                    self.palette.append(t)
                elif t == "\x1b7":
                    self.saved = self.y, self.x
                elif t == "\x1b8":
                    self.y, self.x = self.saved
                elif len(t) == 1:
                    self.unknown.add(t)
            elif t == "\r":
                self.x = 0
            elif t == "\n":
                self.down()
            elif t == "\b":
                self.x = max(self.x - 1, 0)
            elif t < " " or "\x7f" <= t < "\xa0":
                self.unknown.add(t)
            else:
                self.put(t)
        return self

    def down(self):
        if self.y == self.h - 1:
            self.grid = self.grid[1:] + [self.blank()]
        else:
            self.y += 1

    def put(self, c):
        if not self.modes.get("2026"):
            self.outside += c
        row, last, n = self.grid[self.y], self.x - 1, cells_of(c)
        while last > 0 and row[last][0] == "":
            last -= 1
        joins = n == 0 or "\N{EMOJI MODIFIER FITZPATRICK TYPE-1-2}" <= c <= "\N{EMOJI MODIFIER FITZPATRICK TYPE-6}"
        if last >= 0 and (joins or row[last][0].endswith("\N{ZERO WIDTH JOINER}")):
            row[last] = (row[last][0] + c, *row[last][1:])
            return
        if self.x + n > self.w:
            self.x = 0
            self.down()
            row = self.grid[self.y]
        for i in range(n):
            row[self.x + i] = ("" if i else c, self.fg, self.bg)
        self.x += n

    def csi(self, private, args, mid, end):
        n = [int(a) if a.isdigit() else 0 for a in args.split(";")]
        one = n[0] or 1
        if private == "?" and end in "hl":
            for a in args.split(";"):
                self.modes[a] = end == "h"
                self.frames += a == "2026" and end == "l"
        elif private or mid:
            self.pushed += (private == ">" and end == "u") - (private == "<" and end == "u")
        elif end == "m":
            self.sgr(args)
        elif end in "Hf":
            self.y, self.x = min(one, self.h) - 1, min((n[1] if len(n) > 1 else 0) or 1, self.w) - 1
        elif end in "ABCDEF":
            dy, dx = dict(A=(-1, 0), B=(1, 0), C=(0, 1), D=(0, -1), E=(1, 0), F=(-1, 0))[end]
            self.y = min(max(self.y + dy * one, 0), self.h - 1)
            self.x = 0 if end in "EF" else min(max(self.x + dx * one, 0), self.w - 1)
        elif end in "G\x60":
            self.x = min(one, self.w) - 1
        elif end == "d":
            self.y = min(one, self.h) - 1
        elif end in "JKX":
            x = min(self.x, self.w - 1)  # after the last column the cursor still stands on it
            a, b = (x, x + one) if end == "X" else (x if n[0] == 0 else 0, x + 1 if n[0] == 1 else self.w)
            self.grid[self.y][a:b] = self.blank()[a:b]
            for y in range(self.h) if end == "J" else ():
                if n[0] >= 2 or n[0] == 0 and y > self.y or n[0] == 1 and y < self.y:
                    self.grid[y] = self.blank()
        elif end == "s":
            self.saved = self.y, self.x
        elif end == "u":
            self.y, self.x = self.saved
        elif end not in "cnqtrhl":
            self.unknown.add(end)

    def sgr(self, args):
        a = [int(x or 0) for x in re.sub(r"([34]8):2:(\d*:\d+:\d+:\d+)", lambda m: f"{m[1]};2;" + ";".join(m[2].split(":")[1:]), args)
             .replace(":", ";").split(";")]
        self.styled = True
        while a:
            c = a.pop(0)
            if c == 0:
                self.fg = self.bg = None
                self.styled = bool(a)
            elif c in (38, 48) and a[:1] == [2] and len(a) > 3:
                rgb = tuple(a[1:4])
                del a[:4]
                if c == 38:
                    self.fg = rgb
                else:
                    self.bg = rgb
            elif c in (38, 48) or 30 <= c <= 37 or 40 <= c <= 47 or 90 <= c <= 107:
                self.palette.append(f"ESC[{args}m")
                a = []
            elif c == 39:
                self.fg = None
            elif c == 49:
                self.bg = None

    def lines(self):
        return ["".join(c[0] for c in r).rstrip() for r in self.grid]


def turn(rgb):
    """Where in the turn of 56 cells a colour stands, or None if it is not on the way between the three."""
    best = None
    for i, a in enumerate(TURN):
        d = [q - p for p, q in zip(a, TURN[(i + 1) % 3])]
        t = min(max(sum((c - p) * e for c, p, e in zip(rgb, a, d)) / sum(e * e for e in d), 0), 1)
        off = max(abs(p + t * e - c) for p, e, c in zip(a, d, rgb))
        if off <= 3 and (best is None or off < best[0]):
            best = off, (i + t) / 3 * 56
    return best and best[1]


def judge_glow(cells, in_ph):
    """cells: (y, x, colour) of all that glows. Without ph the place decides, wherever the turn begins."""
    if in_ph:
        return [f"({y}, {x}) glows and has {c} and not {GLOW}" for y, x, c in cells if c != GLOW][:3]
    bad, begin = [], None
    for y, x, c in cells:
        t = turn(c) if c else None
        if t is None:
            bad.append(f"({y}, {x}) glows and has {c}, which is not between purple, blue and pink")
            continue
        off = t - (x + y)
        begin = off if begin is None else begin
        if abs((off - begin + 28) % 56 - 28) > 1:
            bad.append(f"({y}, {x}) has {c}, {(off - begin) % 56:.1f} cells away from its place in the turn")
    return bad[:3]


def judge_colours(vt, in_ph, screen=True):
    """Every cell of a settled picture. screen=False: the output of status or report, without a frame and a selection."""
    bad, glows = [], []

    def glow(c):
        return c == GLOW if in_ph else c is not None and c not in TEXT | STATES and turn(c) is not None
    for y, r in enumerate(vt.grid):
        at = "".join(c[0] or "\0" for c in r).find("conductor") if y < 2 else -1
        for x, (c, fg, bg) in enumerate(r):
            if screen and c and c in "╭╮╰╯─│▌" or 0 <= at <= x < at + 9:
                glows.append((y, x, fg))
            elif c.strip() and fg not in TEXT | STATES and not glow(fg):
                bad.append(f"({y}, {x}) {c!r} has the colour {fg}")
            if bg not in (None, GROUND, CHOSEN):
                bad.append(f"({y}, {x}) has the ground {bg}")
    bad += judge_glow(glows, in_ph) if glows else ["nothing glows, not even the name"]
    for r in rows_of(vt.lines()):
        (_, mark), *rest = [(x, c) for x, c in enumerate(vt.grid[r["y"]]) if c[0].strip() and c[0] not in "│▌"]
        if mark[0] not in MARKS[r["state"]][0] or mark[1] != MARKS[r["state"]][1]:
            bad.append(f"{r['id']} is {r['state']} and its mark is {mark[0]!r} in {mark[1]}")
        if any(glow(c[1]) for _, c in rest):
            bad.append(f"the text of {r['id']} glows")
        grounds = {c[2] for _, c in rest[:len(r["id"] + r["state"])]}
        if screen and (r["chosen"] and grounds != {CHOSEN} or not r["chosen"] and CHOSEN in grounds):
            bad.append(f"{r['id']} is {'' if r['chosen'] else 'not '}selected and its ground is {grounds}")
    return bad


def judge_keys(vt, in_ph):
    """The bottom line or the row above it names the keys: their letters glow and what they do does not."""
    glows, words = [], []
    for y in (vt.h - 2, vt.h - 1):
        for x, (c, fg, _) in enumerate(vt.grid[y]):
            lit = fg == GLOW if in_ph else fg is not None and fg not in TEXT | STATES and turn(fg) is not None
            c = " " if not c.strip() or c in "╭╮╰╯─│▌" else c
            glows.append(c if lit else " ")
            words.append(" " if lit else c)
    lit = "".join(glows)
    keys = set(re.findall(r"Enter|⏎|↵", lit)) | set(re.sub(r"Enter|C-c|Escape|Esc", " ", lit)) - {" "}
    bad = [f"the key {k} does not glow at the bottom: {' '.join(lit.split())!r}" for k in "jkaq" if k not in keys]
    if not keys & {"Enter", "⏎", "↵"}:
        bad.append(f"the key Enter does not glow at the bottom: {' '.join(lit.split())!r}")
    return bad + ["the bottom does not say what the keys do"] * (not re.search(r"[a-z]{3}", "".join(words)))


def judge_stream(vt, screen=True):
    """All that was ever written: no palette, nothing drawn outside of synchronised output, nothing we do not know."""
    bad = [f"a palette colour: {p!r}" for p in vt.palette[:3]] + [f"an unknown sequence or character: {u!r}" for u in sorted(vt.unknown)[:3]]
    if screen and not vt.frames:
        bad.append("no synchronised output")
    if screen and vt.outside.strip():
        bad.append(f"drawn outside of synchronised output: {vt.outside.strip()[:60]!r}")
    if vt.modes.get("2026"):
        bad.append("synchronised output was not ended")
    return bad


def judge_left(vt):
    """After the end every mode is as in a new terminal: the cursor (25) and the wrap (7) on, all others off."""
    bad = [f"the mode ?{m} stays {'on' if on else 'off'}" for m, on in vt.modes.items() if on != (m in ("25", "7"))]
    if vt.pushed:
        bad.append(f"{vt.pushed} keyboard modes were not taken back")
    if vt.styled:
        bad.append("a colour or a style stays on")
    return bad


def judge_plain(data):
    """Bytes for a pipe: no escape and no control character but the newline, which may be CR LF at a terminal."""
    bad = sorted(set(re.findall(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]", data.decode().replace("\r\n", "\n"))))
    return [f"control characters {bad}: {data[:120]!r}"] if bad else []


def judge_no_colour(data):
    full = re.findall(rb"\x1b\[[0-9;:]*[34]8[;:]2[0-9;:]*m", data)
    return [f"a colour: {c!r}" for c in Vt(200, 50).feed(data).palette[:3] + full[:3]]


def judge_quiet(before, after, written, marks, times=()):
    """marks: the places (y, x) that may turn, times: those where a time counts, whose row may be drawn anew. Nothing else changes or is written."""
    moved = {(y, x) for y, (a, b) in enumerate(zip(before, after)) for x, (p, q) in enumerate(zip(a, b)) if p != q}
    bad = [f"cells changed that are no turning mark: {sorted(moved - set(marks) - set(times))[:5]}"] if moved - set(marks) - set(times) else []
    if not marks and not times and written:
        bad.append(f"{len(written)} bytes were written with nothing going on: {written[:60]!r}")
    text = Vt.TOKEN.sub(lambda m: m[0] if len(m[0]) == 1 else "", written.decode(errors="replace"))
    counts = {c[0] for y in {y for y, _ in times} for c in before[y]} | set("0123456789dhms " if times else "")
    if set(text) - set("◐◓◑◒\r\n") - counts:
        bad.append(f"more than the mark was written: {text[:60]!r}")
    return bad


def judge_columns(text, words):
    """words: for each row its id and the word that stands in the next column. Both stand under each other."""
    seen, bad = set(), []
    for id, word in words:
        m = re.search(rf"^(.*?)(?<![\w-]){re.escape(id)}(?![\w-])(.*?)(?<![\w-]){re.escape(word)}(?![\w-])", text, re.M)
        if m:
            seen.add((cells_of(m[1]), cells_of(m[1] + id + m[2])))
        else:
            bad.append(f"no row with {id} and {word}")
    return bad + ([f"the columns begin at {sorted(seen)}"] if len(seen) > 1 else [])


# Judges of numbers and shapes

def judge_report(got, want, slack=1.0):
    """want: busy, idle_with_work, idle_empty in seconds, and runs as (id, attempt, start, end, result)."""
    bad = [f"{k} is {got[k]} and not {want[k]}" for k in ("busy", "idle_with_work", "idle_empty") if abs(got[k] - want[k]) > slack]
    whole, parts = got["until"] - got["since"], got["busy"] + got["idle_with_work"] + got["idle_empty"]
    if abs(whole - parts) > 0.01:
        bad.append(f"the three add up to {parts} and the whole is {whole}")

    def near(a, b):
        return a is b is None or None not in (a, b) and abs(a - b) <= slack
    runs = sorted((r["id"], r["attempt"], r["result"] or "", r["start"], r["end"]) for r in got["runs"])
    wants = sorted((i, n, r or "", s, e) for i, n, s, e, r in want["runs"])
    if [r[:3] for r in runs] != [r[:3] for r in wants]:
        return bad + [f"the runs are {[r[:3] for r in runs]} and not {[r[:3] for r in wants]}"]
    return bad + [f"the run {a} and not {b}" for a, b in zip(runs, wants) if not near(a[3], b[3]) or not near(a[4], b[4])]


NUM, NONE = (int, float), type(None)
PIECE = dict(id=str, folder=str, agent=(str, NONE), model=(str, NONE), args=[str], brief=(str, NONE), check=str, after=[str],
             project=str, filler=bool, timeout=NUM)
STATUS = dict(engine=dict(running=bool, pid=(int, NONE), mode=str, paused_until=(*NUM, NONE), problem=str),
              settings=dict(all=int, project=int, tries=int, starts=int, low=int, agents=str), left=int, low=bool,
              pieces=[dict(state=str, why=str, approved=bool, pane=(str, NONE), attempt=(int, NONE), started=(*NUM, NONE),
                           ended=(*NUM, NONE), **PIECE)])
REPORT = dict(since=NUM, until=NUM, busy=NUM, idle_with_work=NUM, idle_empty=NUM,
              runs=[dict(id=str, attempt=int, start=NUM, end=(*NUM, NONE), result=(str, NONE), why=str)])


def judge_shape(value, shape, at="it"):
    if isinstance(shape, dict):
        if not isinstance(value, dict):
            return [f"{at} is no object"]
        bad = [f"{at} has the keys {sorted(set(value) ^ set(shape))} too many or too few"] if set(value) != set(shape) else []
        return bad + [b for k in shape if k in value for b in judge_shape(value[k], shape[k], f"{at}.{k}")]
    if isinstance(shape, list):
        if not isinstance(value, list):
            return [f"{at} is no list"]
        return [b for n, v in enumerate(value) for b in judge_shape(v, shape[0], f"{at}[{n}]")]
    kinds = shape if isinstance(shape, tuple) else (shape,)
    ok = isinstance(value, kinds) and (bool in kinds or not isinstance(value, bool))  # True is an int for Python, not for JSON
    return [] if ok else [f"{at} is {value!r}"]


def right(complaints, what=""):
    assert not complaints, f"{what}: " * bool(what) + "; ".join(complaints[:4])
