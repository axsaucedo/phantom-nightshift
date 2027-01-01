"""The hands of the view checks: the screen in a pane of our ph or at a terminal of its own, logs with chosen times, stand-ins."""
import base64, copy, fcntl, json, os, pty, select, socket, struct, subprocess, sys, termios, threading, time

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import bench
from bench import LONG, TICK, World, digest, line, ph, problem, until
from eye import *


# Our ph, through its socket for what no command gives

def request(keep=False, **req):
    assert bench.env()["PH_SOCK"] == bench.SOCK
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(LONG)
    s.connect(bench.SOCK)
    body = json.dumps(req).encode()  # without "v", the number of ph's protocol, ph takes a request of any age
    s.sendall(b"J" + struct.pack(">I", len(body)) + body)

    def take(n):
        b = b""
        while len(b) < n:
            got = s.recv(n - len(b))
            if not got:
                raise RuntimeError(f"ph closed the connection of {req['op']}")
            b += got
        return b
    answer = json.loads(take(struct.unpack(">I", take(5)[1:])[0]))
    if not answer["ok"]:
        raise RuntimeError(f"{req['op']}: {answer.get('err')}")
    if keep:
        return s
    s.close()
    return answer


def raw(name):
    """What ph knows of a pane: its place, size and pid."""
    state = json.loads(request(op="state")["text"])
    return next((p for t in state["tabs"] for p in t["panes"] if p["name"] == name), None)


def listed():
    return {p["pane"]: p for p in json.loads(ph("ls", "--json").stdout)}


def size(cols, rows):
    """A pane that is alone in its tab gets cols x rows: a border, the tab bar and the status line go off."""
    request(op="ui-size", cols=cols + 2, rows=rows + 4)


class Client:
    """A window of ph that shows the tab in front, as the owner's terminal does."""

    def __init__(self, cols, rows):
        self.s = request(keep=True, op="ui", cols=cols + 2, rows=rows + 4, cwd=bench.ROOT)
        self.s.settimeout(None)
        threading.Thread(target=self.drain, daemon=True).start()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.s.shutdown(socket.SHUT_RDWR)
        self.s.close()

    def drain(self):
        try:
            while self.s.recv(65536):
                pass
        except OSError:
            pass

    def cells(self, name):
        """The cells of a pane in front, as ph draws them. A blank and the second half of a wide character are empty."""
        p, grids = raw(name), json.loads(request(op="frames")["text"])
        return [r[p["x"]:p["x"] + p["term_w"]] for r in grids[0]["cells"][p["y"]:p["y"] + p["term_h"]]] if p and grids else []


class Screen:
    """The screen of a world in a pane of our ph."""

    def __init__(self, w, name="screen", cols=100, rows=40):
        self.w, self.name = w, name
        size(cols, rows)
        ph("new", "-n", name, "-c", w.dir, "--", "/usr/bin/env", "CONDUCTOR_DIR=" + w.data, bench.BIN)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        ph("close", self.name, ok=False)

    def lines(self):
        r = ph("read", self.name, "--json", ok=False)
        if r.returncode:
            raise RuntimeError(f"the pane of the screen is gone: {r.stderr.strip()}")
        return json.loads(r.stdout)["text"].split("\n")

    def key(self, *keys):
        """Keys by a name longer than one letter, or one letter as text."""
        for k in keys:
            ph("send", self.name, *(["--key", k] if len(k) > 1 else [k]))

    def until(self, what, judge, limit=LONG):
        """Waits until judge(lines) has no complaint. The last complaint and the last picture go into the message."""
        end = time.time() + limit
        while True:
            lines = self.lines()
            bad = judge(lines)
            if not bad:
                return lines
            p = raw(self.name)
            if p is None or p.get("exit"):
                raise RuntimeError(f"{what}: the screen has ended and its pane shows {' / '.join(l for l in lines if l)[:300]!r}")
            if time.time() > end:
                raise TimeoutError(f"after {limit} s still not: {what}: {'; '.join(bad[:3])}\n" + "\n".join(lines))
            time.sleep(0.15)

    def agrees(self, what="the screen says what the status says", whole=True, paused=None, extra=lambda lines, s: []):
        """Head and rows say what status --json says, and extra(lines, status) has no complaint either."""
        def judge(lines):
            s = self.w.status()
            if "left" not in s:
                return ["status --json gives nothing"]
            return judge_head(lines, s, paused) + judge_rows(lines, s, whole) + extra(lines, s)
        return self.until(what, judge)

    def shows(self, *words, what="the words are on the screen"):
        return self.until(what, lambda l: [f"no {w!r}" for w in words if w not in "\n".join(l)])

    def at(self, id):
        return self.until(f"{id} is selected", lambda l: [] if chosen(l) == id else [f"{chosen(l)} is selected"])

    def go(self, id):
        """Moves the selection to a piece, by the rows as they stand."""
        lines = self.until("one row is selected", lambda l: [] if chosen(l) else ["none is"])
        ids = [r["id"] for r in rows_of(lines)]
        d = ids.index(id) - ids.index(chosen(lines))
        for _ in range(abs(d)):
            self.key("j" if d > 0 else "k")
        return self.at(id)

    def state(self, what, state, message=None):
        """Waits until ph ls has the pane in this state, with this message."""
        last = {}

        def look():
            last.update(listed().get(self.name) or dict(state="gone", kind="", message=""))
            return last["state"] == state and message in (None, last["message"])
        try:
            until(what, look)
        except TimeoutError as e:
            raise TimeoutError(f"{e}: ph ls has {last['state']!r} {last['kind']!r} {last['message']!r} and not {state!r} {message!r}")
        return last


class Tty:
    """A command of a world at a terminal of its own, outside of ph, with every byte it writes."""

    def __init__(self, w, *args, cols=100, rows=40, before=(), **more):
        """before: words in front of the program, such as a shell that starts it."""
        self.cols, self.rows, self.data, self.seen, self.fed = cols, rows, b"", Vt(cols, rows), 0
        self.master, self.slave = pty.openpty()
        os.set_blocking(self.master, False)
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

        def own_terminal():
            os.setsid()
            fcntl.ioctl(self.slave, termios.TIOCSCTTY, 0)
        self.p = subprocess.Popen([*before, bench.BIN, *args], env=bench.env(CONDUCTOR_DIR=w.data, **more), cwd=w.dir,
                                  preexec_fn=own_terminal, stdin=self.slave, stdout=self.slave, stderr=self.slave)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.p.poll() is None:
            self.p.kill()
        os.close(self.master)  # first, since on macOS a killed program does not end while its output is unread
        os.close(self.slave)
        self.p.wait()

    def read(self, wait=0.1):
        while select.select([self.master], [], [], wait)[0]:
            try:
                got = os.read(self.master, 65536)
            except OSError:
                got = b""
            if not got:  # the program has ended, and macOS has taken the terminal away
                break
            self.data, wait = self.data + got, 0
        return self.data

    def key(self, data):
        """Types data and gives the place in the stream where the answer begins."""
        self.read(0)
        at = len(self.data)
        end = time.time() + LONG
        while data:  # the program may wait for us to read before it takes more keys
            try:
                data = data[os.write(self.master, data[:20]):]
            except BlockingIOError:
                assert time.time() < end, "the program takes no keys"
            self.read(0.01)
        return at

    def vt(self, end=None):
        """The picture now, or after the first end bytes. What was read up to the last whole frame is not read again."""
        if end is not None:
            return Vt(self.cols, self.rows).feed(self.data[:end])
        whole = self.data.rfind(b"\x1b[?2026l") + 8
        if whole > max(self.fed, 7):
            self.seen.feed(self.data[self.fed:whole])
            self.fed = whole
        return copy.deepcopy(self.seen).feed(self.data[self.fed:])

    def until(self, what, judge, limit=LONG):
        """Waits until judge(vt) has no complaint, at a moment between two frames."""
        end = time.time() + limit
        while True:
            self.read()
            vt = self.vt()
            bad = ["a frame is not finished"] if vt.modes.get("2026") else judge(vt)
            if not bad:
                return vt
            if self.p.poll() is not None:
                raise RuntimeError(f"{what}: the program ended with {self.p.returncode} and showed {self.data[-300:]!r}")
            if time.time() > end:
                raise TimeoutError(f"after {limit} s still not: {what}: {'; '.join(bad[:3])}\n" + "\n".join(vt.lines()))

    def ended(self):
        def look():
            self.read(0.05)
            return self.p.poll() is not None
        until("the program at the terminal ends", look)
        self.read(0.2)
        return self.p.returncode


# Lists and stand-ins

def full(w, id, **more):
    """A piece as it stands in the log: all keys, with the defaults."""
    return {**dict(agent=None, model=None, args=[], brief=None, after=[], filler=False), **w.piece(id, **{"agent": None, **more})}


class Past:
    """A log written by hand, with the times that we choose. The hashes are ours."""

    def __init__(self, w):
        self.w, self.out, self.hash = w, [], {}

    def put(self, t, op, **more):
        self.out.append({"t": t, "op": op, **more})

    def add(self, t, id, **more):
        p = full(self.w, id, **more)
        self.hash[id] = digest(p)
        self.put(t, "add", piece=p)

    def approve(self, t, *ids):
        self.put(t, "approve", pieces={i: self.hash[i] for i in ids})

    def start(self, t, id, attempt=1):
        self.put(t, "start", id=id, attempt=attempt, hash=self.hash[id])

    def end(self, t, id, attempt=1, result="passed", why=""):
        self.put(t, "end", id=id, attempt=attempt, result=result, why=why)

    def write(self):
        """In the order of the times. Lines of one time stay as they were put."""
        self.w.write(b"".join(json.dumps(o, ensure_ascii=False).encode() + b"\n" for o in sorted(self.out, key=lambda o: o["t"])))
        s = self.w.status()
        assert "left" in s and not s["engine"]["problem"], f"the log written by hand is refused: {s['engine']['problem']}"


def quiet_list(w):
    """Pieces in each state that needs no engine, out of the order of the screen. On hold, so nothing starts."""
    p, t = Past(w), time.time() - 3600
    p.put(t, "mode", mode="hold")
    for n, i in enumerate(("prop-1", "pass-1", "wait-1", "fail-1", "prop-2", "wait-2", "fail-2", "pass-2")):
        p.add(t + 1 + n, i)
    p.add(t + 10, "out-1", after=["fail-1"])
    p.add(t + 11, "wait-3")
    p.add(t + 12, "out-2", after=["out-1"])
    p.approve(t + 20, "pass-1", "wait-1", "fail-1", "wait-2", "fail-2", "pass-2", "out-1", "out-2", "wait-3")
    for n, i in enumerate(("pass-1", "fail-1", "fail-2", "pass-2")):
        p.start(t + 30 + 10 * n, i)
        p.end(t + 35 + 10 * n, i, result="passed" if "pass" in i else "failed", why="" if "pass" in i else f"exit 1: {i} saw 4 and not 3")
    p.write()
    w.must("set", "low=0")


QUIET = ["fail-1", "fail-2", "wait-1", "wait-2", "wait-3", "prop-1", "prop-2", "out-1", "out-2", "pass-1", "pass-2"]
SAY = r"printf '\033]7501;state=%s\033\\' "


def behave(w, id, asks=None, kind="question"):
    """The stand-in of a piece works until the file go is there. With asks it asks that first, until the file yes is there."""
    text = SAY + "working\n"
    if asks is not None:
        words = base64.b64encode(asks.encode()).decode()
        text += f"/bin/sleep 0.3\n{SAY}'blocked:kind={kind}:msg={words}'\nuntil [ -f yes ]; do /bin/sleep 0.3; done\n{SAY}working\n"
    with open(f"{w.dir}/f/{id}/agent.sh", "w") as f:
        f.write(text + "until [ -f go ]; do /bin/sleep 0.3; done\n")


def let(w, id):
    """The piece gets its answer and may end."""
    for f in ("yes", "go"):
        open(f"{w.dir}/f/{id}/{f}", "w").close()


NIGHT = {"prop": "proposed", "good": "passed", "bad": "failed", "works": "running", "ask-1": "asking", "next": "waiting",
         "ask-2": "asking", "out": "left-out", "proves": "checking"}


def night(w, one="which colour?", two="may I go on?"):
    """A real night with a stand-in of each kind, until each is in its state of NIGHT. Then only let() lets them go on."""
    w.add(w.piece("prop", agent=None), w.piece("good", agent=None),
          w.piece("bad", agent=None, check="echo saw 4 and not 3; mark bad; exit 1"), w.piece("works"), w.piece("ask-1"),
          w.piece("next", agent=None, after=["ask-1"]), w.piece("ask-2"), w.piece("out", agent=None, after=["bad"]),
          w.piece("proves", check="until [ -f go ]; do /bin/sleep 0.3; done; mark proves"))
    behave(w, "works")
    behave(w, "ask-1", one)
    behave(w, "ask-2", two, "permission")
    w.approve(*(i for i in NIGHT if i != "prop"))
    w.on("low=0")
    w.engine()
    reach(w, NIGHT)


def reach(w, want):
    """Waits until the status has these states, and ends at once with its last words when the engine is gone."""
    last = {}

    def look():
        if w.proc and w.proc.poll() is not None:
            raise RuntimeError(f"the engine ended with {w.proc.returncode}: {w.said()}")
        last.update({p["id"]: p["state"] for p in w.status()["pieces"]})
        return all(last.get(i) == s for i, s in want.items())
    try:
        until("the pieces are in their states", look)
    except TimeoutError as e:
        raise TimeoutError(f"{e}: {({i: last.get(i) for i, s in want.items() if last.get(i) != s})} and not {want}")
