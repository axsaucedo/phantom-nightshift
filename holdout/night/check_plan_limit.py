"""The plan's limit is reached in the middle of the night."""
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from night import STAY, Night, lives, story

SAYS = "You have hit your session limit, it resets at 3am"


def hour_is_over(w):
    """The log is the truth: a pause that ended a minute ago."""
    out = []
    for l in w.lines():
        o = json.loads(l)
        if o["op"] == "pause" and o["until"] > time.time():
            l = json.dumps({**o, "until": time.time() - 60}).encode() + b"\n"
        out.append(l)
    w.replace(b"".join(out))


def paused(w, agent):
    def look():
        until = w.status()["engine"]["paused_until"]
        return until and abs(until - time.time() - 3600) < 120
    w.wait("the status says that nothing starts for an hour", look)
    w.wait("the agent was ended", lambda: not lives(agent))
    w.nothing_new(8)


def check_limit_while_asking():
    """Intent 7. Source: processes. A question about the plan's limit ends the agent, nothing starts for an hour, no try is lost."""
    with Night() as w:
        once = f"[ -e once ] || {{ touch once; echo '{SAYS}'; ask '{SAYS}'; {STAY}; }}"
        w.ready(w.agent("asks", once + f"; job end asks agent $$; state done; {STAY}"), w.job("next"), all=1, tries=1)
        paused(w.engine(), w.begun("asks", "agent"))
        w.kill_engine()  # the pause is in the log and not in the engine's head
        w.engine()
        w.must("go")
        w.wait("the engine runs", lambda: w.status()["engine"]["running"])
        w.nothing_new(8)
        assert not story(w.marks(), "next"), "something started in the pause"
        hour_is_over(w)
        w.came_to(asks=("passed", "agent", "agent", "check"), next=("passed", "check"))


def check_limit_on_the_screen():
    """Intent 5. Source: exit status. The words on the last screen count only if the check failed, and only on the agent's screen."""
    with Night() as w:
        says = "echo 'Usage limit reached'; /bin/sleep 0.3; job end {0} agent $$; state done; " + STAY
        w.ready(w.agent("passes", says.format("passes")),
                w.agent("noisy", check="echo 'rate limit reached'", exit=1),
                w.agent("limit", says.format("limit"), check="[ -e once ]; r=$?; touch once; (exit $r)", exit="$?"),
                w.job("next"), all=1, tries=1)
        w.engine()
        agent = w.begun("limit", "agent")
        assert not w.status()["engine"]["paused_until"], "a check that passed, or the words of a check, made a pause"
        w.came_to(passes=("passed", "agent", "check"), noisy=("failed", "agent", "check"))
        paused(w, agent)
        assert not story(w.marks(), "next"), "something started in the pause"
        hour_is_over(w)
        w.came_to(limit=("passed", "agent", "check", "agent", "check"), next=("passed", "check"))
