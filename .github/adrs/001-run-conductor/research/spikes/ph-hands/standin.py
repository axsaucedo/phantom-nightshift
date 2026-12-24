"""standin.py ATTEMPT_DIR [--states] [--ignore-hup] [--exit N] [--child]: a program in place of an agent.

It ends when ATTEMPT_DIR/release is there. A lock of its own, that no child gets, is the witness for "never two at once".
"""
import base64, fcntl, os, signal, subprocess, sys, time

d, opts = sys.argv[1], sys.argv[2:]


def mark(what):
    with open(d + "/marks", "a") as f:
        f.write(f"{what} {os.getpid()} {time.time()}\n")


def wait_for(name):
    end = time.time() + 900
    while not os.path.exists(f"{d}/{name}") and time.time() < end:
        time.sleep(0.01)


if "--ignore-hup" in opts:
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
witness = open(d + "/witness", "w")
try:
    fcntl.flock(witness, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    mark("overlap")
if "--child" in opts:  # something the agent leaves behind, such as a server; it gets the lock as any child may
    subprocess.Popen([sys.executable, "-c", "import time; time.sleep(900)", d], close_fds=False, start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
mark("begin")
if "--states" in opts:
    for s in ("working", "blocked:kind=question:msg=" + base64.b64encode(b"which colour?").decode(), "done"):
        wait_for("say-" + s.split(":")[0])
        mark("say-" + s.split(":")[0])
        print(f"\x1b]7501;state={s}\x1b\\", end="", flush=True)
wait_for("release")
mark("end")
sys.exit(int(opts[opts.index("--exit") + 1]) if "--exit" in opts else 0)
