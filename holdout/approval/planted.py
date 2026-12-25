#!/usr/bin/env python3
"""A test tool, bad on purpose: a tiny conductor with a switch for single faults. It is no model for the real one.

PLANTED names the fault, or none. It has no tries, no limits but starts, no recovery and no wrapper.
"""
import argparse, fcntl, hashlib, json, os, shlex, subprocess, sys, time

FAULT = os.environ.get("PLANTED", "none")
assert FAULT in """none nohash oldapproval skipbroken torn noterminal halfterminal inpane anyanswer raw latehash nameall deps
runsfile agentsoff nostarts mode setgo stale allifnone unreadable latebrief otherhash unknown""".split(), FAULT
DIR, LOG = os.environ["CONDUCTOR_DIR"], os.environ["CONDUCTOR_DIR"] + "/log.jsonl"
DEFAULT = dict(agent=None, model=None, args=[], brief=None, after=[], filler=False, timeout=7200, project="none")
f, OLD = FAULT.__eq__, [b""]


def digest(p):
    text = json.dumps(p) if f("otherhash") else json.dumps(p, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def read():
    s = dict(pieces={}, ok={}, results={}, attempts={}, starts=0, problem="", settings=dict(starts="40", agents="off", mode="go"))
    try:
        data = open(LOG, "rb").read() if os.path.exists(LOG) else b""
    except OSError as e:
        return {**s, "problem": "" if f("unreadable") else f"the log cannot be read: {e}"}
    if f("stale"):  # reads only what is new
        data = OLD[0] + data[len(OLD[0]):]
        OLD[0] = data[:data.rfind(b"\n") + 1]
    lines = data.split(b"\n")
    if not (f("torn") and lines[-1].endswith(b"}")):
        lines.pop()
    for n, l in enumerate(lines, 1):
        try:
            apply(s, **json.loads(l))
        except Exception as e:
            s["problem"] = s["problem"] or ("" if f("skipbroken") else f"line {n} of the log is broken: {e!r}")
    return s


def apply(s, t, op, piece={}, id=None, pieces={}, settings={}, mode="", attempt=0, hash="", result="", why="", until=0):
    assert op in ("add", "rm", "approve", "set", "mode", "start", "end") and isinstance(t, (int, float)), op
    if op == "add":
        assert set(piece) == {*DEFAULT, "id", "folder", "check"} and s["results"].get(piece["id"]) != "running", "add"
        s["pieces"][piece["id"]] = piece
        s["results"].pop(piece["id"], None)
        if FAULT not in ("oldapproval", "nohash", "unknown"):
            s["ok"].pop(piece["id"], None)
    elif op == "rm":
        s["pieces"].pop(id)
    elif op == "approve":
        assert pieces, "approves nothing"
        for i, h in pieces.items():
            assert f("nohash") or f("unknown") and i not in s["pieces"] or h == digest(s["pieces"][i]), f"approval of {i}"
        s["ok"].update(pieces)
    elif op in ("set", "mode"):
        s["settings"].update(settings or {"mode": mode})
    elif op == "start":
        assert approved(s, id) and id not in s["results"] and attempt > s["attempts"].get(id, 0), f"start of {id}"
        s["attempts"][id], s["results"][id] = attempt, "running"
        s["starts"] += bool(s["pieces"][id]["agent"])
    else:
        assert s["results"][id] == "running" and s["attempts"][id] == attempt, f"end of {id}"
        s["results"][id] = result


def approved(s, i):
    return (i in s["ok"] and (f("nohash") or s["ok"][i] == digest(s["pieces"][i])) or f("allifnone") and not s["ok"]
            or f("runsfile") and os.path.exists(f"{DIR}/runs/{i}/1"))


def locked():
    fcntl.flock(l := open(DIR + "/lock", "w"), fcntl.LOCK_EX)
    return l  # closing it lets go


def append(op, **more):
    with open(LOG, "ab+") as out:
        out.truncate(open(LOG, "rb").read().rfind(b"\n") + 1)
        out.write(json.dumps({"t": time.time(), "op": op, **more}).encode() + b"\n")


def look(s):
    for i, p in s["pieces"].items() if not s["problem"] else ():
        exit, r = f"{DIR}/runs/{i}/{s['attempts'].get(i, 0)}/check/exit", s["results"].get(i)
        if r == "running" and os.path.exists(exit):
            append("end", id=i, attempt=s["attempts"][i], result="passed" if open(exit).read()[0] == "0" else "failed", why="")
        full = s["starts"] >= int(s["settings"]["starts"]) and not f("nostarts")
        waits = [a for a in p["after"] if s["results"].get(a) != "passed" and not (f("deps") and not approved(s, a))]
        if (r or not approved(s, i) or waits or s["settings"]["mode"] != "go" and not f("mode")
                or p["agent"] and (full or s["settings"]["agents"] != "on" and not f("agentsoff"))):
            continue
        n = max([s["attempts"].get(i, 0), *map(int, os.listdir(f"{DIR}/runs/{i}") if os.path.exists(f"{DIR}/runs/{i}") else [])]) + 1
        append("start", id=i, attempt=n, hash=digest(p))
        os.makedirs(d := f"{DIR}/runs/{i}/{n}/check")
        run = 'cd "$1"; d=$2; c=$3; shift 3; [ -n "$1" ] && "$@"; /bin/sh -c "$c"; echo "$? itself" > "$d/x"; mv "$d/x" "$d/exit"'
        brief = open(open(f"{DIR}/file-{i}").read()).read() if f("latebrief") and os.path.exists(f"{DIR}/file-{i}") else p["brief"]
        agent = [p["agent"], "--model", p["model"], *p["args"], brief] if p["agent"] else []
        subprocess.run(["ph", "new", "-n", f"{i}-{n}", "--", "/usr/bin/env", "CONDUCTOR_PIECE=" + i, "/bin/sh", "-c", run, "sh",
                        p["folder"], d, p["check"], *agent], env={**os.environ, "PH_PANE": "x"}, stdout=subprocess.DEVNULL)
        break  # the list may have changed


def options(args):
    o = argparse.ArgumentParser()
    o.add_argument("-c", dest="folder", default=os.getcwd())
    o.add_argument("--filler", action="store_true")
    for k in ("id", "--agent", "--model", "--brief", "--brief-file", "--check", "--project", "--args", "--after", "--timeout"):
        o.add_argument(k)
    if "--args" in args:  # argparse does not take a value that begins with a dash
        i = args.index("--args")
        args[i:i + 2] = ["--args=" + args[i + 1]]
    p = {k: v for k, v in vars(o.parse_args(args)).items() if v is not None}
    if b := p.pop("brief_file", None):
        p["brief"] = open(b).read()
        open(f"{DIR}/file-{p['id']}", "w").write(b)
    return [{**p, "args": shlex.split(p.get("args", "")), "after": p["after"].split(",") if "after" in p else [],
             "timeout": int(p.get("timeout", "7200s")[:-1])}]


command, args, s = sys.argv[1], sys.argv[2:], read()
if command == "run":
    open(DIR + "/pid", "w").write(str(os.getpid()))
    while True:
        time.sleep(float(os.environ.get("CONDUCTOR_TICK", 1)))
        with locked():
            look(read())
if s["problem"] and command in ("add", "rm", "approve", "set", "go"):
    sys.exit(s["problem"])
if command in ("approve", "set", "go"):
    free = f("noterminal") and command == "approve" or f("setgo") and command != "approve"
    tty = sys.stdin.isatty() and (sys.stdout.isatty() or f("halfterminal"))
    if not free and (not tty or "CONDUCTOR_PIECE" in os.environ and not f("inpane")):
        sys.exit(f"{command} is for a person at a terminal")
if command == "add":
    new = json.load(sys.stdin if args[0] == "-" else open(args[0])) if args[0].endswith(("-", ".json")) else options(args)
    with locked():
        if any(read()["results"].get(p["id"]) == "running" for p in new):
            sys.exit("it runs")
        for p in new:
            append("add", piece={**DEFAULT, **p})
elif command == "rm":
    append("rm", id=args[0])
elif command == "approve":
    show = {i: p for i, p in s["pieces"].items() if (not args or i in args or f("nameall")) and i not in s["ok"]}
    for k, v in [kv for p in show.values() for kv in p.items()]:
        print(f"{k}: {v}" if f("raw") else f"{k}: {ascii(v)}")
    if not show or not ((answer := input("type yes: ")) == "yes" or f("anyanswer") and answer[:1] in "yY"):
        sys.exit("not approved")
    with locked():
        now = read()["pieces"]
        same = {i: p for i, p in now.items() if (not args or i in args if f("latehash") else show.get(i) == p)}
        if same:
            append("approve", pieces={i: digest(p) for i, p in same.items()})
    sys.exit(f"changed: {', '.join(set(show) - set(same))}" if set(show) - set(same) else 0)
elif command == "set":
    append("set", settings=dict(a.split("=") for a in args))
elif command in ("hold", "stop", "go"):
    append("mode", mode=command)
elif command == "status":
    pid = int(open(DIR + "/pid").read() or 0) if os.path.exists(DIR + "/pid") else 0
    alive = pid and subprocess.run(["/bin/kill", "-0", str(pid)], capture_output=True).returncode == 0
    print(json.dumps({"engine": {"running": bool(alive), "pid": pid, "mode": s["settings"]["mode"], "problem": s["problem"]},
                      "pieces": [{"id": i, "approved": approved(s, i)} for i in s["pieces"]]}))
