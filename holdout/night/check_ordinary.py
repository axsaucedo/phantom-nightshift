"""Ordinary nights: agents that finish, lie, ask, end, hang and are looked at."""
import fcntl, json, os, pty, struct, subprocess, sys, termios, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from night import STAY, TICK, Night, bench, lives, most, overlaps, story, table, until


def shell(command, folder):
    return subprocess.run(["/bin/sh", "-c", command], cwd=folder, env=bench.env(), capture_output=True, timeout=bench.LONG).returncode


def check_done_is_not_passed():
    """Intent 5. Source: exit status. An agent says done although its check fails: it gets one more try, then it has failed."""
    with Night() as w:
        w.ready(w.agent("liar", exit=1), w.job("after-liar", after=["liar"]), w.job("later", after=["after-liar"]), w.agent("honest"),
                w.job("after-honest", after=["honest"]), all=2)
        w.engine().came_to(liar=("failed", "agent", "check", "agent", "check"), after_liar=("left-out",), later=("left-out",),
                           honest=("passed", "agent", "check"), after_honest=("passed", "check"))


def check_real_make_and_git():
    """Intent 5. Source: exit status. The checks are real calls of make and git that fail until the agent has done the work."""
    with Night() as w:
        again = "[ -e tried ] && {{ {}; }}; touch tried; job end {} agent $$; state done; " + STAY
        make, git, never = "/usr/bin/make -s out", "/usr/bin/git diff --exit-code", "/usr/bin/git rev-parse --verify no-such-branch"
        commit = "/usr/bin/git -c user.name=t -c user.email=t@localhost commit -qam work"
        pieces = [w.agent("made", again.format("touch built", "made"), check=make, exit="$?"),
                  w.agent("committed", again.format(commit, "committed"), check=git, exit="$?"),
                  w.agent("never", check=never, exit="$?")]
        with open(w.path("made", "Makefile"), "w") as f:
            f.write("out:\n\ttest -e built\n")
        for id in ("committed", "never"):
            shell(f"/usr/bin/git init -q && echo a > file && /usr/bin/git add file && {commit} && echo b > file", w.dir + "/f/" + id)
        where = [(make, w.dir + "/f/made"), (git, w.dir + "/f/committed"), (never, w.dir + "/f/never")]
        before = [shell(*x) for x in where]
        assert all(before), f"the commands should fail before the work, they ended with {before}"
        w.ready(*pieces, all=2)
        w.engine().all_over()
        after = [shell(*x) for x in where]
        assert not after[0] and not after[1] and after[2], f"by hand the commands end with {after} after the work"
        twice = ("agent", "check") * 2
        w.came_to(made=("passed", *twice), committed=("passed", *twice), never=("failed", *twice))


def check_asks_and_goes_on():
    """Intent 7. Source: ph. An agent asks, others go on, an answer typed with ph send reaches it, and asking costs no time."""
    with Night() as w:
        body = f"ask 'which colour?'; read answer; echo \"$answer\" > answer; state working; job end asker agent $$; state done; {STAY}"
        w.ready(w.agent("asker", body, timeout=4), w.job("other", "/bin/sleep 2"), w.job("third", "/bin/sleep 1"), all=1)
        w.engine().begun("asker", "agent")
        began = time.time()
        w.wait("asker is asking", lambda: w.states()["asker"] == "asking")
        p = next(p for p in w.status()["pieces"] if p["id"] == "asker")
        real = next(x for x in json.loads(bench.ph("ls", "--json").stdout) if x["pane"] == "asker-1")
        assert real["state"] == "blocked" and real["message"] in p["why"] and p["pane"] == "asker-1", f"ph says {real}, the status {p}"
        w.ended("third", "check")
        time.sleep(max(0, began + 7 - time.time()))  # longer than its time limit
        assert w.states()["asker"] == "asking", "the question did not stay open"
        bench.ph("send", "asker-1", "blue", "--enter")
        w.came_to(asker=("passed", "agent", "check"), other=("passed", "check"), third=("passed", "check"))
        with open(w.path("asker", "answer")) as f:
            assert f.read() == "blue\n", "the answer did not reach the agent"
        at_once = most([m for m in w.marks() if m[1] != "asker"])
        assert at_once == 1, f"{at_once} ran beside the one that asks, with a limit of 1"


def check_owner_closes_a_pane():
    """Intent 8. Source: ph. ph close on an agent has its check judge it; ph close on a check has the check run again."""
    with Night() as w:
        w.ready(w.agent("closed", STAY), w.job("shut", f"[ -e once ] || {{ touch once; {STAY}; }}"), all=2)
        w.engine()
        agent, check = w.begun("closed", "agent"), w.begun("shut", "check")
        bench.ph("close", "closed-1")
        bench.ph("close", "shut-1-check")
        w.came_to(closed=("passed", "agent", "check"), shut=("passed", "check", "check"))
        assert not lives(agent) and not lives(check), "what ran in a closed pane still lives"


def window():
    """A real window of ph on our own daemon, in a terminal that nobody looks at."""
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 160, 0, 0))

    def own_terminal():
        os.setsid()
        fcntl.ioctl(slave, termios.TIOCSCTTY, 0)
    p = subprocess.Popen([bench.PH, "attach"], env=bench.env(), cwd=bench.ROOT, stdin=slave, stdout=slave, stderr=slave, preexec_fn=own_terminal)
    os.close(slave)

    def drain():
        try:
            while os.read(master, 65536):
                pass
        except OSError:
            pass
    threading.Thread(target=drain, daemon=True).start()
    return p


def check_owner_looks_at_it():
    """Intent 5. Source: ph. The owner has the pane in front, so ph shows idle and never done: the check runs all the same."""
    with Night() as w:
        eye = window()
        try:
            w.ready(w.agent("watched", f"/bin/sleep 2; job end watched agent $$; state done; {STAY}"), all=1)
            w.engine().begun("watched", "agent")
            bench.ph("focus", "watched-1")
            seen = set()

            def look():
                seen.update(p["state"] for p in json.loads(bench.ph("ls", "--json").stdout) if p["pane"] == "watched-1")
                return "idle" in seen or story(w.marks(), "watched") == ["agent", "check"]
            until("ph shows idle", look, step=0.05)
            assert "idle" in seen and "done" not in seen, f"ph showed {seen}, so this check tested nothing"
            w.came_to(watched=("passed", "agent", "check"))
        finally:
            eye.kill()
            eye.wait()


def check_agent_ends_or_hangs():
    """Intent 5. Source: processes. Agents that end with 0 or 3, never say a state, or are over their time all get their check."""
    with Night() as w:
        w.ready(w.agent("zero", "job end zero agent $$; exit 0"), w.agent("three", "job end three agent $$; exit 3"),
                w.agent("mute", STAY, silent=True, timeout=4), w.agent("slow", STAY, timeout=4),
                w.job("slow-check", STAY, timeout=4), w.job("last", after=["mute", "slow"]), all=2)
        w.engine().came_to(zero=("passed", "agent", "check"), three=("passed", "agent", "check"), mute=("passed", "agent", "check"),
                           slow=("passed", "agent", "check"), slow_check=("failed", "check"), last=("passed", "check"))
        at = {m[:3]: int(m[4]) for m in w.marks()}
        for id in ("mute", "slow"):
            took = at["begin", id, "check"] - at["begin", id, "agent"]
            assert took >= 3, f"{id} had {took} s of its 4"
        w.nothing_lives()


def check_says_error():
    """Intent 5. Source: ph. An agent that shows error in ph and stays is judged by its check, as one that is done."""
    with Night() as w:
        w.ready(w.agent("wrong", f"job end wrong agent $$; state error; {STAY}"), all=1)
        w.engine().came_to(wrong=("passed", "agent", "check"))


def check_ignores_the_hangup():
    """Intent 5. Source: processes. An agent and a child that ignore every polite signal are gone before the check begins."""
    with Night() as w:
        def deaf(id, end):
            child = f"/bin/sh -c 'trap \"\" HUP TERM INT; {STAY}' {w.dir} & job child {id} agent $!; "
            return w.agent(id, f"trap '' HUP TERM INT; {child} job end {id} agent $$; {end}; {STAY}")
        w.ready(deaf("deaf", "state done"), deaf("deaf-closed", ":"), all=2)
        w.engine().begun("deaf-closed", "agent")
        w.ended("deaf-closed", "agent")
        bench.ph("close", "deaf-closed-1")
        w.came_to(deaf=("passed", "agent", "check"), deaf_closed=("passed", "agent", "check"))
        w.nothing_lives()


def check_second_try_knows_why():
    """Intent 5. Source: own rule. The second try gets the first brief and after it the end of what the check printed."""
    with Night() as w:
        says = "/usr/bin/seq 1 5000; echo 'LAST gr\xfc\xdfe'; echo 'and an error' >&2"
        w.ready(w.agent("again", check=f"{says}; [ -e once ]; r=$?; touch once; (exit $r)", exit="$?"), all=1)
        w.engine().came_to(again=("passed", "agent", "check", "agent", "check"))
        first, second = [r[-1] for r in w.ran() if r[0] == "claude"]
        assert first == "again work" and second.startswith(first), f"the briefs were {first!r} and {second[:200]!r}"
        assert "5000\nLAST gr\xfc\xdfe\n" in second.replace("\r", "") and "and an error" in second, f"no end of the output: {second[-300:]!r}"
        assert "\n1\n2\n3\n" not in second.replace("\r", ""), "it got all of the output and not the end"


def check_same_folder():
    """Intent 3. Source: processes. Pieces in one folder never run side by side, whatever the limits say."""
    with Night() as w:
        one = w.piece("one")["folder"]
        w.ready(*(w.job(i, "/bin/sleep 1", folder=one) for i in ("one", "two", "three")), w.job("else", "/bin/sleep 3"), all=3, project=3)
        w.engine().came_to(one=("passed", "check"), two=("passed", "check"), three=("passed", "check"))
        w.came_to(**{"else": ("passed", "check")})
        same = most(w.marks(), ("one", "two", "three"))
        assert same == 1 and most(w.marks()) == 2, f"{same} at once in one folder, {most(w.marks())} in all"


def check_limits():
    """Intent 3. Source: processes. Never more than all, never more than project of one project, and both limits are reached."""
    with Night() as w:
        x = [f"x-{n}" for n in range(4)]
        w.ready(*(w.job(i, "/bin/sleep 2", project="x") for i in x), *(w.job(f"y-{n}", "/bin/sleep 2") for n in range(3)), all=0)
        w.engine().wait("the engine runs", lambda: w.status()["engine"]["running"])
        w.nothing_new()
        assert not w.marks(), "with all=0 something started"
        w.must("set", "all=3", "project=2")
        top = 0
        while not all(s == "passed" for s in w.states().values()):
            pids = [int(m[3]) for m in w.marks() if m[0] == "begin"]
            top = max(top, sum(lives(p) for p in pids[-6:]))
            assert top <= 3 and len(w.marks()) < 99, f"{top} live at once"
        w.came_to(**{i.replace("-", "_"): ("passed", "check") for i in w.states()})
        assert (most(w.marks()), most(w.marks(), x)) == (3, 2), f"{most(w.marks())} at once in all and {most(w.marks(), x)} of one project"


def check_fillers():
    """Intent 11. Source: own rule. A filler at the top of the list starts only when nothing else can."""
    with Night() as w:
        w.ready(w.job("fill", filler=True), w.job("a", "/bin/sleep 1"), w.job("b", after=["a"]), w.job("c"), all=1)
        w.engine().all_over()
        order = [m[1] for m in w.marks() if m[0] == "begin"]
        assert order == ["a", "b", "c", "fill"], f"with one at a time they began as {order}"
    with Night() as w:
        w.ready(w.job("fill", filler=True), w.job("a", "/bin/sleep 3"), w.job("b", after=["a"]), all=2)
        w.engine().all_over()
        order = [m[:2] for m in w.marks()]
        assert order.index(("begin", "fill")) < order.index(("end", "a")), f"a filler waited although nothing else could start: {order}"
