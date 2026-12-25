"""The program in each pane of the conductor: wrapper.py --session-id X JOB. It runs one job, once, and writes down how it ended.

JOB is a folder in the attempt's folder. The files there:
job.json    what to run, written by the engine
wrapper     locked as long as the wrapper lives; its time is when it was last alive, its text the seconds that the job has run
alive       locked by the program and all that it leaves behind
started     the process group of the program. A job with this file never begins again
over        written by the engine: end it, and why
output      the last screen of an agent, all output of a check
exit        {"status", "why"}: it is over
A file 'stop' in the attempt's folder ends every job of it.
"""
import fcntl, json, os, signal, struct, sys, termios, time

STEP = 0.1  # seconds between two looks
GRACE = 5  # seconds from the hangup to the kill


def put(path, text):
    """All of it or nothing, also when we are killed here."""
    with open(f"{path}.{os.getpid()}", "w") as f:
        f.write(text)
    os.rename(f.name, path)


def read(path, last=None):
    """The text of a file, or only its last bytes. None without a file."""
    try:
        with open(path, errors="replace") as f:
            if last:
                f.buffer.seek(max(os.fstat(f.fileno()).st_size - last, 0))
            return f.read()
    except FileNotFoundError:
        return None


def held(path):
    """Whether a process has the lock. F_GETLK only asks: to take the lock for a test would make a wrapper that starts now give up."""
    try:
        with open(path, "rb") as f:
            answer = fcntl.fcntl(f, fcntl.F_GETLK, struct.pack("qqihh", 0, 0, 0, fcntl.F_WRLCK, 0))
            return struct.unpack("qqihh", answer)[3] != fcntl.F_UNLCK
    except FileNotFoundError:
        return False


def signal_group(group, *signals):
    """Whether the group has a living process. Signal 0 only asks."""
    try:
        for s in signals or [0]:
            os.killpg(group, s)
        return True
    except (ProcessLookupError, PermissionError):
        return False  # the Mac says PermissionError when only processes are left that have ended


def child(spec, job, go):
    """After the fork: becomes the program."""
    try:
        os.setpgid(0, 0)
        # The front of the terminal, so that what the owner types reaches the program. SIGTTOU is ignored here, it would stop us.
        os.tcsetpgrp(0, os.getpid())
    except OSError:
        pass  # no terminal: it runs all the same
    for s in (signal.SIGHUP, signal.SIGINT, signal.SIGQUIT, signal.SIGTERM, signal.SIGTSTP, signal.SIGTTOU, signal.SIGPIPE, signal.SIGXFSZ):
        signal.signal(s, signal.SIG_DFL)
    if not os.read(go, 1):
        os._exit(0)  # the wrapper died before it could write 'started'
    try:
        if not spec["screen"]:
            os.dup2(os.open(os.devnull, os.O_RDONLY), 0)
            out = os.open(job + "/output", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            os.dup2(out, 1)
            os.dup2(out, 2)
        os.chdir(spec["folder"])
        os.execvpe(spec["argv"][0], spec["argv"], {**os.environ, "CONDUCTOR_PIECE": spec["id"]})
    except (OSError, ValueError) as e:
        os.write(2, f"conductor: {e}\n".encode())
    os._exit(127)


def main(args):
    # ph starts the panes that it had again after a restart, and writes --resume in place of --session-id then. Whether the job may begin now is for the engine to say.
    if len(args) != 3 or args[0] != "--session-id":
        return
    job = args[2]
    stop = os.path.dirname(job) + "/stop"
    lock = os.open(job + "/wrapper", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    hangup = []
    for s in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(s, lambda *_: hangup.append(1))
    for s in (signal.SIGINT, signal.SIGQUIT, signal.SIGTSTP, signal.SIGTTOU):
        signal.signal(s, signal.SIG_IGN)
    # Looked at with the lock in hand. Who wants to end a job writes its file first and then asks for the lock, so one of the two sees the other.
    if hangup or any(map(os.path.exists, (job + "/started", job + "/exit", job + "/over", stop))):
        return
    spec = json.loads(read(job + "/job.json"))
    alive = os.open(job + "/alive", os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(alive, fcntl.LOCK_EX)
    os.set_inheritable(alive, True)
    wait, go = os.pipe()
    pid = os.fork()
    if not pid:
        os.close(go)
        child(spec, job, wait)
    # This clock stands still while the Mac sleeps and does not jump, so neither ends a healthy job.
    status, shown, born, beat = None, 0, time.monotonic(), 0

    def reap():
        nonlocal status
        if status is None:
            done, code = os.waitpid(pid, os.WNOHANG)
            if done:
                status = os.waitstatus_to_exitcode(code)
        return status is not None

    def output():
        """The screen of an agent into the file, or what is new in the file of a check onto the screen."""
        nonlocal shown
        if spec["screen"]:
            for _ in range(20):
                # What the program printed last may still be on its way to ph.
                if not struct.unpack("i", fcntl.ioctl(1, termios.TIOCOUTQ, bytes(4)))[0]:
                    break
                time.sleep(STEP)
            put(job + "/output", ph.call("read", os.environ["PH_PANE"], limit=3, program=spec["ph"]))
        elif os.path.exists(job + "/output"):
            with open(job + "/output", "rb") as f:
                f.seek(shown)
                while data := f.read(65536):
                    shown += (sent := os.write(1, data))
                    if sent < len(data):
                        break

    def show():
        try:
            output()
        except (OSError, KeyError, ValueError):
            pass  # without ph or its terminal there is nothing to show, and the job matters more

    if not spec["screen"]:
        os.set_blocking(1, False)  # a ph that hangs must not keep us from ending the check
    put(job + "/started", str(pid))
    os.write(go, b"1")
    os.close(go)
    why = ""
    while not why and not reap():
        try:
            why = "hangup" if hangup else "stopped" if os.path.exists(stop) else read(job + "/over") or ""
            os.stat(job + "/wrapper")
            if time.monotonic() - beat > 1:
                beat = time.monotonic()
                os.pwrite(lock, b"%012.1f" % (beat - born), 0)
        except (FileNotFoundError, NotADirectoryError):
            why = "hangup"  # our files were taken away, and without them nobody can find the program any more
        except OSError:
            pass  # a disk that is full or a folder that is closed for a moment is no reason to end it
        if not spec["screen"]:
            show()
        time.sleep(0 if why else STEP)
    if not why and status:
        time.sleep(2 * STEP)  # a program that dies with its terminal can be faster than our own hangup
        why = "hangup" if hangup else ""
    if why != "hangup":
        show()  # before the end, since a program may clear its screen when it is ended
    signal_group(pid, signal.SIGHUP, signal.SIGTERM, signal.SIGCONT)
    begin = time.monotonic()
    while not reap() or signal_group(pid):
        # ph kills us a second after its hangup, and then nobody writes 'exit'.
        if time.monotonic() - begin > (4 * STEP if hangup else GRACE):
            signal_group(pid, signal.SIGKILL)
        time.sleep(STEP / 2)
    if not spec["screen"]:
        show()
    while os.path.isdir(os.path.dirname(job)):
        try:
            os.makedirs(job, exist_ok=True)
            return put(job + "/exit", json.dumps({"status": status, "why": why or "itself"}))
        except OSError:
            if hangup:
                return
            time.sleep(1)  # a full disk: without this file the work would count as cut off


if __name__ == "__main__":
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    from conductor import ph
    main(sys.argv[1:])
    # Always with 0, for then ph closes the pane.
