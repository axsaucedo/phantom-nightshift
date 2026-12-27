"""The test bench: a ph daemon of our own, stand-in agents, and ways to run the conductor. Nothing in it reaches the owner's ph or a real agent.

    here = bench.place()                                   a new folder for this check
    bench.conductor(here, "add", "a", "--check", "true")   run it to its end: returncode, stdout, stderr
    bench.at_terminal(here, "yes", "approve")              the same at a terminal, with 'yes' typed
    bench.wait_for(lambda: "end a" in ...)                 a condition, never a short sleep
    bench.panes(), bench.marks(FILE), bench.processes(TEXT)

All of it is in ROOT, which goes away at the end. After each check the runner calls tidy(). ROOT has a mark file that install() writes: a folder without it is not ours, and nothing in it is started, killed or deleted.
"""
import atexit, itertools, json, os, pty, select, shutil, signal, subprocess, sys, termios, time

TESTS = os.path.dirname(os.path.abspath(__file__))
CONDUCTOR = os.path.abspath(os.environ.get("CONDUCTOR_BIN") or os.path.dirname(TESTS) + "/bin/conductor")
PH = os.path.realpath(shutil.which("ph") or os.path.expanduser("~/.local/bin/ph"))
# The playground has a folder that stays, so that it can be reached from any shell.
ROOT = os.environ.get("BENCH_ROOT") or os.path.realpath(os.path.expanduser("~")) + f"/.ph-conductor-{os.getpid()}"
MARK = ROOT + "/.bench"
MAIN = ROOT + "/ph"  # the folder of the daemon that the whole run shares; a daemon is named by its folder
AGENTS = ("claude", "codex", "copilot")
LIMIT = 120  # seconds; the machine is shared and slow, so only a hang should reach it
daemons, count = {}, itertools.count(1)


def env(home=MAIN, **more):
    """The environment for all that we start. It is built from nothing, so nothing of the owner's leaks in."""
    e = dict(PH_SOCK=home + "/s", PH_DIR=home, PH_STORES=home + "/stores", PH_DEFAULT_CMD="/bin/sh", SHELL="/bin/sh", PH_BIN=PH,
             PH_AWAKE_DRY=home + "/awake", PH_POWER_FILE=home + "/power", PH_NOTIFY_DRY="1", PH_NOTIFY_HELPER="/usr/bin/true", PH_NO_PHANTOM="1",
             HOME=home, TMPDIR=home, CLAUDE_CONFIG_DIR=home + "/claude", CODEX_HOME=home + "/codex",
             PATH=ROOT + "/bin:/usr/bin:/bin:/usr/sbin:/sbin", TERM="xterm-256color", LANG="en_US.UTF-8")
    e.update(more)
    # The two safety rules of the bench, looked at on every start.
    if not os.path.realpath(e["PH_SOCK"]).startswith(ROOT + "/") or len(e["PH_SOCK"]) > 103:
        raise RuntimeError(f"not a socket of ours: {e['PH_SOCK']}")
    for name in AGENTS:
        if shutil.which(name, path=e["PATH"]) not in (None, f"{ROOT}/bin/{name}"):
            raise RuntimeError(f"a real {name} is on the PATH")
    return e


def ours():
    """The safety rule of the end: BENCH_ROOT may name any folder, and we kill by its name and delete it."""
    if os.path.exists(ROOT) and not os.path.exists(MARK):
        raise RuntimeError(f"{ROOT} is not a folder that the bench made, so nothing in it is started, killed or deleted")


def install():
    os.makedirs(ROOT, mode=0o700)  # fails if it is there: the mark goes only into a folder that we made
    open(MARK, "w").close()
    os.mkdir(ROOT + "/bin", 0o700)
    os.symlink(PH, ROOT + "/bin/ph")
    os.symlink(os.path.realpath(sys.executable), ROOT + "/bin/python3")
    with open(ROOT + "/bin/caffeinate", "w") as f:
        # In place of the real one: says how it was called, and ends with the process that it is to watch.
        f.write(f'#!/bin/sh\necho "$@" >> {ROOT}/caffeinated\nwhile kill -0 "$3" 2>/dev/null; do sleep 1; done\n')
    os.chmod(f.name, 0o700)
    with open(TESTS + "/standin.py") as f:
        text = f"#!{ROOT}/bin/python3 -IS\n" + f.read()
    for name in AGENTS:
        with open(f"{ROOT}/bin/{name}", "w") as f:
            f.write(text)
        os.chmod(f.name, 0o700)


def place():
    """A new folder. The conductor of a check has its data in 'data' in it."""
    ours()
    if not os.path.exists(ROOT):
        install()
    d = f"{ROOT}/c{next(count)}"
    os.makedirs(d)
    return d


def wait_for(condition, limit=LIMIT, what="the condition"):
    end = time.monotonic() + limit
    while True:
        value = condition()
        if value:
            return value
        if time.monotonic() > end:
            raise TimeoutError(f"{what} did not hold within {limit} s")
        time.sleep(0.1)


# ph

def start(home=MAIN, restore=False):
    ours()
    if not os.path.exists(ROOT):
        install()
    for d in ("stores", "claude", "codex"):
        os.makedirs(f"{home}/{d}", mode=0o700, exist_ok=True)
    with open(home + "/daemon.log", "a") as log:
        daemons[home] = subprocess.Popen([PH, "daemon", home + "/s", home + "/layout.json", home + "/log", *(["restore"] if restore else [])],
                                         env=env(home), cwd=home, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    wait_for(lambda: ph("ls", "--json", home=home, ok=False).returncode == 0, what="our ph")


def kill(home, how=signal.SIGKILL):
    daemons[home].send_signal(how)
    daemons[home].wait(LIMIT)


def second():
    """A daemon that a check may kill() and start(home, restore=True). The shared one stops first, so there is one at a time; it comes back when needed."""
    if MAIN in daemons:
        kill(MAIN)
        del daemons[MAIN]
    home = f"{ROOT}/ph{next(count)}"
    start(home)
    return home


def ph(*args, home=MAIN, ok=True):
    if home == MAIN and MAIN not in daemons:
        start()
    r = subprocess.run([PH, *args], env=env(home), cwd=home, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=LIMIT)
    if ok and r.returncode:
        raise RuntimeError(f"ph {args}: {r.stderr}")
    return r


def panes(home=MAIN):
    return {p["pane"]: p for p in json.loads(ph("ls", "--json", home=home).stdout)}


# The conductor

def conductor_env(here, home=MAIN, **more):
    if home == MAIN and MAIN not in daemons:
        start()
    if not os.path.exists(CONDUCTOR):
        raise FileNotFoundError(f"there is no conductor at {CONDUCTOR}")
    return env(home, CONDUCTOR_DIR=here + "/data", CONDUCTOR_TICK="0.2", **more)


def conductor(here, *args, home=MAIN, stdin="", limit=LIMIT, **more):
    return subprocess.run([CONDUCTOR, *args], env=conductor_env(here, home, **more), cwd=here, input=stdin, capture_output=True, text=True, timeout=limit)


def at_terminal(here, answer, *args, home=MAIN, limit=LIMIT, meanwhile=None, ahead=None, cols=None, **more):
    """Runs it at a terminal of its own and types the answer, after the question if it is approve. stdout has all that the terminal showed, the answer too. meanwhile() is called while it asks for 'yes', before the answer is typed. ahead is typed before the program begins. cols is the width of the terminal; without it the terminal does not know its size."""
    e = conductor_env(here, home, **more)
    pid, fd = pty.fork()
    if pid == 0:
        try:
            if cols:
                termios.tcsetwinsize(0, (40, cols))
            os.chdir(here)
            os.execve(CONDUCTOR, [CONDUCTOR, *args], e)
        finally:
            os._exit(127)
    shown, status, end = b"", None, time.monotonic() + limit
    asked = b"Type yes to approve" if "approve" in args else b""
    try:
        if ahead is not None:
            os.write(fd, ahead.encode() + b"\n")
        while True:
            if asked is not None and asked in shown:
                asked = None
                if meanwhile:
                    meanwhile()
                os.write(fd, answer.encode() + b"\n")
            if select.select([fd], [], [], 0.1)[0]:
                try:
                    data = os.read(fd, 65536)
                except OSError:
                    data = b""
                shown += data
                if data:
                    continue
            if status is not None:
                break
            # Its end and not that of the terminal: something that it started may hold the terminal open. One more round then reads the rest.
            done, code = os.waitpid(pid, os.WNOHANG)
            if done:
                status = code
                continue
            if time.monotonic() > end:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
                raise TimeoutError(f"conductor {args} at a terminal did not end within {limit} s: {shown!r}")
            time.sleep(0.05)
    finally:
        os.close(fd)
    return subprocess.CompletedProcess(args, os.waitstatus_to_exitcode(status), shown.decode(errors="replace").replace("\r\n", "\n"), "")


# What happened

def marks(path):
    """[(begin or end, text, pid)] in the order in which it happened."""
    try:
        with open(path) as f:
            return [(what, text, int(pid)) for what, text, pid in (l.split() for l in f)]
    except FileNotFoundError:
        return []


def processes(marker):
    """{pid: (group, command)} of the processes with the marker in their command line, this one left out."""
    out = subprocess.run(["/bin/ps", "-axwwo", "pid=,pgid=,command="], capture_output=True, text=True, errors="replace").stdout
    rows = (l.split(None, 2) for l in out.splitlines())
    return {int(r[0]): (int(r[1]), r[2]) for r in rows if len(r) == 3 and marker in r[2] and int(r[0]) != os.getpid()}


# The end

def leftovers():
    """Ours are the processes that name ROOT, and a conductor that has a file open in it: an engine need not name it."""
    out = subprocess.run(["/usr/sbin/lsof", "-t", "+D", ROOT], capture_output=True, text=True).stdout
    holds = {int(p) for p in out.split()}
    return set(processes(ROOT + "/")) | (holds & set(processes("conductor")))


def end_all(keep=()):
    ours()
    def left():
        found = leftovers() - set(keep)
        for pid in found:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        return not found
    wait_for(left, what="the end of our processes")


def tidy():
    """After each check: ends what it left and closes its panes, so that the next may use the same names."""
    ours()
    for home in [h for h in daemons if h != MAIN]:
        daemons.pop(home).kill()
    if not os.path.exists(ROOT):
        return
    alive = MAIN in daemons and daemons[MAIN].poll() is None
    end_all([daemons[MAIN].pid] if alive else [])
    if alive:
        for name in panes():
            ph("close", name, ok=False)
    else:
        daemons.pop(MAIN, None)


def stop():
    """Ends everything of ours and removes the folder. The bench can be used again after it."""
    ours()
    if os.path.exists(ROOT):
        for d in daemons.values():
            d.kill()
            d.wait()
        daemons.clear()
        end_all()
        shutil.rmtree(ROOT)


def at_exit():
    # A second signal must not cut the cleaning short.
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, signal.SIG_IGN)
    stop()


def interrupted(*_):
    raise KeyboardInterrupt


atexit.register(at_exit)
for s in (signal.SIGTERM, signal.SIGHUP):
    signal.signal(s, interrupted)
