"""The test bench: a ph daemon of our own, stand-in agents, and ways to run the conductor. Nothing in it reaches the owner's ph or a real agent.

    here = bench.place()                                   a new folder for this check
    bench.conductor(here, "add", "a", "--check", "true")   run it to its end: returncode, stdout, stderr
    bench.at_terminal(here, "yes", "approve")              the same at a terminal, with 'yes' typed
    bench.wait_for(lambda: "end a" in ...)                 a condition, never a short sleep
    bench.panes(), bench.marks(FILE), bench.processes(TEXT)

All of it is in ROOT, which goes away at the end. After each check the runner calls tidy(). ROOT has a mark file that install() writes: a folder without it is not ours, and nothing in it is started, killed or deleted.

Only a process that the bench knows by its id gets a signal, see learn(). One that merely names ROOT may be somebody's tail or grep: it makes the check fail, which says its id and command, and it is not stopped.
"""
import atexit, itertools, json, os, pty, select, shutil, signal, subprocess, sys, termios, time, traceback

TESTS = os.path.dirname(os.path.abspath(__file__))
CONDUCTOR = os.path.abspath(os.environ.get("CONDUCTOR_BIN") or os.path.dirname(TESTS) + "/bin/conductor")
PH = os.path.realpath(shutil.which("ph") or os.path.expanduser("~/.local/bin/ph"))
# The playground has a folder that stays, so that it can be reached from any shell.
ROOT = os.environ.get("BENCH_ROOT") or os.path.realpath(os.path.expanduser("~")) + f"/.ph-conductor-{os.getpid()}"
MARK = ROOT + "/.bench"
MAIN = ROOT + "/ph"  # the folder of the daemon that the whole run shares; a daemon is named by its folder
AGENTS = ("claude", "codex", "copilot")
LIMIT = 120  # seconds; the machine is shared and slow, so only a hang should reach it
GRACE = 10  # seconds in which what is about to end may do so, before it counts as left over
daemons, count = {}, itertools.count(1)
known = {}  # {pid: start time} of what we started and what that has started
named = set()  # (pid, start time) of what a check has failed for already, so that the next one does not fail for it too


def env(home=MAIN, **more):
    """The environment for all that we start. It is built from nothing, so nothing of the owner's leaks in."""
    e = dict(PH_SOCK=home + "/s", PH_DIR=home, PH_STORES=home + "/stores", PH_DEFAULT_CMD="/bin/sh", SHELL="/bin/sh", PH_BIN=PH,
             PH_AWAKE_DRY=home + "/awake", PH_POWER_FILE=home + "/power", PH_NOTIFY_DRY="1", PH_NOTIFY_HELPER="/usr/bin/true", PH_NO_PHANTOM="1",
             PH_TERMINAL=PH,  # the checks play the person at the keyboard: what 'ph send' types counts as theirs, since only theirs may answer a question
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
    """The safety rule of the end: BENCH_ROOT may name any folder, and we end what its files name and delete it."""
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
    pid = daemons[home].pid
    with open(home + "/daemon.pid", "w") as f:
        # The playground is ended by another process than the one that started it, and perhaps in a pane of this daemon.
        json.dump({"pid": pid, "born": table()[pid][3]}, f)
    wait_for(lambda: ph("ls", "--json", home=home, ok=False).returncode == 0, what="our ph")


def kill(home, how=signal.SIGKILL):
    learn()  # what runs in its panes has no parent that we know after this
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
    """{pid: (group, command)} of the processes with the marker in their command line, this one left out. To look only: a name is no proof that a process is ours."""
    return {pid: (group, command) for pid, (_, group, _, _, command) in table().items() if marker in command and pid != os.getpid()}


# Which processes are ours

def ps(*args):
    # The start time has the words of the language, and it is compared and read.
    p = subprocess.Popen(["/bin/ps", *args], env={**os.environ, "LC_ALL": "C"}, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace")
    return p.pid, p.communicate()[0].splitlines()


def table():
    """{pid: (parent, group, terminal, start time, command)} of all that runs, without ps itself and without what has ended and only waits to be asked for its status."""
    own, lines = ps("-axwwo", "pid=,ppid=,pgid=,tty=,stat=,lstart=,command=")
    rows = (l.split(None, 10) for l in lines)
    return {int(r[0]): (int(r[1]), int(r[2]), r[3], " ".join(r[5:10]), r[10]) for r in rows if len(r) == 11 and r[4][0] != "Z" and int(r[0]) != own}


def parents(rows):
    """This process, the one that started it, and so on up to the first."""
    line = [os.getpid()]
    while line[-1] in rows and rows[line[-1]][0] not in line:
        line.append(rows[line[-1]][0])
    return line


def note(rows, pid, path):
    """Knows a process from now on that has written its id into this file. A number in a file is only believed for a process that was born after the bench and before the file: another one is a stranger, and all that it has started would be taken for ours too. The start times are whole seconds, so we and our parents, who may be as young as the bench, are refused by number."""
    if pid <= 1 or pid not in rows or pid in parents(rows):
        return False
    born = time.mktime(time.strptime(rows[pid][3], "%a %b %d %H:%M:%S %Y"))  # in whole seconds
    if not int(os.stat(MARK).st_mtime) <= born <= os.stat(path).st_mtime:
        return False
    known[pid] = rows[pid][3]
    return True


def own(path):
    """For a check that leaves processes behind on purpose: they wrote their ids into this file as marks, and tidy() ends them."""
    rows = table()
    for *_, pid in marks(path):
        note(rows, pid, path)


def learn():
    """Notes the start time of each process that is ours, and gives {pid: command} of those that run.

    Ours is what we started, and what a process of ours has started, seen by its parent or its group while that lives. A process whose parent has ended is known by the file in which our programs write down an id: daemon.pid, the engine.json of an engine and the started of a job."""
    rows, servers = table(), set()
    for folder, _, files in os.walk(ROOT):
        for name in {"daemon.pid", "engine.json", "started"} & set(files):
            path = f"{folder}/{name}"
            try:
                with open(path) as f:
                    said = json.load(f)
                if name != "daemon.pid":
                    note(rows, said["pid"] if name == "engine.json" else said, path)
                elif said["pid"] > 1 and rows[said["pid"]][3] == said["born"]:  # written by a bench, with the start time
                    known[said["pid"]] = said["born"]
                    servers.add(said["pid"])
            except (OSError, ValueError, KeyError, TypeError):
                pass  # taken away meanwhile, or a check has put something else there
    me = os.getpid()
    ours = {me} | {pid for pid, born in known.items() if pid in rows and rows[pid][3] == born}
    # Of what a daemon starts, only the panes: they have a terminal. A helper of a daemon that goes on is not ours to end.
    while new := {pid for pid, (parent, group, terminal, *_) in rows.items() if pid not in ours
                  and (parent in ours and (parent not in servers or terminal != "??") or group in ours - servers - {me})}:
        ours |= new
    ours.remove(me)
    known.update((pid, rows[pid][3]) for pid in ours)
    return {pid: rows[pid][4] for pid in ours}


def send(pid, how=signal.SIGKILL):
    """A signal to a process that we know. Its start time is looked at right before, for its number may belong to a stranger by now."""
    born = [" ".join(l.split()) for l in ps("-o", "lstart=", "-p", str(pid))[1]]
    if pid not in known or born != [known[pid]]:
        raise ProcessLookupError(f"{pid} is not a process that the bench knows")
    os.kill(pid, how)


# The end

def strays(keep):
    """{(pid, start time): command} of what seems to belong to us and is not known: a process that names ROOT, and a conductor that has a file open in it, for an engine need not name it."""
    out = subprocess.run(["/usr/sbin/lsof", "-t", "+D", ROOT], capture_output=True, text=True).stdout
    holds = {int(p) for p in out.split()}
    return {(pid, born): command for pid, (*_, born, command) in table().items()
            if (ROOT + "/" in command or pid in holds and "conductor" in command) and pid not in {os.getpid(), *keep}}


def end_all(keep=()):
    """Ends all that we know, and gives what is left over and was not named before."""
    ours()

    def over():
        left = set(learn()) - set(keep)
        for pid in left:
            try:
                send(pid)
            except (ProcessLookupError, PermissionError):
                pass  # it has just ended, or it is a ps, which runs as root and ends by itself
        return not left
    end = time.monotonic() + GRACE
    while True:
        wait_for(over, what="the end of our processes")
        left = {who: command for who, command in strays(keep).items() if who not in named}
        if not left or time.monotonic() > end:
            named.update(left)
            return left
        time.sleep(0.1)


def complain(left):
    if left:
        raise RuntimeError("left over, and not stopped, since the bench does not know who started it: " + "; ".join(f"{pid} {command}" for (pid, _), command in left.items()))


def tidy():
    """After each check: ends what it left and closes its panes, so that the next may use the same names. Fails if something is left over that we do not know."""
    ours()
    if not os.path.exists(ROOT):
        return
    alive = MAIN in daemons and daemons[MAIN].poll() is None
    left = end_all([daemons[MAIN].pid] if alive else [])
    for home in [h for h in daemons if h != MAIN or not alive]:
        daemons.pop(home).wait()
    if alive:
        for name in panes():
            ph("close", name, ok=False)
    complain(left)


def stop():
    """Ends everything of ours and removes the folder, also if something is left over, which it then says. The bench can be used again after it."""
    ours()
    if os.path.exists(ROOT):
        left = end_all()
        for d in daemons.values():
            if d:
                d.wait()
        daemons.clear()
        shutil.rmtree(ROOT)
        complain(left)


def at_exit():
    # A second signal must not cut the cleaning short.
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, signal.SIG_IGN)
    try:
        stop()
    except Exception:
        # Python prints an error of this place and ends with 0 all the same.
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)


def interrupted(*_):
    raise KeyboardInterrupt


atexit.register(at_exit)
for s in (signal.SIGTERM, signal.SIGHUP):
    signal.signal(s, interrupted)
