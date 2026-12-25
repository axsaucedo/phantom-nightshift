#!/usr/bin/env python3
"""The playground of WALKTHROUGH.md: a second ph with stand-ins in place of real agents, and a list of its own. It lives in tmp/try of this repository until 'demo end'.

    demo                    opens its window, with a shell and the screen of the conductor (also: make try)
    demo conductor ARGS...  runs the conductor on its list
    demo ph ARGS...         runs ph on its panes
    demo end                ends all that runs in it and deletes its folder

Each of them works from any shell in any folder, and starts the playground if it is not there. Nothing here reaches your own ph, a real agent or ~/.conductor.
"""
import atexit, json, os, shutil, signal, subprocess, sys

REPO = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
HERE = REPO + "/tmp/try"
os.environ["BENCH_ROOT"] = HERE
import bench


def env(**more):
    """For all that runs in it, the daemon too, so that every pane has the program and its list."""
    return plain(**{"CONDUCTOR_DIR": HERE + "/data", "PATH": f"{REPO}/bin:{HERE}/bin:/usr/bin:/bin:/usr/sbin:/sbin", "PS1": "$ ", "BASH_SILENCE_DEPRECATION_WARNING": "1", **more})


plain, bench.env = bench.env, lambda *home, **more: env(**more)


def prepare():
    """Starts it if it does not run. What is in its list stays."""
    if os.path.exists(HERE) and subprocess.run([bench.PH, "ls"], env=env(), capture_output=True).returncode == 0:
        bench.daemons[bench.MAIN] = None  # it runs, but another process has started it
        return
    if not os.path.exists(HERE):
        bench.install()
    for name in "night.json", "one.json":
        with open(f"{REPO}/docs/walkthrough/{name}") as f:
            pieces = json.load(f)
        shutil.copy(f.name, HERE)
        for piece in pieces:
            os.makedirs(f"{HERE}/{piece['folder']}", exist_ok=True)
    bench.start()
    bench.ph("new", "-n", "shell", "-c", HERE)
    bench.ph("new", "--right", "shell", "-n", "screen", "-c", HERE, "--", "conductor")
    bench.ph("focus", "shell")


def main(args):
    atexit.unregister(bench.at_exit)  # it outlives this command
    signal.signal(signal.SIGHUP, signal.SIG_DFL)
    if args == ["end"]:
        signal.signal(signal.SIGHUP, signal.SIG_IGN)  # it may be typed in a pane that ends with it
        bench.stop()
        return "the playground is gone"
    if args and args[0] not in ("conductor", "ph"):
        sys.exit(__doc__)
    here = os.environ.get("PH_SOCK") == bench.MAIN + "/s"
    seen = {k: os.environ[k] for k in ("TERM", "COLORTERM", "TERM_PROGRAM", "NO_COLOR") if k in os.environ}
    if not args and (here or not sys.stdin.isatty()):
        sys.exit("you are in the playground" if here else "the window of the playground needs a terminal")
    prepare()
    os.chdir(HERE)
    program, *rest = args or ["ph", "attach"]
    path = bench.PH if program == "ph" else bench.CONDUCTOR
    os.execve(path, [path, *rest], env(**seen))


if __name__ == "__main__":
    print(main(sys.argv[1:]))
