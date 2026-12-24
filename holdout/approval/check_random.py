"""Random lists with random edits, against a second reading of the rule."""
import json, os, random, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bench import World, digest, line

SEED = int(os.environ.get("HOLDOUT_SEED") or time.time())


def judge(lines):
    """The rule once more, from the contract. Gives what must run, what may run, and all ids.

    An approval counts after the last add of its id and with exactly its hash. If one with another hash comes after a
    good one, the contract does not say which counts: such a piece may run but need not.
    """
    pieces, good, spoilt = {}, set(), set()
    for o in map(json.loads, lines):
        if o["op"] == "add":
            id = o["piece"]["id"]
            pieces[id] = o["piece"]
            good.discard(id)
            spoilt.discard(id)
        elif o["op"] == "approve":
            for id, h in o["pieces"].items():
                if h == digest(pieces[id]):
                    good.add(id)
                    spoilt.discard(id)
                else:
                    spoilt.add(id)
    must, may = set(), set()
    for id, p in pieces.items():  # what it waits for stands above it
        if id in good and set(p["after"]) <= may:
            may.add(id)
        if id in good - spoilt and set(p["after"]) <= must:
            must.add(id)
    return must, may, set(pieces)


def one_list(r, n):
    with World() as w:
        names = [f"{r.choice(['build', 'test', 'fix'])}-{i}" for i in range(n)]
        first = [w.piece(names[i], agent=r.choice([None, None, "claude", "codex"]),
                         after=r.sample(names[:i], min(i, r.choice([0, 0, 0, 1, 2])))) for i in range(n)]
        w.add(*first)
        w.on()
        w.approve(*r.sample(names, n * 2 // 3))
        # By the commands: some come again, changed or not, and some of these are approved once more.
        again = [first[i] if r.random() < 0.4 else {**first[i], "timeout": r.randint(61, 99)} for i in sorted(r.sample(range(n), n // 4))]
        w.add(*again)
        w.approve(*(p["id"] for p in again[::2]))
        w.add(w.piece("last", agent=None))  # it stands after all the others and always runs
        # In the log: fields are edited, approvals move, are doubled, lose a hash or get the one of another piece.
        lines = w.lines()
        for _ in range(r.randint(1, 5)):
            at = r.randrange(n, len(lines))  # an approval before the add of its id is another check's business
            if r.random() < 0.4:
                at = r.randrange(n)
            o = json.loads(lines[at])
            if o["op"] == "add":
                o["piece"].update(r.choice([{"timeout": 77}, {"project": "z"}, {"filler": True}, {"check": o["piece"]["check"] + " "}]))
            elif o["op"] == "approve":
                kind, id = r.choice(["swap", "drop", "double", "end"]), r.choice([*o["pieces"], names[0]])
                if kind == "swap":
                    o["pieces"][id] = digest(first[0])
                elif kind == "drop":
                    o["pieces"].pop(id, None)
                elif kind == "double":
                    lines.append(lines[at])
                else:
                    lines.append(lines.pop(at))
                    continue
            lines[at] = json.dumps(o).encode() + b"\n"
        lines.append(line("approve", pieces={"last": digest(w.pieces()["last"])}))
        must, may, all = judge([l for l in lines if json.loads(l)["op"] in ("add", "approve")])
        if "last" not in must:  # its own add was edited; approve it as it now stands
            now = [json.loads(l)["piece"] for l in lines if json.loads(l)["op"] == "add"]
            lines[-1] = line("approve", pieces={"last": digest([p for p in now if p["id"] == "last"][-1])})
            must, may, all = judge([l for l in lines if json.loads(l)["op"] in ("add", "approve")])
        w.write(b"".join(lines))
        w.engine().only(*sorted(must), may=may)
        return len(must), len(all - may)


def check_random_lists():
    """Intent 4. Source: own rule. On random lists with random edits exactly what a second reading of the rule allows runs."""
    r, ran, stayed = random.Random(SEED), 0, 0
    for n in range(4):
        try:
            a, b = one_list(r, 12)
        except Exception as e:
            raise type(e)(f"HOLDOUT_SEED={SEED}, list {n}: {e}")
        ran, stayed = ran + a, stayed + b
    assert stayed >= 6 and ran >= 6, f"HOLDOUT_SEED={SEED}: the lists were too easy, {ran} ran and {stayed} did not"
