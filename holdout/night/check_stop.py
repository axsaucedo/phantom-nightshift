"""hold lets finish, stop ends now, go goes on."""
import os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from night import STAY, TICK, Night, story

GATE = "until [ -e go ]; do /bin/sleep 0.1; done"


def check_hold_while_an_agent_works():
    """Intent 10. Source: processes. On hold the agent finishes and gets its check, but no second try and nothing new begins."""
    with Night() as w:
        w.ready(w.agent("now", f"{GATE}; job end now agent $$; state done; {STAY}", check="[ -e once ]; r=$?; touch once; (exit $r)", exit="$?"),
                w.job("next"), all=1)
        w.engine().begun("now", "agent")
        w.command("hold")
        w.touch("now", "go")
        w.ended("now", "check")
        w.nothing_new(10)
        assert (story(w.marks(), "now"), story(w.marks(), "next")) == (["agent", "check"], []), f"on hold these began: {w.marks()}"
        w.must("go")
        w.came_to(now=("passed", "agent", "check", "agent", "check"), next=("passed", "check"))


def three(w):
    """One in its agent, one in the check after its agent, one that is only a check; they stay as they are until the second time."""
    first = f"[ -e {{0}} ] || {{{{ touch {{0}}; {STAY}; }}}}"
    w.ready(w.agent("agent", first.format("x") + f"; job end agent agent $$; state done; {STAY}"), w.agent("judged", check=first.format("y")),
            w.job("alone", first.format("z")), w.job("last", after=["agent", "judged", "alone"]), all=3, tries=1)
    w.engine()
    for id, kind in (("agent", "agent"), ("judged", "check"), ("alone", "check")):
        w.begun(id, kind)


def stopped(w):
    w.command("stop")
    w.nothing_lives()
    w.nothing_new()


def again(w):
    """After go each begins from its start, and with tries=1 a stop is no try."""
    w.must("go")
    w.came_to(agent=("passed", "agent", "agent", "check"), judged=("passed", "agent", "check", "agent", "check"),
              alone=("passed", "check", "check"), last=("passed", "check"))


def check_stop_with_an_engine():
    """Intent 10. Source: processes. When stop comes back nothing that ran is there; after go it begins again, with no try lost."""
    with Night() as w:
        three(w)
        stopped(w)
        again(w)


def check_stop_without_an_engine():
    """Intent 10. Source: processes. stop does the same when the engine was killed, and a new engine starts nothing until go."""
    with Night() as w:
        three(w)
        w.kill_engine()
        stopped(w)
        w.engine().wait("the engine runs", lambda: w.status()["engine"]["running"])
        w.nothing_new()
        again(w)


def check_stop_with_a_broken_list():
    """Intent 10. Source: processes. stop ends all that runs also when the list is broken, with an engine and without one."""
    for engine in (True, False):
        with Night() as w:
            three(w)
            w.append(b"broken\n")
            if not engine:
                w.kill_engine()
            stopped(w)
            w.replace(w.bytes().replace(b"broken\n", b""))
            if not engine:
                w.engine()
            w.wait("the list is right again", lambda: not w.status()["engine"]["problem"])
            w.nothing_new()
            again(w)


def check_stop_in_the_gaps():
    """Intent 10. Source: processes. stop just after the start line, or between agent and check: nothing begins after it came back."""
    with Night() as w:
        w.ready(w.agent("g"), all=1, tries=1)
        w.command("hold")
        w.engine()
        for gap in ("start", "start, no engine", "agent", "agent, no engine"):
            seen = len(w.lines())
            before = sum(m[:3] == ("end", "g", "agent") for m in w.marks())
            w.must("go")
            if not w.proc:
                w.engine()
            if gap.startswith("start"):
                w.wait("a start in the log", lambda: any(b'"start"' in l for l in w.lines()[seen:]), step=0.005)
            else:
                w.ended("g", "agent", before + 1)
            if gap.endswith("no engine"):
                w.kill_engine()
            try:
                stopped(w)
            except AssertionError as e:
                raise AssertionError(f"after {gap}: {e}")
            assert w.proc is None or w.states()["g"] == "waiting", f"after {gap} it is {w.states()['g']}"
        w.must("go")
        w.engine() if not w.proc else None
        w.all_over()
        assert w.states()["g"] == "passed" and story(w.marks(), "g")[-2:] == ["agent", "check"], f"it came to {w.states()}: {w.marks()}"
        time.sleep(3 * TICK)
        w.came_to(g=("passed", *story(w.marks(), "g")))
