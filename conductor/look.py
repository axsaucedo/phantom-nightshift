"""The look of docs/look.md: its colours and marks, text cut and padded by cells, and foreign text made safe. A row is a list of runs, (text, style)."""
import os, re, shlex, sys, time, unicodedata

NEON, DEEP, CHOSEN = (184, 44, 255), (55, 13, 77), (50, 34, 77)
STOPS, TURN = ((168, 112, 255), (0, 176, 255), (255, 94, 135), (168, 112, 255)), 56
BLUE, GREY = (79, 163, 255), (138, 138, 138)
COLOURS = {"text": (230, 230, 230), "names": (176, 176, 186), "dim": (150, 150, 150), "faint": (112, 112, 120),
           "running": BLUE, "checking": BLUE, "asking": (251, 183, 41), "passed": (41, 201, 121), "failed": (255, 92, 92),
           "waiting": GREY, "proposed": GREY, "left-out": (108, 108, 108), "cut-off": GREY, "stopped": GREY, "limit": GREY}
TURNING = "◐◓◑◒"
MARKS = {"asking": "▲", "passed": "●", "failed": "✕", "left-out": "·"}
# Letters for Python, but a terminal shows nothing for them, or joins them to the letter before and may count the cells in another way than we do.
JOINING = re.compile("[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u3164\ufe00-\ufe0f\uffa0\U0001f3fb-\U0001f3ff\U000e0100-\U000e01ef]")


def visible(text):
    """Any text that is not ours: control characters, and those that turn, hide or join text, as escapes."""
    return "".join(c if c.isprintable() and not JOINING.match(c) else c.encode("unicode_escape", "surrogatepass").decode() for c in str(text))


def coloured():
    # An empty NO_COLOR does not count, says no-color.org.
    return sys.stdout.isatty() and os.environ.get("TERM", "dumb") != "dumb" and not os.environ.get("NO_COLOR")


def cell(c):
    """How many cells a letter takes. The later parts of a Korean letter written in parts stand in the cells of the first."""
    if unicodedata.category(c) in ("Mn", "Me") or "\u1160" <= c <= "\u11ff" or "\ud7b0" <= c <= "\ud7ff":
        return 0
    return 2 if unicodedata.east_asian_width(c) in "WF" else 1


def cells(text):
    return sum(map(cell, text))


def split(text, width):
    """As much of a text as goes into so many cells, and the rest."""
    for i, c in enumerate(text):
        width -= cell(c)
        if width < 0:
            return text[:i], text[i:]
    return text, ""


def wrap(text, width):
    rows = []
    while text:
        # One letter at least, or a wide one in one cell would never end. Between two words if there is a place for it.
        row = split(text, width)[0] or text[0]
        space = row.rfind(" ") + 1
        if len(row) < len(text) and space > len(row) // 2:
            row = row[:space]
        rows.append(row)
        text = text[len(row):]
    return rows or [""]


def fit(runs, width):
    """The runs in exactly so many cells: cut with … or filled up."""
    out, room = [], max(width, 0)
    cut = sum(cells(text) for text, _ in runs) > room > 0
    for text, style in runs:
        text, rest = split(text, room - cut)
        out.append((text, style))
        room -= cells(text)
        if rest:
            break
    if cut:
        out.append(("…", style))
        room -= 1
    return out + [(" " * room, None)]


def place(x, y):
    """The colour that glows at a place where no shader makes one."""
    turn = (x + y) / TURN % 1 * 3
    a, b = STOPS[int(turn)], STOPS[int(turn) + 1]
    return tuple(round(p + (q - p) * (turn % 1)) for p, q in zip(a, b))


def paint(runs, x=0, y=0, ground=None):
    """The runs as text for the terminal. What glows has one colour in a pane of ph, whose shader finds it; elsewhere each letter has the colour of its place."""
    if not coloured():
        return "".join(text for text, _ in runs)
    out, neon = [], "PH_PANE" in os.environ
    for text, style in runs:
        glows, under = style in ("glow", "name"), DEEP if style == "name" else ground
        begin = "\x1b[0" + ";1" * (style == "name") + (";48;2;%d;%d;%d" % under if under else "")
        for part in text if glows and not neon else [text]:
            ink = COLOURS.get(style) or glows and (NEON if neon else place(x, y))
            out.append(begin + (";38;2;%d;%d;%d" % ink if ink else "") + "m" + part)
            x += cells(part)
    return "".join(out) + "\x1b[0m"


def span(seconds):
    s = max(int(seconds), 0)
    return f"{s}s" if s < 60 else f"{s // 60}m{s % 60:02}s" if s < 3600 else f"{s // 3600}h{s // 60 % 60:02}m"


def mark(state, turn=0):
    return TURNING[turn % 4] if state in ("running", "checking") else MARKS.get(state, "○")


def head(seen, run=None, left=None):
    """The words of the first row. The two numbers can be given, for while they count."""
    engine = seen["engine"]
    if run is None:
        run, left = running(seen), seen["left"]
    words = ["conductor", engine["mode"], f"{run} run", f"{left} left"] + ["no engine"] * (not engine["running"])
    if engine["paused_until"]:
        words.append("paused until " + time.strftime("%H:%M", time.localtime(engine["paused_until"])))
    return words + ["low"] * seen["low"]


def running(seen):
    return sum(p["state"] in ("running", "asking", "checking") for p in seen["pieces"])


def title(words):
    return [(f" {words[0]} ", "name")] + [run for w in words[1:] for run in (("· ", "faint"), (w + " ", "text"))]


def row(p, width, now, turn=0):
    """A piece in one row: mark, id, state, why. One that runs or has passed has no why, so its time stands there."""
    why, style = visible(p["why"]), "text" if p["state"] in ("asking", "failed") else "dim"
    if not why and p["started"]:
        why, style = "took " + span(p["ended"] - p["started"]) if p["ended"] else "for " + span(now - p["started"]), "faint"
    quiet = p["state"] in ("passed", "left-out")
    return [(mark(p["state"], turn) + " ", p["state"]), (split(p["id"], width)[0].ljust(width) + "  ", "names" if quiet else "text"), (f"{p['state']:8}  ", p["state"]), (why, style)]


def fields(piece):
    """(key, text) for each row that shows a piece in full. Each line of a brief is a row behind '| ', so that none can pass for a field."""
    for key in ("folder", "project", "agent", "model", "args", "brief", "check", "after", "filler", "timeout"):
        value = piece[key]
        if key == "brief" and value is not None:
            for i, line in enumerate(value.split("\n")):
                yield "" if i else key, "| " + visible(line)
            continue
        if key == "args":
            value = shlex.join(value)
        elif key == "after":
            value = ", ".join(value)
        elif key == "filler":
            value = "yes" if value else "no"
        elif key == "timeout":
            value = f"{value} s"
        yield key, visible("none" if value is None else value)
