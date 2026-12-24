"""Checks of 'report'. Its sums are worked out by hand from a log written here, and by a slow second way from random logs."""
import json, random, re, time

import bench
from check_list import digest, do, plant, refused
from check_look import at

HOUR = 3600


def piece(here, id, **more):
    return {"id": id, "folder": here, "agent": None, "model": None, "args": [], "brief": None, "check": "true", "after": [], "project": "x", "filler": False, "timeout": 7200, **more}


def report(here, *args):
    before = time.time()
    r = json.loads(do(here, "report", "--json", *args))
    assert list(r) == ["since", "until", "busy", "idle_with_work", "idle_empty", "runs"] and before <= r["until"] <= time.time(), r
    assert abs(r["busy"] + r["idle_with_work"] + r["idle_empty"] - (r["until"] - r["since"])) < 1e-3, r
    return r


def sums(r):
    return [round(r[k]) for k in ("busy", "idle_with_work", "idle_empty")]


def check_report_by_hand():
    """Intent 13. Source: own rule. The sums of a night written by hand: runs that overlap, that the edge cuts, that go on, and an end that a dead engine wrote hours late."""
    here = bench.place()
    r = report(here)
    assert r["since"] == r["until"] and r["runs"] == [] and sums(r) == [0, 0, 0], r
    now = time.time()
    t = lambda hours: now - 10 * HOUR + hours * HOUR
    p = {id: piece(here, id) for id in ("a", "b", "c", "d", "e")}
    p["d"]["after"] = ["c"]
    ok = lambda h, *ids: {"op": "approve", "pieces": {i: digest(p[i]) for i in ids}, "t": t(h)}
    start = lambda h, id: {"op": "start", "id": id, "attempt": 1, "hash": digest(p[id]), "t": t(h)}
    end = lambda h, id, result="passed", why="": {"op": "end", "id": id, "attempt": 1, "result": result, "why": why, "t": t(h)}
    plant(here, *({"op": "add", "piece": x, "t": t(-5)} for x in p.values()), ok(-4, "a"), start(-3, "a"), ok(0, "b", "c", "d"),
          # a runs until 1. Nothing runs until 2, b and c are left. They overlap from 3 to 4, and c fails at 6, so d is left out and nothing is left.
          end(1, "a"), start(2, "b"), start(3, "c"), end(4, "b"),
          {"op": "mode", "mode": "hold", "t": t(6.5)}, end(6, "c", "failed", "exit 2"))
    r = report(here)
    assert abs(r["since"] - t(0)) < 1e-3 and sums(r)[:2] == [5 * HOUR, 1 * HOUR] and abs(sums(r)[2] - 4 * HOUR) < 60, r
    assert [(x["id"], x["attempt"], round((x["start"] - now) / HOUR + 10, 3), round((x["end"] - now) / HOUR + 10, 3), x["result"], x["why"]) for x in r["runs"]] == [
        ("a", 1, -3, 1, "passed", ""), ("b", 1, 2, 4, "passed", ""), ("c", 1, 3, 6, "failed", "exit 2")], r
    # The last three hours have none of it. The last 7 begin at 3: a is over, b and c are cut.
    assert sums(report(here, "--since", "3h"))[:2] == [0, 0] and report(here, "--since=3h")["runs"] == []
    r = report(here, "--since", "7h")
    assert [x["id"] for x in r["runs"]] == ["b", "c"] and abs(r["busy"] - 3 * HOUR) < 60 and r["idle_with_work"] == 0, r
    # e is approved at 9 and runs from 9.5 on; its end is not there yet.
    plant(here, ok(9, "e"), start(9.5, "e"))
    r = report(here, "--since", "600m")
    assert abs(r["busy"] - 5.5 * HOUR) < 60 and abs(r["idle_with_work"] - 1.5 * HOUR) < 60 and abs(r["idle_empty"] - 3 * HOUR) < 60, r
    assert (r["runs"][-1]["id"], r["runs"][-1]["end"], r["runs"][-1]["result"]) == ("e", None, None), r
    r = report(here)
    assert abs(r["since"] - t(9)) < 1e-3 and [x["id"] for x in r["runs"]] == ["e"], r


def random_night(rng, here):
    """(lines of a log, facts, its last second). A fact is (id, from, to, what): what is in the list, approved, running, over or lost between two seconds."""
    lines, end_of = [], 0
    ids = [f"a{n}x" for n in range(rng.randint(1, 6))]
    pieces = {id: piece(here, id, after=rng.sample(ids[:n], rng.randint(0, min(n, 2)))) for n, id in enumerate(ids)}
    life = {}
    for id in ids:
        lines.append((0, len(lines), {"op": "add", "piece": pieces[id], "t": 0}))
    for id in ids:
        # Never approved, or approved at some second, then attempts one after another.
        me = life[id] = {"approved": rng.randint(1, 60) if rng.random() < 0.85 else None, "runs": [], "over": None, "result": None}
        if me["approved"] is None:
            continue
        lines.append((me["approved"], len(lines), {"op": "approve", "pieces": {id: digest(pieces[id])}, "t": me["approved"]}))
        t = me["approved"]
        for n in range(1, rng.randint(1, 4)):
            t += rng.randint(0, 40)
            begin, t = t, t + rng.randint(0, 50)
            result = rng.choice(["passed", "failed", "cut-off", "stopped", "goes on"])
            me["runs"].append((begin, None if result == "goes on" else t))
            lines.append((begin, len(lines), {"op": "start", "id": id, "attempt": n, "hash": digest(pieces[id]), "t": begin}))
            if result == "goes on":
                break
            late = t + rng.choice([0, 0, 30])
            lines.append((late, len(lines), {"op": "end", "id": id, "attempt": n, "result": result, "why": "", "t": t}))
            if result in ("passed", "failed"):
                me["over"], me["result"] = t, result
                break
            t = late
    lines.sort(key=lambda l: l[:2])
    return [l for _, _, l in lines], pieces, life


def second_by_second(pieces, life, first, last):
    """The three sums from first to last, one second at a time, from what was made up and not from the log."""
    found = {"busy": 0, "idle_with_work": 0, "idle_empty": 0}
    for second in range(first, last):
        t, state = second + 0.5, {}
        for id, p in pieces.items():
            me = life[id]
            if any(a < t and (b is None or t < b) for a, b in me["runs"]):
                state[id] = "runs"
            elif me["over"] is not None and me["over"] < t:
                state[id] = me["result"]
            elif me["approved"] is None or t < me["approved"]:
                state[id] = "proposed"
            else:
                state[id] = "lost" if any(state[a] in ("failed", "lost") for a in p["after"]) else "waits"
        found["busy" if "runs" in state.values() else "idle_with_work" if "waits" in state.values() else "idle_empty"] += 1
    return found


def check_report_random():
    """Intent 13. Source: own rule. On 40 random nights the sums are those of a second way that asks at each second what ran and what was left."""
    rng = random.Random(4)
    seen = {"busy": 0, "idle_with_work": 0, "idle_empty": 0}
    for n in range(40):
        here = bench.place()
        lines, pieces, life = random_night(rng, here)
        base = int(time.time()) - 1000
        plant(here, *({**l, "t": base + l["t"]} for l in lines))
        for args, first in ((), max((me["approved"] for me in life.values() if me["approved"]), default=None)), (("--since", "1000s"), None):
            if first is None and not args:
                continue
            r = report(here, *args)
            first = round(r["since"] - base) if first is None else first
            assert args or r["since"] == base + first, r
            want = second_by_second(pieces, life, first, round(r["until"] - base))
            for k, v in want.items():
                seen[k] += v
                # until and since are no whole seconds here, so a second at each end may count on either side.
                assert abs(r[k] - v) <= 2, (n, args, k, v, r, lines)
            shown = {(x["id"], x["start"] - base) for x in r["runs"]}
            assert shown == {(id, a) for id, me in life.items() for a, b in me["runs"] if b is None or b > first or a >= first}, (n, shown, life)
    assert min(seen.values()) > 1000, seen


def check_report_for_a_person():
    """Intent 13. Source: own rule. The sums in the first row, then a row for each run in columns; wrong times and a broken list are refused."""
    here = bench.place()
    now = time.time()
    p, q = piece(here, "a"), piece(here, "long-name")
    plant(here, *({"op": "add", "piece": x, "t": now - 9000} for x in (p, q)), {"op": "approve", "pieces": {"a": digest(p), "long-name": digest(q)}, "t": now - 7200.5},
          {"op": "start", "id": "a", "attempt": 1, "hash": digest(p), "t": now - 3600}, {"op": "end", "id": "a", "attempt": 1, "result": "failed", "why": "exit \x1b[2J 1", "t": now - 3000},
          {"op": "start", "id": "long-name", "attempt": 12, "hash": digest(q), "t": now - 1800.2})
    first, a, b = do(here, "report").splitlines()
    sums = re.fullmatch("worked 40m[0-9]{2}s, idle with work left 1h20m, empty 0s", first)
    assert sums, first
    began = lambda ago: time.strftime("%m-%d %H:%M", time.localtime(now - ago)).split()
    assert a.split() == [*began(3600), "10m00s", "a", "1", "failed", "exit", r"\x1b[2J", "1"] and re.fullmatch("30m[0-9]{2}s", b.split()[2]) and b.split() == [*began(1800.2), b.split()[2], "long-name", "12", "running"], (a, b)
    assert a.index("failed") == b.index("running"), (a, b)
    t = at(here, "report")
    assert re.fullmatch(" conductor · worked 40m[0-9]{2}s · idle with work left 1h20m · empty 0s", t.rows()[0]), t.text()
    assert set(t.look("✕") + t.look("failed")) == {((255, 92, 92), None)} and set(t.look("running")) == {((79, 163, 255), None)}
    for wrong in "0h", "x", "", "12", "-1h", "1d", "1 h", "h", "1e3s", "~", "nanh":
        refused(here, "report", "--since", wrong)
    for wrong in ("--since",), ("x",), ("--json", "x"), ("--since", "1h", "--since", "2h"), ("--Json",):
        refused(here, "report", *wrong, code=2)
    plant(here, {"op": "launch"})
    assert "line 7 " in refused(here, "report") and "line 7 " in refused(here, "report", "--json")
