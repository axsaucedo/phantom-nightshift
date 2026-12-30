"""A long night with stand-ins: python3 tests/hour.py [PIECES] [SECONDS]. PIECES (100) of about SECONDS (70) each, in three projects.

While it runs, the engine, wrappers and ph itself are killed at random, there is one hold and one stop, some agents ask and get their answer late, and one piece is put in and never approved. It is no check of make test, since it takes an hour. The end is judged by make, by the marks that the stand-ins left, by samples of the process list and by the report.
"""
import collections, json, os, random, signal, sys, time

import bench, night
from make_reference import make

MANY = int(sys.argv[1]) if len(sys.argv) > 1 else 100
LONG = float(sys.argv[2]) if len(sys.argv) > 2 else 70
ALL = 3
r = random.Random(12)
here, home = bench.place(), bench.second()
notes, wrong, began = collections.Counter(), [], time.time()


def say(*what):
    print(time.strftime("%T"), *what, flush=True)


def want(good, *what):
    if not good:
        wrong.append(what)
        say("WRONG", *what)


def do(*args, **more):
    p = bench.conductor(here, *args, home=home, **more)
    assert p.returncode == 0, (args, p)
    return p.stdout


def typed(*args):
    p = bench.at_terminal(here, "yes", *args, home=home)
    assert p.returncode == 0, (args, p)


def status():
    s = json.loads(do("status", "--json"))
    return s["engine"], {p["id"]: p for p in s["pieces"]}


def engine():
    do("start")
    return status()[0]["pid"]


def cuts(id, p):
    """How often this piece was cut off, its check too. After three it fails by rule, and make knows nothing of that."""
    checks = [d for d in os.listdir(f"{here}/data/runs/{id}/{p['attempt']}") if d.startswith("check-")] if p["attempt"] else []
    return night.ends(here, id).count("cut-off") + len(checks)


# The list. A piece fails its check for good, fails it once and passes on the second try, or passes.
jobs, pieces = [], []
for n in range(MANY):
    id = f"j{n}"
    after = sorted(r.sample([j[0] for j in jobs[-12:]], min(len(jobs), r.choice((0, 0, 1, 1, 2)))))
    fate = r.choices(("passes", "second", "fails"), (80, 12, 8))[0]
    asks = [f"ask which colour for {id}?"] if r.random() < 0.08 else []
    seconds = round(r.uniform(0.4, 1.6) * LONG, 1)
    folder = f"{here}/{id}"
    os.makedirs(folder)
    checks = {"passes": "true", "second": "test -e tried || { touch tried; echo not yet; exit 1; }", "fails": "echo never; exit 1"}
    jobs.append((id, after, int(fate == "fails")))
    pieces.append({"id": id, "agent": r.choice(bench.AGENTS), "model": "m-1", "folder": folder, "project": f"p{n % 3}", "after": after, "filler": r.random() < 0.1,
                   "brief": "\n".join([f"alone {id}", f"mark begin {id}", "state working", *asks, f"sleep {seconds}", "write finished", "exit"]),
                   "check": f"echo begin check $$ >> marks; sleep 1; test -e finished || exit 9; {checks[fate]}"})
do("add", "-", stdin=json.dumps(pieces))
typed("approve")
typed("set", "agents=on", f"all={ALL}", "project=2", "starts=1000")
do("add", "never", "-c", here, "--check", f"touch {here}/never-ran")
pid = engine()
say(f"{MANY} pieces, engine {pid}")

asked, passed, most = {}, {}, 0
next_kill = time.time() + LONG
held = stopped = False
while True:
    time.sleep(2)
    if bench.ph("ls", "--json", home=home, ok=False).returncode:
        want(False, "ph does not answer")
        break
    e, now = status()
    runs = {id: p for id, p in now.items() if p["pane"]}
    states = collections.Counter(p["state"] for p in now.values())
    if not runs and not states["waiting"]:
        break
    if time.time() - began > 3 * 3600:
        want(False, "it does not end", states)
        break
    wrappers = {p: c for p, c in night.ours(here).items() if "wrapper.py" in c}
    most = max(most, len(wrappers))
    want(e["running"] and not e["problem"], "the engine", e)
    for id, p in now.items():
        if p["state"] == "passed":
            passed.setdefault(id, len(night.begun(here, id)))
        if p["state"] == "asking":
            asked.setdefault((id, p["attempt"]), time.time())
            if time.time() - asked[id, p["attempt"]] > LONG * 1.5:
                bench.ph("send", p["pane"], "blue", "--enter", home=home, ok=False)
                notes["questions answered"] += 1
                asked[id, p["attempt"]] = time.time()
    # One that asks leaves its place to one other, which may still run after the answer.
    want(len(wrappers) <= ALL + any((id, p["attempt"]) in asked for id, p in runs.items()), "too many at once", wrappers)
    done = 1 - (states["waiting"] + len(runs)) / MANY
    if done > 0.35 and not held:
        held = True
        do("hold")
        before = len(night.log(here, "start"))
        time.sleep(LONG / 2)
        want(len(night.log(here, "start")) == before, "a start while on hold")
        typed("go")
        notes["holds"] += 1
    elif done > 0.6 and not stopped:
        stopped = True
        do("stop")
        want(not night.ours(here), "something runs after stop", night.ours(here))
        before = len(night.log(here, "start"))
        time.sleep(LONG / 4)
        want(len(night.log(here, "start")) == before, "a start after stop")
        typed("go")
        notes["stops"] += 1
    elif time.time() > next_kill:
        next_kill = time.time() + r.uniform(0.7, 2.2) * LONG
        what = r.choice(("engine", "engine", "wrapper", "ph"))
        few = all(cuts(id, p) < 2 for id, p in runs.items())
        if what == "engine":
            night.kill(pid)
            time.sleep(r.uniform(0, 3))
            pid = engine()
        elif not few or not wrappers:
            notes["kills left out"] += 1
            continue
        elif what == "wrapper":
            try:
                bench.learn()
                bench.send(r.choice(list(wrappers)))
            except ProcessLookupError:
                continue
        else:
            bench.kill(home)
            time.sleep(r.uniform(0, 5))
            bench.start(home, restore=True)
            time.sleep(1)  # the engine asks ph once a tick and says until then that it does not answer
        notes[f"kills of {what}"] += 1
        say(f"killed {what}; {dict(states)}")

e, now = status()
theirs = make(jobs, 2)
by = lambda state: {id for id, p in now.items() if p["state"] == state}
want(by("failed") == theirs["failed"], "failed", by("failed") ^ theirs["failed"])
want(by("left-out") == theirs["left_out"], "left out", by("left-out") ^ theirs["left_out"])
want(by("passed") == set(theirs["ran"]) - theirs["failed"], "passed", by("passed") ^ (set(theirs["ran"]) - theirs["failed"]))
want(by("proposed") == {"never"} and not os.path.exists(here + "/never-ran"), "what was never approved")
starts, ends = night.log(here, "start"), night.log(here, "end")
want(sorted((l["id"], l["attempt"]) for l in starts) == sorted((l["id"], l["attempt"]) for l in ends), "a start without an end")
want(len({(l["id"], l["attempt"]) for l in starts}) == len(starts), "an attempt that started twice")
for id, *_ in jobs:
    want(not night.overlaps(here, id), "beside itself", id)
    want(len(night.begun(here, id)) <= sum(l["id"] == id for l in starts), "more agents than starts", id)
    want(night.ends(here, id).count("passed") <= 1 and len(night.begun(here, id)) == passed.get(id, len(night.begun(here, id))), "ran again after it passed", id)
report = json.loads(do("report", "--json"))
want(len(report["runs"]) == len(starts), "the runs of the report", len(report["runs"]), len(starts))
want(abs(report["busy"] + report["idle_with_work"] + report["idle_empty"] - (report["until"] - report["since"])) < 0.01, "the sums of the report", report["busy"])
print(do("report").splitlines()[0])
night.kill(pid, signal.SIGTERM)
say(json.dumps({"minutes": round((time.time() - began) / 60, 1), "pieces": MANY, "starts": len(starts), "ends": dict(collections.Counter(l["result"] for l in ends)),
                "most at once": most, **notes, "make": {"failed": len(theirs["failed"]), "left out": len(theirs["left_out"])}, "wrong": len(wrong)}))
sys.exit(bool(wrong))
