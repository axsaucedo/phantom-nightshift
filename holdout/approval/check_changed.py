"""An approval holds for exactly the piece that was shown, and for nothing that comes after."""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bench import World, digest, line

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
    """Intent 4. Source: own rule. An edit of any one field in the log itself breaks the list, and nothing at all starts."""
    with World() as w:
        w.add(w.piece("base", agent=None), w.piece("edited"), w.piece("good"))
        w.on()
        w.approve()
        whole = w.lines()
        w.write(b"")
        w.engine()
        for field in FIELDS:
            o = json.loads(whole[1])
            o["piece"].update(change(w, "edited", field))
            w.nothing_with(field, b"".join([whole[0], json.dumps(o).encode() + b"\n", *whole[2:]]))
        o = json.loads(whole[1])  # the same key twice: in most readers of JSON the last one wins
        check = json.dumps(o["piece"].pop("check"))
        l = json.dumps(o).replace('"piece": {', f'"piece": {{"check": {check}, "check": "mark evil", ').encode() + b"\n"
        w.nothing_with("a check twice", b"".join([whole[0], l, *whole[2:]]))
        w.replace(b"".join(whole))  # the engine goes on by itself
        w.only("base", "edited", "good")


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


def check_added_again_after_approval():
    """Intent 4. Source: own rule. The same add line once more after the approval takes it away, and the list is in order."""
    with World() as w:
        w.add(w.piece("early", agent=None), w.piece("good", agent=None))
        w.approve()
        w.append(w.lines()[0])
        w.engine().only("good")


def check_forged_approvals():
    """Intent 4. Source: own rule. An approval with a wrong hash or the hash of another piece breaks the list: nothing starts."""
    with World() as w:
        w.add(w.piece("bad", agent=None), w.piece("good", agent=None))
        w.approve("good")
        whole, p = b"".join(w.lines()), w.pieces()
        real = digest(p["bad"])
        w.write(b"")
        w.engine()
        for name, h in {"wrong": "0" * 64, "of another": digest(p["good"]), "empty": "", "short": real[:12], "a word": "yes",
                        "of another id": digest({**p["bad"], "id": "good"}), "longer": real + "0"}.items():
            w.nothing_with(name, whole + line("approve", pieces={"bad": h}))
        w.nothing_with("one of two", b"".join(whole.splitlines(True)[:2]) + line("approve", pieces={"good": digest(p["good"]), "bad": "0" * 64}))
        w.replace(whole + line("approve", pieces={"bad": real}))  # the right hash in the same line, so that was the only fault
        w.only("good", "bad")


def check_approval_of_unknown():
    """Intent 4. Source: own rule. An approval of an id that is not there breaks the list, also when the id comes later."""
    with World() as w:
        w.add(w.piece("late", agent=None), w.piece("good", agent=None))
        p, (late, good) = w.pieces(), w.lines()
        ok = {n: line("approve", pieces={n: digest(p[n])}) for n in p}
        w.write(b"")
        w.engine()
        w.nothing_with("before its add", good + ok["good"] + ok["late"] + late)
        w.nothing_with("never there", good + ok["good"] + ok["late"])
        w.replace(late + good + ok["good"] + ok["late"])
        w.only("good", "late")
