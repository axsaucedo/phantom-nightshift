"""make try: a second ph of its own, with stand-ins in place of real agents and an empty list. All of it lives in a folder that goes away when you leave.

A night of made-up work lies ready in night.json. Nothing here reaches your own ph, a real agent or ~/.conductor.
"""
import json, os, shutil, subprocess, sys

import bench

REPO = os.path.dirname(bench.TESTS)


def prepare():
    """The folder of the playground, and the environment for all that runs in it."""
    here = bench.place()
    for name in "night.json", "one.json":
        shutil.copy(f"{REPO}/docs/walkthrough/{name}", here)
        with open(f"{here}/{name}") as f:
            for piece in json.load(f):
                os.makedirs(f"{here}/{piece['folder']}", exist_ok=True)
    plain = bench.env
    # Also for the daemon, so that every pane of this ph has the program and its list.
    bench.env = lambda *home, **more: plain(*home, **{"CONDUCTOR_DIR": here + "/data", "PATH": f"{REPO}/bin:{bench.ROOT}/bin:/usr/bin:/bin:/usr/sbin:/sbin", "PS1": "$ ", "BASH_SILENCE_DEPRECATION_WARNING": "1", **more})
    bench.start()
    bench.ph("new", "-n", "shell", "-c", here)
    return here


def main():
    if not sys.stdin.isatty():
        sys.exit("make try needs a terminal")
    here = prepare()
    env = bench.env(**{k: os.environ[k] for k in ("TERM", "COLORTERM", "TERM_PROGRAM") if k in os.environ})
    subprocess.run([bench.PH, "attach"], env=env, cwd=here)
    print("the playground is gone")


if __name__ == "__main__":
    main()
