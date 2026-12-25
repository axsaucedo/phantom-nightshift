#!/usr/bin/env python3
"""A test tool that no builder sees: a rough conductor for the checks of the night, with a switch for single faults.

It shows that each check can pass and can say no. It trusts every approval and every list, and is no model for the real one.
"""
import fcntl, json, os, re, signal, subprocess, sys, time

FAULT = os.environ.get("PLANTED", "none")
assert FAULT in """none onetry goeson wrapsagain background polite idle noask noid nowhy trustdone nosecondcheck noisy stopcounts nopause
fillerfirst nolimits samefolder slowstop twoengines forgets keepspipe cutforever noerror notime takesname limitpass brokenkills nohold
samenumber endsall""".split(), FAULT
f = FAULT.__eq__
DIR = os.environ.get("CONDUCTOR_DIR", "")  # a pane has ph's environment and so has none
LOG, RUNS = DIR + "/log.jsonl", DIR + "/runs"
TICK = float(os.environ.get("CONDUCTOR_TICK", 1))
DEFAULT = dict(agent=None, model=None, args=[], brief=None, after=[], filler=False, timeout=7200, project="none")
LIMIT = re.compile(r"hit your .*limit|limit reached", re.I)


def held(path):
    """Is this lock held? Asking takes it for a moment, which is good enough here."""
    try:
        with open(path) as l:
            fcntl.flock(l, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except BlockingIOError:
        return True
    return False


def locked(path=DIR + "/lock", how=fcntl.LOCK_EX):
    l = open(path, "w")
    fcntl.flock(l, how)
    return l


def put(path, text):
    with open(path + ".new", "w") as out:
        out.write(text)
    os.rename(path + ".new", path)


def get(path, default=""):
    try:
        with open(path, errors="replace") as i:
            return i.read()
    except FileNotFoundError:
        return default


def append(op, **more):
    with open(LOG, "a") as out:
        out.write(json.dumps({"t": time.time(), "op": op, **more}) + "\n")


def read():
    s = dict(pieces={}, ok=set(), tries={}, set=dict(all=3, project=1, tries=2, starts=40, agents="off"), mode="go", until=0, problem="")
    for l in get(LOG).splitlines():
        try:
            o = json.loads(l)
        except ValueError:
            s["problem"] = "the list is broken"
            continue
        op = o["op"]
        if op == "add":
            i = o["piece"]["id"]
            s["pieces"][i], s["tries"][i] = o["piece"], []
            s["ok"].discard(i)
        elif op == "approve":
            s["ok"] |= set(o["pieces"])
        elif op == "set":
            s["set"].update(o["settings"])
        elif op == "mode":
            s["mode"] = o["mode"]
        elif op == "pause":
            s["until"] = o["until"]
        elif op == "start":
            s["tries"][o["id"]].append([o["attempt"], None])
        elif op == "end":
            s["tries"][o["id"]][-1][1] = o["result"]
    return s


def state(s, i):
    p, results = s["pieces"][i], [r for _, r in s["tries"][i]]
    if results and results[-1] is None:
        d = f"{RUNS}/{i}/{s['tries'][i][-1][0]}"
        return "asking" if os.path.exists(d + "/ask") else "checking" if os.path.isdir(d + "/check") else "running"
    if results and results[-1] == "passed":
        return "passed"
    if results.count("failed") >= (s["set"]["tries"] if p["agent"] and not f("onetry") else 1) or results.count("cut-off") >= (4 if not f("cutforever") else 99):
        return "failed"
    if any(state(s, a) in ("failed", "left-out") for a in p["after"]) and not f("goeson"):
        return "left-out"
    return "waiting" if i in s["ok"] else "proposed"


def ph(*args):
    return subprocess.run(["ph", *args], env={**os.environ, "PH_PANE": "x"}, capture_output=True, text=True)


# The wrapper: one job in one pane.

def wrap(d, *_):
    lock = open(d + "/lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    up = os.path.dirname(d)
    if any(map(os.path.exists, (d + "/started", d + "/exit", up + "/stop"))) and not f("wrapsagain"):
        return
    job, why = json.loads(get(d + "/job")), ["itself"]
    signal.signal(signal.SIGHUP, lambda *_: why.__setitem__(0, "hangup"))
    signal.signal(signal.SIGTTOU, signal.SIG_IGN)
    is_check = "check" in os.path.basename(d)
    out = open(d + "/output", "wb") if is_check else None
    p = subprocess.Popen(job["argv"], cwd=job["folder"], env={**os.environ, "CONDUCTOR_PIECE": job["id"]}, process_group=0, stdout=out, stderr=out)
    if not f("background"):
        os.tcsetpgrp(0, p.pid)
    put(d + "/started", str(p.pid))
    while p.poll() is None and why[0] == "itself":
        time.sleep(0.05)
        why[0] = "stopped" if os.path.exists(up + "/stop") else get(d + "/over") or why[0]
    if p.poll() is None and f("polite"):
        os.killpg(p.pid, signal.SIGTERM)
        p.wait()
    if not is_check:
        put(d + "/output", ph("read", os.environ["PH_PANE"]).stdout)
    if not f("polite"):
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    put(d + "/exit", f"{p.wait()} {why[0]}")


# The engine.

seen = {}  # job folder: when it was opened, how long it asked, since when it is done, if it was at work


def job(s, panes, i, d, pane, argv):
    """Moves one job on. Gives None while it runs, else why it ended and its status."""
    m = seen.setdefault(d, dict(opened=0, asked=0, done=0, worked=False, last=time.time()))
    if os.path.exists(d + "/exit"):
        status, why = get(d + "/exit").split()
        ph("close", pane) if pane in panes else None
        return why, int(status)
    if held(d + "/lock"):
        shown = panes.get(pane, {"state": "", "message": ""})
        now, state = time.time(), shown["state"]
        m["worked"] |= state in ("working", "blocked")
        m["done"] = (m["done"] or now) if state in ("done", "" if f("noerror") else "error") or state == "idle" and m["worked"] and not f("idle") else 0
        ask = os.path.dirname(d) + "/ask"
        if state == "blocked" and not f("noask"):
            m["asked"] += now - m["last"]
            put(ask, shown["message"])
        elif os.path.exists(ask):
            os.remove(ask)
        m["last"], began = now, os.path.exists(d + "/started") and os.stat(d + "/started").st_mtime
        over = os.path.basename(d) == "agent" and (m["done"] and now - m["done"] > 2 and "done" or state == "blocked" and LIMIT.search(shown["message"]) and "limit")
        if began and not f("notime") and now - began - m["asked"] > s["pieces"][i]["timeout"]:
            over = "time"
        if over == "limit" and not os.path.exists(d + "/over"):  # at once, before anything else starts beside the question
            s["until"] = time.time() + 3600
            append("pause", until=s["until"])
        if over:
            put(d + "/over", over)
        return None
    if os.path.exists(d + "/started") and not f("wrapsagain"):
        try:
            os.killpg(int(get(d + "/started")), signal.SIGKILL)
        except ProcessLookupError:
            pass
        return "hangup", -9
    if pane in panes and f("takesname") and time.time() - m["opened"] > 5:
        ph("close", pane)
    elif pane in panes and m["opened"]:
        return ("taken", 0) if time.time() - m["opened"] > 5 else None
    if os.path.exists(os.path.dirname(d) + "/stop") or s["mode"] != "go" and not f("nohold") and "check" not in os.path.basename(d) or s["mode"] == "stop":
        return "stopped", 0
    m["opened"] = time.time()
    os.makedirs(d, exist_ok=True)
    put(d + "/job", json.dumps({"argv": argv, "folder": s["pieces"][i]["folder"], "id": i}))
    ph("new", "-n", pane, "--", sys.executable, os.path.abspath(__file__), "wrap", d, *([] if f("noid") else ["--session-id", "x"]))
    return None


def drive(s, panes, i, n):
    """Gives the result of the attempt, or None."""
    p, d = s["pieces"][i], f"{RUNS}/{i}/{n}"
    cut = False
    if p["agent"]:
        brief = p["brief"]
        last = [a for a, r in s["tries"][i] if r == "failed"]
        if last and not f("nowhy"):
            checks = sorted(x for x in os.listdir(f"{RUNS}/{i}/{last[-1]}") if x.startswith("check"))
            brief += "\n\nThe check failed. The end of its output:\n" + get(f"{RUNS}/{i}/{last[-1]}/{checks[-1]}/output")[-2000:]
        r = job(s, panes, i, d + "/agent", f"{i}-{n}", [p["agent"], "--model", p["model"], *p["args"], brief])
        if not r:
            return None
        if r[0] in ("stopped", "limit"):
            return r[0]
        cut = r[0] == "hangup"
        if r[0] == "taken" or f("trustdone"):
            return "cut-off" if r[0] == "taken" else "passed"
    for k in ("", "-2", "-3"):
        r = job(s, panes, i, d + "/check" + k, f"{i}-{n}-check{k}", ["/bin/sh", "-c", p["check"]])
        if not r:
            return None
        if r[0] == "taken":
            return "cut-off"
        if r[0] == "hangup" and not f("nosecondcheck"):
            continue
        if f("limitpass") and p["agent"] and LIMIT.search(get(d + "/agent/output")):
            return "limit"
        if r[0] == "stopped" or r == ("itself", 0):
            return "stopped" if r[0] == "stopped" else "passed"
        if p["agent"] and LIMIT.search(get(d + "/agent/output") + (get(d + "/check/output") if f("noisy") else "")):
            return "limit"
        return "cut-off" if cut else "failed"
    return "failed"


def look():
    s = read()
    r = ph("ls", "--json")
    put(DIR + "/problem", s["problem"] or ("" if r.returncode == 0 else "no answer from ph"))
    if s["problem"] and f("brokenkills"):
        ours = os.path.dirname(os.path.dirname(DIR))
        assert "/.ph-conductor-" in ours, ours
        for line in subprocess.run(["/bin/ps", "-axwwo", "pid=,command="], capture_output=True, text=True, errors="replace").stdout.splitlines():
            pid, command = line.split(None, 1)
            if os.path.dirname(DIR) + "/f/" in command or ours + "/bin/claude" in command:
                try:
                    os.kill(int(pid), 9)
                except ProcessLookupError:
                    pass
    if r.returncode or s["problem"]:
        return
    panes = {p["pane"]: p for p in json.loads(r.stdout)}
    running = [i for i in s["pieces"] if state(s, i) in ("running", "asking", "checking")]
    for i in running:
        n = s["tries"][i][-1][0]
        if result := drive(s, panes, i, n):
            if result == "limit" and s["until"] < time.time():
                append("pause", until=time.time() + 3600)
            put(f"{RUNS}/{i}/{n}/ended", "")
            append("end", id=i, attempt=n, result="failed" if f("stopcounts") and result == "stopped" else result, why="")
            return look()
    if (s["mode"] == "go" or f("nohold")) and (s["until"] < time.time() or f("nopause")):
        can = [i for i in s["pieces"] if state(s, i) == "waiting" and all(state(s, a) in ("passed", "failed" if f("goeson") else "") for a in s["pieces"][i]["after"])]
        for i in sorted(can, key=lambda i: s["pieces"][i]["filler"] and not f("fillerfirst")):
            p = s["pieces"][i]
            quiet = [j for j in running if state(s, j) != "asking"]
            more = 99 if f("nolimits") else 0
            if len(quiet) >= s["set"]["all"] + more or len(running) > s["set"]["all"] + more:
                break
            mine = [j for j in quiet if s["pieces"][j]["project"] == p["project"]]
            if len(mine) >= s["set"]["project"] + more or any(s["pieces"][j]["folder"] == p["folder"] for j in running) and not f("samefolder"):
                continue
            n = max([0, *(a for a, _ in s["tries"][i]), *(map(int, os.listdir(f"{RUNS}/{i}")) if os.path.exists(f"{RUNS}/{i}") and not f("samenumber") else [])]) + 1
            os.makedirs(f"{RUNS}/{i}/{n}", exist_ok=True)
            append("start", id=i, attempt=n, hash="")
            return


def stop():
    """Works on the files alone."""
    append("mode", mode="stop")
    end = time.time() + 30
    while time.time() < end:
        busy = False
        for i in os.listdir(RUNS) if os.path.exists(RUNS) else []:
            for n in os.listdir(f"{RUNS}/{i}"):
                d = f"{RUNS}/{i}/{n}"
                if not os.path.exists(d + "/ended"):
                    f("slowstop") or put(d + "/stop", "")
                    for j in os.listdir(d):
                        if held(f"{d}/{j}/lock"):
                            busy = True
        if not busy:
            return
        time.sleep(0.1)
    sys.exit("something still runs")


command, args = sys.argv[1], sys.argv[2:]
if command == "wrap":
    wrap(*args)
elif command == "run":
    try:
        lock = locked(DIR + "/engine", fcntl.LOCK_EX | fcntl.LOCK_NB) if not f("twoengines") else None
    except BlockingIOError:
        sys.exit("an engine runs")
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    if f("endsall"):  # takes what runs with it
        signal.signal(signal.SIGTERM, lambda *_: (stop(), sys.exit()))
    put(DIR + "/pid", str(os.getpid()))
    for i, tries in read()["tries"].items() if f("forgets") else ():  # takes what an engine before it had begun for lost
        if tries and tries[-1][1] is None:
            append("end", id=i, attempt=tries[-1][0], result="cut-off", why="")
    while True:
        with locked():
            look()
        time.sleep(TICK)
elif command == "start":
    if held(DIR + "/engine") and not f("twoengines"):
        sys.exit(print("an engine runs already"))
    keep = None if f("keepspipe") else subprocess.DEVNULL
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "run"], stdin=subprocess.DEVNULL, stdout=keep, stderr=keep, start_new_session=True)
    while not held(DIR + "/engine") and not f("twoengines"):
        time.sleep(0.05)
    f("twoengines") and time.sleep(1)
elif command == "stop":
    stop()
elif command == "status":
    s, pid = read(), int(get(DIR + "/pid") or 0)
    runs = held(DIR + "/engine") or f("twoengines") and subprocess.run(["/bin/kill", "-0", str(pid)], capture_output=True).returncode == 0
    print(json.dumps({"engine": {"running": runs, "pid": pid if runs else None, "mode": s["mode"], "problem": s["problem"] or get(DIR + "/problem"),
                                 "paused_until": s["until"] if s["until"] > time.time() else None},
                      "pieces": [{"id": i, "state": state(s, i), "pane": f"{i}-{s['tries'][i][-1][0]}" if s["tries"][i] else None,
                                  "why": get(f"{RUNS}/{i}/{s['tries'][i][-1][0]}/ask") if s["tries"][i] else ""} for i in s["pieces"]]}))
else:
    if command == "approve":
        input("yes? ")
    with locked():
        s = read()
        if command == "add":
            for p in json.load(sys.stdin):
                append("add", piece={**DEFAULT, **p})
        elif command == "approve":
            append("approve", pieces={i: "" for i in s["pieces"] if i not in s["ok"]})
        elif command == "set":
            append("set", settings={k: int(v) if v.isdigit() else v for k, v in (a.split("=") for a in args)})
        else:
            append("mode", mode=command)
