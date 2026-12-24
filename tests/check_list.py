"""Checks of the commands that keep the list, all from outside. The engine comes later, so its lines are written into the log here as docs/contract.md has them."""
import fcntl, hashlib, json, os, re, subprocess, threading

import bench

BACK, HIDDEN, HALF = chr(0x202E), chr(0x200B), chr(0xD800)  # turns the text around, cannot be seen, is no character


def log(here):
    try:
        with open(here + "/data/log.jsonl", "rb") as f:
            return f.read()
    except FileNotFoundError:
        return b""


def lines(here):
    return [json.loads(l) for l in log(here).splitlines()]


def plant(here, *new):
    """Puts lines into the log: dicts, or bytes as they are."""
    os.makedirs(here + "/data", exist_ok=True)
    with open(here + "/data/log.jsonl", "ab") as f:
        f.write(b"".join(l if isinstance(l, bytes) else json.dumps({"t": 1e9, **l}).encode() + b"\n" for l in new))


def digest(piece):
    return hashlib.sha256(json.dumps(piece, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def do(here, *args, **more):
    r = bench.conductor(here, *args, **more)
    assert r.returncode == 0 and not r.stderr, (args, r)
    return r.stdout


def refused(here, *args, code=1, terminal=False, **more):
    before = log(here)
    r = bench.at_terminal(here, "yes", *args, **more) if terminal else bench.conductor(here, *args, **more)
    said = r.stdout if terminal else r.stderr
    assert r.returncode == code and said.strip() and "Traceback" not in said and (terminal or said.count("\n") == 1), (args, r)
    assert log(here) == before, args
    return said


def status(here):
    return json.loads(do(here, "status", "--json"))


def rows(here):
    return {p["id"]: p for p in status(here)["pieces"]}


def names(here):
    return [p["id"] for p in status(here)["pieces"]]


def approve(here, *ids):
    r = bench.at_terminal(here, "yes", "approve", *ids)
    assert r.returncode == 0, r
    return r.stdout


def check_add_one():
    """Intent 1. Source: own rule. A piece from options has every field as given, the others their defaults, in all forms of the options; the brief of a file is copied in."""
    here = bench.place()
    assert status(here)["pieces"] == [] and not os.path.exists(here + "/data")
    do(here, "add", "a", "--check", "make test")
    a = rows(here)["a"]
    assert a == {"id": "a", "state": "proposed", "why": "not approved", "approved": False, "pane": None, "attempt": None, "started": None, "ended": None, "folder": here,
                 "project": os.path.basename(here), "agent": None, "model": None, "args": [], "brief": None, "check": "make test", "after": [], "filler": False, "timeout": 7200}, a
    assert os.stat(here + "/data").st_mode & 0o777 == 0o700
    os.mkdir(here + "/sub")
    with open(here + "/brief.txt", "w", encoding="utf-8") as f:
        f.write("one\ntwo \xe9\n")
    want = {"folder": here + "/sub", "project": "x", "agent": "codex", "model": "m-1", "args": ["--full", "a b"], "brief": "one\ntwo \xe9\n", "check": "-x",
            "after": ["a"], "filler": True, "timeout": 5400}
    options = [("-c", "sub"), ("--project", "x"), ("--agent", "codex"), ("--model", "m-1"), ("--args", "--full 'a b'"), ("--brief-file", "brief.txt"), ("--check", "-x"), ("--after", "a"), ("--timeout", "90m")]
    apart = [w for o in options for w in o]
    joined = ["-csub"] + [f"{o}={v}" for o, v in options[1:]]
    for id, args in {"b1": ["b1", *apart, "--filler"], "b2": [*apart, "--filler", "b2"], "b3": ["b3", "--filler", *joined], "b4": [*joined, "--filler", "b4"], "b5": [*joined[:4], "--filler", "b5", *joined[4:]]}.items():
        do(here, "add", *args)
        b = rows(here)[id]
        assert {k: b[k] for k in want} == want, (id, b)
    os.remove(here + "/brief.txt")
    assert rows(here)["b1"]["brief"] == want["brief"]
    do(here, "add", "c", "--check", "true", "--after", "a,b1", "--timeout=90s", "--agent", "claude", "--model", "m-1", "--args=--verbose", "--brief", "- say x=y")
    c = rows(here)["c"]
    assert (c["after"], c["timeout"], c["args"], c["brief"]) == (["a", "b1"], 90, ["--verbose"], "- say x=y")
    do(here, "add", "d", "--check", "true", "--timeout", "2h", "--args", "")
    assert rows(here)["d"]["timeout"] == 7200


def check_add_refuses():
    """Intent 1. Source: exit status. Each piece that the contract does not allow is refused in one line, with the log unchanged."""
    here = bench.place()
    do(here, "add", "a", "--check", "true")
    ok, agent = ("--check", "true"), ("--check", "true", "--agent", "claude", "--model", "m-1", "--brief", "x")
    for args in [("p7", *ok), ("A", *ok), ("7a", *ok), ("a_b", *ok), ("x" * 41, *ok), ("", *ok), ("b\nc", *ok), ("b",), ("b", "--check", " "),
                 ("b", *ok, "-c", "nowhere"), ("b", *ok, "-c", "data/log.jsonl"), ("b", *ok, "--after", "c"), ("b", *ok, "--after", "b"), ("b", *ok, "--after", "a,a"), ("b", *ok, "--after", ""),
                 ("b", *ok, "--timeout", "90"), ("b", *ok, "--timeout", "0s"), ("b", *ok, "--timeout", "1d"), ("b", *ok, "--project", ""), ("b", *ok, "--brief", "x"), ("b", *ok, "--model", "m-1"), ("b", *ok, "--args", "x"),
                 ("b", *agent[:4]), ("b", *agent[:6]), ("b", *agent[:4], "--brief", "x"), ("b", *agent[:5], "opus", *agent[6:]), ("b", *ok, "--agent", "gemini", *agent[4:]),
                 ("b", *agent, "--args", "'open"), ("b", *agent[:6], "--brief-file", "nowhere"), ("a", *ok, "--after", "a"), ("nowhere.json",)]:
        refused(here, "add", *args)
    for args in [("add",), ("add", "b", "c", *ok), ("add", "b", *ok, "--colour", "red"), ("add", "b", "--check"), ("add", "b", *ok, *ok), ("add", "b", *agent, "--brief-file", "x"), ("add", "b", *ok, "--filler=no"),
                 ("add", "-", *ok), ("status", "--yaml"), ("status", "--json", "x"), ("rm",), ("hold", "x"), ("start-all",)]:
        refused(here, *args, code=2)
    for args in [("stop",), ("start",), ("run",), ("report",), ()]:
        assert "not built" in refused(here, *args, code=2)
    assert names(here) == ["a"]


def check_add_many():
    """Intent 14. Source: own rule. A list from a file or stdin comes in whole and in order, or not at all; what status --json gives can be given back."""
    here = bench.place()
    many = [{"id": "a", "check": "true"}, {"id": "b", "check": "true", "after": ["a"], "timeout": 1.5, "agent": "claude", "model": "m-1", "brief": "x", "args": ["-v"], "filler": True}]
    with open(here + "/list.json", "w") as f:
        json.dump(many, f)
    do(here, "add", "list.json")
    do(here, "add", "-", stdin=json.dumps([{"id": "c", "check": "true", "after": ["b"]}, {"id": "d", "check": "true", "after": ["c"]}]))
    assert names(here) == ["a", "b", "c", "d"] and {k: rows(here)["b"][k] for k in many[1]} == many[1]
    e = {"id": "e", "check": "true"}
    f = lambda **more: json.dumps([e, {"id": "f", "check": "true", **more}])
    for bad in ["", "{", "[]", json.dumps(e), json.dumps([e, 1]), json.dumps([e, e]), f(colour="red"), f(after=["g"]), f(check=None), f(check=["x"]), f(timeout=True), f(timeout="2h"), f(timeout=-1), f(timeout=1e9),
                f(timeout=1)[:-3] + "NaN}]", f(filler=1), f(after="a"), f(args="x"), f(folder=None), f(folder="nowhere"), f(project=None), f(id="p1"), f(id=None), f(check="x\0"), f(check=HALF),
                f(agent="claude", model="m-1", brief="x", args=["\0"]), f()[:-2] + ', "check": "false"}]', "[" * 100000]:
        refused(here, "add", "-", stdin=bad)
    assert names(here) == ["a", "b", "c", "d"]
    back = [{k: v for k, v in p.items() if k not in ("state", "why", "approved", "pane", "attempt", "started", "ended")} for p in status(here)["pieces"]]
    there = bench.place()
    do(there, "add", "-", stdin=json.dumps(back))
    assert [l["piece"] for l in lines(there)] == [l["piece"] for l in lines(here)]


def check_project_and_folder():
    """Intent 3. Source: own rule. The project is the main folder of the git repository, also from a worktree and below it; the folder has its links resolved and the letters of the disk."""
    here = bench.place()
    git = lambda *args: subprocess.run(["/usr/bin/git", "-c", "user.name=x", "-c", "user.email=x", *args], env=bench.env(), check=True, capture_output=True)
    git("init", "-q", here + "/Main")
    git("-C", here + "/Main", "commit", "-q", "--allow-empty", "-m", "x")
    git("-C", here + "/Main", "worktree", "add", "-q", here + "/side")
    os.makedirs(here + "/Main/deep/er")
    os.symlink(here + "/Main/deep", here + "/link")
    for id, folder in {"a": "Main", "b": "side", "c": "link/er", "d": "main/DEEP", "e": "."}.items():
        do(here, "add", id, "--check", "true", "-c", folder)
    got = {id: (p["project"], p["folder"].removeprefix(here)) for id, p in rows(here).items()}
    assert got == {"a": ("Main", "/Main"), "b": ("Main", "/side"), "c": ("Main", "/Main/deep/er"), "d": ("Main", "/Main/deep"), "e": (os.path.basename(here), "")}, got


def check_rm():
    """Intent 1. Source: own rule. rm takes out all or none, and not a piece that another waits for unless both are named, in any order."""
    here = bench.place()
    do(here, "add", "-", stdin=json.dumps([{"id": "a", "check": "true"}, {"id": "b", "check": "true", "after": ["a"]}, {"id": "c", "check": "true", "after": ["b"]}, {"id": "d", "check": "true"}]))
    for args in ("a",), ("d", "a"), ("a", "b"), ("d", "x"), ("a", "c"):
        refused(here, "rm", *args)
    do(here, "rm", "b", "c")
    assert names(here) == ["a", "d"] and [l["id"] for l in lines(here)[4:]] == ["c", "b"]
    do(here, "rm", "a")
    do(here, "add", "a", "--check", "true", "--after", "d")
    assert names(here) == ["d", "a"]
