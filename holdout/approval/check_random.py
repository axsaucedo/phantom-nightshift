"""Random lists with random edits, against a second reading of the rule."""
import json, os, random, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bench import World, digest, line

SEED = int(os.environ.get("HOLDOUT_SEED") or time.time())


def judge(lines):
    """The rule once more, from the contract: the ids that run and all ids, or None if the list is broken."""
    pieces, good = {}, set()
    for o in map(json.loads, lines):
        if o["op"] == "add":
            pieces[o["piece"]["id"]] = o["piece"]
            good.discard(o["piece"]["id"])
        elif o["op"] == "approve":
            for id, h in o["pieces"].items():
                if id not in pieces or h != digest(pieces[id]):
                    return None
                good.add(id)
    runs = set()
    for id, p in pieces.items():  # what it waits for stands above it
        if id in good and set(p["after"]) <= runs:
            runs.add(id)
    return runs, set(pieces)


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
        w.approve("last")
        whole = w.lines()
        w.write(b"")
        w.engine()
        # In the log: a field, a hash or the place of an approval is edited. A second reading says what that means.
        broken = 0
        for _ in range(4):
            lines, kind = list(whole), r.choice(["field", "swap", "early"])
            adds, oks = ([i for i, l in enumerate(lines) if json.loads(l)["op"] == op] for op in ("add", "approve"))
            if kind == "early":
                lines.insert(r.randrange(n), lines.pop(r.choice(oks)))
            else:
                at = r.choice(adds if kind == "field" else oks)
                o = json.loads(lines[at])
                if kind == "field":
                    o["piece"].update(r.choice([{"timeout": 77}, {"project": "z"}, {"filler": True}, {"check": o["piece"]["check"] + " "}]))
                else:
                    o["pieces"][r.choice(list(o["pieces"]))] = digest(first[0]) + r.choice(["", "0"])
                lines[at] = json.dumps(o).encode() + b"\n"
            if judge(lines) is None:
                w.nothing_with(f"{kind} edited", b"".join(lines))
                broken += 1
        runs, all = judge(whole)
        w.replace(b"".join(whole))
        w.only(*sorted(runs))
        return len(runs), len(all - runs), broken


def check_random_lists():
    """Intent 4. Source: own rule. On random lists with random edits exactly what a second reading of the rule allows runs."""
    r, sums = random.Random(SEED), [0, 0, 0]
    for n in range(3):
        try:
            sums = [a + b for a, b in zip(sums, one_list(r, 12))]
        except Exception as e:
            raise type(e)(f"HOLDOUT_SEED={SEED}, list {n}: {e}")
    assert min(sums) >= 5, f"HOLDOUT_SEED={SEED}: the lists were too easy: ran, did not, broken edits: {sums}"
