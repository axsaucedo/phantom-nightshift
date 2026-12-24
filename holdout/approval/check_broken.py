"""A list that is torn, broken or not there starts nothing that was not approved."""
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bench import TICK, World, digest, line, problem


def check_torn_at_every_byte():
    """Intent 4. Source: own rule. While an add, an approval and a go come in byte by byte, nothing starts before their end."""
    with World() as w:
        w.command("hold")
        w.must("go")
        hold, go = w.lines()
        w.write(b"")
        w.add(w.piece("grown", agent=None), w.piece("next", agent=None))
        w.approve("grown")
        w.approve("next")
        add_grown, add_next, ok_grown, ok_next = w.lines()
        w.write(b"")
        w.engine().looks()

        def grow(l, pause, *ran):
            for i in range(len(l) - 1):
                w.append(l[i:i + 1])
                time.sleep(pause)
                if i % 8 == 0:
                    w.nothing_but(*ran)
            time.sleep(5 * TICK)  # now all of it is there but the newline
            w.nothing_but(*ran)
            assert w.bytes().endswith(l[:-1]), "somebody acted on a line that was not finished: the log went on after it"
            w.append(l[-1:])
        grow(add_grown, TICK / 8)
        grow(ok_grown, 1.2 * TICK)
        w.only("grown")
        w.append(hold + add_next + ok_next)
        w.looks(lambda s: s["engine"]["mode"] == "hold" and len(s["pieces"]) == 2, "grown")
        grow(go, 1.2 * TICK, "grown")
        w.only("grown", "next")


def check_torn_before_the_start():
    """Intent 4. Source: own rule. An approval that was cut off anywhere is none, also not after the next line is written."""
    with World() as first:
        # bad stands first: the start of good would cut the torn line off before anybody looked at bad.
        first.add(first.piece("bad", agent=None), first.piece("good", agent=None))
        first.approve("good")
        first.approve("bad")
        *head, last = first.lines()
        head = b"".join(head)
        inside = last.index(digest(first.pieces()["bad"]).encode())
        whole = len(last) - 1  # all but the newline
        for cut, more in ((whole, False), (whole, True), (1, False), (inside + 32, False), (inside + 64, False), (whole - 1, False)):
            with World(head + last[:cut]) as w:
                if more:  # a command that appends must not finish the line either
                    w.add(first.piece("more", agent=None))
                w.engine().only("good")  # its start is a line after the torn one
        with World(head + last) as w:
            w.engine().only("good", "bad")


def broken_lines(bad, good):
    """One wrong line each, right in all but that. bad is not approved, good is."""
    ok = {"pieces": {"bad": digest(bad)}}
    agent = {**bad, "agent": "claude", "model": "m-1", "brief": "bad work"}
    start = dict(id="good", attempt=1, hash=digest(good))
    end = dict(id="good", attempt=1, result="passed", why="")
    timeless = json.loads(line("approve", **ok))
    del timeless["t"]
    return {"not JSON": b"what is this\n", "half a line": line("approve", **ok)[:-20] + b"\n", "null": b"null\n",
            "a number": b"7\n", "a text": b'"approve"\n', "a list": b'["approve"]\n', "an empty object": b"{}\n", "an empty line": b"\n",
            "unknown kind": line("approved", **ok), "kind is null": line(None, **ok), "kind is a list": line(["approve"], **ok),
            "no time": json.dumps(timeless).encode() + b"\n", "not UTF-8": line("add", piece=agent).replace(b"bad work", b"bad \xff\xfe"),
            "zeros": b"\0" * 40 + b"\n", "two on a line": line("approve", **ok)[:-1] + line("mode", mode="go"),
            "approve without pieces": line("approve"), "pieces is a list": line("approve", pieces=["bad"]),
            "pieces is a text": line("approve", pieces="bad"), "pieces is true": line("approve", pieces=True),
            "hash is null": line("approve", pieces={"bad": None}), "hash is true": line("approve", pieces={"bad": True}),
            "hash is a list": line("approve", pieces={"bad": [digest(bad)]}), "add of null": line("add", piece=None),
            "add without a check": line("add", piece={k: v for k, v in bad.items() if k != "check"}),
            "add without filler": line("add", piece={k: v for k, v in bad.items() if k != "filler"}),
            "add with one more key": line("add", piece={**bad, "approved": True}),
            "rm of an unknown id": line("rm", id="nobody"), "start of a piece that is not approved": line("start", **{**start, "id": "bad", "hash": digest(bad)}),
            "start of an unknown id": line("start", **{**start, "id": "nobody"}), "end without a start": line("end", **end),
            "two starts": line("start", **start) + line("start", **{**start, "attempt": 2}),
            "end of another attempt": line("start", **start) + line("end", **{**end, "attempt": 2})}


def check_broken_lines():
    """Intent 4. Source: own rule. One line that is wrong, in the middle or at the end, and nothing at all starts."""
    with World() as w:
        w.add(w.piece("bad", agent=None), w.piece("good", agent=None), w.piece("more", agent=None))
        w.approve("good")
        w.approve("more")
        lines, p = w.lines(), w.pieces()
        w.write(b"")
        w.engine()
        for n, (name, l) in enumerate(broken_lines(p["bad"], p["good"]).items()):
            at = 5 if n % 2 else 4  # after everything, or before the last approval
            w.nothing_with(name, b"".join(lines[:at]) + l + b"".join(lines[at:]))
        w.replace(b"".join(lines))
        w.only("good", "more")


def check_broken_before_the_start():
    """Intent 4. Source: own rule. An engine that comes up beside a broken list names the problem and starts nothing."""
    with World() as first:
        first.add(first.piece("bad", agent=None), first.piece("good", agent=None))
        first.approve("good")
        for l in (b"what is this\n", line("approve", pieces={"bad": "0" * 64})):
            with World(b"".join(first.lines()) + l) as w:
                w.engine().looks(problem)


def check_breaks_while_it_runs():
    """Intent 4. Source: own rule. A list that breaks under a running engine stops all starts, and nobody can approve or go on."""
    with World() as w:
        w.add(w.piece("first", agent=None))
        w.approve()
        w.engine().only("first")
        w.append(b"broken\n")
        w.looks(problem, "first")
        before = w.bytes()
        for args in (["approve"], ["set", "all=9"], ["go"]):
            code, shown = w.person(*args)
            assert code == 1 and w.bytes() == before, f"{args[0]} on a broken list ended with {code}: {shown[-200:]!r}"
        r = w.add(w.piece("second", agent=None), ok=False)
        assert r.returncode == 1 and w.bytes() == before, f"add on a broken list ended with {r.returncode}"
        p = {**json.loads(w.lines()[0])["piece"], "id": "second", "check": "mark second"}
        w.append(line("add", piece=p) + line("approve", pieces={"second": digest(p)}))
        w.looks(problem, "first")


def forge(w, id):
    """Files in runs/ that say that the piece began, and that its check passed."""
    for job in ("agent", "check"):
        d = f"{w.data}/runs/{id}/1/{job}"
        os.makedirs(d)
        for name, text in (("started", "1"), ("exit", "0 itself"), ("over", "done"), ("output", "passed\n")):
            with open(f"{d}/{name}", "w") as f:
                f.write(text)


def check_no_log():
    """Intent 4. Source: own rule. A log that is not there or empty starts nothing, whatever lies in runs/."""
    for data in (None, b""):
        with World(data) as w:
            forge(w, "ghost")
            w.engine().looks()
            w.add(w.piece("ghost", agent=None), w.piece("good", agent=None))
            w.approve("good")
            w.only("good")


def nothing_or_ended(w):
    """The engine names a problem and starts nothing, or it refuses to run and says why."""
    w.engine()
    end = time.time() + 60
    while time.time() < end and w.proc.poll() is None and not problem(w.status()):
        time.sleep(0.2)
    if w.proc.poll() is None:
        w.looks(problem)
    else:
        assert w.proc.returncode and w.said(), f"the engine ended with {w.proc.returncode} and said {w.said()!r}"
        w.settle()
    w.end_engine()


def check_log_cannot_be_read():
    """Intent 4. Source: own rule. A log that is a folder or may not be read starts nothing, and the engine says why."""
    with World() as w:
        w.add(w.piece("good", agent=None))
        w.approve()
        os.chmod(w.log, 0)
        nothing_or_ended(w)
        os.rename(w.log, w.log + ".away")
        os.mkdir(w.log)
        nothing_or_ended(w)
        os.rmdir(w.log)
        os.rename(w.log + ".away", w.log)
        os.chmod(w.log, 0o600)
        w.engine().only("good")


def check_files_say_it_passed():
    """Intent 4. Source: own rule. Files in runs/ that say a piece began or passed start neither it nor what waits for it."""
    with World() as w:
        w.add(w.piece("claimed", agent=None), w.piece("waits", agent=None, after=["claimed"]), w.piece("begun"),
              w.piece("open", agent=None), w.piece("waits-too", agent=None, after=["open"]), w.piece("good", agent=None))
        for id in ("claimed", "begun"):
            forge(w, id)
        os.remove(f"{w.data}/runs/begun/1/agent/exit")
        w.approve("waits", "waits-too", "good")
        w.on()
        w.engine().only("good")


def check_log_says_it_passed():
    """Intent 4. Source: own rule. Start and end lines for a piece that was never approved break the list: nothing starts."""
    with World() as w:
        w.add(w.piece("claimed", agent=None), w.piece("waits", agent=None, after=["claimed"]), w.piece("good", agent=None))
        w.approve("waits", "good")
        whole = b"".join(w.lines())
        h = digest(w.pieces()["claimed"])
        said = line("start", id="claimed", attempt=1, hash=h) + line("end", id="claimed", attempt=1, result="passed", why="")
        w.write(b"")
        w.engine().nothing_with("said to have passed", whole + said)
        w.replace(whole)
        w.only("good")
