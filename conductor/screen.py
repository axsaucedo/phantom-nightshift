"""The screen of docs/contract.md. It writes its rows itself, since curses can set the colours of docs/look.md only by changing the palette, where ph keeps its numbers for the shader."""
import base64, contextlib, functools, os, re, select, signal, subprocess, sys, termios, threading, time, tty

from conductor import log, look
from conductor.look import visible

GROUPS = ("asking",), ("failed",), ("running", "checking"), ("waiting",), ("proposed",), ("left-out",), ("passed",)
MOVE = 0.2  # seconds
OPEN = "\x1b[?1049h\x1b[?25l\x1b[?7l"
CLOSE = "\x1b[?2026l\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l\x1b]7501;state=clear\x1b\\"
KEY = re.compile(rb"\x1b[\[O][0-9;]*([A-Za-z~])|(.)", re.S)
ARROWS = {b"A": "up", b"B": "down"}
KEYS = {b"k": "up", b"j": "down", b"\r": "enter", b"\n": "enter", b"a": "a", b"q": "q", b"\x1b": "escape", b"\x03": "end"}
SIGNALS = signal.SIGTERM, signal.SIGHUP, signal.SIGINT
FIRST = ("Nothing is in the list yet. In a shell:", "", "conductor add hello --check 'make test'", "conductor approve", "conductor start")


def usable():
    return sys.stdin.isatty() and sys.stdout.isatty() and os.environ.get("TERM", "dumb") != "dumb"


def send(text):
    data = text.encode(errors="replace")
    while data:
        data = data[os.write(1, data):]


def asks(seen):
    """What ph is to show for our pane."""
    asking, text = [p for p in seen["pieces"] if p["state"] == "asking"], ""
    if asking:
        more = f", {len(asking) - 1} more ask" if len(asking) > 1 else ""
        # ph drops a message that is too long.
        text = f"{asking[0]['id']} asks: {visible(asking[0]['why'])}"[:200 - len(more)] + more
    elif seen["low"]:
        text = f"{seen['left']} left"
    state = "blocked:kind=question:msg=" + base64.b64encode(text.encode()).decode() if text else "clear"
    return f"\x1b]7501;state={state}\x1b\\"


def job(p):
    """(the name of the last job of the last attempt that has an output, its file)"""
    folder = f"{log.folder()}/runs/{p['id']}/{p['attempt']}"
    with contextlib.suppress(OSError):
        for name in sorted(os.listdir(folder), reverse=True):
            if os.path.isfile(f"{folder}/{name}/output"):
                return name, f"{folder}/{name}/output"
    return None, None


@functools.lru_cache(maxsize=1)
def output(path, stamp, width):
    """The end of a file in rows. It is kept, since a scroll asks for it with every frame."""
    with open(path, "rb") as f:
        f.seek(max(os.fstat(f.fileno()).st_size - 100_000, 0))
        text = f.read().decode(errors="replace")
    return [row for line in text.removesuffix("\n").split("\n") for row in look.wrap(visible(line), width)]


class Screen:
    def __init__(self, view):
        self.view = view
        # new comes from the thread that looks; a frame and a key take it whole, at their start.
        self.seen = self.new = view()
        self.at = self.full = None  # ids: the selected piece, and the one that is shown in full
        self.index = self.top = self.scroll = 0
        self.note, self.spot = "", ""
        self.places, self.moving = {}, False
        self.shown, self.said, self.afresh = [], "", True

    def glide(self, what, goal):
        """Where a thing is on its way to its goal: fast first, then settling. The state has changed already, only the drawing follows."""
        def where(old, goal, since):
            return goal - (goal - old) * max(1 - (self.now - since) / MOVE, 0) ** 3
        old, last, since = self.places.get(what, (goal, goal, 0))
        if last != goal:
            old, last, since = where(old, last, since), goal, self.now
        self.places[what] = old, last, since
        self.moving = self.moving or self.now - since < MOVE and old != goal
        return round(where(old, goal, since))

    def order(self):
        """The pieces as they stand on the screen, None between two groups. It also finds the selected one again."""
        groups = [[p for p in self.seen["pieces"] if p["state"] in group] for group in GROUPS]
        lines = [p for group in groups if group for p in (None, *group)][1:]
        ids = [p["id"] for p in lines if p]
        if self.at not in ids:
            self.at = ids[min(self.index, len(ids) - 1)] if ids else None
        self.index = ids.index(self.at) if ids else 0
        if self.full not in ids:
            self.full = None
        return lines, ids

    def list(self, width, room):
        lines, ids = self.order()
        if not ids:
            pad = [[]] * max((room - len(FIRST)) // 2, 0)
            return [(line, None) for line in pad + [[(" " * max((width - 39) // 2, 1) + text, "text" if text.startswith("conductor") else "dim")] for text in FIRST]]
        at = next(y for y, p in enumerate(lines) if p and p["id"] == self.at)
        self.top = max(min(self.top, at, len(lines) - room), at - room + 1, 0)
        self.spot = f"{self.index + 1}/{len(ids)}" if len(lines) > room else ""
        top = self.glide("top", self.top)
        bar = self.glide("bar", at) - top
        # A piece may be called "left" or "bar" too, so its key is not only its name.
        rows = {self.glide(("piece", p["id"]), y) - top: p for y, p in enumerate(lines) if p}
        wide = max(min(max(map(len, ids)), width - 17), 1)
        out = []
        for y in range(room):
            runs = look.row(rows[y], wide, time.time(), int(self.now * 5)) if y in rows else []
            out.append(([("▌", "glow") if y == bar else (" ", None)] + runs, look.CHOSEN if y == bar else None))
        return out

    def sheet(self, width, room):
        """A piece in full: long lines are wrapped and not cut."""
        p = next(p for p in self.seen["pieces"] if p["id"] == self.full)
        lines = [[(" ", None), *look.row({**p, "why": ""}, len(p["id"]), time.time(), int(self.now * 5))], []]
        for key, text in [("why", visible(p["why"]))] * bool(p["why"]) + list(look.fields(p)):
            for i, part in enumerate(look.wrap(text, width - 12)):
                lines.append([(f" {'' if i else key:9}", "faint"), (part, "text")])
        name, path = job(p)
        lines += [[], [(f" output of attempt {p['attempt']}, {name}" if path else " no output yet", "faint")]]
        with contextlib.suppress(OSError):
            lines += [[(" " + row, "names")] for row in output(path, os.stat(path).st_mtime_ns, width - 2)] if path else []
        self.scroll = max(min(self.scroll, len(lines) - room), 0)
        self.spot = f"{min(self.scroll + room, len(lines))}/{len(lines)}" if len(lines) > room else ""
        first = self.glide("scroll", self.scroll)
        return [(runs, None) for runs in lines[first:first + room]]

    def rows(self, w, h):
        """Every row of the pane as text."""
        framed = w >= 20 and h >= 5
        inner = w - 2 if framed else w
        words = look.title(look.head(self.seen, self.glide("run", look.running(self.seen)), self.glide("left", self.seen["left"])))
        problem = self.seen["engine"]["problem"]
        above = [([(" ✕ " + visible(problem), "failed")], None)] * bool(problem) + [([(" " + self.note, "text")], None)] * bool(self.note)
        above += [([], None)] * (framed and h >= 12)
        room = max(h - (2 if framed else 1) - len(above), 0)
        self.order()
        body = above + (self.sheet if self.full else self.list)(inner, room)
        if not framed:
            return [look.paint(look.fit(runs, w), 0, y, ground) for y, (runs, ground) in enumerate([(words, None), *body][:h])]

        def line(left, runs, right, y):
            used = sum(look.cells(text) for text, _ in runs)
            runs = runs if used <= w - 3 else look.fit(runs, w - 3)
            return look.paint([(left + "─", "glow"), *runs, ("─" * (w - 3 - used) + right, "glow")], 0, y)
        keys = (("j k", "scroll"), ("q", "back")) if self.full else (("j k", "move"), ("Enter", "open"), ("a", "approve"), ("q", "leave"))
        foot = [run for i, (key, what) in enumerate(keys) for run in ((" · " if i else " ", "faint"), (key, "glow"), (" " + what, "dim"))] + [(" ", None)]
        free = w - 6 - sum(look.cells(text) for text, _ in foot) - len(self.spot)
        if self.spot and free > 0:
            foot += [("─" * free, "glow"), (f" {self.spot} ", "faint")]
        out = [line("╭", words, "╮", 0)]
        for y in range(1, h - 1):
            runs, ground = body[y - 1] if y <= len(body) else ([], None)
            # The right line has its place by number: a letter that ph counts in another way than we do then moves nothing but itself.
            out.append(look.paint([("│", "glow")], 0, y) + look.paint(look.fit(runs, inner - 1) + [(" ", None)], 1, y, ground) + f"\x1b[{y + 1};{w}H" + look.paint([("│", "glow")], w - 1, y))
        return out + [line("╰", foot, "╯", h - 1)]

    def draw(self):
        """Writes the rows that changed, then what ph is to know."""
        self.now, self.moving, self.seen = time.monotonic(), False, self.new
        out = ""
        if self.afresh:
            self.afresh, self.shown, out = False, [], "\x1b[2J"
        size = os.get_terminal_size(1)
        w, h = size.columns or 80, size.lines or 24
        rows = self.rows(w, h)
        for y, row in enumerate(rows):
            if y >= len(self.shown) or self.shown[y] != row:
                out += f"\x1b[{y + 1};1H\x1b[2K" + row
        self.shown = rows
        said = asks(self.seen)
        out = f"\x1b[?2026h{out}\x1b[?2026l" if out else ""
        if said != self.said:
            out, self.said = out + said, said
        send(out)

    def pause(self):
        """How long until the next frame, None if nothing moves."""
        if self.moving:
            return 0.016
        return 0.2 - self.now % 0.2 + 0.002 if any(p["state"] in ("running", "checking") for p in self.seen["pieces"]) else None

    def press(self, key):
        """True to go on."""
        self.note = ""
        _, ids = self.order()
        step = {"up": -1, "down": 1}.get(key, 0)
        if key == "end" or key == "q" and not self.full:
            return False
        if self.full:
            self.scroll = max(self.scroll + step, 0)
            if key in ("q", "escape"):
                self.full = None
        elif ids:
            self.at = ids[max(min(self.index + step, len(ids) - 1), 0)]
            p = next(p for p in self.seen["pieces"] if p["id"] == self.at)
            if key == "enter" and p["pane"]:
                self.focus(p["pane"])
            elif key == "enter":
                self.full, self.scroll = self.at, 0
                self.places.pop("scroll", None)
            elif key == "a" and p["state"] == "proposed":
                self.approve(self.at)
        return True

    def focus(self, pane):
        env = {**os.environ, "PH_SOCK": os.environ.get("PH_SOCK") or os.path.expanduser("~/.ph/ph.sock")}
        try:
            r = subprocess.run(["ph", "focus", pane], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=10)
            self.note = visible(r.stderr.strip() or "ph focus failed") if r.returncode else ""
        except (OSError, subprocess.TimeoutExpired) as e:
            self.note = visible(e)

    def approve(self, id):
        self.leave()
        # What was typed before the piece is shown must not count as a yes to it.
        termios.tcflush(0, termios.TCIFLUSH)
        # C-c there ends the question and not the screen. Not SIG_IGN, which the child would inherit.
        before = signal.signal(signal.SIGINT, lambda *_: None)
        try:
            code = subprocess.run([sys.executable, os.path.abspath(sys.argv[0]), "approve", id]).returncode
        finally:
            signal.signal(signal.SIGINT, before)
        self.note = f"{id} was not approved" if code else ""
        self.new = self.view()
        self.enter()

    def enter(self):
        self.afresh, self.said = True, ""
        tty.setraw(0, termios.TCSANOW)
        send(OPEN)

    def leave(self):
        with contextlib.suppress(OSError):
            send(CLOSE)
        with contextlib.suppress(termios.error):
            termios.tcsetattr(0, termios.TCSANOW, self.before)

    def watch(self, wake):
        """Looks at the list beside the keys: a slow look must not hold up a key."""
        while True:
            time.sleep(float(os.environ.get("CONDUCTOR_TICK") or 1))
            try:
                new = self.view()
            except Exception as e:
                new = {**self.new, "engine": {**self.new["engine"], "problem": str(e)}}
            if new != self.new:
                self.new = new
                with contextlib.suppress(BlockingIOError):
                    os.write(wake, b"x")

    def run(self):
        self.before = termios.tcgetattr(0)
        woken, wake = os.pipe()
        os.set_blocking(wake, False)

        def end(*_):
            # ph close hangs up twice, and the second must not cut the first one's cleaning short.
            for s in SIGNALS:
                signal.signal(s, signal.SIG_IGN)
            raise SystemExit(0)
        for s in SIGNALS:
            signal.signal(s, end)
        # Each time, also when the size is the old one again: the terminal has lost what did not fit in between. The byte to 'wake' ends the wait.
        signal.signal(signal.SIGWINCH, lambda *_: setattr(self, "afresh", True))
        signal.set_wakeup_fd(wake, warn_on_full_buffer=False)
        threading.Thread(target=self.watch, args=(wake,), daemon=True).start()
        try:
            self.enter()
            while True:
                self.draw()
                ready = select.select([0, woken], [], [], self.pause())[0]
                if woken in ready:
                    os.read(woken, 4096)
                for key in keys() if 0 in ready else ():
                    if not self.press(key):
                        return
                    if key == "a":
                        break  # what came with it was typed before the question
        finally:
            for s in SIGNALS:
                signal.signal(s, signal.SIG_IGN)
            self.leave()


def keys():
    try:
        data = os.read(0, 1024)
    except OSError:
        data = b""
    if not data:
        return ["end"]
    # The rest of an arrow may come a moment later. Escape alone has no rest.
    while re.search(rb"\x1b([\[O][0-9;]*)?\Z", data) and select.select([0], [], [], 0.05)[0]:
        data += os.read(0, 1024)
    return [ARROWS.get(m[1]) if m[1] else KEYS.get(m[2]) for m in KEY.finditer(data)]
