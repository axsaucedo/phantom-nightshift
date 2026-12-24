"""Looking back at the night: the sums, the runs, and the hours in which nothing ran.

Most logs here are written by hand with chosen times, so that the check knows the answer to the second. The last stretch of a
report ends now, so it is worked out with the report's own until, after a look that this is the time of the call.
"""
import os, random, re, signal, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rig import *

M, H = 60, 3600


def ask(w, *args):
    """The report as JSON, made now."""
    a = time.time()
    r = json.loads(w.command("report", "--json", *args).stdout)
    right(judge_shape(r, REPORT, "the report"))
    assert a - 1 <= r["until"] <= time.time() + 1, f"until is {r['until']} and not the time of the call"
    return r


def compare(w, spans, runs, *args, ago=None, since=None):
    """spans: (from, to, kind) over the whole time, the last one open. runs: (id, attempt, start, end, result)."""
    r = ask(w, *args)
    since = since or r["until"] - ago
    assert abs(r["since"] - since) <= 1, f"since is {r['since']} and not {since}"
    total = dict(busy=0, idle_with_work=0, idle_empty=0)
    for a, b, kind in spans:
        total[kind] += max(0, min(b or r["until"], r["until"]) - max(a, r["since"]))
    want = [x for x in runs if x[3] is None or x[3] > r["since"]]  # one that goes across the cut keeps its real start
    right(judge_report(r, dict(total, runs=want), slack=2), f"report {' '.join(args)}")
    return r


def hand_made(w, now):
    """A night of ten hours. Gives its spans and runs."""
    p, t = Past(w), now - 10 * H
    p.put(t - 9, "set", settings={"agents": "on"})
    for i, more in (("a", {}), ("b", {}), ("c", dict(agent="claude", model="m-1", brief="c work")), ("d", dict(after=["b"])), ("e", {}), ("f", {})):
        p.add(t - 5, i, **more)
    p.approve(t, "a", "b", "c", "d")
    runs = [("a", 1, t + 10 * M, t + 70 * M, "passed"),        # ten minutes with work and nothing running
            ("b", 1, t + 40 * M, t + 100 * M, "failed"),       # beside a, and it takes d with it
            ("c", 1, t + 100 * M, t + 160 * M, "failed"),      # one try is left, so work is left
            ("c", 2, t + 5 * H, t + 6 * H, "cut-off"),         # the engine was dead in between
            ("c", 3, t + 6 * H + 1 * M, t + 7 * H, "passed"),  # then only d, which is left out: nothing is left
            ("e", 1, t + 8 * H, t + 9 * H, "passed")]          # approved as it starts; then f waits on hold
    for i, n, s, e, res in runs[:5]:
        p.start(s, i, n)
        p.end(e, i, n, res, "" if res == "passed" else f"{i} saw 4 and not 3")
    p.approve(t + 8 * H, "e")
    p.start(t + 8 * H, "e")
    p.end(t + 9 * H, "e")
    p.put(t + 9 * H + 10 * M, "mode", mode="hold")
    p.approve(t + 9 * H + 30 * M, "f")
    p.write()
    spans = [(0, 10 * M, "idle_with_work"), (10 * M, 160 * M, "busy"), (160 * M, 5 * H, "idle_with_work"), (5 * H, 6 * H, "busy"),
             (6 * H, 6 * H + M, "idle_with_work"), (6 * H + M, 7 * H, "busy"), (7 * H, 8 * H, "idle_empty"), (8 * H, 9 * H, "busy"),
             (9 * H, 9 * H + 30 * M, "idle_empty")]
    return [(t + a, t + b, k) for a, b, k in spans] + [(t + 9 * H + 30 * M, None, "idle_with_work")], runs


def check_sums_of_a_known_night():
    """Intent 13. Source: own rule. Tries, a run beside another, a dead engine, left out work and hold: every second counts right."""
    with World() as w:
        now = time.time()
        spans, runs = hand_made(w, now)
        r = compare(w, spans, runs, "--since", "599m", ago=599 * M)
        whys = {(x["id"], x["attempt"]): x["why"] for x in r["runs"]}
        assert "saw 4 and not 3" in whys["b", 1] and whys["a", 1] == "", f"the whys are {whys}"


def check_since_cuts():
    """Intent 13. Source: own rule. --since cuts a run that goes across it, leaves out what ended before, and takes h, m and s."""
    with World() as w:
        now = time.time()
        spans, runs = hand_made(w, now)
        for since, seconds in (("9h", 9 * H), ("510m", 510 * M), ("8h", 8 * H), ("16200s", 16200), ("90m", 90 * M), ("20m", 20 * M)):
            compare(w, spans, runs, "--since", since, ago=seconds)
        compare(w, spans, runs, "--since=90m", ago=90 * M)


def check_since_the_last_approval():
    """Intent 13. Source: own rule. Without --since the report begins at the last approval, also when a run goes across it."""
    with World() as w:
        p, t = Past(w), time.time() - 5 * H
        for i in ("a", "b", "c"):
            p.add(t - 9, i)
        p.approve(t, "a", "b")
        p.start(t + M, "a")
        p.end(t + 30 * M, "a")
        p.start(t + H, "b")
        p.approve(t + 2 * H, "c")
        p.end(t + 3 * H, "b")
        p.start(t + 4 * H, "c")
        p.end(t + 4.5 * H, "c")
        p.write()
        compare(w, [(t + H, t + 3 * H, "busy"), (t + 3 * H, t + 4 * H, "idle_with_work"), (t + 4 * H, t + 4.5 * H, "busy"), (t + 4.5 * H, None, "idle_empty")],
                [("a", 1, t + M, t + 30 * M, "passed"), ("b", 1, t + H, t + 3 * H, "passed"), ("c", 1, t + 4 * H, t + 4.5 * H, "passed")], since=t + 2 * H)


def check_random_nights():
    """Intent 13. Source: own rule. Nights made of random stretches of each kind, so that the sums are known before the log is."""
    for seed in range(4):
        rnd = random.Random(seed)
        with World() as w:
            now = time.time()
            p, t, spans, runs, n = Past(w), now - 11 * H, [], [], 0
            begin = t
            while t < now - 40 * M:
                kind, long = rnd.choice(["busy", "idle_with_work", "idle_empty"]), rnd.uniform(M, 40 * M)
                spans.append((t, t + long, kind))
                if kind != "idle_empty":
                    ids = [f"n{n}-{k}" for k in range(rnd.choice([1, 1, 2, 3]) if kind == "busy" else 1)]
                    for i in ids:
                        p.add(t, i)
                        p.approve(t, i)
                    if kind == "busy":  # the first one runs all the time, the others within it
                        for k, i in enumerate(ids):
                            a, b = (t, t + long) if k == 0 else sorted(rnd.uniform(t, t + long) for _ in range(2))
                            res = rnd.choice(["passed", "failed"])
                            p.start(a, i)
                            p.end(b, i, result=res, why="" if res == "passed" else "no")
                            runs.append((i, 1, a, b, res))
                    else:  # it goes away without a run
                        p.put(t + long, "rm", id=ids[0])
                t, n = t + long, n + 1
            spans.append((t, None, "idle_empty"))
            p.write()
            try:
                for m in (int((now - begin) / M) - 1, rnd.randrange(60, 600), rnd.randrange(5, 60)):
                    compare(w, spans, runs, "--since", f"{m}m", ago=m * M)
            except AssertionError as e:
                raise AssertionError(f"seed {seed}: {e}")


def check_report_of_nothing():
    """Intent 13. Source: own rule. No list, an empty one and one without an approval give a report without runs and an exit 0."""
    with World() as w:
        for fill in (lambda: None, lambda: w.write(b""), lambda: w.add(w.piece("prop", agent=None))):
            fill()
            for args in ((), ("--since", "1h")):
                r = ask(w, *args)
                right(judge_report(r, dict(busy=0, idle_with_work=0, idle_empty=r["until"] - r["since"], runs=[])), str(args))
                assert args or r["since"] == r["until"], f"without an approval since is {r['since']} and until {r['until']}"
                assert not args or abs(r["until"] - r["since"] - H) < 1, f"--since 1h goes back {r['until'] - r['since']} s"
                assert w.command("report", *args).stdout.strip(), "it prints nothing for a person"


def check_since_that_is_no_time():
    """Intent 13. Source: exit status. --since without a value is a wrong use (2), with a value that is no time a failure (1)."""
    with World() as w:
        w.add(w.piece("one", agent=None))
        for args, code in ((("--since",), 2), (("--since", "soon"), 1), (("--since", "0h"), 1), (("--since", "1d"), 1), (("--since", "90"), 1), (("--sinse", "1h"), 2), (("more",), 2)):
            r = w.command("report", *args, ok=False)
            assert r.returncode == code, f"report {' '.join(args)} ends with {r.returncode} and not {code}"
            assert r.stderr.strip() and len(r.stderr.strip().split("\n")) == 1 and "Traceback" not in r.stderr, f"it says {r.stderr!r}"


def check_report_refuses_a_broken_list():
    """Intent 13. Source: exit status. With a broken line anywhere report prints no sums, names the line and exits with 1."""
    with World() as w:
        hand_made(w, time.time())
        lines = w.lines()
        for at in (len(lines), 7):
            w.write(b"".join(lines[:at]) + b"no JSON\n" + b"".join(lines[at:]))
            for args in ((), ("--json",), ("--since", "9h"), ("--since", "9h", "--json")):
                r = w.command("report", *args, ok=False)
                assert (r.returncode, r.stdout) == (1, ""), f"report {' '.join(args)} on a broken list ends with {r.returncode} and prints {r.stdout[:200]!r}"
                assert re.search(rf"\bline {at + 1}\b", r.stderr) and len(r.stderr.strip().split("\n")) == 1, f"line {at + 1} is broken, and it says {r.stderr!r}"
        w.write(b"".join(lines))
        ask(w)


def check_real_night_in_the_report():
    """Intent 13. Source: processes. The runs of a real night span the marks that the stand-ins left; a dead engine is idle time."""
    with World() as w:
        w.add(w.piece("good", check="mark good"), w.piece("bad", agent=None, check="mark bad; exit 1"), w.piece("late", agent=None),
              w.piece("goes"))
        behave(w, "good")
        behave(w, "goes")
        began = time.time()
        w.approve("good", "bad")
        w.on()
        w.engine()
        reach(w, {"good": "running", "bad": "failed"})
        time.sleep(3)
        let(w, "good")
        reach(w, {"good": "passed"})
        os.killpg(w.proc.pid, signal.SIGKILL)
        w.proc.wait()
        dead = time.time()
        w.approve("late")
        time.sleep(5)
        w.engine()
        back = time.time()
        reach(w, {"late": "passed"})
        w.approve("goes")
        reach(w, {"goes": "running"})
        r = ask(w, "--since", f"{int(time.time() - began) + 1}s")
        seen = {}
        for name in os.listdir(bench.ROOT + "/ran"):
            path = f"{bench.ROOT}/ran/{name}"
            words = open(path).read().split("\0")
            if name not in w.old:
                id = words[2] if words[0] == "mark" else words[-2].split()[0]
                seen.setdefault(id, []).append(os.stat(path).st_mtime)
        runs = {x["id"]: x for x in r["runs"]}
        assert sorted(x["id"] for x in r["runs"]) == ["bad", "goes", "good", "late"], f"the runs are {[x['id'] for x in r['runs']]}"
        assert {i: x["result"] for i, x in runs.items()} == dict(good="passed", bad="failed", late="passed", goes=None), f"the results are {runs}"
        assert runs["goes"]["end"] is None, "a run that goes on has an end"
        for id, marks in seen.items():
            x = runs[id]
            assert x["start"] <= min(marks) + 0.1 and (x["end"] is None or x["end"] >= max(marks) - 0.1), f"{id} left marks at {marks} and the report has {x}"
        assert len(seen["good"]) == 2 and runs["good"]["end"] - runs["good"]["start"] >= 3, f"good worked for 3 s, the report has {runs['good']}"
        assert runs["good"]["end"] <= dead and runs["late"]["start"] >= back, "a run reaches into the time without an engine"
        edges = sorted((x["start"], x["end"] or r["until"]) for x in r["runs"])
        busy, at = 0, r["since"]
        for a, b in edges:
            busy, at = busy + max(0, b - max(a, at)), max(at, b)
        assert abs(r["busy"] - busy) < 0.1, f"busy is {r['busy']} and the runs cover {busy}"
        assert r["idle_with_work"] >= back - dead - 1, f"late waited {back - dead:.0f} s for an engine, and idle_with_work is {r['idle_with_work']}"
        assert abs(r["busy"] + r["idle_with_work"] + r["idle_empty"] - (r["until"] - r["since"])) < 0.01, f"the three do not add up: {r}"


def check_ended_while_the_engine_was_dead():
    """Intent 13. Source: processes. A check that ends without an engine ends its run then, and the rest of the gap is idle."""
    with World() as w:
        w.add(w.piece("alone", agent=None, check="mark alone; until [ -f go ]; do /bin/sleep 0.2; done; date > over; mark alone"),
              w.piece("next", agent=None, after=["alone"]))
        w.approve()
        w.engine()
        until("the check of alone runs", lambda: w.passed_checks() == {"alone"} or w.proc.poll() is not None)
        reach(w, {"alone": "checking"})
        os.killpg(w.proc.pid, signal.SIGKILL)
        w.proc.wait()
        let(w, "alone")
        over = f"{w.dir}/f/alone/over"
        until("the check ends without an engine", lambda: len(w.ran()) == 2)
        ended = os.stat(over).st_mtime
        time.sleep(8)
        w.engine()
        back = time.time()
        reach(w, {"alone": "passed", "next": "passed"})
        r = ask(w)
        runs = {x["id"]: x for x in r["runs"]}
        assert ended - 0.1 <= runs["alone"]["end"] <= ended + 4, f"the check ended at {ended}, the engine came back at {back}, the run ends at {runs['alone']['end']}"
        assert runs["next"]["start"] >= back, "next began without an engine"
        gap = runs["next"]["start"] - runs["alone"]["end"]
        assert r["idle_with_work"] >= gap - 0.1, f"nothing ran for {gap:.1f} s with work left, and idle_with_work is {r['idle_with_work']}"
        ends = next(p["ended"] for p in w.status()["pieces"] if p["id"] == "alone")
        assert abs(ends - runs["alone"]["end"]) < 0.01, "status and report have another end"


def check_report_for_a_person():
    """Intent 13. Source: own rule. One row says the three sums, then one row for each run says the same as the JSON, in columns."""
    with World() as w:
        spans, runs = hand_made(w, time.time())
        text = w.command("report", "--since", "599m").stdout
        rows, found = text.split("\n"), []
        for id, n, start, end, result in runs:
            clock = time.strftime("%H:%M", time.localtime(start))
            hits = [y for y, l in enumerate(rows) if clock in l and f" {id} " in l + " " and result in l and f" {n} " in l]
            assert len(hits) == 1, f"{len(hits)} rows have {clock}, {id}, {n} and {result}:\n{text}"
            assert result == "passed" or f"{id} saw 4 and not 3" in rows[hits[0]], f"the row has no why: {rows[hits[0]]!r}"
            found.append(hits[0])
        first = [y for y in range(min(found)) if rows[y].strip()]
        assert first, f"no row with the sums stands before the runs:\n{text}"
        assert len(set(found)) == len(runs), "two runs share a row"
        assert len({rows[y].index(result) for y, (*_, result) in zip(found, runs)}) == 1, f"the results do not stand under each other:\n{text}"
