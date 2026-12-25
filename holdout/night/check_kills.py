"""SIGKILL for each part, and other accidents. A piece does its work once, never beside its living self, and none is lost."""
import json, os, signal, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from night import STAY, Night, bench, kill, lives, story, wrapper_of

ONCE = f"[ -e once ] || {{ touch once; {STAY}; }}"  # hangs the first time and passes the second


def check_engine_killed_in_each_gap():
    """Intent 8. Source: processes. The engine dies after its start line, in the agent, after it, in the check and after it: each once."""
    with Night() as w:
        gaps = {"started": lambda i: w.in_log("start", i), "agent": lambda i: w.begun(i, "agent"), "between": lambda i: w.ended(i, "agent"),
                "check": lambda i: w.begun(i, "check"), "after": lambda i: w.ended(i, "check")}
        w.ready(*(w.agent(i, check="/bin/sleep 0.5") for i in gaps), all=1)
        w.engine()
        for id, reached in gaps.items():
            reached(id)
            w.kill_engine()
            w.engine()
        w.came_to(**{i: ("passed", "agent", "check") for i in gaps})


def check_wrapper_agent_check_killed():
    """Intent 8. Source: processes. Wrapper, agent and check die one by one: the check judges, and what was cut off begins again."""
    with Night() as w:
        w.ready(w.agent("a-wrapper", STAY), w.agent("a-again", ONCE + f"; job end a-again agent $$; state done; {STAY}", check="[ -e fine ]; r=$?; touch fine; (exit $r)", exit="$?"),
                w.job("c-wrapper", ONCE), w.agent("a-itself", STAY), w.job("c-itself", STAY), all=2, tries=1)
        w.engine()
        kill(wrapper_of(w.begun("a-wrapper", "agent")))
        kill(wrapper_of(w.begun("a-again", "agent")))
        kill(wrapper_of(w.begun("c-wrapper", "check")))
        kill(w.begun("a-itself", "agent"))
        kill(w.begun("c-itself", "check"))
        w.came_to(a_wrapper=("passed", "agent", "check"), a_again=("passed", "agent", "check", "agent", "check"),
                  c_wrapper=("passed", "check", "check"), a_itself=("passed", "agent", "check"), c_itself=("failed", "check"))
        w.nothing_lives()


def check_cut_off_too_often():
    """Intent 8. Source: processes. A check that is cut off a third time, and an agent that is cut off a fourth time, have failed."""
    with Night() as w:
        w.ready(w.job("check", STAY), w.agent("agent", STAY, exit=1), all=2, tries=1)
        w.engine()
        for n in range(1, 5):
            if n < 4:
                kill(wrapper_of(w.begun("check", "check", n)))
            kill(wrapper_of(w.begun("agent", "agent", n)))
        w.came_to(check=("failed", *["check"] * 3), agent=("failed", *["agent", "check"] * 4))


def check_ph_dies():
    """Intent 8. Source: ph. ph is killed or told to end, and comes back with restore or without: no job is lost and none doubled."""
    with Night() as w:
        ways = {"kill": (signal.SIGKILL, False), "restore": (signal.SIGKILL, True), "server": ("kill-server", True)}
        w.ready(w.job("zero"), all=3)
        w.engine().came_to(zero=("passed", "check"))
        for way, (how, restore) in ways.items():
            w.add(w.agent(f"{way}-a", STAY), w.agent(f"{way}-deaf", f"trap '' HUP; {STAY}"), w.job(f"{way}-c", ONCE), w.job(f"{way}-n", after=[f"{way}-c"]))
            w.approve()
            for id, kind in (("a", "agent"), ("deaf", "agent"), ("c", "check")):
                w.begun(f"{way}-{id}", kind)
            bench.down(how)
            w.problem()
            bench.up(restore)
            w.came_to(**{f"{way}_a": ("passed", "agent", "check"), f"{way}_deaf": ("passed", "agent", "check"),
                         f"{way}_c": ("passed", "check", "check"), f"{way}_n": ("passed", "check")})
            began = [r for r in w.ran() if r[0] == "claude" and r[-1].startswith(way)]
            assert len(began) == 2, f"agents began outside of the list: {began}"  # ph may type a resume of its own
        w.nothing_lives()


def check_ph_dies_without_an_engine():
    """Intent 8. Source: ph. Engine and ph both die, as in a loss of power, and come back in either order: nothing is doubled."""
    with Night() as w:
        w.ready(w.agent("first", STAY), w.agent("second", STAY), all=1)
        w.engine().begun("first", "agent")
        w.kill_engine()
        bench.down(signal.SIGKILL)
        w.engine()
        w.problem()
        bench.up(True)
        w.begun("second", "agent")
        w.kill_engine()
        bench.down(signal.SIGKILL)
        bench.up(True)
        time.sleep(1)
        w.engine().came_to(first=("passed", "agent", "check"), second=("passed", "agent", "check"))


def check_new_log_beside_old_runs():
    """Intent 8. Source: processes. With a new log the same id begins anew, in a folder of its own, and the old one stays as it was."""
    with Night() as w:
        w.ready(w.job("same"), all=1)
        w.engine().came_to(same=("passed", "check"))
        w.end_engine()
        old = f"{w.data}/runs/same/1"
        assert os.path.isdir(old), "there is no runs/same/1"
        was = {f: os.stat(os.path.join(d, f)).st_mtime_ns for d, _, fs in os.walk(old) for f in fs}
        os.remove(w.log)
        w.ready(w.job("same"), all=1)
        w.engine().came_to(same=("passed", "check", "check"))
        assert os.path.isdir(f"{w.data}/runs/same/2"), f"the second attempt is not 2: {os.listdir(w.data + '/runs/same')}"
        assert was == {f: os.stat(os.path.join(d, f)).st_mtime_ns for d, _, fs in os.walk(old) for f in fs}, "the old attempt was changed"


def check_pane_name_is_taken():
    """Intent 8. Source: ph. A pane of the owner that has the name is never touched, and the work is still done, not only judged."""
    with Night() as w:
        for name in ("agent-1", "alone-1-check"):
            bench.ph("new", "-n", name, "--", "/bin/sleep", "900")
        before = bench.raw()
        w.ready(w.agent("agent"), w.job("alone"), all=2, tries=1)
        w.engine().all_over()
        after = bench.raw()
        for name in ("agent-1", "alone-1-check"):
            assert name in after and after[name]["pid"] == before[name]["pid"] and not after[name]["exit"], f"the pane {name} was touched"
        w.came_to(agent=("passed", "agent", "check"), alone=("passed", "check"))
