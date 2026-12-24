#!/usr/bin/env python3
"""A test tool: a tiny conductor with a screen, to try the checks of the view before the real one is there.

It is no model for the real one: no wrapper, no tries, no recovery, no motion. PLANTED names one fault, or none.
"""
import base64, fcntl, hashlib, json, os, re, select, signal, struct, subprocess, sys, termios, time, tty, unicodedata

FAULT = os.environ.get("PLANTED", "none")
FAULTS = "none notime wrongtime nowrap typed dots marked asksaway late cutstart kind keys nocolour last long greyless palette unsynced restless order loses leaves wrap raw deadkeys noblock sums since focus wide size colour json".split()
assert FAULT in FAULTS, FAULT
f = FAULT.__eq__
DIR, LOG, TICK = os.environ["CONDUCTOR_DIR"], os.environ["CONDUCTOR_DIR"] + "/log.jsonl", float(os.environ.get("CONDUCTOR_TICK", 1))
KEYS = ["id", "folder", "agent", "model", "args", "brief", "check", "after", "project", "filler", "timeout"]
DEFAULT = dict(agent=None, model=None, args=[], brief=None, after=[], filler=False, timeout=7200)
MARKS = dict(running=("◐", (79, 163, 255)), checking=("◐", (79, 163, 255)), asking=("▲", (251, 183, 41)), passed=("●", (41, 201, 121)),
             failed=("✕", (255, 92, 92)), waiting=("○", (138, 138, 138)), proposed=("○", (138, 138, 138)))
MARKS["left-out"] = ("·", (108, 108, 108))
GROUP = ["asking", "failed", "running", "waiting", "proposed", "left-out", "passed"]
LIVE = ("running", "asking", "checking")
IN_PH = "PH_PANE" in os.environ


def digest(p):
    return hashlib.sha256(json.dumps(p, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def replay():
    s = dict(pieces={}, ok={}, tries={}, mode="go", until=None, problem="", events=[],
             settings=dict(all=3, project=1, tries=2, starts=40, low=3, agents="off"))
    data = open(LOG, "rb").read() if os.path.exists(LOG) else b""
    for n, l in enumerate(data.split(b"\n")[:-1], 1):
        try:
            o = json.loads(l)
            op = o["op"]
            if op == "add":
                s["pieces"][o["piece"]["id"]] = o["piece"]
                s["ok"].pop(o["piece"]["id"], None)
                s["tries"].pop(o["piece"]["id"], None)
            elif op == "rm":
                del s["pieces"][o["id"]]
            elif op == "approve":
                s["ok"].update(o["pieces"])
            elif op == "set":
                s["settings"].update(o["settings"])
            elif op == "mode":
                s["mode"] = o["mode"]
            elif op == "pause":
                s["until"] = o["until"]
            elif op == "start":
                s["tries"][o["id"]] = dict(id=o["id"], attempt=o["attempt"], start=o["t"], end=None, result=None, why="")
                s["events"].append(s["tries"][o["id"]])
            elif op == "end":
                s["tries"][o["id"]].update(end=o["t"], result=o["result"], why=o["why"])
            else:
                raise ValueError(op)
            left = sum(p["state"] == "waiting" for p in states(s))
            s.setdefault("left", []).append((o["t"], left, op))
        except Exception as e:
            s["problem"] = f"line {n} of the log is broken: {e!r}"
            break
    return s


def states(s):
    out, by = [], {}
    for i, p in s["pieces"].items():
        t, why = s["tries"].get(i), ""
        if t and not t["result"]:
            state, d = "running", f"{DIR}/runs/{i}/{t['attempt']}"
            if os.path.exists(d + "/check"):
                state = "checking"
            elif os.path.exists(d + "/asks"):
                state, why = "asking", open(d + "/asks").read()
        elif t and (t["result"] == "passed" or t["result"] == "failed" and not (p["agent"] and t["attempt"] < s["settings"]["tries"])):
            state, why = t["result"], t["why"]
        elif s["ok"].get(i) != digest(p):
            state, why = "proposed", "not approved"
        elif any(by.get(a) in ("failed", "left-out") for a in p["after"]):
            state, why = "left-out", ", ".join(a for a in p["after"] if by.get(a) in ("failed", "left-out")) + " has failed"
        else:
            waits = [a for a in p["after"] if by.get(a) != "passed"]
            state, why = "waiting", "waits for " + ", ".join(waits) if waits else "on " + s["mode"]
        by[i], live = state, state in LIVE
        out.append(dict(id=i, state=state, why=why, approved=s["ok"].get(i) == digest(p), pane=f"{i}-{t['attempt']}" + "-check" * (state == "checking") if live else None,
                        attempt=t and t["attempt"], started=t and t["start"], ended=t and t["end"], **{k: p[k] for k in KEYS[1:]}))
    return out


def status():
    s, pid = replay(), None
    try:
        pid = int(open(DIR + "/pid").read())
        os.kill(pid, 0)
    except (OSError, ValueError):
        pid = None
    ps = states(s)
    left = sum(p["state"] == "waiting" for p in ps)
    until = s["until"] if s["until"] and s["until"] > time.time() else None
    return dict(engine=dict(running=bool(pid), pid=pid, mode=s["mode"], paused_until=until, problem=s["problem"]), settings=s["settings"],
                left=left, low=left < s["settings"]["low"] and any(p["state"] in (*LIVE, "waiting") for p in ps), pieces=ps)


def append(op, at=None, **more):
    with open(LOG, "ab") as out:
        fcntl.flock(out, fcntl.LOCK_EX)
        out.write(json.dumps({"t": at or time.time(), "op": op, **more}, ensure_ascii=False).encode() + b"\n")


AGENT = """cd "$1"; d=$2; shift 2; "$@"; echo > "$d/ended" """
CHECK = """cd "$1"; d=$2; /bin/sh -c "$3" > "$d/check/output" 2>&1; echo $? > "$d/x"; mv "$d/x" "$d/exit" """


def job(p, d, check):
    """Opens the pane of the agent, or of the check."""
    if check:
        os.makedirs(d + "/check")
    words = [CHECK, "sh", p["folder"], d, p["check"]] if check else [AGENT, "sh", p["folder"], d, p["agent"], "--model", p["model"], *p["args"], p["brief"]]
    subprocess.run(["ph", "new", "-n", f"{p['id']}-1" + "-check" * check, "--", "/bin/sh", "-c", *words], env={**os.environ, "PH_PANE": "x"},
                   stdout=subprocess.DEVNULL)


def engine():
    open(DIR + "/pid", "w").write(str(os.getpid()))
    while True:
        time.sleep(TICK)
        s, panes = replay(), {p["pane"]: p for p in json.loads(subprocess.run(["ph", "ls", "--json"], capture_output=True).stdout or "[]")}
        for i, t in s["tries"].items():
            d, p = f"{DIR}/runs/{i}/{t['attempt']}", panes.get(f"{i}-{t['attempt']}", {})
            if t["result"]:
                continue
            if os.path.exists(d + "/exit"):
                ok, said = open(d + "/exit").read().strip() == "0", open(d + "/check/output").read().strip().split("\n")[-1]
                append("end", time.time() if f("late") else os.stat(d + "/exit").st_mtime, id=i, attempt=t["attempt"],
                       result="passed" if ok else "failed", why="" if ok else said)
            elif os.path.exists(d + "/ended") and not os.path.exists(d + "/check"):
                job(s["pieces"][i], d, True)
            elif p.get("state") == "blocked":
                open(d + "/asks.new", "w").write(f"{p['kind']}: {p['message']}")
                os.rename(d + "/asks.new", d + "/asks")
            elif os.path.exists(d + "/asks"):
                os.remove(d + "/asks")
        s = replay()
        ps = states(s)
        by = {p["id"]: p["state"] for p in ps}
        for p in ps:
            if (p["state"] != "waiting" or s["mode"] != "go" or s["problem"] or any(by[a] != "passed" for a in p["after"])
                    or p["agent"] and s["settings"]["agents"] != "on" or s["until"] and s["until"] > time.time()):
                continue
            append("start", id=p["id"], attempt=1, hash=s["ok"][p["id"]])
            os.makedirs(d := f"{DIR}/runs/{p['id']}/1")
            job(p, d, not p["agent"])


def width(c):
    return 0 if unicodedata.category(c) in ("Mn", "Me", "Cf") else 2 if unicodedata.east_asian_width(c) in "WF" else 1


def clean(t):
    if f("raw"):
        return t
    keep = "".join(c if c.isprintable() else "" if c == "\N{ZERO WIDTH JOINER}" or c == "\N{VARIATION SELECTOR-16}" else ascii(c)[1:-1] for c in t)
    return re.sub("[\N{EMOJI MODIFIER FITZPATRICK TYPE-1-2}-\N{EMOJI MODIFIER FITZPATRICK TYPE-6}\N{VARIATION SELECTOR-16}]", "", keep)


def cut(t, w):
    if f("wide"):
        return t[:w].ljust(w)
    if sum(map(width, t)) > w:
        while t and sum(map(width, t)) > w - 1:
            t = t[:-1]
        t += "…"
    return t + " " * (w - sum(map(width, t))) if w > 0 else ""


def neon(n):
    if IN_PH:
        return (184, 44, 255)
    stops = [(168, 112, 255), (0, 176, 255), (255, 94, 135)]
    n = n % 56 / 56 * 3
    return tuple(round(p + (q - p) * (n - int(n))) for p, q in zip(stops[int(n)], stops[(int(n) + 1) % 3]))


def paint(row, y, on=False, plain=False):
    """row: parts (text, colour or None for what glows)."""
    if plain:
        return "".join(t for t, _ in row)
    out, x = "\x1b[48;2;50;34;77m" if on else "\x1b[49m", 0
    for t, c in row:
        if c:
            out += ("\x1b[33m" if f("palette") else "\x1b[38;2;%d;%d;%dm" % c) + t
            x += sum(map(width, t))
        else:
            for ch in t:
                out += "\x1b[38;2;%d;%d;%dm" % neon(x + y) + ch
                x += width(ch)
    return out + "\x1b[0m"


LIGHT, DIM = (230, 230, 230), (150, 150, 150)


def head(s):
    e, parts = s["engine"], []
    parts += [e["mode"], f"{sum(p['state'] in LIVE for p in s['pieces'])} run", f"{s['left']} left"]
    parts += ["no engine"] * (not e["running"])
    if e["paused_until"]:
        parts.append(time.strftime("paused until %H:%M", time.localtime(e["paused_until"])))
    parts += ["low"] * s["low"]
    return "".join((", " if plain and not f("dots") else " · ") + p for p in parts)


def row(p, idw, spin=0):
    mark, c = MARKS[p["state"]]
    if p["state"] in ("running", "checking"):
        mark = "◐◓◑◒"[spin % 4]
    if f("colour") and p["state"] == "failed":
        c = (255, 92, 93)
    why = clean(p["why"])
    if not why and not plain and not f("notime"):
        n = (p["ended"] or time.time()) - p["started"] + 9 * f("wrongtime")
        why = ("took " if p["ended"] else "for ") + human(n).replace(" ", "")
    return ([] if plain and not f("marked") else [(mark + " ", c)]) + [(p["id"].ljust(idw), LIGHT), (" " + p["state"].ljust(9), DIM), (why, DIM)]


class Screen:
    def __init__(self):
        self.on, self.top, self.full, self.said, self.shown, self.old = None, 0, None, None, None, termios.tcgetattr(0)

    def enter(self):
        tty.setraw(0)
        os.write(1, b"\x1b[?1049h\x1b[?25l")
        self.shown = None

    def leave(self):
        os.write(1, b"" if f("leaves") else b"\x1b[0m\x1b[?25h\x1b[?1049l" + b"\x1b]7501;state=clear\x1b\\" * (IN_PH and not f("asksaway")))
        self.said = None
        termios.tcsetattr(0, termios.TCSADRAIN, self.old)

    def say(self, s):
        asks = [p for p in s["pieces"] if p["state"] == "asking"]
        m = f"{asks[0]['id']} asks: {asks[0]['why']}" + (f", {len(asks) - 1} more ask" if asks[1:] else "") if asks else ""
        m = m or (f"{s['left']} left" if s["low"] else "")
        m = m if f("long") else m[:200]
        if m != self.said and IN_PH and not f("noblock"):
            self.said = m
            os.write(1, (f"\x1b]7501;state=blocked:kind={'permission' if f('kind') and not asks else 'question'}:msg={base64.b64encode(m.encode()).decode()}" if m else "\x1b]7501;state=clear").encode() + b"\x1b\\")

    def draw(self, s, spin):
        rows, cols, *_ = struct.unpack("HHHH", fcntl.ioctl(1, termios.TIOCGWINSZ, b"\0" * 8))
        if f("size"):
            rows, cols = self.__dict__.setdefault("first", (rows, cols))
        w, body, at = cols - 2, [], 0
        order = sorted(s["pieces"], key=lambda p: 0 if f("order") else GROUP.index(p["state"].replace("checking", "running")))
        ids = [p["id"] for p in order]
        if self.on not in ids:
            self.on = ids[-1 if f("last") else 0] if ids else None
        if f("loses") and ids:
            self.index = min(getattr(self, "index", 0), len(ids) - 1)
            self.on = ids[self.index]
        self.ids = ids
        if self.full:
            p = next((p for p in s["pieces"] if p["id"] == self.full), None)
            if not p:
                self.full = None
                return self.draw(s, spin)
            out = f"{DIR}/runs/{p['id']}/{p['attempt']}/check/output"
            body = [[(clean(f"{k}: {v}"), LIGHT)] for k, v in p.items()]
            body += [[(clean(l), DIM)] for l in open(out).read()[-99999:].split("\n")] if os.path.exists(out) else []
            if not f("nowrap"):
                body = [[(" " + t[i:i + w - 2], c)] for [(t, c)] in body for i in range(0, max(len(t), 1), w - 2)]
            at = self.down = min(self.down, max(len(body) - (rows - 3 - 2), 0))
            self.top = at
        else:
            before = None
            for p in order:
                group = p["state"].replace("checking", "running")
                if before not in (None, group):
                    body.append([])
                before = group
                if p["id"] == self.on:
                    at = len(body)
                body.append([("▌" if p["id"] == self.on else " ", None)] + row(p, max(map(len, ids)), spin))
        top = [[("conductor", None), (head(s), DIM)], []]
        if s["engine"]["problem"]:
            top.insert(1, [("✕ " + clean(s["engine"]["problem"]), (255, 92, 92))])
        room = max(rows - 3 - len(top), 1)
        self.top = max(min(self.top, at, len(body) - room), at - room + 1, 0)
        lines = (top + body[self.top:self.top + room])[:max(rows - 3, 0)]
        lines += [[]] * (rows - 3 - len(lines))
        keys = [(" ", None)]
        for k, what in (("j k", "move"), ("Enter", "open"), ("a", "approve"), ("q", "leave")):
            keys += [(k, DIM if f("keys") else None), (f" {what}  ", DIM)]
        lines.append(keys)
        out = [paint([("╭" + "─" * w + "╮", None)], 0)]
        for y, l in enumerate(lines, 1):
            left, inner = w, [("│", None)]
            if l and l[0][0] != "▌":
                l = [(" ", None)] + (l[1:] if l[0][0] == " " else l)
            for t, c in l:
                t = cut(t, left) if sum(map(width, t)) > left and not f("wide") else t
                inner.append((t, c))
                left -= sum(len(ch) if f("wide") else width(ch) for ch in t)
            on = bool(l) and l[0][0] == "▌"
            out.append(paint(inner + [(" " * max(left, 0), LIGHT)], y, on) + paint([("│", None)], y + cols - 1))
        out.append(paint([("╰" + "─" * w + "╯", None)], rows - 1))
        if cols < 4 or rows < 3:
            out = []
        shown = [rows, cols, *out]
        if shown != self.shown or f("restless"):
            old = self.shown if self.shown and self.shown[:2] == [rows, cols] and not f("restless") else [None] * len(shown)
            new = []
            for y, (a, b) in enumerate(zip(old[2:], out)):
                if a is None:
                    new.append(f"\x1b[{y + 1};1H{b}\x1b[K" if f("wrap") else f"\x1b[{y + 1};1H{b}")
                elif a != b:
                    x = next(n for n, (p, q) in enumerate(zip(a, b)) if p != q)
                    if a[:x] + a[x + 1:] == b[:x] + b[x + 1:] and b[x] in "◐◓◑◒":
                        new.append(f"\x1b[{y + 1};3H\x1b[38;2;79;163;255m{b[x]}\x1b[0m")
                    else:
                        new.append(f"\x1b[{y + 1};1H{b}")
            data = ("\x1b[2J" if old[0] is None else "") + "".join(new)
            if "NO_COLOR" in os.environ and not f("nocolour"):
                data = re.sub(r"\x1b\[[0-9;]*m", "", data)
            os.write(1, (data if f("unsynced") else "\x1b[?2026h" + data + "\x1b[?2026l").encode())
            self.shown = shown

    def key(self, k, s):
        i = self.ids.index(self.on) if self.ids else 0
        if self.full:
            self.down = max(self.down + (k == b"j") - (k == b"k"), 0)
            if k in (b"q", b"\x1b"):
                self.full = None
            return False
        elif f("deadkeys"):
            return k in (b"q", b"\x03")
        elif k in (b"j", b"\x1b[B", b"\x1bOB", b"k", b"\x1b[A", b"\x1bOA") and self.ids:
            self.index = min(max(i + (1 if k in (b"j", b"\x1b[B", b"\x1bOB") else -1), 0), len(self.ids) - 1)
            self.on = self.ids[self.index]
        elif k == b"\r" and self.ids:
            p = next(p for p in s["pieces"] if p["id"] == self.on)
            if p["pane"]:
                pane = next(q["pane"] for q in s["pieces"] if q["pane"]) if f("focus") else p["pane"]
                subprocess.run(["ph", "focus", pane], capture_output=True)
            else:
                self.full, self.down = self.on, 0
        elif k == b"a" and self.ids and next(p for p in s["pieces"] if p["id"] == self.on)["state"] == "proposed":
            self.leave()
            subprocess.run([sys.argv[0], "approve", self.on], **(dict(input=b"yes\n") if f("typed") and b"yes" in self.data else {}))
            self.enter()
        return k in (b"q", b"\x03")

    def loop(self):
        self.enter()
        try:
            n, s = 0, status()
            while True:
                self.draw(s, int(time.time() * 5))
                self.say(s)
                if select.select([0], [], [], TICK)[0]:
                    data = self.data = os.read(0, 999)
                    for k in re.findall(rb"\x1b\[[A-D]|\x1bO[A-D]|.", data, re.S):
                        if self.key(k, s):
                            return
                        s = status()
                        self.draw(s, 0)
                s = status()
        finally:
            self.leave()


def report(since):
    s, now = replay(), time.time()
    since = since or max([t for t, _, op in s.get("left", []) if op == "approve"], default=now)
    marks = sorted({since, now, *(t for r in s["events"] for t in (r["start"], r["end"]) if t), *(t for t, _, _ in s.get("left", []))})
    sums = [0.0, 0.0, 0.0]
    for a, b in zip(marks, marks[1:]):
        if since <= a and b <= now:
            left = [n for t, n, _ in s.get("left", []) if t <= a][-1:] or [0]
            busy = any(r["start"] <= a and (r["end"] or now) >= b for r in s["events"])
            sums[0 if busy else 1 if left[0] or f("sums") else 2] += b - a
    runs = [dict(r, start=max(r["start"], since) if f("cutstart") else r["start"]) for r in s["events"] if f("since") or (r["end"] or now) > since]
    return dict(since=since, until=now, busy=sums[0], idle_with_work=sums[1], idle_empty=sums[2], runs=runs)


def human(n):
    return f"{int(n // 3600)}h {int(n % 3600 // 60):02}m" if n >= 3600 else f"{int(n // 60)}m {int(n % 60):02}s"


def show(rows, plain):
    for y, r in enumerate(rows):
        print(paint(r, y, plain=plain))


command, args = (sys.argv + [""])[1], sys.argv[2:]
plain = not sys.stdout.isatty() or "NO_COLOR" in os.environ or os.environ.get("TERM") == "dumb"
if command == "run":
    engine()
elif command == "add":
    for p in json.load(sys.stdin):
        append("add", piece={**DEFAULT, **p})
elif command == "rm":
    for i in args:
        append("rm", id=i)
elif command == "approve":
    ps = {i: p for i, p in replay()["pieces"].items() if replay()["ok"].get(i) != digest(p) and (not args or i in args)}
    for p in ps.values():
        print(ascii(p), flush=True)
    if sys.stdin.isatty():
        termios.tcflush(0, termios.TCIFLUSH)
    if input("type yes: ") != "yes":
        sys.exit("not approved")
    append("approve", pieces={i: digest(p) for i, p in ps.items()})
elif command == "set":
    append("set", settings={k: int(v) if v.isdigit() else v for k, v in (a.split("=") for a in args)})
elif command in ("hold", "stop", "go"):
    append("mode", mode=command)
elif command == "report":
    args = [x for a in args for x in (a.split("=", 1) if a.startswith("--since=") else [a])]
    n = args.pop(args.index("--since") + 1) if "--since" in args[:-1] else ""
    if set(args) - {"--json", "--since"} or not n and "--since" in args:
        print("a wrong use", file=sys.stderr)
        sys.exit(2)
    if n and not re.fullmatch(r"0*[1-9]\d*[smh]", n):
        sys.exit(f"{n} is no time")
    if bad := replay()["problem"]:
        sys.exit(bad)
    o = report(n and time.time() - int(n[:-1]) * dict(s=1, m=60, h=3600)[n[-1]])
    if "--json" in args:
        print(json.dumps(o, ensure_ascii=False))
    else:
        dot = ", " if plain else " · "
        rows = [[("conductor", None), (f"{dot}busy {human(o['busy'])}{dot}idle with work {human(o['idle_with_work'])}{dot}empty {human(o['idle_empty'])}", DIM)]]
        wide = max([len(r["id"]) for r in o["runs"]], default=0)
        for r in o["runs"]:
            res = r["result"] or "running"
            c = MARKS.get(res, MARKS["left-out" if f("greyless") else "waiting"])
            rows.append([(c[0] + " ", c[1])] * (not plain) + [(time.strftime("%H:%M ", time.localtime(r["start"])) + human((r["end"] or o["until"]) - r["start"]).rjust(9)
                         + " " + r["id"].ljust(wide) + f" {r['attempt']} {res.ljust(8)} " + clean(r["why"]), LIGHT)])
        show(rows, plain)
elif command == "status" and "--json" in args:
    s = status()
    if f("json"):
        s["pieces"] = [{k: v for k, v in p.items() if k != "timeout"} for p in s["pieces"]]
    print(json.dumps(s, ensure_ascii=False))
elif command == "status" or not sys.stdout.isatty() or os.environ.get("TERM") == "dumb":
    s = status()
    show([[("conductor", None), (head(s), DIM)]] + [row(p, max(map(len, [p["id"] for p in s["pieces"]]))) for p in s["pieces"]], plain)
else:
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(0))
    plain = False  # NO_COLOR takes only the colours from the screen
    Screen().loop()
