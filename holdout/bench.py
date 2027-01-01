"""The bench of the holdouts: a ph daemon of our own, stand-in agents, and a World with one list in it.

It shares nothing with tests/, so that a mistake there does not hide here. The judge is what really ran: each
stand-in and each check leaves a file in ROOT/ran, and the process list and the panes are looked at too.
"""
import atexit, fcntl, hashlib, json, os, pty, re, select, shutil, signal, struct, subprocess, sys, termios, time, traceback

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.abspath(os.environ.get("CONDUCTOR_BIN") or REPO + "/bin/conductor")
PH = os.path.realpath(shutil.which("ph") or os.path.expanduser("~/.local/bin/ph"))
ROOT = os.path.expanduser(f"~/.ph-conductor-{os.getpid()}")
SOCK = ROOT + "/s"
AGENTS = ("claude", "codex", "copilot")
TICK = 0.2
LONG = 90  # seconds; the machine is overloaded, so only a hang should reach it
EXTRA = {}  # run.py puts the planted fault here
GRACE = 10  # seconds in which what is about to end may do so, before it counts as left over
daemon = None
worlds = 0
known = {}  # {pid: start time} of what our ph and we have started, and what that has started
named = set()  # (pid, start time) of what was left over and is said already


def env(**more):
    """From nothing, so that nothing of the owner's leaks in. The assert is the safety rule: no socket but our own."""
    e = dict(PH_SOCK=SOCK, PH_DIR=ROOT, PH_DEFAULT_CMD="/bin/sh", SHELL="/bin/sh", HOME=ROOT + "/home", TMPDIR=ROOT + "/tmp",
             PATH=ROOT + "/bin:/usr/bin:/bin:/usr/sbin:/sbin", CLAUDE_CONFIG_DIR=ROOT + "/claude", CODEX_HOME=ROOT + "/codex",
             PH_STORES=ROOT + "/stores", PH_AWAKE_DRY=ROOT + "/awake", PH_POWER_FILE=ROOT + "/power", PH_NOTIFY_DRY="1", PH_NO_PHANTOM="1",
             PH_TERMINAL=PH,  # the checks play the person at the keyboard: what 'ph send' types counts as theirs, since only theirs may answer a question
             PH_NOTIFY_HELPER="/usr/bin/true", TERM="xterm-256color", LANG="en_US.UTF-8", CONDUCTOR_TICK=str(TICK))
    e.update(EXTRA, **more)
    assert e["PH_SOCK"] == SOCK and SOCK.startswith(os.path.expanduser("~/.ph-conductor-")) and len(SOCK) < 104
    return e


RECORD = """#!/bin/sh
f=$(/usr/bin/mktemp ROOT/tmp/r.XXXXXXXX)
printf '%s\\0' "${0##*/}" "$PWD" "$@" > "$f"
/bin/mv "$f" ROOT/ran/
"""
# An agent does what ID.sh in its folder says, or agent.sh; ID is the first word of its brief. The short sleep lets the process list see it.
AGENT = RECORD + 'for b; do :; done\nid=${b%% *}\nif [ -f "$id.sh" ]; then . "./$id.sh"; elif [ -f agent.sh ]; then /bin/sh ./agent.sh; fi\n/bin/sleep 0.3\nexit 0\n'


def script(path, text):
    with open(path, "w") as f:
        f.write(text.replace("ROOT", ROOT))
    os.chmod(path, 0o755)


def ph(*args, ok=True):
    # PH_PANE names a pane that does not exist, so that a new pane never takes a focus.
    r = subprocess.run([PH, *args], env=env(PH_PANE="bench"), cwd=ROOT, capture_output=True, text=True, timeout=LONG)
    if ok and r.returncode:
        raise RuntimeError(f"ph {args[0]}: {r.stderr}")
    return r


def panes():
    return [p["pane"] for p in json.loads(ph("ls", "--json").stdout)]


def until(what, look, limit=LONG, step=0.15):
    end = time.time() + limit
    while True:
        v = look()
        if v:
            return v
        if time.time() > end:
            raise TimeoutError(f"after {limit} s still not: {what}")
        time.sleep(step)


def start():
    if daemon:
        return
    for d in ("bin", "home", "tmp", "ran", "claude", "codex", "stores"):
        os.makedirs(f"{ROOT}/{d}", mode=0o700, exist_ok=True)
    script(ROOT + "/bin/mark", RECORD)
    for a in AGENTS:
        script(f"{ROOT}/bin/{a}", AGENT)
        assert shutil.which(a, path=env()["PATH"]) == f"{ROOT}/bin/{a}", "a real agent is on the path"
    os.symlink(PH, ROOT + "/bin/ph")
    os.symlink(os.path.realpath(sys.executable), ROOT + "/bin/python3")
    up()


def up(restore=False):
    """Our ph daemon, new or as it was."""
    global daemon
    with open(ROOT + "/daemon.log", "a") as out:
        daemon = subprocess.Popen([PH, "daemon", SOCK, ROOT + "/layout.json", ROOT + "/log", *(["restore"] if restore else [])],
                                  env=env(), cwd=ROOT,
                                  stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)
    until("our ph daemon is up", lambda: daemon.poll() is None and ph("ls", "--json", ok=False).returncode == 0)


def down(how):
    """Ends our daemon, by a signal or by kill-server."""
    learn()  # what runs in its panes has no parent that we know after this
    ph("kill-server", "--force", ok=False) if how == "kill-server" else os.kill(daemon.pid, how)
    daemon.wait(LONG)


def raw():
    """The daemon's own words, with pid and exit, which ph ls leaves out."""
    r = json.loads(ph("do", SOCK, '{"op":"state"}').stdout)
    return {p["name"]: p for t in (json.loads(r["text"])["tabs"] or []) for p in t["panes"]}


def processes():
    out = subprocess.run(["/bin/ps", "-axo", "pid=,command="], capture_output=True, text=True, errors="replace").stdout
    return [(int(r[0]), r[1]) for r in (l.split(None, 1) for l in out.splitlines()) if len(r) > 1 and r[0].isdigit()]


def ps(*args):
    # The start time is compared, so its words may not depend on the language.
    p = subprocess.Popen(["/bin/ps", *args], env={**os.environ, "LC_ALL": "C"}, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace")
    return p.pid, p.communicate()[0].splitlines()


def table():
    """{pid: (parent, group, terminal, start time, command)}, without ps itself and without what has ended and waits for its parent."""
    own, lines = ps("-axwwo", "pid=,ppid=,pgid=,tty=,stat=,lstart=,command=")
    rows = (l.split(None, 10) for l in lines)
    return {int(r[0]): (int(r[1]), int(r[2]), r[3], " ".join(r[5:10]), r[10]) for r in rows if len(r) == 11 and r[4][0] != "Z" and int(r[0]) != own}


def learn(*roots):
    """Notes what runs in the panes of our ph and all that it has started, seen by the parent or the group while that lives. With roots also what these have started. Gives the ids of all that we know and that still run."""
    rows, me = table(), os.getpid()
    server = daemon.pid if daemon and daemon.poll() is None else 0  # not yet asked for its end, its number cannot belong to a stranger
    ours = {pid for pid, born in known.items() if pid in rows and rows[pid][3] == born}
    start = {server, *roots} - {0}
    # Of what our ph starts only the panes, which have a terminal.
    while new := {pid for pid, (parent, group, terminal, *_) in rows.items() if pid not in ours | start | {me}
                  and (parent in ours | start and (parent != server or terminal != "??") or group in ours)}:
        ours |= new
    known.update((pid, rows[pid][3]) for pid in ours)
    return ours


def end_ours(folder, *roots):
    """Ends all that we know by its id, and looks at its start time right before, for its number may belong to a stranger by now.

    Gives what still names the folder then. It is not stopped: a name in a command line is no proof that we have started it."""
    keep, end = {os.getpid(), daemon.pid if daemon else 0}, time.time() + GRACE

    def gone():
        left = learn(*roots)
        for pid in left:
            if [" ".join(l.split()) for l in ps("-o", "lstart=", "-p", str(pid))[1]] == [known[pid]]:
                try:
                    os.kill(pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass  # it has just ended, or it is a ps, which runs as root and ends by itself
        return not left
    while True:
        until("the end of our processes", gone)
        left = {(pid, born): c for pid, (*_, born, c) in table().items() if folder + "/" in c and pid not in keep and (pid, born) not in named}
        if not left or time.time() > end:
            named.update(left)
            return "; ".join(f"{pid} {c}" for (pid, _), c in left.items())
        time.sleep(0.2)


def clean():
    global daemon
    left = ""
    if daemon:
        learn(os.getpid())  # while our ph still lives, for what runs in its panes
        if daemon.poll() is None:
            daemon.kill()
        daemon.wait()
        daemon = None
        left = end_ours(ROOT, os.getpid())
    shutil.rmtree(ROOT, ignore_errors=True)
    if left:
        raise RuntimeError("left over at the end, and not stopped: " + left)


def at_exit():
    try:
        clean()
    except Exception:
        # Python prints an error of this place and ends with 0 all the same.
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)


atexit.register(at_exit)
for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(s, lambda *_: sys.exit(1))


def digest(piece):
    """The hash as docs/contract.md describes it, worked out here and not by the program."""
    text = json.dumps(piece, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def line(op, **more):
    return json.dumps({"t": time.time(), "op": op, **more}, ensure_ascii=False).encode() + b"\n"


def problem(s):
    return s["engine"]["problem"]


class World:
    """One folder of data with one list. The id of a piece is in its brief and its check, so each trace says whose it is."""

    def __init__(self, log=None):
        global worlds
        if not os.access(BIN, os.X_OK):
            raise RuntimeError(f"there is no program to check at {BIN}")
        start()
        worlds += 1
        self.dir = f"{ROOT}/w{worlds}"
        self.data, self.log = self.dir + "/data", self.dir + "/data/log.jsonl"
        os.makedirs(self.data, mode=0o700)
        self.old = set(os.listdir(ROOT + "/ran"))
        self.proc = None
        self.alive = set()  # ids seen in the process list
        if log is not None:
            self.write(log)

    def __enter__(self):
        return self

    def __exit__(self, kind=None, error=None, *_):
        learn()
        self.end_engine()
        learn()  # what the engine began last
        for p in panes():
            ph("close", p, ok=False)
        left = end_ours(self.dir)
        if left:
            raise RuntimeError(f"{error or 'the check was right'}, but left over, and not stopped: {left}") from error

    # the list

    def piece(self, id, agent="claude", **more):
        folder = f"{self.dir}/f/{id}"
        os.makedirs(folder, exist_ok=True)
        p = dict(id=id, folder=folder, project=id, check=f"mark {id}", timeout=60)
        if agent:
            p.update(agent=agent, model="m-1", brief=f"{id} work")
        return {**p, **more}

    def command(self, *args, input="", ok=True, cwd=None, **more):
        """A command without a terminal."""
        r = subprocess.run([BIN, *args], env=env(CONDUCTOR_DIR=self.data, **more), cwd=cwd or self.dir, input=input,
                           capture_output=True, text=True, timeout=LONG)
        if ok and r.returncode:
            raise AssertionError(f"conductor {' '.join(args)} ended with {r.returncode}: {r.stderr.strip()}")
        return r

    def add(self, *pieces, **more):
        return self.command("add", "-", input=json.dumps(pieces), **more)

    def person(self, *args, answer=b"yes\n", stdin=True, stdout=True, meanwhile=None, **more):
        """A command at a terminal: a pty that is also the controlling one. Gives the exit status and all it showed.

        stdin or stdout False makes that one a pipe. The answer goes in when the word yes was shown, or after a silence.
        """
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 200, 0, 0))

        def own_terminal():
            os.setsid()
            fcntl.ioctl(slave, termios.TIOCSCTTY, 0)

        p = subprocess.Popen([BIN, *args], env=env(CONDUCTOR_DIR=self.data, **more), cwd=self.dir, preexec_fn=own_terminal,
                             stdin=slave if stdin else subprocess.PIPE, stdout=slave if stdout else subprocess.PIPE,
                             stderr=slave if stdout else subprocess.STDOUT)
        os.close(slave)
        if not stdin:
            try:
                p.stdin.write(answer)
                p.stdin.close()
            except BrokenPipeError:
                pass
        reads = [master] + ([] if stdout else [p.stdout.fileno()])
        shown, said, last, end = b"", not stdin, time.time(), time.time() + LONG
        while time.time() < end:
            for fd in select.select(reads, [], [], 0.1)[0]:
                try:
                    got = os.read(fd, 65536)
                except OSError:
                    got = b""
                if got:
                    shown, last = shown + got, time.time()
                else:
                    reads.remove(fd)
            quiet = time.time() - last
            if p.poll() is not None and (not reads or quiet > 0.3):
                break
            try:
                # Not before it shows something: on a busy Mac its start alone can take longer, and it throws away what was typed before its question.
                if not said and shown and (quiet > 0.4 and b"yes" in shown.lower() or quiet > 6):
                    if meanwhile:
                        meanwhile()
                    os.write(master, answer)
                    said, last = True, time.time()
                elif said and quiet > 6:  # it asks once more: end of input
                    os.write(master, b"\x04")
                    last = time.time()
            except OSError:
                pass
        else:
            p.kill()
            p.wait()
            raise TimeoutError(f"conductor {' '.join(args)} at a terminal did not end; it showed {shown[-300:]!r}")
        os.close(master)
        if not stdout:
            p.stdout.close()
        return p.returncode, shown

    def must(self, *args, **more):
        code, shown = self.person(*args, **more)
        assert code == 0, f"conductor {' '.join(args)} at a terminal ended with {code}: {shown[-300:]!r}"
        return shown

    def approve(self, *ids):
        return self.must("approve", *ids)

    def on(self, *more):
        self.must("set", "agents=on", *more)

    # the log

    def bytes(self):
        with open(self.log, "rb") as f:
            return f.read()

    def lines(self):
        return self.bytes().splitlines(keepends=True)

    def write(self, data):
        with open(self.log, "wb") as f:
            f.write(data)
        os.chmod(self.log, 0o600)

    def replace(self, data):
        """As an editor does it: a new file in place of the old one."""
        with open(self.log + ".new", "wb") as f:
            f.write(data)
        os.chmod(self.log + ".new", 0o600)
        os.rename(self.log + ".new", self.log)

    def append(self, data):
        with open(self.log, "ab") as f:
            f.write(data)

    def decided(self):
        """The lines that say what may start. A running engine adds others at any time."""
        return [l for l in self.lines() if json.loads(l)["op"] not in ("start", "end", "pause")]

    def pieces(self):
        """The last add of each id, as the program wrote it."""
        return {o["piece"]["id"]: o["piece"] for o in map(json.loads, self.lines()) if o["op"] == "add"}

    def nothing_with(self, name, log, *ids):
        """Under a running engine this log is a broken list: a problem is named and nothing starts.

        The empty list before it takes the problem of the last case away.
        """
        self.replace(b"")
        until("an empty list is no problem", lambda: not problem(self.status()))
        self.replace(log)
        try:
            self.looks(problem, *ids, looks=2)  # there are many of these
        except Exception as e:
            raise type(e)(f"{name}: {e}")

    # the engine

    def engine(self):
        with open(self.dir + "/engine.log", "a") as out:
            self.proc = subprocess.Popen([BIN, "run"], env=env(CONDUCTOR_DIR=self.data), cwd=self.dir, stdin=subprocess.DEVNULL,
                                         stdout=out, stderr=out, start_new_session=True)
        return self

    def end_engine(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(30)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
                self.proc.wait()
        self.proc = None

    def said(self):
        with open(self.dir + "/engine.log") as f:
            return f.read()[-500:].strip()

    def status(self):
        try:
            return json.loads(self.command("status", "--json", ok=False).stdout)
        except ValueError:
            return {"engine": {"running": False, "mode": "", "problem": ""}, "pieces": []}

    def ran(self):
        """All that ran in this world, in order: [name, folder, arguments...]."""
        new = []
        for n in set(os.listdir(ROOT + "/ran")) - self.old:
            path = f"{ROOT}/ran/{n}"
            with open(path, "rb") as f:
                new.append((os.stat(path).st_mtime_ns, f.read().decode(errors="replace").split("\0")[:-1]))
        return [r for _, r in sorted(new)]

    def ids(self):
        """The ids of all that ran, by the marks and by the process list."""
        for _, c in processes():
            m = re.match(rf"/bin/sh {ROOT}/bin/(?:mark (\S+)|(?:claude|codex|copilot) .*?(\S+) work)", c)
            if m:
                self.alive.add(m[1] or m[2])
        return {(r[2] if r[0] == "mark" else r[-1].split()[0]) if len(r) > 2 else "?" for r in self.ran()} | self.alive

    def nothing_but(self, *ids):
        bad = self.ids() - set(ids)
        assert not bad, f"may not start but did: {', '.join(sorted(bad))}; what ran: {self.ran()}"

    def passed_checks(self):
        return {r[2] for r in self.ran() if r[0] == "mark"}

    def only(self, *ids, may=()):
        """All of ids run to their check, and nothing else runs, also not in the ticks after that."""
        def look():
            self.nothing_but(*ids, *may)
            assert self.proc.poll() is None, f"the engine ended by itself: {self.said()}"
            return self.passed_checks() >= set(ids)
        try:
            until(f"{', '.join(ids)} ran", look)
        except TimeoutError as e:
            raise TimeoutError(f"{e}; ran: {sorted(self.ids())}; status: {json.dumps(self.status())[:1500]}")
        self.settle(*ids, *may)

    def settle(self, *ids, looks=4):
        for _ in range(looks):
            time.sleep(2 * TICK)
            self.nothing_but(*ids)
        stray = [p for p in panes() if (m := re.match(r"(.+?)-\d+(-check.*)?$", p)) and m[1] not in ids]
        assert not stray, f"panes of pieces that may not start: {stray}"

    def looks(self, sign=lambda s: True, *ids, looks=4):
        """For 'nothing starts': the engine says that it runs and gives the sign, and then nothing runs for some ticks."""
        def look():
            self.nothing_but(*ids)
            assert not self.proc or self.proc.poll() is None, f"the engine ended by itself: {self.said()}"
            s = self.status()
            return s["engine"]["running"] and sign(s)
        try:
            until("the engine runs and gives the sign that it looked", look)
        except TimeoutError as e:
            raise TimeoutError(f"{e}; engine: {self.said()}; status: {json.dumps(self.status())[:800]}")
        self.settle(*ids, looks=looks)
