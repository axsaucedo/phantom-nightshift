"""wrapper.py [--once] [--catch-hup] [--session-id X | --resume X] ATTEMPT_DIR: the design under test.

Without options it is the design as proposed. The options are the changes the spike tries.
"""
import fcntl, json, os, signal, subprocess, sys, time

d, opts, agent = sys.argv[-1], sys.argv[1:-1], None


def note(what):
    with open(d + "/events", "a") as f:
        f.write(f"{what} {os.getpid()} {int('--resume' in opts)}\n")


def put(name, text):
    with open(f"{d}/{name}.tmp", "w") as f:
        f.write(text)
    os.rename(f"{d}/{name}.tmp", f"{d}/{name}")


note("up")
while os.path.exists(d + "/hold"):  # only for the test: makes the gap before the lock as long as we like
    time.sleep(0.01)
lock = os.open(d + "/lock", os.O_RDWR | os.O_CREAT, 0o600)
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    note("refused-locked")
    sys.exit(0)
if os.path.exists(d + "/exit"):
    note("refused-exit")
    sys.exit(0)
if "--once" in opts:
    if os.path.exists(d + "/started"):
        note("refused-started")
        sys.exit(0)
    put("started", str(os.getpid()))
if "--catch-hup" in opts:
    # When ph dies only the first process of the pane, we, gets the hangup, so it is passed on. We stay to write the
    # exit file; and while we live ph kills the whole group a second later, also an agent that ignores the hangup.
    # A handler and not SIG_IGN: exec gives the agent the default back.
    signal.signal(signal.SIGHUP, lambda *_: agent.send_signal(signal.SIGHUP) if agent else sys.exit(129))
note("runs")
with open(d + "/argv.json") as f:
    argv = json.load(f)
agent = subprocess.Popen(argv, pass_fds=[lock], env={**os.environ, "ATTEMPT": d})
code = agent.wait()
put("exit", str(code))
sys.exit(code if code >= 0 else 128 - code)
