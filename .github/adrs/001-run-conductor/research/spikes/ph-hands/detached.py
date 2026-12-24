"""Question 4: does a process that a 'ph auto' command detaches outlive the run, and ph? detached.py [ROUNDS]"""
import json, os, signal, sys, time
import ph as P

N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
SPAWN = P.ROOT + "/spawn.py"
P.start()
with open(SPAWN, "w") as f:
    f.write("""import os, subprocess, sys
own, out = sys.argv[1] == 'detached', sys.argv[2]
beat = "import os,sys,time\\nwhile 1: open(sys.argv[1],'w').write(str(time.time())); time.sleep(.2)"
p = subprocess.Popen([sys.executable, '-c', beat, out + '.beat'], start_new_session=own, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(p.pid, *[int(k in os.environ) for k in ('PH_PANE', 'PH_SOCK', 'PH_RUN_ID')], file=open(out + '.tmp', 'w'))
os.rename(out + '.tmp', out)
""")


def beats(pid, out):
    """It lives, and it still does its work."""
    if not P.alive(pid):
        return False
    a = os.stat(out + ".beat").st_mtime
    return P.until("beat or death", lambda: not P.alive(pid) or os.stat(out + ".beat").st_mtime > a) and P.alive(pid)


for kind in ("plain", "detached"):
    for how in (signal.SIGKILL, "kill-server"):
        for r in range(N):
            name = f"{kind}-{'kill' if how == signal.SIGKILL else 'server'}-{r}"
            out = f"{P.ROOT}/{name}.out"
            P.ph("auto", "add", name, "--when", "weekly sat 09:00", "-c", P.ROOT, "--cmd", f"{sys.executable} {SPAWN} {kind} {out}")
            P.ph("auto", "run", name)
            run = P.until("the run is over", lambda: [x for x in json.loads(P.ph("auto", "log", name, "--json").stdout) if x["outcome"]])[-1]
            P.until("said", lambda: os.path.exists(out))
            pid, *env = map(int, P.lines(out)[0].split())
            time.sleep(3)  # ph kills what is left of a closed pane after 1 s
            a = beats(pid, out)
            P.stop(how)
            time.sleep(3)
            b = beats(pid, out)
            P.start(restore=True)
            time.sleep(3)
            c = beats(pid, out)
            print(f"{kind}: outcome {run['outcome']} exit {run['exit']}; PH_PANE, PH_SOCK, PH_RUN_ID set {env}; lives after the run {a}, after ph ended by {how!r} {b}, after ph came back {c}", flush=True)
            if P.alive(pid) and pid in P.ours():
                os.kill(pid, signal.SIGKILL)
            P.ph("auto", "rm", name, ok=False)
