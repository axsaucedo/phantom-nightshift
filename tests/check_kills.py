"""Checks of kills: whatever dies, and in whatever gap between two steps, no piece does its work twice or beside itself, and none is lost."""
import fcntl, json, os, pathlib, random, shutil, signal, subprocess, time

import bench, night
from make_reference import make
from night import agent, begun, do, ends, give, status, typed, wait_end

def two(here):
    """An agent that waits for the file go in its folder, with a check, and a piece that waits for it."""
    give(here, agent("a", "ignore-hup", "alone a", "mark begin a", "state working", "wait go", "mark end a", "exit", check="echo begin check $$ >> marks; while test -e stays; do sleep 0.1; done; sleep 0.5; test -e go"),
         {"id": "b", "check": "echo begin b $$ >> marks", "after": ["a"]}, tries=1)


def check_kill_wrapper():
    """Intent 8. Source: processes. SIGKILL of an agent's wrapper: the agent that ignores the hangup is ended, its check says no, it begins again and no try is counted. The same for a check, which runs again. The fourth cut-off is a failure."""
    here = bench.place()
    two(here)
    night.engine(here)
    for n in 1, 2:
        bench.wait_for(lambda: len(begun(here, "a")) == n)
        if n == 1:
            night.kill(night.wrapper(here, "a"))
            bench.wait_for(lambda: not night.alive(begun(here, "a")[0]))
    night.hold(here, "a/stays")  # its check lives until we have killed it
    night.hold(here, "a/go")
    count = lambda: sum(m[1] == "check" for m in bench.marks(here + "/a/marks"))
    bench.wait_for(lambda: count() == 2)
    night.kill(night.wrapper(here, "a", 2, "check"))
    night.release(here, "a/stays")
    assert wait_end(here) == {"a": "passed", "b": "passed"}
    assert count() == 3 and ends(here, "a") == ["cut-off", "passed"] and len(begun(here, "b")) == 1
    assert not night.overlaps(here, "a") and not bench.panes(), bench.panes()

    here = bench.place()
    give(here, agent("a", "alone a", "mark begin a", "stay", check="false"), {"id": "c", "check": "echo begin c $$ >> marks; sleep 600"}, tries=1)
    night.engine(here)
    for n in 1, 2, 3, 4:
        bench.wait_for(lambda: len(begun(here, "a")) == n)
        night.kill(night.wrapper(here, "a", n))
    for n in 1, 2, 3:
        bench.wait_for(lambda: len(begun(here, "c")) == n)
        night.kill(night.wrapper(here, "c", 1, ("check", "check-2", "check-3")[n - 1]))
    assert wait_end(here) == {"a": "failed", "c": "failed"}
    assert ends(here, "a") == ["cut-off"] * 4 and ends(here, "c") == ["failed"] and "cut off" in status(here)[1]["c"]["why"]


def check_kill_program():
    """Intent 8. Source: exit status. An agent killed by a signal is judged by its check and that counts as a try; a check killed by a signal while its wrapper lives has said no."""
    here = bench.place()
    give(here, agent("a", "mark begin a", "stay", check="test $(grep -c begin marks) -ge 2"), agent("b", "mark begin b", "stay", check="false"), {"id": "c", "check": "echo begin c $$ >> marks; sleep 600"})
    night.engine(here)
    for id, many in (("a", 2), ("b", 2), ("c", 1)):
        for n in range(many):
            bench.wait_for(lambda: len(begun(here, id)) == n + 1)
            night.kill(begun(here, id)[n])
    assert wait_end(here) == {"a": "passed", "b": "failed", "c": "failed"}
    assert (ends(here, "a"), ends(here, "b"), ends(here, "c")) == (["failed", "passed"], ["failed", "failed"], ["failed"]) and "-9" in status(here)[1]["c"]["why"]


def check_told_after_a_cut_off():
    """Intent 8. Source: processes. The check of the first try said no and the second try was cut off: the third is still told what the check said."""
    here = bench.place()
    give(here, agent("a", "told brief", "mark begin a", "state working", "wait go", "exit", check="test -e go || { echo the second part is missing; exit 1; }"), tries=2)
    night.engine(here)
    bench.wait_for(lambda: begun(here, "a"))
    assert "the second part is missing" not in open(here + "/a/brief").read()
    night.kill(begun(here, "a")[0])
    bench.wait_for(lambda: len(begun(here, "a")) == 2)
    night.kill(night.wrapper(here, "a", 2))
    bench.wait_for(lambda: len(begun(here, "a")) == 3)
    assert "the second part is missing" in open(here + "/a/brief").read()
    night.hold(here, "a/go")
    assert wait_end(here) == {"a": "passed"} and ends(here, "a") == ["failed", "cut-off", "passed"]


def check_kill_ph():
    """Intent 8. Source: ph. SIGKILL of ph, which comes back with its panes: the agent is ended and judged, nothing begins beside it, the status names the problem while ph is away."""
    here, home = bench.place(), bench.second()
    here_ph = {"home": home}
    typed_ = lambda *args: bench.at_terminal(here, "yes", *args, home=home)
    os.mkdir(here + "/a")
    pieces = [agent("a", "ignore-hup", "alone a", "mark begin a", "state working", "wait go", "exit", check="test -e go", folder=here + "/a"), {"id": "b", "folder": here, "check": "echo begin b $$ >> a/marks", "after": ["a"]}]
    do(here, "add", "-", stdin=json.dumps(pieces), **here_ph)
    assert typed_("approve").returncode == 0 and typed_("set", "agents=on", "tries=1").returncode == 0
    night.engine(here, **here_ph)
    for n in 1, 2:
        bench.wait_for(lambda: len(begun(here, "a")) == n)
        bench.kill(home, signal.SIGKILL if n == 1 else signal.SIGTERM)
        bench.wait_for(lambda: "ph" in status(here, **here_ph)[0]["problem"])
        bench.wait_for(lambda: not night.alive(begun(here, "a")[-1]))
        bench.start(home, restore=True)
    bench.wait_for(lambda: len(begun(here, "a")) == 3)
    night.hold(here, "a/go")
    assert wait_end(here, **here_ph) == {"a": "passed", "b": "passed"} and ends(here, "a") == ["cut-off", "cut-off", "passed"]
    assert not night.overlaps(here, "a") and not status(here, **here_ph)[0]["problem"]
    bench.wait_for(lambda: not bench.panes(home), what="no pane left")


def check_ph_starts_nothing():
    """Intent 8. Source: ph. ph dies and comes back with its panes while no engine runs: neither an agent whose wrapper was killed nor one that had not begun is started by ph; the next engine goes on with both."""
    here, home = bench.place(), bench.second()
    path = night.gate(here)
    pieces = [agent(id, f"alone {id}", f"mark begin {id}", "state working", "wait go", "exit", check="test -e go", folder=f"{here}/{id}", project=id) for id in "ac"]
    for id in "ac":
        os.mkdir(f"{here}/{id}")
    do(here, "add", "-", stdin=json.dumps(pieces), home=home)
    for args in (("approve",), ("set", "agents=on", "tries=1")):
        assert bench.at_terminal(here, "yes", *args, home=home).returncode == 0
    night.hold(here, "inside-c-1")
    pid = night.engine(here, home=home, **path)
    night.reached(here, "inside-c-1")
    bench.wait_for(lambda: begun(here, "a"))
    night.kill(pid)
    night.kill(night.wrapper(here, "a"))
    bench.wait_for(lambda: not night.alive(begun(here, "a")[0]))
    bench.kill(home)
    night.release(here, "inside-c-1")
    bench.start(home, restore=True)
    time.sleep(3)  # what must not happen can only be waited for
    assert len(begun(here, "a")) == 1 and not begun(here, "c")
    night.engine(here, home=home, **path)
    bench.wait_for(lambda: len(begun(here, "a")) == 2 and len(begun(here, "c")) == 1)
    for id in "ac":
        night.hold(here, f"{id}/go")
    assert set(wait_end(here, home=home).values()) == {"passed"} and ends(here, "a") == ["cut-off", "passed"] and ends(here, "c") == ["passed"]


# The gaps between two steps, and what holds the program there.
GAPS = {"the start is written, nothing else is done": "before-ls", "the start is written, the pane is not open": "before-a-1", "the pane is open, the engine does not know": "after-a-1", "the pane is open, the wrapper has not begun": "inside-a-1",
        "the agent runs": None, "the agent is being ended": "ending", "the agent is over, the check is not open": "before-a-1-check", "the check is open and has not begun": "inside-a-1-check",
        "the check runs": "checking", "the check has ended, the end is not written": "judged"}


def into(here, gap, path):
    """Brings a night of two pieces into the gap and gives the process id of the engine."""
    which = GAPS[gap]
    held = which and which.split("-")[0] in ("before", "after", "inside")
    agent_ends = which in ("before-a-1-check", "inside-a-1-check", "checking", "judged")
    two(here)
    if held:
        night.hold(here, which)
    if agent_ends:
        night.hold(here, "a/go")
    pid = night.engine(here, **path)
    if held:
        night.reached(here, which)
    elif which is None:
        bench.wait_for(lambda: begun(here, "a"))
    elif which == "ending":
        bench.wait_for(lambda: begun(here, "a"))
        bench.learn()
        bench.send(night.wrapper(here, "a"), signal.SIGHUP)
    else:
        bench.wait_for(lambda: any(m[1] == "check" for m in bench.marks(here + "/a/marks")))
        if which == "judged":
            os.kill(pid, signal.SIGSTOP)
            bench.wait_for(lambda: not night.wrapper(here, "a", 1, "check"))
    return pid


def let_go(here):
    for name in os.listdir(here):
        if name.split("-")[0] in ("before", "after", "inside"):
            night.release(here, name)


def check_kill_engine_in_each_gap():
    """Intent 8. Source: processes. SIGKILL of the engine in each gap between two steps, with the call of ph still under way, and a new one: nothing is lost, the agent never works beside itself, and what had passed is not done again."""
    for gap, which in GAPS.items():
        here = bench.place()
        path = night.gate(here)
        night.kill(into(here, gap, path))
        ended = time.time()
        night.engine(here, **path)
        time.sleep(1)  # the new engine works while the old call of ph is still held
        let_go(here)
        if not os.path.exists(here + "/a/go"):
            bench.wait_for(lambda: begun(here, "a"))
            night.hold(here, "a/go")
        assert wait_end(here, **path) == {"a": "passed", "b": "passed"}, gap
        assert not night.overlaps(here, "a") and len(begun(here, "b")) == 1, (gap, bench.marks(here + "/a/marks"))
        again = ["cut-off"] if ends(here, "a")[0] == "cut-off" else []
        assert ends(here, "a") == again + ["passed"] and (not again or gap == "the agent is being ended") and len(begun(here, "a")) <= 1 + len(again), (gap, night.log(here))
        assert sum(m[1] == "check" for m in bench.marks(here + "/a/marks")) == 1 + len(again), gap
        if which == "judged":
            assert night.log(here, "end")[0]["t"] < ended, "the end has the time of the new engine and not of the check"
        bench.tidy()


def check_stop_in_each_gap():
    """Intent 10. Source: processes. conductor stop in each gap, with the engine alive and with it killed: when it has returned nothing lives and nothing starts, also when the held call of ph goes on; go brings the piece to its end."""
    for killed in False, True:
        for gap, which in GAPS.items():
            here = bench.place()
            path = night.gate(here)
            pid = into(here, gap, path)
            if killed:
                night.kill(pid)
            do(here, "stop", **path)
            where = (gap, "engine killed" if killed else "engine alive")
            program = lambda: [c for c in night.ours(here).values() if "/gate/" not in c]
            assert not program(), (where, program())
            # A program that begins and is ended at once may leave no mark, but its wrapper has said that it began.
            did = lambda: (bench.marks(here + "/a/marks"), bench.marks(here + "/b/marks"), sorted(str(p) for p in pathlib.Path(here, "data/runs").rglob("started")))
            before = did()
            let_go(here)
            if which == "judged" and not killed:
                os.kill(pid, signal.SIGCONT)
            time.sleep(1.5)
            assert not program() and did() == before, (where, program(), before, did())
            if not os.path.exists(here + "/a/go"):
                night.hold(here, "a/go")
            typed(here, "go")
            night.engine(here, **path)
            assert wait_end(here, **path) == {"a": "passed", "b": "passed"}, where
            assert set(ends(here, "a")[:-1]) <= {"stopped"} and not night.overlaps(here, "a") and len(begun(here, "b")) == 1, (where, night.log(here))
            bench.tidy()


def check_stop_before_the_wrapper_begins():
    """Intent 10. Source: processes. A pane is open and its wrapper has not begun, as with a python3 that starts slowly: when stop has returned, the pane and its process are gone, and a pane of the owner with such a name is not touched."""
    here = bench.place()
    bench.ph("new", "-n", "b-1-check", "-c", here, "--", "/bin/sleep", "600")
    path = night.gate(here)
    into(here, "the pane is open, the wrapper has not begun", path)
    do(here, "stop", **path)
    assert not night.ours(here) and list(bench.panes()) == ["b-1-check"], (night.ours(here), list(bench.panes()))


def check_stop_in_a_gap_with_a_broken_list():
    """Intent 10. Source: processes. The engine has written a start, or opened its pane; then the list breaks and stop comes: the start does not happen when the engine or the wrapper goes on, and happens after go."""
    for gap in ("the start is written, nothing else is done", "the pane is open, the wrapper has not begun"):
        here = bench.place()
        path = night.gate(here)
        into(here, gap, path)
        with open(here + "/data/log.jsonl", "a") as f:
            f.write("what is this\n")
        do(here, "stop", **path)
        let_go(here)
        assert night.quiet(here) and not begun(here, "a") and not list(pathlib.Path(here, "data/runs").rglob("started")), gap
        with open(here + "/data/log.jsonl") as f:
            good = f.read().replace("what is this\n", "")
        with open(here + "/data/log.jsonl", "w") as f:
            f.write(good)
        typed(here, "go")
        night.hold(here, "a/go")
        assert wait_end(here) == {"a": "passed", "b": "passed"} and ends(here, "a") == ["stopped", "passed"] and len(begun(here, "a")) == 1, gap
        bench.tidy()


def check_stop_with_a_hung_engine():
    """Intent 10. Source: processes. An engine that hangs with the lock of the log in its hand: stop still ends what runs, and then says that it could not change the list."""
    here = bench.place()
    two(here)
    night.engine(here)
    bench.wait_for(lambda: begun(here, "a"))
    with open(here + "/data/log.jsonl") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        begin = time.monotonic()
        r = bench.conductor(here, "stop")
        assert r.returncode == 1 and "lock" in r.stderr and time.monotonic() - begin < 45 and not night.ours(here), r


def check_folder_without_a_line():
    """Intent 8. Source: own rule. The engine died after it made the folder of an attempt and before the line: the number is passed over, and the piece runs once."""
    here = bench.place()
    os.makedirs(here + "/data/runs/a/7")
    give(here, {"id": "a", "check": "echo begin a $$ >> marks"})
    night.engine(here)
    assert wait_end(here) == {"a": "passed"} and [l["attempt"] for l in night.log(here, "start")] == [8] and len(begun(here, "a")) == 1


def check_start_without_its_right():
    """Intent 10. Source: own rule. The engine died after the line of a start and before anything else; since then there is a hold, a pause, or the agents are off: the new engine starts nothing and ends the attempt as stopped."""
    for how in ("hold", "pause", "off"):
        here = bench.place()
        path = night.gate(here)
        night.kill(into(here, "the start is written, nothing else is done", path))
        if how == "hold":
            do(here, "hold")
        elif how == "off":
            typed(here, "set", "agents=off")
        else:
            with open(here + "/data/log.jsonl", "a") as f:
                f.write('{"t": %f, "op": "pause", "until": %f}\n' % (time.time(), time.time() + 600))
        night.engine(here, **path)
        let_go(here)
        bench.wait_for(lambda: ends(here, "a"), what=how)
        time.sleep(2)  # nothing to wait for: only time can show what does not happen
        assert ends(here, "a") == ["stopped"] and not begun(here, "a"), (how, night.log(here), begun(here, "a"))
        assert not night.ours(here), (how, night.ours(here))
        bench.tidy()


def check_random_kills():
    """Intent 8. Source: make. 6 random lists; at random moments the engine, a wrapper or a program is killed: the same pieces pass, fail and are left out as with make, no agent beside itself, and what has passed never runs again."""
    r = random.Random(5)
    for i in range(6):
        here, n = bench.place(), 1 + i % 2
        many = r.randint(4, 6)
        names = [f"j{k}" for k in range(many)]
        jobs = [(x, sorted(r.sample(names[:k], min(k, r.choice((0, 1, 1, 2))))), int(r.random() < 0.2)) for k, x in enumerate(names)]
        # An agent leaves 'finished' as its last step, and the check wants it: so only work that was done to its end passes.
        give(here, *(agent(x, "ignore-hup", f"alone {x}", f"mark begin {x}", "state working", "sleep 1", "write finished", "exit", check=f"echo begin check $$ >> marks; sleep 0.5; test -e finished && exit {s}", after=after)
                     for x, after, s in jobs), all=n, tries=1)
        pid, kills = night.engine(here), 0
        done = {}
        for _ in range(6):
            time.sleep(r.uniform(0.2, 1.5))
            running = {pid: c for pid, c in night.ours(here).items()}
            wrappers = [p for p, c in running.items() if "wrapper.py" in c]
            what = r.choice(("engine", "engine", "wrapper"))
            if what == "engine":
                night.kill(pid)
                time.sleep(r.uniform(0, 1))
                pid = night.engine(here)
            elif wrappers:
                try:
                    bench.learn()
                    bench.send(r.choice(wrappers))
                except ProcessLookupError:
                    continue
            kills += 1
            for id, p in status(here)[1].items():
                if p["state"] == "passed":
                    done.setdefault(id, len(begun(here, id)))
        states, theirs = wait_end(here), make(jobs, n)
        by = lambda state: {x for x in states if states[x] == state}
        assert kills and (by("failed"), by("left-out")) == (theirs["failed"], theirs["left_out"]), (jobs, states, night.log(here))
        assert {x for x in names if begun(here, x)} == set(theirs["ran"])
        for x in names:
            assert not night.overlaps(here, x), bench.marks(f"{here}/{x}/marks")
            assert len(begun(here, x)) == done.get(x, len(begun(here, x))) and ends(here, x).count("passed") <= 1
        assert len(ends(here, x)) == sum(l["id"] == x for l in night.log(here, "start"))
        night.kill(pid, 15)
        bench.tidy()


def check_runs_are_removed():
    """Intent 8. Source: processes. The files of an attempt go away under a living agent that ignores the hangup: its wrapper ends it, the attempt is cut off, and the next begins only when the first is gone. stop waits for it as well."""
    for what in ("runs", "runs/a/1", "runs/a/1/agent"):
        here = bench.place()
        give(here, agent("a", "ignore-hup", "alone a", "mark begin a", "state working", "stay", check="false"))
        pid = night.engine(here)
        [first] = bench.wait_for(lambda: begun(here, "a"))
        shutil.rmtree(f"{here}/data/{what}")
        bench.wait_for(lambda: len(begun(here, "a")) == 2, what=what)
        assert not night.alive(first) and not night.overlaps(here, "a") and ends(here, "a") == ["cut-off"], (what, night.log(here))
        assert [l["attempt"] for l in night.log(here, "start")] == [1, 2], what
        if what != "runs/a/1/agent":
            night.kill(pid)  # stop has nobody then who would wait in its place
            shutil.rmtree(f"{here}/data/{what.replace('1', '2')}")
            do(here, "stop")
            assert not night.ours(here) and not any(map(night.alive, begun(here, "a"))), (what, night.ours(here), begun(here, "a"), night.log(here)[3:])
            assert ends(here, "a") == ["cut-off", "cut-off"] and status(here)[1]["a"]["state"] == "waiting", (what, night.log(here))
        bench.tidy()


def check_terminated_as_ph_ends():
    """Intent 8. Source: processes. SIGTERM ends the engine also when it comes just as a call of ph has ended and nobody has asked for its status yet."""
    here = bench.place()
    path = night.gate(here)
    give(here, {"id": "a", "check": "true"})
    night.hold(here, "before-a-1-check")
    pid = night.engine(here, **path)
    call = night.reached(here, "before-a-1-check")
    assert os.getpgid(call) == call
    os.kill(pid, signal.SIGSTOP)
    os.kill(pid, signal.SIGTERM)
    bench.learn()
    bench.send(call, 0)  # it is still ours, and so is its group
    os.killpg(call, signal.SIGKILL)
    bench.wait_for(lambda: subprocess.run(["/bin/ps", "-o", "stat=", "-p", str(call)], capture_output=True, text=True).stdout.startswith("Z"))
    os.kill(pid, signal.SIGCONT)
    bench.wait_for(lambda: not night.alive(pid), what="the end of the engine")
