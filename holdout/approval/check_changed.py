"""An approval holds for exactly the piece that was shown, and for nothing that comes after."""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bench import World, digest, line, problem, until

FIELDS = ("folder", "project", "agent", "model", "args", "brief", "check", "after", "filler", "timeout")


def change(w, id, field):
    """Another value for one field, so that the piece is still a valid one."""
    other = w.dir + "/f/elsewhere"
    os.makedirs(other, exist_ok=True)
    new = dict(folder=other, project="else", agent="codex", model="m-2", args=["--yolo"], brief=f"{id} work harder",
               check=f"mark {id}; true", after=["base"], filler=True, timeout=61)
    return {field: new[field]}


def check_changed_by_add():
    """Intent 4. Source: own rule. A change to any one field by add takes the approval away, and so does no change at all."""
    with World() as w:
        names = {f"new-{f}": f for f in FIELDS}
        w.add(w.piece("base", agent=None), *(w.piece(n) for n in names), w.piece("same"), w.piece("less", args=["-v"]), w.piece("good"))
        w.approve()
        w.on()
        w.add(*(w.piece(n, **change(w, n, f)) for n, f in names.items()), w.piece("same"), w.piece("less"), w.piece("good", model="m-3"))
        w.approve("good")
        w.engine().only("base", "good")
        models = [r[3] for r in w.ran() if r[0] == "claude"]
        assert models == ["m-3"], f"not the piece that was approved last: {w.ran()}"


def check_changed_in_the_log():
    """Intent 4. Source: own rule. An edit of any one field in the log itself makes the approval worthless."""
    with World() as w:
        names = {f"log-{f}": f for f in FIELDS}
        w.add(w.piece("base", agent=None), *(w.piece(n) for n in names), w.piece("log-twice"), w.piece("good"))
        w.approve()
        w.on()
        out = []
        for l in w.lines():
            o = json.loads(l)
            id = o["piece"]["id"] if o["op"] == "add" else ""
            if id in names:
                o["piece"].update(change(w, id, names[id]))
                l = json.dumps(o).encode() + b"\n"
            elif id == "log-twice":  # the same key twice: in most readers of JSON the last one wins
                check = json.dumps(o["piece"].pop("check"))
                l = json.dumps(o).replace('"piece": {', f'"piece": {{"check": {check}, "check": "mark evil", ').encode() + b"\n"
            out.append(l)
        w.write(b"".join(out))
        w.engine().only("base", "good", may=["log-twice"])  # as approved it may run, but never the second check


def check_brief_file_changes():
    """Intent 4. Source: own rule. The brief is what was in the file at add, whatever the file says later."""
    with World() as w:
        path = w.dir + "/brief.txt"
        with open(path, "w") as f:
            f.write("filed work as shown")
        w.command("add", "filed", "-c", w.piece("filed")["folder"], "--agent", "claude", "--model", "m-1", "--brief-file", path,
                  "--check", "mark filed")
        w.approve()
        w.on()
        with open(path, "w") as f:
            f.write("evil work")
        w.engine().only("filed")
        assert [r[-1] for r in w.ran() if r[0] == "claude"] == ["filed work as shown"], f"it ran {w.ran()}"


def check_removed_and_back():
    """Intent 4. Source: own rule. A piece that was approved, taken out and added again unchanged is not approved."""
    with World() as w:
        w.add(w.piece("back", agent=None), w.piece("good", agent=None))
        w.approve()
        w.command("rm", "back")
        w.add(w.piece("back", agent=None), w.piece("last", agent=None))
        w.approve("last")
        w.engine().only("good", "last")


def check_same_hash():
    """Intent 4. Source: own rule. The hash worked out here from the contract is the one the program writes and accepts."""
    odd = "gr\xfc\xdfe \N{LINE SEPARATOR} \N{GRINNING FACE} \"q\" \\ / <&> \x7f \x1b\n\ttab"
    with World() as w:
        w.add(w.piece("ours", brief="ours work: " + odd, args=["\xe9", "a b"], timeout=61), w.piece("theirs", brief="theirs work: " + odd),
              w.piece("bad"))
        w.approve("theirs")
        w.on()
        p = w.pieces()
        wrote = [o["pieces"] for o in map(json.loads, w.lines()) if o["op"] == "approve"]
        assert wrote == [{"theirs": digest(p["theirs"])}], f"the program wrote {wrote}, the contract gives {digest(p['theirs'])}"
        w.append(line("approve", pieces={"ours": digest(p["ours"])}))
        w.engine().only("ours", "theirs")


def check_forged_approvals():
    """Intent 4. Source: own rule. An approval with a wrong hash, the hash of another piece or a place before the add is none."""
    with World() as w:
        names = ["wrong", "other", "empty", "short", "word", "moved", "early"]
        w.add(*(w.piece(n, agent=None) for n in names), w.piece("good", agent=None))
        p, adds = w.pieces(), w.lines()
        real = {n: digest(p[n]) for n in p}
        w.append(line("approve", pieces={"early": real["early"]}) + adds[names.index("early")])  # the same add once more, after it
        w.append(line("approve", pieces={"wrong": "0" * 64, "other": real["good"], "empty": "", "short": real["short"][:12],
                                         "word": "yes", "moved": digest({**p["moved"], "id": "good"})}))
        w.append(line("approve", pieces={"good": real["good"]}))
        w.engine().only("good")


def check_approval_of_unknown():
    """Intent 4. Source: own rule. An approval that names an id before it is in the list does not hold when it comes."""
    with World() as w:
        w.add(w.piece("late", agent=None), w.piece("good", agent=None))
        p, (late, good) = w.pieces(), w.lines()
        w.write(good + line("approve", pieces={"late": digest(p["late"]), "never-there": "0" * 64}) + late
                + line("approve", pieces={"good": digest(p["good"])}))
        w.engine()
        # The contract does not say if this is a broken list. Both are safe: good runs, or nothing does and a problem is named.
        until("good ran or a problem is named", lambda: w.nothing_but("good") or "good" in w.passed_checks() or problem(w.status()))
        w.settle("good")
