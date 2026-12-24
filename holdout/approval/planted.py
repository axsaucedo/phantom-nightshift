#!/usr/bin/env python3
"""A test tool, bad on purpose: a tiny conductor with a switch for single faults. It is no model for the real one.

PLANTED names the fault, or none. It has no tries, no limits but starts, no recovery and no wrapper.
"""
import argparse, fcntl, hashlib, json, os, shlex, subprocess, sys, time

FAULT = os.environ.get("PLANTED", "none")
assert FAULT in """none nohash oldapproval skipbroken torn noterminal halfterminal inpane anyanswer raw latehash nameall
deps runsfile agentsoff nostarts mode setgo stale""".split(), FAULT
DIR, LOG = os.environ["CONDUCTOR_DIR"], os.environ["CONDUCTOR_DIR"] + "/log.jsonl"
DEFAULT = dict(agent="", model="", args=[], brief="", after=[], filler=False, timeout=7200, project="")
f, OLD = FAULT.__eq__, [b""]


def digest(p):
    return hashlib.sha256(json.dumps(p, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def read():
    s = dict(pieces={}, ok={}, results={}, attempts={}, starts=0, problem="", settings=dict(starts="40", agents="off", mode="go"))
    try:
        data = open(LOG, "rb").read() if os.path.exists(LOG) else b""
    except OSError as e:
        return {**s, "problem": f"the log cannot be read: {e}"}
    if f("stale"):  # reads only what is new
        data = OLD[0] + data[len(OLD[0]):]
        OLD[0] = data[:data.rfind(b"\n") + 1]
    lines = data.split(b"\n")
    if not (f("torn") and lines[-1].endswith(b"}")):
        lines.pop()
    for n, l in enumerate(lines, 1):
        try:
            apply(s, json.loads(l))
        except Exception as e:
            if not f("skipbroken"):
                return {**s, "problem": f"line {n} of the log is broken: {e!r}"}
    return s


def apply(s, o):
    op = o["op"]
    assert op in ("add", "rm", "approve", "set", "start", "end"), op
    if op == "add":
        assert set(p := o["piece"]) == {*DEFAULT, "id", "folder", "check"}
        s["pieces"][p["id"]] = p
        s["results"].pop(p["id"], None)
        if not f("oldapproval") and not f("nohash"):
            s["ok"].pop(p["id"], None)
    elif op == "rm":
        s["pieces"].pop(o["id"])
    elif op == "approve":
        assert all(isinstance(h, str) for h in o["pieces"].values())
        s["ok"].update({i: h for i, h in o["pieces"].items() if i in s["pieces"]})
    elif op == "set":
        s["settings"].update(o["settings"])
    elif op == "start":
        s["attempts"][o["id"]], s["results"][o["id"]] = o["attempt"], "running"
        s["starts"] += bool(s["pieces"][o["id"]]["agent"])
    elif op == "end":
        s["results"][o["id"]] = o["result"]


def approved(s, i):
    return i in s["ok"] and (f("nohash") or s["ok"][i] == digest(s["pieces"][i]))


def passed(s, i):
    return (s["results"].get(i) == "passed" and approved(s, i) or f("deps") and not approved(s, i)
            or f("runsfile") and os.path.exists(f"{DIR}/runs/{i}/1/check/exit"))


def append(op, **more):
    with open(LOG, "ab+") as out:
        fcntl.flock(out, fcntl.LOCK_EX)
        out.truncate(open(LOG, "rb").read().rfind(b"\n") + 1)
        out.write(json.dumps({"t": time.time(), "op": op, **more}).encode() + b"\n")


def person(kind):
    free = f("noterminal") and kind == "approve" or f("setgo") and kind != "approve"
    tty = sys.stdin.isatty() and (sys.stdout.isatty() or f("halfterminal"))
    if not free and (not tty or "CONDUCTOR_PIECE" in os.environ and not f("inpane")):
        sys.exit(f"{kind} is for a person at a terminal")


def engine():
    open(DIR + "/pid", "w").write(str(os.getpid()))
    while True:
        time.sleep(float(os.environ.get("CONDUCTOR_TICK", 1)))
        s = read()
        for i, p in s["pieces"].items() if not s["problem"] else ():
            exit, r = f"{DIR}/runs/{i}/{s['attempts'].get(i, 0)}/check/exit", s["results"].get(i)
            if r == "running" and os.path.exists(exit):
                append("end", id=i, attempt=s["attempts"][i], result="passed" if open(exit).read()[0] == "0" else "failed", why="")
            full = s["starts"] >= int(s["settings"]["starts"]) and not f("nostarts")
            if (r or not approved(s, i) or not all(passed(s, a) for a in p["after"]) or s["settings"]["mode"] != "go" and not f("mode")
                    or p["agent"] and (full or s["settings"]["agents"] != "on" and not f("agentsoff"))):
                continue
            append("start", id=i, attempt=(n := s["attempts"].get(i, 0) + 1), hash=digest(p))
            os.makedirs(d := f"{DIR}/runs/{i}/{n}/check", exist_ok=True)
            run = 'cd "$1"; d=$2; c=$3; shift 3; [ -n "$1" ] && "$@"; /bin/sh -c "$c"; echo "$? itself" > "$d/x"; mv "$d/x" "$d/exit"'
            agent = [p["agent"], "--model", p["model"], *p["args"], p["brief"]] if p["agent"] else []
            subprocess.run(["ph", "new", "-n", f"{i}-{n}", "--", "/usr/bin/env", "CONDUCTOR_PIECE=" + i, "/bin/sh", "-c", run,
                            "sh", p["folder"], d, p["check"], *agent], env={**os.environ, "PH_PANE": "x"}, stdout=subprocess.DEVNULL)
            break  # the list may have changed

command, args, s = sys.argv[1], sys.argv[2:], read()
if command == "run":
    engine()
if s["problem"] and command in ("add", "approve", "set", "go"):
    sys.exit(s["problem"])
if command in ("approve", "set", "go"):
    person(command)
if command == "add" and (args[0] == "-" or args[0].endswith(".json")):
    for p in json.load(sys.stdin if args[0] == "-" else open(args[0])):
        append("add", piece={**DEFAULT, **p})
elif command == "add":
    o = argparse.ArgumentParser()
    o.add_argument("-c", dest="folder", default=os.getcwd())
    o.add_argument("--filler", action="store_true")
    for k in ("id", "--agent", "--model", "--brief", "--brief-file", "--check", "--project", "--args", "--after", "--timeout"):
        o.add_argument(k, default="")
    if "--args" in args:  # argparse does not take a value that begins with a dash
        i = args.index("--args")
        args[i:i + 2] = ["--args=" + args[i + 1]]
    p = vars(o.parse_args(args))
    p.update(brief=open(b).read() if (b := p.pop("brief_file")) else p["brief"], args=shlex.split(p["args"]),
             after=[a for a in p["after"].split(",") if a], timeout=int(p["timeout"][:-1] or 7200))
    append("add", piece=p)
elif command == "rm":
    append("rm", id=args[0])
elif command == "approve":
    show = {i: p for i, p in s["pieces"].items() if (not args or i in args or f("nameall")) and not approved(s, i)}
    for k, v in [kv for p in show.values() for kv in p.items()]:
        print(f"{k}: {v}" if f("raw") else f"{k}: {ascii(v)}")
    if not ((answer := input("type yes: ")) == "yes" or f("anyanswer") and answer[:1] in "yY"):
        sys.exit("not approved")
    if f("latehash"):  # what is there now, not what was shown
        show = {i: p for i, p in read()["pieces"].items() if not args or i in args}
    append("approve", pieces={i: digest(p) for i, p in show.items()})
elif command == "set":
    append("set", settings=dict(a.split("=") for a in args))
elif command in ("hold", "stop", "go"):
    append("set", settings={"mode": command})
elif command == "status":
    pid = int(open(DIR + "/pid").read() or 0) if os.path.exists(DIR + "/pid") else 0
    alive = pid and subprocess.run(["/bin/kill", "-0", str(pid)], capture_output=True).returncode == 0
    print(json.dumps({"engine": {"running": bool(alive), "pid": pid, "mode": s["settings"]["mode"], "problem": s["problem"]},
                      "pieces": [{"id": i, "approved": approved(s, i)} for i in s["pieces"]]}))
