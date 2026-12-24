"""Question 2: kill each part in turn, start the same attempt again as a new engine would, count what ran.

kills.py [ROUNDS] [case ...]. Every round begins the attempt again blindly, also when the lock or the exit file says no:
the guard under test is the wrapper, not the engine's good sense. What the files say is recorded beside it.
"""
import collections, os, random, signal, subprocess, sys, time
import ph as P

N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
WANT = sys.argv[2:]
KILL = signal.SIGKILL
FORMS = {"proposed": [], "changed": ["--once", "--catch-hup"]}
random.seed(1)


def engine(d, name, pause, form):
    return subprocess.Popen([sys.executable, P.ENGINE, d, name, pause, *form], env=P.env(pane="conductor"), cwd=P.ROOT)


def again(d, name, form):
    """A new engine starts the attempt again: under its name, and if ph refuses that, under another."""
    before = len(P.lines(d + "/events"))
    r = P.new(name, d, *form, ok=False, pane="conductor")
    if r.returncode:
        P.new(name + "-again", d, *form, pane="conductor")
    P.until("the second wrapper has decided", lambda: any(l.split()[0] != "up" for l in P.lines(d + "/events")[before:]))
    word = P.lines(d + "/events")[-1].split()[0]
    return ("name free, " if r.returncode == 0 else "name taken, ") + word


def begun(d):
    return P.until("agent begins", lambda: P.marks(d, "begin"))[0]


def finish(d):
    P.touch(d + "/release")
    P.until("nothing holds the lock", lambda: not P.held(d))


def before(d, n, form, see):
    e = engine(d, n, "before", form)
    P.until("at before", lambda: os.path.exists(d + "/at-before"))
    e.send_signal(KILL); e.wait()
    see(P.truth(d))
    see(again(d, n, form)); begun(d); finish(d)


def after(d, n, form, see):
    """ph new is done, the wrapper has not reached the lock; a second one comes, and both go for it at once."""
    P.touch(d + "/hold")
    e = engine(d, n, "after", form)
    P.until("at after", lambda: os.path.exists(d + "/at-after"))
    P.until("wrapper waits", lambda: P.lines(d + "/events"))
    e.send_signal(KILL); e.wait()
    see(P.truth(d))
    assert P.new(n, d, *form, ok=False).returncode, "ph took a name twice"
    P.new(n + "-again", d, *form, pane="conductor")
    P.until("two wait", lambda: len(P.lines(d + "/events")) == 2)
    os.unlink(d + "/hold")
    begun(d)
    P.until("other refused", lambda: any("refused" in l for l in P.lines(d + "/events")))
    see([l.split()[0] for l in P.lines(d + "/events") if "refused" in l][0]); finish(d)


def anytime(d, n, form, see):
    """The engine dies at a random moment around ph new; ph new itself may go on without it."""
    e = engine(d, n, "no", form)
    while not P.lines(d + "/log"):
        time.sleep(0.001)
    time.sleep(random.uniform(0, 0.1))
    e.send_signal(KILL); e.wait()
    see(again(d, n, form)); begun(d); finish(d)


def wrapper(d, n, form, see):
    P.new(n, d, *form); a = begun(d)
    w = P.raw()[n]["pid"]
    os.kill(w, KILL)
    P.until("wrapper gone", lambda: P.raw()[n]["exit"])
    time.sleep(0.5)  # time for the hangup to reach the agent; only what we record depends on it
    see("agent lives, " + P.truth(d) if P.alive(a) else "agent gone, " + P.truth(d))
    see(again(d, n, form))
    finish(d)
    see("later: " + again(d, n + "-later", form)); finish(d)


def agent(d, n, form, see):
    P.new(n, d, *form); os.kill(begun(d), KILL)
    P.until("exit file", lambda: os.path.exists(d + "/exit"))
    see("exit file says " + P.lines(d + "/exit")[0])
    P.until("free", lambda: not P.held(d))
    see(again(d, n, form)); finish(d)


def ph_dies(how):
    def f(d, n, form, see):
        P.new(n, d, *form); a = begun(d)
        P.stop(how)
        time.sleep(0.5)
        see(("agent lives, " if P.alive(a) else "agent gone, ") + P.truth(d) + " while ph is down")
        P.start(restore=True)
        see(("agent lives, " if P.alive(a) else "agent gone, ") + P.truth(d) + " when ph is back")
        see(again(d, n, form)); finish(d)
    return f


def close(d, n, form, see):
    P.new(n, d, *form); a = begun(d)
    P.ph("close", n)
    P.until("wrapper gone", lambda: n not in P.raw())
    time.sleep(3)  # ph kills the group after 1 s
    see(("agent lives, " if P.alive(a) else "agent gone, ") + P.truth(d))
    see(again(d, n, form)); finish(d)


def twice(d, n, form, see):
    P.touch(d + "/hold")
    ps = [subprocess.Popen([P.PH, "new", "-n", f"{n}-{i}", "-c", P.ROOT, "--", *P.command(d, *form)],
                           env=P.env(pane="conductor"), stdout=subprocess.DEVNULL) for i in (1, 2)]
    [p.wait() for p in ps]
    P.until("two wait", lambda: len(P.lines(d + "/events")) == 2)
    os.unlink(d + "/hold")
    begun(d)
    P.until("other refused", lambda: any("refused" in l for l in P.lines(d + "/events")))
    finish(d)


def twice_free(d, n, form, see):
    """As twice, without the hold and with one name: what two engines would really do."""
    ps = [subprocess.Popen([P.PH, "new", "-n", n, "-c", P.ROOT, "--", *P.command(d, *form)],
                           env=P.env(pane="conductor"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _ in (1, 2)]
    see("exits of ph new " + str(sorted(p.wait() for p in ps)))
    begun(d); finish(d)


def child(d, n, form, see):
    """The agent ends well but leaves a process of its own behind, which has inherited the lock."""
    P.new(n, d, *form); begun(d)
    P.touch(d + "/release")
    P.until("exit", lambda: os.path.exists(d + "/exit"))
    P.until("pane gone", lambda: n not in P.raw())
    see("exit file there, lock " + ("held" if P.held(d) else "free"))
    [os.kill(p, KILL) for p in P.ours() if p != P.daemon.pid and p != os.getpid()]


CASES = {  # name: (what is done, options of the stand-in)
    "engine before ph new": (before, []),
    "engine after ph new, before the lock": (after, []),
    "engine at a random moment": (anytime, []),
    "wrapper": (wrapper, []),
    "wrapper, agent ignores the hangup": (wrapper, ["--ignore-hup"]),
    "agent": (agent, []),
    "ph by SIGKILL": (ph_dies(KILL), []),
    "ph by SIGKILL, agent ignores the hangup": (ph_dies(KILL), ["--ignore-hup"]),
    "ph kill-server": (ph_dies("kill-server"), []),
    "ph kill-server, agent ignores the hangup": (ph_dies("kill-server"), ["--ignore-hup"]),
    "ph close": (close, []),
    "ph close, agent ignores the hangup": (close, ["--ignore-hup"]),
    "two starts at once": (twice, []),
    "two starts at once, one name": (twice_free, []),
    "agent leaves a child": (child, ["--child"]),
}
print("load", os.getloadavg()[0], "rounds", N, flush=True)
P.start()
i = 0
for case, (run, opts) in CASES.items():
    if WANT and case not in WANT:
        continue
    for form, words in FORMS.items():
        seen, began, overlaps = collections.Counter(), collections.Counter(), 0
        for _ in range(N):
            i += 1
            n = f"k{i}"
            d = P.attempt(n, *opts)
            step = [0]
            def see(what):
                step[0] += 1
                seen[f"{step[0]}. {what}"] += 1
            run(d, n, words, see)
            began[len(P.marks(d, "begin"))] += 1
            overlaps += len(P.marks(d, "overlap"))
            for p in P.ls():
                P.ph("close", p, ok=False)
        print(f"{case} [{form}]: agent began " + ", ".join(f"{k} times in {v}" for k, v in sorted(began.items())) + f"; beside a living one {overlaps}")
        for k, v in sorted(seen.items()):
            print(f"    {v:3} {k}", flush=True)
print("load", os.getloadavg()[0])
