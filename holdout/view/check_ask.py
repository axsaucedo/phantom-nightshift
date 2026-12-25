"""The pane of the screen calls the owner through ph: when a piece asks, and when approved work is low."""
import os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rig import *


def check_blocked_while_a_piece_asks():
    """Intent 9. Source: ph. ph ls has the screen blocked with the question while pieces ask, counts the others, then none."""
    with World() as w, Screen(w) as s:
        w.add(w.piece("ask-1"), w.piece("ask-2"))
        behave(w, "ask-1", "which colour? \N{LATIN SMALL LETTER U WITH DIAERESIS}")
        behave(w, "ask-2", "may I go on?", "permission")
        s.agrees()
        s.state("nothing asks yet", "none")
        w.approve("ask-1")
        w.on("low=0")
        w.engine()
        reach(w, {"ask-1": "asking"})

        def asks(id, more=""):
            why = next(p["why"] for p in w.status()["pieces"] if p["id"] == id)
            p = s.state(f"the screen is blocked for {id}{more}", "blocked", f"{id} asks: {why}{more}")
            assert p["kind"] == "question", f"the kind is {p['kind']!r}"
        asks("ask-1")
        w.approve("ask-2")
        reach(w, {"ask-1": "asking", "ask-2": "asking"})
        asks("ask-1", ", 1 more ask")
        let(w, "ask-1")
        reach(w, {"ask-1": "passed"})
        asks("ask-2")
        let(w, "ask-2")
        reach(w, {"ask-2": "passed"})
        s.state("nothing asks any more", "none")
        s.agrees()


def check_long_question():
    """Intent 9. Source: ph. A question too long for a message is cut at 200 letters, so that ph takes it, with wide ones too."""
    for letter in ("abcdefghi ", "\N{CJK UNIFIED IDEOGRAPH-8272}"):
        with World() as w, Screen(w) as s:
            w.add(w.piece("asks"))
            behave(w, "asks", "which " + (letter * 300)[:300])
            w.approve()
            w.on("low=0")
            w.engine()
            reach(w, {"asks": "asking"})
            full = "asks asks: " + w.status()["pieces"][0]["why"]
            got = s.state("the screen is blocked", "blocked")["message"]
            assert len(full) > 200, f"the why is {full!r}, so this check tests nothing"
            assert 195 <= len(got) <= 200 and full.startswith(got.removesuffix("…")), f"ph has {len(got)} letters: {got!r}"
            s.agrees()


def check_told_when_work_is_low():
    """Intent 12. Source: ph. ph ls has the screen blocked with 'N left' while approved work is low; a question goes before it."""
    with World() as w, Screen(w) as s:
        w.add(*(w.piece(f"wait-{n}", agent=None) for n in range(4)), w.piece("asks"))
        behave(w, "asks", "which colour?")
        s.agrees()
        s.state("nothing is approved, so nothing is low", "none")
        w.command("hold")
        w.approve("wait-0", "wait-1", "wait-2")
        s.agrees("three are left", extra=lambda l, st: [] if "3 left" in head_of(l) else ["not three"])
        s.state("three left are not fewer than three", "none")
        w.must("set", "low=4")
        p = s.state("three left are fewer than four", "blocked", "3 left")
        assert p["kind"] == "question", f"the kind for low work is {p['kind']!r}"
        w.approve("wait-3")
        s.state("four are left", "none")
        w.command("rm", "wait-1", "wait-2")
        s.state("two are left", "blocked", "2 left")
        w.approve("asks")
        s.state("three are left again", "blocked", "3 left")
        w.on()
        w.must("go")
        w.engine()
        reach(w, {"asks": "asking", "wait-0": "passed", "wait-3": "passed"})
        s.state("a question goes before low work", "blocked", f"asks asks: {next(p['why'] for p in w.status()['pieces'] if p['id'] == 'asks')}")
        open(f"{w.dir}/f/asks/yes", "w").close()
        reach(w, {"asks": "running"})
        s.state("it runs and nothing is left behind it", "blocked", "0 left")
        let(w, "asks")
        reach(w, {"asks": "passed"})
        s.state("all is over, so nothing is low", "none")


def check_how_much_is_left():
    """Intent 12. Source: own rule. left counts what is approved and still to start, and low follows the setting, in all outputs."""
    with World() as w:
        w.add(*(w.piece(f"p-{n}", agent=None) for n in range(6)), w.piece("behind", agent=None, after=["p-0"]))
        w.command("hold")

        def says(left, low):
            s = w.status()
            assert (s["left"], s["low"]) == (left, low), f"left and low are {s['left']}, {s['low']} and not {left}, {low}"
            text = w.command("status").stdout.split("\n")
            right(judge_head(text, s, plain=True), "status for a person")
        says(0, False)
        w.approve("p-0", "p-1", "p-2", "behind")
        says(4, False)
        w.command("rm", "p-1")
        says(3, False)
        w.add(w.piece("p-2", agent=None, check="mark changed"))
        says(2, True)
        w.must("set", "low=2")
        says(2, False)
        w.approve("p-3")
        w.must("set", "low=0")
        says(3, False)
        w.must("set", "low=9")
        says(3, True)
        w.must("go")
        w.engine()
        reach(w, {"p-0": "passed", "p-3": "passed", "behind": "passed"})
        says(0, False)
