"""The one way to ph for these scripts: a daemon of our own, never the owner's."""
import atexit, fcntl, json, os, shutil, signal, struct, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
PH = os.path.expanduser("~/.local/bin/ph")
ROOT = os.path.expanduser(f"~/.ph-conductor-{os.getpid()}")
SOCK, STATE = ROOT + "/s", ROOT + "/layout.json"
WRAPPER, STANDIN, ENGINE = (f"{HERE}/{n}.py" for n in ("wrapper", "standin", "engine"))
STEP = 0.1  # seconds between two looks; many of them start a process
LONG = 180  # seconds; only a hang reaches it, the machine is heavily loaded
daemon = None


def env(pane="", **more):
    """From nothing, so that nothing of the owner's leaks in. The assert is the safety rule."""
    assert SOCK.startswith(os.path.expanduser("~/.ph-conductor-")) and len(SOCK) < 104
    e = dict(PH_SOCK=SOCK, PH_DIR=ROOT, PH_DEFAULT_CMD="/bin/sh", SHELL="/bin/sh", HOME=ROOT, TMPDIR=ROOT,
             PATH=f"{ROOT}/bin:/usr/bin:/bin", CLAUDE_CONFIG_DIR=ROOT + "/claude", CODEX_HOME=ROOT + "/codex",
             PH_STORES=ROOT + "/stores", PH_AWAKE_DRY=ROOT + "/awake", PH_POWER_FILE=ROOT + "/power",
             PH_NOTIFY_DRY="1", PH_NOTIFY_HELPER="/usr/bin/true", PH_BIN=PH, TERM="xterm-256color")
    if pane:
        e["PH_PANE"] = pane
    return {**e, **more}


def ph(*args, pane="", ok=True, **more):
    r = subprocess.run([PH, *args], env=env(pane, **more), cwd=ROOT, capture_output=True, text=True, timeout=LONG)
    if ok and r.returncode:
        raise RuntimeError(f"ph {args}: {r.stderr}")
    return r


def ls():
    return {p["pane"]: p for p in json.loads(ph("ls", "--json").stdout)}


def raw():
    """The daemon's own snapshot: it has pid, argv and exit, which ph ls leaves out."""
    r = json.loads(ph("do", SOCK, '{"op":"state"}').stdout)
    return {p["name"]: p for t in (json.loads(r["text"])["tabs"] or []) for p in t["panes"]}


def until(what, f, limit=LONG):
    end = time.time() + limit
    while time.time() < end:
        v = f()
        if v:
            return v
        time.sleep(STEP)
    raise TimeoutError(what)


def up():
    return daemon.poll() is None and ph("ls", "--json", ok=False).returncode == 0


def start(restore=False, **more):
    global daemon
    for d in ("bin", "claude", "codex", "stores", "a"):
        os.makedirs(f"{ROOT}/{d}", mode=0o700, exist_ok=True)
    assert (shutil.which("claude", path=env()["PATH"]) or ROOT).startswith(ROOT), "a real agent is on the path"
    with open(ROOT + "/daemon.log", "a") as log:
        daemon = subprocess.Popen([PH, "daemon", SOCK, STATE, ROOT + "/log", *(["restore"] if restore else [])],
                                  env=env(**more), cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                  start_new_session=True)
    until("daemon up", up)


def stop(how="kill-server"):
    if how == "kill-server":
        ph("kill-server", ok=False)
    else:
        os.kill(daemon.pid, how)
    daemon.wait(LONG)


def ours():
    """Processes that name our folder in their command line. Nothing else is ever killed."""
    out = subprocess.run(["/bin/ps", "-axo", "pid=,command="], capture_output=True, text=True).stdout
    rows = (l.split(None, 1) for l in out.splitlines())
    return [int(r[0]) for r in rows if len(r) > 1 and ROOT + "/" in r[1] and int(r[0]) != os.getpid()]


def clean():
    if daemon and daemon.poll() is None:
        daemon.kill()
        daemon.wait()
    for _ in range(20):
        left = ours()
        for p in left:
            try:
                os.kill(p, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if not left:
            break
        time.sleep(0.2)
    shutil.rmtree(ROOT, ignore_errors=True)


atexit.register(clean)
for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(s, lambda *_: sys.exit(1))


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def held(d):
    """Is the lock held? F_GETLK only asks: taking the lock to test it would make a wrapper that starts now give up."""
    try:
        with open(d + "/lock", "rb") as f:
            r = fcntl.fcntl(f, fcntl.F_GETLK, struct.pack("qqihh", 0, 0, 0, fcntl.F_WRLCK, 0))
            return struct.unpack("qqihh", r)[3] != fcntl.F_UNLCK
    except FileNotFoundError:
        return False


def truth(d):
    if os.path.exists(d + "/exit"):
        return "finished"
    if held(d):
        return "runs"
    return "cut off" if os.path.exists(d + "/started") else "not started"


def lines(path):
    try:
        with open(path) as f:
            return f.read().splitlines()
    except FileNotFoundError:
        return []


def marks(d, word):
    return [int(l.split()[1]) for l in lines(d + "/marks") if l.split()[0] == word]


def attempt(name, *standin):
    d = f"{ROOT}/a/{name}"
    os.makedirs(d)
    with open(d + "/argv.json", "w") as f:
        json.dump([sys.executable, STANDIN, d, *standin], f)
    return d


def command(d, *form):
    return [sys.executable, WRAPPER, *form, d]


def new(name, d, *form, **kw):
    return ph("new", "-n", name, "-c", ROOT, "--", *command(d, *form), **kw)


def touch(path):
    open(path, "w").close()


def median(xs):
    return sorted(xs)[len(xs) // 2]
