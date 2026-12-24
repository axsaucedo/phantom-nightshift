"""Checks of rules.py. It is the one part that is called and not driven from outside: make can judge it only on many lists, and only without a clock.

The lists go through log.apply line by line, as the engine writes them, so replay is under test here as well.
"""
import collections, random, sys

import bench
from make_reference import make

sys.path.insert(0, bench.TESTS + "/..")
from conductor import log, pieces, rules

QUIET = {"problem": "", "asking": {}, "checking": []}


def piece(id, after=(), folder=None, project=None, agent=False, filler=False):
    return {"id": id, "folder": folder or "/" + id, "project": project or id, "check": "true", "after": list(after), "filler": filler, "timeout": 60, "args": [],
            "agent": "claude" if agent else None, "model": "m-1" if agent else None, "brief": "do it" if agent else None}


class List:
    """The lines that an engine would write, with a clock of its own."""
    def __init__(self, items, approved=None, **settings):
        self.state, self.now, self.last = log.empty(), 1e9, collections.Counter()
        for p in items:
            self.line("add", piece=p)
        self.line("set", settings={"agents": "on", **settings})
        for p in items:
            if approved is None or p["id"] in approved:
                self.line("approve", pieces={p["id"]: pieces.digest(p)})

    def line(self, op, **fields):
        log.apply(self.state, {"t": self.now, "op": op, **fields})

    def start(self, id):
        self.last[id] += 1
        self.line("start", id=id, attempt=self.last[id], hash=self.state["pieces"][id]["hash"])

    def end(self, id, result, why=""):
        self.line("end", id=id, attempt=self.last[id], result=result, why=why)

    def look(self, **facts):
        return rules.look(self.state, {**QUIET, **facts}, self.now)


def random_list(r):
    many = r.randint(3, 20)
    names = [f"j{i}" for i in range(many)]
    r.shuffle(names)
    return [(x, sorted(r.sample(names[:i], min(i, r.choice((0, 0, 1, 1, 2, 3))))), int(r.random() < 0.2)) for i, x in enumerate(names)]


def simulate(jobs, n, r):
    """Works through the list as an engine would, with ends in a random order."""
    status = {x: s for x, _, s in jobs}
    # Pieces with an agent take other paths through the rules, and with one try they must do the same.
    l = List([piece(x, after, agent=r.random() < 0.5) for x, after, _ in jobs], all=n, tries=1, starts=1000)
    ran, running, most = [], [], 0
    while True:
        start, seen = l.look()
        for x in start:
            l.start(x)
        ran += start
        running += start
        most = max(most, len(running))
        if not running:
            break
        x = running.pop(r.randrange(len(running)))
        l.end(x, "failed" if status[x] else "passed")
    by = lambda state: {x for x in seen if seen[x][0] == state}
    assert by("passed") | by("failed") | by("left-out") == set(status), seen
    assert by("passed") | by("failed") == set(ran) and len(ran) == len(set(ran)), (ran, seen)
    return {"ran": ran, "failed": by("failed"), "left_out": by("left-out"), "most": most}


def check_same_as_make():
    """Intent 2. Source: make. 60 random lists: the same pieces run, fail and are left out, never more than N at once, and with N = 1 in the same order."""
    r, left, many = random.Random(1), 0, 0
    for i in range(60):
        jobs, n = random_list(r), (1, 1, 2, 3)[i % 4]
        ours, theirs = simulate(jobs, n, r), make(jobs, n)
        for key in ("failed", "left_out"):
            assert ours[key] == theirs[key], (key, n, jobs, ours, theirs)
        assert sorted(ours["ran"]) == sorted(theirs["ran"]) and ours["most"] <= n and theirs["most"] <= n, (n, jobs, ours, theirs)
        if n == 1:
            assert ours["ran"] == theirs["ran"], (jobs, ours, theirs)
        left += len(ours["left_out"])
        many += ours["most"] == n > 1
    # Lists in which nothing is lost or nothing runs beside another would prove little.
    assert left > 50 and many > 20, (left, many)


class Model:
    """What docs/contract.md says about starting, written a second time from its words, with bookkeeping of its own."""
    def __init__(self, items, approved, settings):
        self.items, self.approved, self.set = {p["id"]: p for p in items}, set(approved), settings
        self.mode, self.pause, self.problem, self.starts = "go", 0, "", []
        self.running, self.asking, self.over, self.count = set(), set(), {}, collections.Counter()

    def may(self, id, now):
        p, others = self.items[id], [self.items[x] for x in self.running]
        room = True
        for group, limit in ((others, self.set["all"]), ([o for o in others if o["project"] == p["project"]], self.set["project"])):
            counted = [o for o in group if o["id"] not in self.asking]
            room = room and len(counted) + 1 <= limit and len(group) + 1 <= limit + 1
        return (id in self.approved and id not in self.running and id not in self.over and room
                and self.mode == "go" and now >= self.pause and not self.problem
                and all(self.over.get(a) == "passed" for a in p["after"])
                and all(o["folder"] != p["folder"] for o in others)
                and (not p["agent"] or self.set["agents"] == "on" and sum(t > now - 86400 for t in self.starts) < self.set["starts"]))

    def expected(self, now):
        """The order of the list, a filler only when nothing else may start. It takes the starts into its books."""
        found = []
        while True:
            may = [x for x in self.items if self.may(x, now)]
            if not may:
                return found
            x = next((x for x in may if not self.items[x]["filler"]), may[0])
            found.append(x)
            self.running.add(x)
            if self.items[x]["agent"]:
                self.starts.append(now)

    def end(self, id, result):
        self.running.discard(id)
        self.asking.discard(id)
        self.count[id, result] += 1
        tries = self.set["tries"] if self.items[id]["agent"] else 1
        if result == "passed":
            self.over[id] = "passed"
        elif self.count[id, "failed"] >= tries or self.count[id, "cut-off"] == 4 or self.count[id, "limit"] == 7:
            self.over[id] = "failed"

    def lost(self, id):
        return any(self.over.get(a) == "failed" or a in self.approved and a not in self.over and a not in self.running and self.lost(a) for a in self.items[id]["after"])

    def state(self, id):
        if id in self.running:
            return "asking" if id in self.asking else "running"
        return self.over.get(id) or ("proposed" if id not in self.approved else "left-out" if self.lost(id) else "waiting")


def check_what_may_start():
    """Intent 3. Source: own rule. 3000 random lists: at each step exactly what the contract lets start, in its order, and nothing forgotten; states agree and every wait has a reason."""
    r, seen_kinds = random.Random(2), collections.Counter()
    for _ in range(3000):
        jobs = random_list(r)
        items = [piece(x, after, folder=f"/f{r.randrange(8)}", project=f"q{r.randrange(3)}", agent=r.random() < 0.6, filler=r.random() < 0.25) for x, after, _ in jobs]
        approved = [p["id"] for p in items if r.random() < 0.9]
        settings = {"all": r.randint(0, 5), "project": r.randint(0, 3), "tries": r.randint(1, 3), "starts": r.choice((0, 2, 5, 40)), "agents": r.choice(("on", "on", "on", "off"))}
        l, m = List(items, approved, **settings), Model(items, approved, settings)
        for _ in range(30):
            start, seen = l.look(problem=m.problem, asking=dict.fromkeys(m.asking, "which?"))
            states = {x: m.state(x) for x in m.items}
            assert {x: s for x, (s, _) in seen.items()} == states, (seen, states)
            for x, (state, why) in seen.items():
                assert bool(why) == (state not in ("running", "passed")), (x, state, why)
            expected = m.expected(l.now)
            assert start == expected, (start, expected, seen, settings)
            assert all((seen[x][1] == "next") == (x in start) for x in seen), seen
            for x in start:
                l.start(x)
                seen_kinds["filler" if m.items[x]["filler"] else "start"] += 1
            seen_kinds["one above"] += len(m.running) > settings["all"]
            l.now += r.choice((1, 60, 3600, 40000))
            what = r.random()
            if what < 0.55 and m.running:
                x = r.choice(sorted(m.running))
                result = r.choice(["passed"] * 6 + ["failed", "failed", "cut-off", "cut-off", "stopped"] + ["limit"] * 2 * bool(m.items[x]["agent"]))
                l.end(x, result, "it ended")
                m.end(x, result)
                seen_kinds[result] += 1
            elif what < 0.8 and m.running:
                m.asking ^= {r.choice(sorted(m.running))}
            elif what < 0.85:
                m.mode = r.choice(("go", "go", "hold", "stop"))
                l.line("mode", mode=m.mode)
            elif what < 0.88:
                until = l.now + r.choice((600, 3600, 100000))
                l.line("pause", until=until)
                m.pause = max(m.pause, until)
            elif what < 0.93:
                m.problem = r.choice(("", "ph does not answer"))
    # Each kind must have come up, or the agreement says nothing about it.
    assert all(seen_kinds[k] > 100 for k in ("filler", "start", "one above", "limit", "cut-off", "stopped", "failed")), seen_kinds


def check_ends_that_do_not_count():
    """Intent 6. Source: own rule. Three cut-offs, six times the plan's limit and any number of stops start again; one more of the first two fails. Tries raised later bring nothing back."""
    for result, times in (("cut-off", 3), ("limit", 6), ("stopped", 20), ("failed", 1)):
        l = List([piece("a", agent=True), piece("b", ["a"])], starts=1000)
        for _ in range(times):
            assert l.look()[0] == ["a"], (result, l.look())
            l.start("a")
            l.end("a", result, "so it was")
        start, _ = l.look()
        assert start == ["a"], (result, start)
        l.start("a")
        l.end("a", result, "so it was")
        start, seen = l.look()
        if result == "stopped":
            assert start == ["a"]
            continue
        assert (start, seen["a"], seen["b"][0]) == ([], ("failed", "so it was"), "left-out"), (result, seen)
        l.line("set", settings={"tries": 9})
        assert l.look()[0] == [] and l.look()[1]["a"][0] == "failed"


def check_reasons():
    """Intent 9. Source: own rule. Each reason to wait is named: what it waits for, agents off, the mode, the pause, the folder, each limit, and a problem."""
    items = [piece("a", folder="/x", project="p", agent=True), piece("b", folder="/x"), piece("c", project="p"), piece("d", ["a"]), piece("e", ["n"]), piece("g", agent=True)]
    items.insert(4, piece("n"))
    def why(id, *lines, running=("a",), facts={}, **settings):
        l = List(items, [p["id"] for p in items if p["id"] != "n"], **settings)
        for x in running:
            l.start(x)
        for op, fields in lines:
            l.line(op, **fields)
        return l.look(**facts)[1][id][1]
    assert "a" in why("b").split() and "folder" in why("b")
    assert "project=1" in why("c") and "all=1" in why("c", all=1)
    assert why("d") == "waits for a" and "n (not approved)" in why("e") and why("n") == "not approved"
    assert "starts=1 " in why("g", starts=1) and "agents are off" in why("g", ("set", {"settings": {"agents": "off"}}))
    assert "hold" in why("c", ("mode", {"mode": "hold"})) and "stop" in why("c", ("mode", {"mode": "stop"}))
    assert "paused for 60 min" in why("c", ("pause", {"until": 1e9 + 3600})) and why("g", ("pause", {"until": 1e9})) == "next"
    assert why("c", facts={"problem": "ph does not answer"}) == "ph does not answer"
    assert why("a", facts={"asking": {"a": "which colour?"}}) == "which colour?" and why("g") == "next"
