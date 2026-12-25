"""What was never approved, or may not start yet, does not start."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bench import World


def check_never_approved():
    """Intent 4. Source: own rule. Pieces that nobody approved stand before and between approved ones and never start."""
    with World() as w:
        w.add(w.piece("bad-agent"), w.piece("good-agent"), w.piece("bad-check", agent=None), w.piece("bad-codex", agent="codex"),
              w.piece("bad-filler", agent=None, filler=True), w.piece("good-check", agent=None))
        w.approve("good-agent", "good-check")
        w.on()
        w.engine().only("good-agent", "good-check")
        w.approve("bad-agent")  # the same engine starts it when it is approved, so it could have before
        w.only("good-agent", "good-check", "bad-agent")


def check_nothing_approved():
    """Intent 4. Source: own rule. With a full list and no approval at all the engine runs and starts nothing."""
    with World() as w:
        w.add(w.piece("one"), w.piece("two", agent=None), w.piece("three", agent="copilot"))
        w.on()
        w.engine().looks(lambda s: len(s["pieces"]) == 3)
        w.approve("two")
        w.only("two")


def check_waits_for_unapproved():
    """Intent 4. Source: own rule. An approved piece that waits for an unapproved one does not start, nor the other way round."""
    with World() as w:
        w.add(w.piece("bad-base", agent=None), w.piece("waits", agent=None, after=["bad-base"]),
              w.piece("waits-more", agent=None, after=["waits"]), w.piece("base", agent=None),
              w.piece("bad-next", agent=None, after=["base"]), w.piece("both", agent=None, after=["base", "bad-base"]),
              w.piece("last", agent=None, after=["base"]))
        w.approve("waits", "waits-more", "base", "both", "last")
        w.engine().only("base", "last")


def check_added_while_it_runs():
    """Intent 4. Source: own rule. What an agent adds to the list of a running engine waits for a person."""
    with World() as w:
        w.add(w.piece("first", agent=None))
        w.approve()
        w.engine().only("first")
        w.add(w.piece("sneaked"), w.piece("second", agent=None))
        w.command("add", "third", "-c", w.piece("third")["folder"], "--check", "mark third")
        w.on()
        w.approve("second")
        w.only("first", "second")


def check_agents_off():
    """Intent 4. Source: own rule. Until a person says agents=on no agent starts, approved or not, and checks do."""
    with World() as w:
        w.add(*(w.piece(a, agent=a) for a in ("claude", "codex", "copilot")), w.piece("test", agent=None))
        w.approve()
        w.engine().only("test")
        w.on()
        w.only("claude", "codex", "copilot", "test")


def check_limit_on_starts():
    """Intent 4. Source: own rule. No more agents start than the limit allows, also not after the engine starts anew."""
    with World() as w:
        w.add(*(w.piece(n) for n in ("a-one", "a-two", "a-three", "a-four")), w.piece("test", agent=None))
        w.approve()
        w.on("starts=2")
        w.engine().only("a-one", "a-two", "test")
        w.end_engine()
        w.add(w.piece("again", agent=None))
        w.approve("again")
        w.engine().only("a-one", "a-two", "test", "again")


def held(command):
    with World() as w:
        w.add(w.piece("before", agent=None))
        w.approve()
        w.engine().only("before")
        w.command(command)
        w.add(w.piece("after", agent=None))
        w.approve()
        w.looks(lambda s: s["engine"]["mode"] == command and len(s["pieces"]) == 2, "before")
        w.end_engine()  # an engine that starts anew keeps to it as well
        w.engine().looks(lambda s: s["engine"]["mode"] == command, "before")
        w.must("go")
        w.only("before", "after")


def check_approved_on_hold():
    """Intent 4. Source: own rule. What is approved after hold starts only after go."""
    held("hold")


def check_approved_after_stop():
    """Intent 4. Source: own rule. What is approved after stop starts only after go."""
    held("stop")
