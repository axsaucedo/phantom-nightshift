"""engine.py ATTEMPT_DIR NAME PAUSE [wrapper options]: the part of the engine that starts a piece.

PAUSE is before or after: it stops there, next to ph new, until it is killed. With no it goes on. Its environment is the caller's.
"""
import os, sys, time

import subprocess

d, name, pause, form = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]


def stop_at(where):
    open(f"{d}/at-{where}", "w").close()
    while pause == where:
        time.sleep(0.01)


with open(d + "/log", "a") as f:
    f.write("start\n")
    f.flush()
    os.fsync(f.fileno())
stop_at("before")
here = os.path.dirname(os.path.abspath(__file__))
subprocess.run([os.environ["PH_BIN"], "new", "-n", name, "-c", d, "--",
                sys.executable, here + "/wrapper.py", *form, d], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
stop_at("after")
