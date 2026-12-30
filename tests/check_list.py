"""Checks of the commands that keep the list, all from outside. The engine comes later, so its lines are written into the log here as docs/contract.md has them."""
import fcntl, hashlib, json, os, re, subprocess, sys, threading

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


def check_hash():
    """Intent 4. Source: spec. The hash in the log is the SHA-256 of the piece as JSON with sorted keys, no spaces and UTF-8 not escaped, worked out here."""
    here = bench.place()
    do(here, "add", "a", "--check", 'echo \xe9 "\\', "--agent", "claude", "--model", "m-1", "--brief", "one\n\ttwo", "--timeout", "90s")
    approve(here)
    added, approved = lines(here)
    assert set(added) == {"t", "op", "piece"} and set(approved) == {"t", "op", "pieces"} and approved["op"] == "approve"
    # Written out by hand, so that the order and the signs do not rest on Python's json alone.
    text = (r'{"after":[],"agent":"claude","args":[],"brief":"one\n\ttwo","check":"echo %s \"\\","filler":false,"folder":"%s","id":"a","model":"m-1","project":"%s","timeout":90}'
            % ("\xe9", here, os.path.basename(here)))
    assert approved["pieces"] == {"a": digest(added["piece"])} == {"a": hashlib.sha256(text.encode()).hexdigest()}, (added, text)


def check_replace():
    """Intent 4. Source: own rule. Adding an id again keeps its place and drops its approval and what it did, also with the same content; one that runs is not replaced or taken out."""
    here = bench.place()
    do(here, "add", "-", stdin=json.dumps([{"id": x, "check": "true"} for x in "abc"]))
    approve(here)
    a, b = (lines(here)[i]["piece"] for i in (0, 1))
    plant(here, {"op": "start", "id": "a", "attempt": 1, "hash": digest(a)}, {"op": "end", "id": "a", "attempt": 1, "result": "passed", "why": ""},
          {"op": "start", "id": "b", "attempt": 1, "hash": digest(b)})
    assert [(p["state"], p["pane"]) for p in status(here)["pieces"]] == [("passed", None), ("running", "b-1"), ("waiting", None)]
    for args in ("add", "b", "--check", "true"), ("rm", "b"), ("rm", "c", "b"):
        refused(here, *args)
    do(here, "add", "a", "--check", "true")
    do(here, "add", "c", "--check", "false", "--after", "a")
    assert [(p["id"], p["state"], p["attempt"]) for p in status(here)["pieces"]] == [("a", "proposed", None), ("b", "running", 1), ("c", "proposed", None)]
    refused(here, "add", "a", "--check", "true", "--after", "c")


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


def check_approve_shows():
    """Intent 4. Source: own rule. approve shows every field of the proposed pieces, with escapes for what a terminal would act on or hide, and approves only those named, only for 'yes'."""
    here = bench.place()
    nasty = f"look\x1b[2K\r\x07 \x9b1A {BACK}back {HIDDEN}\nend"
    piece = {"id": "a", "check": "make \x1b[8mhidden", "agent": "copilot", "model": "m-9", "brief": nasty, "args": ["--allow", "a b", "\x1b]0;t\x07"], "project": "proj", "timeout": 1234, "filler": True}
    do(here, "add", "-", stdin=json.dumps([piece, {"id": "b", "check": "true", "after": ["a"]}, {"id": "c", "check": "true"}]))
    for answer in "no", "", "y", "yes please", "YES":
        before = log(here)
        r = bench.at_terminal(here, answer, "approve")
        assert r.returncode == 1 and log(here) == before, r
    # The colours are ours. What is left has none that came with a piece.
    shown = re.sub(r"\x1b\[0(;[34]8;2;[0-9]+;[0-9]+;[0-9]+)*m", "", approve(here, "a", "b"))
    for text in (here, "proj", "copilot", "m-9", "--allow 'a b'", r"look\x1b[2K\r\x07 \x9b1A \%sback \%s" % ("u202e", "u200b"), "\n           | end\n", r"make \x1b[8mhidden", r"\x1b]0;t\x07", "1234", "yes"):
        assert text in shown, (text, shown)
    assert not re.search(f"[\x00-\x09\x0b-\x1f\x7f-\x9f{BACK}{HIDDEN}]", shown), shown
    fields = [l.split()[0] for l in shown.splitlines() if re.match("  [^ ]", l)]
    assert set(fields) == {"folder", "project", "agent", "model", "args", "brief", "check", "after", "filler", "timeout"} and len(fields) == 20, shown
    assert [(p["id"], p["approved"], p["state"]) for p in status(here)["pieces"]] == [("a", True, "waiting"), ("b", True, "waiting"), ("c", False, "proposed")]
    refused(here, "approve", "a", terminal=True)
    refused(here, "approve", "x", terminal=True)
    approve(here)
    refused(here, "approve", terminal=True)


def check_approve_wraps():
    """Intent 4. Source: own rule. At the terminal's edge a long value goes on behind '| ', so no part of it looks like a field of its own; nothing is lost, and what fits stands as it is."""
    for cols in 60, 100:
        here = bench.place()
        # Spaces that bring the next words to the first column of the next row, where a field stands.
        fake = lambda n: "tidy" + " " * (cols - n) + "  check    make test" + " " * (cols - 20) + "  timeout  60 s"
        os.mkdir(here + "/" + "f" * 90)
        piece = {"id": "a", "folder": here + "/" + "f" * 90, "agent": "claude", "model": "m-1", "brief": "one\n" + fake(17), "check": fake(15), "args": [fake(16)], "project": fake(15)}
        do(here, "add", "-", stdin=json.dumps([piece]))
        r = bench.at_terminal(here, "no", "approve", cols=cols, NO_COLOR="1")
        rows = r.stdout.split("Type yes")[0].splitlines()
        assert all(len(row) <= cols for row in rows), (cols, [row for row in rows if len(row) > cols])
        fields = [row.split()[0] for row in rows if re.match("  [a-z]", row)]
        assert fields == ["folder", "project", "agent", "model", "args", "brief", "check", "after", "filler", "timeout"], fields
        assert all(re.match("( {11}|  [a-z]+ +)[|] ", row) for row in rows if row[:3] == " " * 3), rows
        text = "".join(row[13:] for row in rows)
        assert all(value in text for value in (piece["folder"], piece["project"], piece["check"], piece["args"][0], fake(17))), rows
        assert "  model    m-1" in rows


def check_approve_only_what_was_shown():
    """Intent 4. Source: own rule. A piece that is changed, taken out or added while the question is open is not approved; the others are."""
    here = bench.place()
    do(here, "add", "-", stdin=json.dumps([{"id": x, "check": "true"} for x in "abc"]))

    def meanwhile():
        do(here, "add", "b", "--check", "false")
        do(here, "rm", "c")
        do(here, "add", "d", "--check", "true")
    r = bench.at_terminal(here, "yes", "approve", meanwhile=meanwhile)
    assert r.returncode == 1 and "b, c" in r.stdout.splitlines()[-1], r
    assert {id: p["approved"] for id, p in rows(here).items()} == {"a": True, "b": False, "d": False}


def check_typed_before_the_question():
    """Intent 4. Source: own rule. A yes that was typed before approve asks answers nothing: the piece was not seen yet. One after the question does."""
    here = bench.place()
    do(here, "add", "a", "--check", "true")
    for ahead in "yes", "yes\nyes":
        r = bench.at_terminal(here, "no", "approve", ahead=ahead)
        assert r.returncode == 1 and not rows(here)["a"]["approved"], r
    assert bench.at_terminal(here, "yes", "approve", ahead="no").returncode == 0 and rows(here)["a"]["approved"]


def check_only_a_person():
    """Intent 4. Source: exit status. approve, set and go refuse without a terminal and inside a piece, and write nothing; hold and reading are for anyone."""
    here = bench.place()
    do(here, "add", "a", "--check", "true")
    do(here, "hold", CONDUCTOR_PIECE="a")
    real = bench.CONDUCTOR
    for args in ("approve",), ("approve", "a"), ("set", "all=9"), ("go",):
        refused(here, *args, stdin="yes\n")
        refused(here, *args, terminal=True, CONDUCTOR_PIECE="a")
        refused(here, *args, terminal=True, CONDUCTOR_PIECE="")
        # At a terminal, but only stdin or only stdout is one.
        for script in '{ "$0" "$@"; echo $? > code; } | cat; exit $(cat code)', 'echo yes | "$0" "$@"':
            bench.CONDUCTOR = "/bin/sh"
            try:
                refused(here, "-c", script, real, *args, terminal=True)
            finally:
                bench.CONDUCTOR = real
    assert status(here)["engine"]["mode"] == "hold" and do(here, "set").splitlines()[0] == "all=3"


def check_settings_and_mode():
    """Intent 10. Source: own rule. set changes and prints, wrong values are refused, all or none; hold and go change the mode; low work is told."""
    here = bench.place()
    defaults = {"all": 3, "project": 1, "tries": 2, "starts": 40, "low": 3, "agents": "off"}
    assert status(here)["settings"] == defaults and status(here)["engine"] == {"running": False, "pid": None, "mode": "go", "paused_until": None, "problem": ""}
    r = bench.at_terminal(here, "", "set", "all=5", "agents=on", "starts=0")
    assert r.returncode == 0 and lines(here)[-1]["settings"] == {"all": 5, "agents": "on", "starts": 0}, r
    assert do(here, "set").split() == ["all=5", "project=1", "tries=2", "starts=0", "low=3", "agents=on"]
    for args in ("all=-1",), ("all=x",), ("all=",), ("all=1.5",), ("tries=0",), ("agents=yes",), ("agents=1",), ("colour=red",), ("all=1", "low=x"):
        refused(here, "set", *args, terminal=True)
    for args in ("all",), ("all=1", "all=2"):
        refused(here, "set", *args, terminal=True, code=2)
    do(here, "add", "-", stdin=json.dumps([{"id": x, "check": "true"} for x in "abcd"]))
    assert (status(here)["left"], status(here)["low"]) == (0, False)
    approve(here, "a", "b", "c")
    assert (status(here)["left"], status(here)["low"]) == (3, False)
    do(here, "rm", "c")
    assert (status(here)["left"], status(here)["low"]) == (2, True)
    do(here, "hold")
    assert status(here)["engine"]["mode"] == "hold" and "hold" in rows(here)["a"]["why"]
    assert bench.at_terminal(here, "", "go").returncode == 0
    assert status(here)["engine"]["mode"] == "go" and "no engine" in rows(here)["a"]["why"]
    plant(here, {"op": "pause", "until": 4e9})
    assert status(here)["engine"]["paused_until"] == 4e9 and "paused" in rows(here)["a"]["why"]


def check_status_of_a_night():
    """Intent 9. Source: own rule. From the log of a night, status gives each piece its state, attempt, times and reason; the plain form says the same in columns, and nothing has an escape."""
    here = bench.place()
    agent = {"check": "true", "agent": "claude", "model": "m-1", "brief": "x"}
    do(here, "add", "-", stdin=json.dumps([{"id": "a", "check": "true"}, {"id": "b", **agent}, {"id": "c-long", "check": "true", "after": ["b"]}, {"id": "d", "check": "true", "after": ["c-long"]},
                                           {"id": "e", **agent}, {"id": "f", "check": "true", "after": ["e"]}, {"id": "g", "check": "true"}]))
    approve(here, *"abdef", "c-long")
    hashes = {l["piece"]["id"]: digest(l["piece"]) for l in lines(here) if l["op"] == "add"}

    def ran(id, n, result, why="", t=1e9):
        return {"op": "start", "id": id, "attempt": n, "hash": hashes[id], "t": t}, {"op": "end", "id": id, "attempt": n, "result": result, "why": why, "t": t + 5}
    plant(here, *ran("a", 1, "passed"), *ran("b", 1, "failed", "exit 1"), *ran("b", 2, "failed", "exit \x1b[31m2", 2e9), *ran("e", 3, "cut-off"), *ran("e", 4, "failed", "exit 3"))
    got = rows(here)
    assert {id: p["state"] for id, p in got.items()} == {"a": "passed", "b": "failed", "c-long": "left-out", "d": "left-out", "e": "waiting", "f": "waiting", "g": "proposed"}, got
    assert [got["b"][k] for k in ("why", "attempt", "started", "ended", "approved", "pane")] == ["exit \x1b[31m2", 2, 2e9, 2e9 + 5, True, None]
    assert "agents are off" in got["e"]["why"] and got["f"]["why"] == "waits for e" and got["a"]["why"] == "" and "b" in got["c-long"]["why"].split()
    plain = do(here, "status")
    for text in plain, do(here, "status", "--json"), do(here, "set"), do(here, "help"):
        assert "\x1b" not in text and text.isascii(), text
    first, *table = plain.splitlines()
    assert "go" in first and "no engine" in first and "2 left" in first and "low" in first, first
    assert [tuple(l.split()[:2]) for l in table] == [(id, p["state"]) for id, p in got.items()] and r"exit \x1b[31m2" in table[1]
    assert len({re.match(r"\S+ +", l).end() for l in table}) == 1, plain


def check_torn_line():
    """Intent 8. Source: own rule. The log cut at every byte of its last line reads as if that line was never written, and the next command cuts it off before it appends."""
    here = bench.place()
    do(here, "add", "a", "--check", "true")
    before = log(here)
    do(here, "rm", "a")
    whole = log(here)
    for cut in range(len(before), len(whole)):
        with open(here + "/data/log.jsonl", "wb") as f:
            f.write(whole[:cut])
        s = status(here)
        assert (len(s["pieces"]), s["engine"]["problem"]) == (1, ""), (cut, s)
        do(here, "hold")
        now = log(here)
        assert now.startswith(before) and json.loads(now[len(before):])["op"] == "mode" and now.endswith(b"\n"), (cut, now)


def check_no_room_for_all():
    """Intent 8. Source: processes. The disk has room for some of the pieces that one command adds, here by a limit on the size of a file: none is in the list, the command says so, and with room all come in."""
    here = bench.place()
    do(here, "add", "a", "--check", "true")
    before = log(here)
    many = json.dumps([{"id": f"b{i}", "check": "true " + "x" * 1000} for i in range(8)])
    # The limit is in KB. It lies behind the fourth of the new pieces.
    small = ["/bin/sh", "-c", 'ulimit -f 6; exec "$@"', "sh", bench.CONDUCTOR, "add", "-"]
    r = subprocess.run(small, env=bench.conductor_env(here), cwd=here, input=many, capture_output=True, text=True, timeout=bench.LIMIT)
    assert r.returncode == 1 and not r.stdout and r.stderr.count("\n") == 1, r
    assert log(here) == before and names(here) == ["a"], names(here)
    do(here, "add", "-", stdin=many)
    assert names(here) == ["a", *(f"b{i}" for i in range(8))]


def check_broken_list():
    """Intent 4. Source: own rule. Each kind of wrong line makes the list broken: status says which line, every command that changes the list refuses, and hold still works."""
    here = bench.place()
    do(here, "add", "-", stdin=json.dumps([{"id": x, "check": "true"} for x in "abcd"] + [{"id": "e", "check": "true", "after": ["d"]}]))
    approve(here, "a", "b", "c", "e")
    p = {l["piece"]["id"]: l["piece"] for l in lines(here) if l["op"] == "add"}
    start = lambda id, n=1, **more: {"op": "start", "id": id, "attempt": n, "hash": digest(p[id]), **more}
    end = lambda id, n=1, result="passed", **more: {"op": "end", "id": id, "attempt": n, "result": result, "why": "", **more}
    plant(here, start("b"), start("c"), end("c"))
    good = log(here)
    n = good.count(b"\n") + 1
    changed = lambda **more: {"op": "add", "piece": {**p["a"], **more}}
    wrong = [b"\n", b"x\n", b"{}\n", b"[]\n", b"1\n", b"\xff\n", good.splitlines()[0][:-1] + b"\n", b'{"t": NaN, "op": "mode", "mode": "go"}\n', b'{"t": 1, "op": "mode", "mode": "hold", "mode": "go"}\n', b"[" * 100000 + b"\n",
             {"op": "launch"}, {"op": ["mode"]}, {"op": "mode"}, {"op": "mode", "mode": "run"}, {"op": "mode", "mode": "go", "x": 1}, {"op": "mode", "mode": "go", "t": "now"}, {"op": "mode", "mode": "go", "t": True},
             changed(check=""), changed(colour="red"), changed(after=["b"]), changed(folder="x"), changed(id="p1"), {"op": "add", "piece": {"id": "a", "check": "true"}}, {"op": "add", "piece": p["b"]}, {"op": "add", "piece": "a"},
             {"op": "rm", "id": "x"}, {"op": "rm", "id": ["a"]}, {"op": "rm", "id": "b"}, {"op": "rm", "id": "d"},
             {"op": "approve", "pieces": {"x": digest(p["a"])}}, {"op": "approve", "pieces": {"d": digest(p["a"])}}, {"op": "approve", "pieces": {"d": None}}, {"op": "approve", "pieces": {}}, {"op": "approve", "pieces": ["d"]},
             {"op": "set", "settings": {}}, {"op": "set", "settings": {"all": "9"}}, {"op": "set", "settings": {"all": True}}, {"op": "set", "settings": {"colour": 1}}, {"op": "set", "settings": {"tries": 0}},
             start("d"), {**start("a"), "id": "x"}, start("a", hash=digest(p["b"])), start("a", 0), start("a", "1"), start("a", True), start("b", 2), start("c", 2),
             end("a"), end("b", 2), end("c"), end("b", result="fine"), end("b", result="limit"), end("b", why=None), end("b", result="failed", why=HALF), {"op": "pause", "until": None}, {"op": "pause", "until": 1e300}]
    path = here + "/data/log.jsonl"
    for line in wrong:
        with open(path, "wb") as f:
            f.write(good)
        # A good line after it must not be taken as if nothing had happened.
        plant(here, line, {"op": "rm", "id": "e"})
        s = status(here)
        assert f"line {n} " in s["engine"]["problem"] and len(s["pieces"]) == 5, (str(line)[:200], s["engine"])
        assert not [x for x in s["pieces"] if x["why"].startswith("next")], (line, s)
    for args in ("add", "z", "--check", "true"), ("rm", "e"):
        assert f"line {n} " in refused(here, *args)
    for args in ("approve",), ("set", "all=1"), ("go",):
        assert f"line {n} " in refused(here, *args, terminal=True)
    before = log(here)
    do(here, "hold")
    assert log(here).startswith(before) and log(here).count(b"\n") == before.count(b"\n") + 1 and status(here)["engine"]["mode"] == "hold"
    # Each of these is right in the same place, so the wrong ones fail for what is wrong in them.
    for line in (start("a"), end("b"), end("b", result="failed"), {"op": "rm", "id": "e"}, changed(check="false"), {"op": "approve", "pieces": {"d": digest(p["d"])}}, {"op": "pause", "until": 5}, {"op": "set", "settings": {"tries": 1}}):
        with open(path, "wb") as f:
            f.write(good)
        plant(here, line)
        assert status(here)["engine"]["problem"] == "", line


def check_log_that_cannot_be_read():
    """Intent 4. Source: own rule. A log that is a folder, a pipe, a link to nowhere or not ours to read is a problem and not an empty list."""
    for make in (os.mkdir, os.mkfifo, lambda path: os.symlink("nowhere", path), lambda path: os.close(os.open(path, os.O_CREAT, 0))):
        here = bench.place()
        os.mkdir(here + "/data")
        make(here + "/data/log.jsonl")
        said = status(here)["engine"]["problem"]
        assert "cannot be read" in said, said
        for args in ("add", "a", "--check", "true"), ("hold",), ("set",):
            r = bench.conductor(here, *args)
            assert r.returncode == 1 and r.stderr.count("\n") == 1, r
        assert bench.at_terminal(here, "yes", "approve").returncode == 1
        assert not os.path.exists(here + "/data/nowhere")


def check_two_writers():
    """Intent 8. Source: own rule. Two that write at the same moment lose no line, and one that has to wait decides by what the other has written."""
    here = bench.place()
    errors = []

    def writer(name):
        for i in range(8):
            try:
                do(here, "add", f"{name}{i}", "--check", "true", *(["--after", f"{name}{i - 1}"] if i else []))
            except AssertionError as e:
                errors.append(e)
    both = [threading.Thread(target=writer, args=(x,)) for x in "ab"]
    for t in both:
        t.start()
    for t in both:
        t.join()
    assert not errors and sorted(names(here)) == sorted(f"{x}{i}" for x in "ab" for i in range(8)), (errors, names(here))
    path = here + "/data/log.jsonl"
    with open(path, "ab") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        late = subprocess.Popen([bench.CONDUCTOR, "add", "late", "--check", "true", "--after", "a7"], env=bench.conductor_env(here), cwd=here, stderr=subprocess.PIPE, text=True)
        try:
            bench.wait_for(lambda: late.poll() is not None or path in subprocess.run(["/usr/sbin/lsof", "-p", str(late.pid)], capture_output=True, text=True).stdout, what="the writer at the lock")
            assert late.poll() is None, "it did not wait for the lock"
            held.write(b'{"t": 1, "op": "rm", "id": "a7"}\n')
            held.flush()
        finally:
            fcntl.flock(held, fcntl.LOCK_UN)
            said = late.communicate(timeout=bench.LIMIT)[1]
    assert late.returncode == 1 and "a7" in said, said
    assert "late" not in names(here) and status(here)["engine"]["problem"] == ""


def check_other_system():
    """Intent 1. Source: exit status. On a system that is not macOS a command is refused in one line, and nothing is written."""
    here = bench.place()
    program = "import runpy, sys; sys.platform = 'linux'; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
    words = [sys.executable, "-c", program, bench.CONDUCTOR, "add", "a", "--check", "true"]
    r = subprocess.run(words, env=bench.conductor_env(here), cwd=here, capture_output=True, text=True)
    assert (r.returncode, r.stdout, r.stderr) == (1, "", "conductor runs on macOS only\n"), r
    assert not os.path.exists(here + "/data"), os.listdir(here)
