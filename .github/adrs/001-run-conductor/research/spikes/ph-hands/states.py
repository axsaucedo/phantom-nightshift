"""Question 1 and 5: states, endings, names, close, focus, environment, cost."""
import json, os, signal, subprocess, sys, time
import ph as P

P.STEP = 0.02  # here the delay is what we measure
P.start(MARK_DAEMON="1")
out = {}

print("== states: seen in ph ls --json, seconds from the print until a call of ph ls has shown it (20 rounds)")
lat = {}
for i in range(20):
    n = f"state-{i}"
    d = P.attempt(n, "--states")
    P.new(n, d)
    for s in ("working", "blocked", "done"):
        P.touch(f"{d}/say-{s}")
        got = P.until(s, lambda: (lambda p: p if p["state"] == s else None)(P.ls()[n]))
        t = time.time()
        said = [float(l.split()[2]) for l in P.lines(d + "/marks") if l.startswith("say-" + s)][0]
        lat.setdefault(s, []).append(t - said)
        if s == "blocked":
            assert (got["kind"], got["message"]) == ("question", "which colour?"), got
    pids = [P.raw()[n]["pid"], P.marks(d, "begin")[0]]
    t = time.time()
    P.ph("close", n)
    P.until("both gone", lambda: not any(map(P.alive, pids)))
    lat.setdefault("close", []).append(time.time() - t)
    out.setdefault("after close", set()).add(P.truth(d) + (", in ls" if n in P.ls() else ", not in ls"))
for k, v in lat.items():
    print(f"  {k}: median {P.median(v):.3f} max {max(v):.3f} n {len(v)}")
print("  after close:", out["after close"])

print("== how a pane that ended looks")
for n, sh in {"end-0": "exit 0", "end-3": "exit 3", "end-sig": "kill -9 $$"}.items():
    P.ph("new", "-n", n, "--", "/bin/sh", "-c", sh)
P.until("ended", lambda: "end-0" not in P.raw() and all(P.raw()[n]["exit"] for n in ("end-3", "end-sig")))
l, r = P.ls(), P.raw()
for n in ("end-0", "end-3", "end-sig"):
    print(f"  {n}:", "gone" if n not in l else (l[n]["state"], "program " + repr(l[n]["program"]), "exit in the raw state " + r[n]["exit"], "pid", r[n]["pid"]))

print("== names")
for n in ("run.1-a_b", "2026-12-24.piece-3.try-1", "a/b", "with space", "7", "p99", "-x", "é", "x" * 200):
    r = P.ph("new", "-n", n, "--", "/bin/sleep", "600", ok=False)
    there = P.ls()
    c = P.ph("close", n, ok=False) if r.returncode == 0 else None
    print(f"  {n[:30]!r}: exit {r.returncode}, printed {r.stdout.strip()[:30]!r} {r.stderr.strip()!r}, in ls {n in there}, close by name {None if c is None else c.returncode} {c.stderr.strip() if c else ''}")
    for left in set(P.ls()) - {"end-3", "end-sig"}:
        P.ph("close", left, ok=False)
P.ph("new", "-n", "taken", "--", "/bin/sleep", "600")
print("  taken, runs:", P.ph("new", "-n", "taken", "--", "/bin/sleep", "600", ok=False).stderr.strip())
print("  taken, ended with 3:", P.ph("new", "-n", "end-3", "--", "/bin/sleep", "600", ok=False).stderr.strip())
r = P.ph("new", "-n", "nocmd", "--", "/no/such/program", ok=False)
print("  a program that is not there:", r.returncode, r.stderr.strip())

print("== place and focus")
focus = lambda: [n for n, p in P.ls().items() if p["focused"]]
P.ph("focus", "taken")
where = lambda n: P.ls()[n]["tab"]
P.ph("new", "-n", "no-pane", "--", "/bin/sleep", "600")
print("  no PH_PANE: own tab", where("no-pane") != where("taken"), "focus moved to", focus())
P.ph("focus", "taken")
P.ph("new", "-n", "from-pane", "--", "/bin/sleep", "600", pane="taken")
print("  PH_PANE=taken: own tab", where("from-pane") != where("taken"), "focus on", focus())
P.ph("new", "-n", "from-gone", "--", "/bin/sleep", "600", pane="no-such-pane")
print("  PH_PANE of a pane that is not there: focus on", focus(), "parent", repr(P.ls()["from-gone"]["parent"]))
P.ph("new", "--right", "from-gone", "-n", "beside", "--", "/bin/sleep", "600", pane="no-such-pane")
print("  --right from-gone: same tab", where("beside") == where("from-gone"), "focus on", focus())
r = P.ph("new", "--right", "-n", "beside2", "--", "/bin/sleep", "600", ok=False)
print("  --right, no pane and no PH_PANE: exit", r.returncode, r.stderr.strip(), "beside the focused one", where("beside2") == where("taken"), "focus on", focus())
for n in ("no-pane", "from-pane", "from-gone", "beside", "beside2"):
    P.ph("close", n, ok=False)

print("== environment of the program: only whether a marker is set")
f = P.ROOT + "/seen"
P.ph("new", "-n", "env", "--", "/bin/sh", "-c", f'echo "daemon=$MARK_DAEMON caller=$MARK_CALLER pane=$PH_PANE" > {f}.tmp; mv {f}.tmp {f}', MARK_CALLER="1")
P.until("env", lambda: os.path.exists(f))
print("  ", P.lines(f)[0])

print("== cost in ms, 20 calls each, load", os.getloadavg()[0])
def cost(what, fn):
    v = []
    for i in range(20):
        t = time.perf_counter()
        fn(i)
        v.append((time.perf_counter() - t) * 1000)
    v.sort()
    print(f"  {what}: median {v[10]:.0f} p90 {v[18]:.0f} max {v[-1]:.0f}")
cost("/usr/bin/true, for comparison", lambda i: subprocess.run(["/usr/bin/true"]))
cost("ph ls --json", lambda i: P.ph("ls", "--json"))
def one(i):
    P.ph("new", "-n", f"c{i}", "--", "/bin/sleep", "600")
v = []
for i in range(20):
    t = time.perf_counter(); one(i); v.append((time.perf_counter() - t) * 1000)
    P.ph("close", f"c{i}")
v.sort()
print(f"  ph new: median {v[10]:.0f} p90 {v[18]:.0f} max {v[-1]:.0f}")
print("load at the end", os.getloadavg()[0])
