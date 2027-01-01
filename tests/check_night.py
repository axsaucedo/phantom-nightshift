"""Checks of a night: what the engine does with agents, checks, questions, limits and the owner's hand, all from outside."""
import json, os, random, subprocess, time

import bench, night
from make_reference import make
from night import agent, begun, do, ends, give, status, typed, wait_end, wait_state


def check_done_is_not_passed():
    """Intent 5. Source: make. An agent says done although a real make fails: a new try with the end of make's output after the brief, and it passes only when make does."""
    here = bench.place()
    os.mkdir(here + "/a")
    with open(here + "/a/Makefile", "w") as f:
        f.write("test:\n\t@test $$(grep -c begin marks) -ge 2 || { echo the second part is missing; exit 3; }\n")
    give(here, agent("a", "told brief", "mark begin a", "state working", "state done", "stay", check="/usr/bin/make test"), {"id": "b", "check": "echo begin b $$ >> marks", "after": ["a"]})
    night.engine(here)
    assert wait_end(here) == {"a": "passed", "b": "passed"}
    assert ends(here, "a") == ["failed", "passed"] and len(begun(here, "a")) == 2 and len(begun(here, "b")) == 1
    told = open(here + "/a/brief").read()
    assert told.index("the second part is missing") > told.index("stay") and "Error 3" in told, told
    first = night.log(here, "end")[0]
    assert "2" in first["why"] and open(here + "/data/runs/a/1/check/output").read().count("the second part is missing") == 1, first
    starts = {(l["id"], l["attempt"]): l["t"] for l in night.log(here, "start")}
    assert starts["b", 1] > starts["a", 2] and not bench.panes() and not night.ours(here)


def check_brief_that_is_a_list():
    """Intent 5. Source: own rule. A brief that begins with '-', as a list does: the last argument of the agent begins with a line break and then has the brief unchanged, also in the second try."""
    here = bench.place()
    a = agent("a", "- the first point", "told brief", "mark begin a", "- the last point", "exit", check="n=$(grep -c begin marks); cp brief brief-$n; test $n -ge 2")
    give(here, a)
    night.engine(here)
    assert wait_end(here) == {"a": "passed"} and ends(here, "a") == ["failed", "passed"]
    first, second = (open(f"{here}/a/brief-{n}").read() for n in (1, 2))
    assert first == "\n" + a["brief"] and second.startswith(first + "\n\nYou have tried this before"), (first, second)
    assert status(here)[1]["a"]["brief"] == a["brief"]


def check_question():
    """Intent 7. Source: ph. A question shows with ph's words, lets one other piece start and not two, takes no time from the limit, and goes on when it is answered with ph send."""
    here = bench.place()
    give(here, agent("a", "mark begin a", "state working", "ask which colour?", "write colour red", "state done", "stay", timeout=6, check="test -e colour"),
         agent("b", "mark begin b", "state working", "stay"), agent("c", "mark begin c", "exit"), all=1)
    night.engine(here)
    a = wait_state(here, "a", "asking")
    assert a["why"] == "question: which colour?" and a["pane"] == "a-1" and bench.panes()["a-1"]["state"] == "blocked"
    wait_state(here, "b", "running")
    time.sleep(8)  # more than its limit
    engine, now = status(here)
    assert (now["a"]["state"], now["b"]["state"], now["c"]["state"]) == ("asking", "running", "waiting") and "all=1" in now["c"]["why"], now
    bench.ph("send", "a-1", "red", "--enter")
    assert wait_state(here, "a", "passed", "failed")["state"] == "passed" and ends(here, "a") == ["passed"]
    with open(here + "/data/runs/a/1/agent/output") as f:
        assert "answer: red" in f.read()


def check_owner_closes():
    """Intent 6. Source: ph. A real ph close of an agent, and of one that ignores the hangup: its check judges, then it begins again without a try counted. A closed check runs again as check-2."""
    here = bench.place()
    give(here, agent("a", "mark begin a", "state working", "stay", check="test $(grep -c 'begin a' marks) -ge 3"),
         agent("b", "ignore-hup", "alone b", "mark begin b", "state working", "stay"),
         {"id": "c", "check": "echo begin c $$ >> marks; while [ ! -e go ]; do sleep 0.1; done"}, tries=1)
    night.engine(here)
    for n in 1, 2, 3:
        bench.wait_for(lambda: len(begun(here, "a")) == n)
        bench.ph("close", f"a-{n}")
    bench.wait_for(lambda: begun(here, "b"))
    bench.ph("close", "b-1")
    bench.wait_for(lambda: begun(here, "c"))
    bench.ph("close", "c-1-check")
    bench.wait_for(lambda: len(begun(here, "c")) == 2)
    assert os.path.isdir(here + "/data/runs/c/1/check-2") and not night.alive(begun(here, "c")[0])
    night.hold(here, "c/go")
    assert set(wait_end(here).values()) == {"passed"}
    assert (ends(here, "a"), ends(here, "b"), ends(here, "c")) == (["cut-off", "cut-off", "passed"], ["passed"], ["passed"])
    assert not night.overlaps(here, "b") and not night.ours(here)


def check_ways_to_be_done():
    """Intent 5. Source: ph. done, error, idle after work and an end without a word lead to the check; what is left of the group has ended before it begins, a process that left the group lives on."""
    here = bench.place()
    # The check fails if the agent or its child still lives.
    gone = "! kill -0 $(cut -d' ' -f3 marks) && ! pgrep -f 'left '$PWD"
    ways = {"d": ["state done", "stay"], "e": ["state error", "stay"], "i": ["state working", "sleep 1", "state idle", "stay"], "x": ["exit 3"], "h": ["ignore-hup", "state done", "stay"]}
    give(here, *(agent(id, f"mark begin {id}", "child left", *steps, check=gone) for id, steps in ways.items()),
         agent("f", "mark begin f", "detach-child far", "exit"), agent("n", "mark begin n", "state idle", "stay", timeout=6), all=2, tries=1)
    night.engine(here)
    assert set(wait_end(here).values()) == {"passed"}, night.log(here, "end")
    assert all(len(begun(here, id)) == 1 for id in [*ways, "f", "n"])
    assert len(bench.processes(f"far {here}")) == 1
    bench.own(here + "/f/children")  # it was meant to live on, so the check ends it
    # Idle without work before it is an agent that waits for its first word: only its time ends it.
    [n] = [e["t"] - s["t"] for s in night.log(here, "start") for e in night.log(here, "end") if s["id"] == e["id"] == "n"]
    assert n >= 6, n


def check_flicker():
    """Intent 5. Source: ph. A done that lasts less than 2 s is no end."""
    here = bench.place()
    give(here, agent("a", "mark begin a", "state working", "state done", "sleep 1", "state working", "sleep 3", "write finished", "state done", "stay", check="test -e finished"), tries=1)
    night.engine(here)
    assert wait_end(here) == {"a": "passed"}, night.log(here)


def check_time():
    """Intent 6. Source: processes. An agent over its time is ended and judged; a check over its time has failed; nothing of them lives on."""
    here = bench.place()
    give(here, agent("a", "mark begin a", "state working", "stay", timeout=2), {"id": "b", "check": "echo begin b $$ >> marks; sleep 600; true", "timeout": 2})
    night.engine(here)
    assert wait_end(here) == {"a": "passed", "b": "failed"} and "time" in status(here)[1]["b"]["why"]
    assert not night.ours(here) and not [c for _, c in bench.processes("sleep 600").values() if here in c]


def check_plan_limit():
    """Intent 3. Source: own rule. A question with the words of the limit ends the agent without a check and pauses all; words that the brief has do not; a failed check with the words on the screen counts as the limit, a passed one passes."""
    here = bench.place()
    check = "echo begin check $$ >> marks; test ! -e bad"
    give(here, agent("q", "mark begin q", "print the brief says limit reached", "ask go on?", "exit", check=check),
         agent("p", "mark begin p", "state working", "ask may I print hit your limit?", "exit", check=check), all=1)
    night.engine(here)
    wait_state(here, "q", "asking")
    wait_state(here, "p", "asking")
    time.sleep(1)
    assert status(here)[0]["paused_until"] is None and not night.log(here, "pause")
    do(here, "stop")

    here = bench.place()
    # The words come out of a file, so the brief does not have them, and are broken over two lines as a narrow screen does it.
    words = lambda id: agent(id, f"mark begin {id}", "say", "state done", "stay", check=check)
    give(here, words("a"), words("b"), words("c"), {"id": "z", "check": "echo begin z $$ >> marks"}, all=1, tries=1)
    for id in "abc":
        with open(f"{here}/{id}/say", "w") as f:
            f.write("You have hit your weekly\n   limit, resets 3am\n")
    open(here + "/b/bad", "w").close()
    night.engine(here)
    wait_state(here, "a", "passed")
    wait_state(here, "b", "waiting", attempt=1)
    engine, now = status(here)
    assert ends(here, "b") == ["limit"] and "paused" in now["c"]["why"] and now["z"]["state"] == "waiting", now
    assert 3500 < engine["paused_until"] - time.time() < 3601, engine
    assert night.quiet(here) and not begun(here, "c") and not begun(here, "z")


def check_plan_limit_asks():
    """Intent 3. Source: own rule. An agent that asks with the words of the limit is ended in that look: no check, no try, and nothing that waited starts, also after a new engine."""
    here = bench.place()
    give(here, agent("a", "mark begin a", "state working", "sleep 1", "say", "ask what now?", "exit", check="echo begin check $$ >> marks; false"),
         {"id": "z", "check": "echo begin z $$ >> marks"}, all=1, tries=1)
    with open(here + "/a/say", "w") as f:
        f.write("5-hour limit reached\n")
    pid = night.engine(here)
    wait_state(here, "a", "waiting", attempt=1)
    assert ends(here, "a") == ["limit"] and [m[1] for m in bench.marks(here + "/a/marks")] == ["a"]
    night.kill(pid)
    night.engine(here)
    engine, now = status(here)
    assert engine["paused_until"] and night.quiet(here) and not begun(here, "z") and now["a"]["state"] == "waiting"


def check_hold_and_go():
    """Intent 10. Source: processes. On hold what runs finishes with its check and nothing starts; go goes on."""
    here = bench.place()
    bench.ph("new", "-n", "mine", "-c", here, "--", "/bin/sleep", "600")
    give(here, agent("a", "mark begin a", "wait go", "exit", check='test "$CONDUCTOR_PIECE" = a'), {"id": "b", "check": "echo begin b $$ >> marks"}, all=1)
    night.engine(here)
    bench.wait_for(lambda: begun(here, "a"))
    assert bench.panes()["mine"]["focused"], "the owner's focus was moved"
    do(here, "hold")
    night.hold(here, "a/go")
    wait_state(here, "a", "passed")
    assert night.quiet(here) and not begun(here, "b")
    typed(here, "go")
    assert wait_end(here) == {"a": "passed", "b": "passed"}


def check_stop_and_go():
    """Intent 10. Source: processes. stop ends an agent that ignores the hangup, a check and one that asks; nothing lives when it returns; go begins them again without a try counted."""
    here = bench.place()
    give(here, agent("a", "ignore-hup", "child near", "mark begin a", "state working", "wait go", "exit"), agent("b", "mark begin b", "ask yes or no?", "exit", check="test -e ../a/go"),
         {"id": "c", "check": "echo begin c $$ >> marks; test -e ../a/go || sleep 600"}, tries=1)
    night.engine(here)
    wait_state(here, "b", "asking")
    bench.wait_for(lambda: begun(here, "a") and begun(here, "c"))
    do(here, "stop")
    assert not night.ours(here) and not any(map(night.alive, begun(here, "a") + begun(here, "b") + begun(here, "c")))
    engine, now = status(here)
    assert engine["mode"] == "stop" and {p["state"] for p in now.values()} == {"waiting"}, now
    assert night.quiet(here)
    night.hold(here, "a/go")
    typed(here, "go")
    wait_state(here, "b", "asking")
    bench.ph("send", "b-2", "yes", "--enter")
    assert set(wait_end(here).values()) == {"passed"}
    assert all(ends(here, id) == ["stopped", "passed"] and len(begun(here, id)) == 2 for id in "abc")


def check_name_taken():
    """Intent 6. Source: ph. A pane of the owner with the name of an attempt is never touched: the attempt ends as cut off without a check, the next has another name, and stop leaves the pane open."""
    here = bench.place()
    bench.ph("new", "-n", "a-1", "-c", here, "--", "/bin/sh", "-c", "sleep 600")
    bench.ph("new", "-n", "a-2", "-c", here)  # a plain shell
    give(here, agent("a", "mark begin a", "exit", check="echo begin check $$ >> marks"))
    night.engine(here)
    assert wait_end(here) == {"a": "passed"} and ends(here, "a") == ["cut-off", "cut-off", "passed"]
    assert [m[1] for m in bench.marks(here + "/a/marks")] == ["a", "check"] and list(bench.panes()) == ["a-1", "a-2"]
    do(here, "stop")
    assert list(bench.panes()) == ["a-1", "a-2"], "stop has closed a pane of the owner"


def check_engine():
    """Intent 9. Source: processes. start returns while the engine goes on without a terminal, a second one says so, run refuses beside it, SIGTERM and SIGINT end it and leave what runs alone, and caffeinate holds the Mac awake while there is work."""
    here, awake = bench.place(), bench.ROOT + "/caffeinated"
    give(here, agent("a", "mark begin a", "wait go", "exit"))
    before = len(open(awake).read().splitlines()) if os.path.exists(awake) else 0
    out = bench.at_terminal(here, "", "start").stdout
    pid = status(here)[0]["pid"]
    assert str(pid) in out and night.alive(pid)
    assert os.getsid(pid) == pid and subprocess.run(["/bin/ps", "-o", "tty=", "-p", str(pid)], capture_output=True, text=True).stdout.strip() == "??"
    again = do(here, "start")
    assert "already" in again and status(here)[0]["pid"] == pid
    r = bench.conductor(here, "run")
    assert r.returncode == 1 and str(pid) in r.stderr, r
    [agent_pid] = bench.wait_for(lambda: begun(here, "a"))
    bench.wait_for(lambda: open(awake).read().splitlines()[before:] == [f"-i -w {pid}"])
    night.kill(pid, 15)
    assert night.alive(agent_pid) and status(here)[0]["running"] is False and status(here)[1]["a"]["state"] == "running"
    e = bench.conductor_env(here)
    p = subprocess.Popen([bench.CONDUCTOR, "run"], env=e, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    bench.wait_for(lambda: status(here)[0]["pid"] == p.pid)
    p.send_signal(2)
    assert p.wait(bench.LIMIT) == 0 and night.alive(agent_pid), p.stderr.read()
    pid = night.engine(here)
    night.hold(here, "a/go")
    assert wait_end(here) == {"a": "passed"} and len(begun(here, "a")) == 1
    bench.wait_for(lambda: not bench.processes(f"caffeinate -i -w {pid}"), what="the end of caffeinate without work")


def check_clock():
    """Intent 9. Source: ph. A real ph auto starts the engine, which outlives the run and works through the list."""
    here = bench.place()
    give(here, agent("a", "mark begin a", "wait go", "exit"))
    e = bench.conductor_env(here)
    line = f"CONDUCTOR_DIR={e['CONDUCTOR_DIR']} CONDUCTOR_TICK=0.2 {bench.CONDUCTOR} start"
    bench.ph("auto", "add", "night", "--when", "daily 03:00", "--cmd", line)
    try:
        bench.ph("auto", "run", "night")
        runs = lambda: json.loads(bench.ph("auto", "log", "night", "--json").stdout)
        bench.wait_for(lambda: runs() and runs()[0]["end"], what="the end of the run")
        assert runs()[0]["outcome"] == "ok", runs()
        bench.wait_for(lambda: begun(here, "a"))
        assert status(here)[0]["running"]
        night.hold(here, "a/go")
        assert wait_end(here) == {"a": "passed"}
    finally:
        bench.ph("auto", "rm", "night")


def check_trouble():
    """Intent 8. Source: own rule. With a broken list or without an answer from ph nothing starts, the status says why, what runs is left alone, and it goes on when it is right again. stop works with a broken list."""
    here = bench.place()
    give(here, agent("a", "mark begin a", "wait go", "exit"), {"id": "b", "check": "echo begin b $$ >> marks", "after": ["a"]}, {"id": "c", "check": "sleep 600"}, all=2)
    log = here + "/data/log.jsonl"
    night.engine(here)
    bench.wait_for(lambda: begun(here, "a"))
    with open(log, "a") as f:
        f.write("what is this\n")
    bench.wait_for(lambda: "broken" in status(here)[0]["problem"])
    night.hold(here, "a/go")
    bench.wait_for(lambda: not night.alive(begun(here, "a")[0]))
    size = os.path.getsize(log)
    time.sleep(2)
    assert os.path.getsize(log) == size and not begun(here, "b") and not os.path.exists(here + "/data/runs/a/1/check")
    do(here, "stop")
    assert not night.ours(here)
    with open(log) as f:
        good = f.read().replace("what is this\n", "")
    with open(log, "w") as f:
        f.write(good)
    bench.wait_for(lambda: not status(here)[0]["problem"])
    typed(here, "go")
    bench.wait_for(lambda: begun(here, "b"))

    here = bench.place()
    give(here, {"id": "a", "check": "echo begin a $$ >> marks"})
    os.makedirs(here + "/gate")
    with open(here + "/gate/ph", "w") as f:
        f.write(f"#!/bin/sh\n[ ! -e {here}/dead ] || exit 1\nexec {bench.PH} \"$@\"\n")
    os.chmod(f.name, 0o700)
    night.hold(here, "dead")
    path = {"PATH": here + "/gate:" + bench.env()["PATH"]}
    night.engine(here, **path)
    engine, now = status(here)
    assert "ph" in engine["problem"] and now["a"]["state"] == "waiting" and night.quiet(here) and not night.log(here, "start"), engine
    night.release(here, "dead")
    assert wait_end(here) == {"a": "passed"} and not status(here)[0]["problem"]


def check_new_log():
    """Intent 4. Source: own rule. A new list beside old runs/ uses no number twice, takes nothing from there, and starts nothing while something lives there that it does not know."""
    here = bench.place()
    give(here, agent("a", "alone a", "mark begin a", "state working", "stay"))
    pid = night.engine(here)
    bench.wait_for(lambda: begun(here, "a"))
    night.kill(pid)
    os.rename(here + "/data/log.jsonl", here + "/old")
    give(here, agent("a", "alone a", "mark begin a", "exit"))
    night.engine(here)
    bench.wait_for(lambda: "a-1" in status(here)[0]["problem"])
    assert len(begun(here, "a")) == 1 and not night.log(here, "start")
    do(here, "stop")
    typed(here, "go")
    assert wait_end(here) == {"a": "passed"} and [l["attempt"] for l in night.log(here, "start")] == [2]
    assert not night.overlaps(here, "a")


def random_pieces(r, here):
    many = r.randint(4, 10)
    names = [f"j{i}" for i in range(many)]
    jobs, pieces = [], []
    for i, x in enumerate(names):
        after, status = sorted(r.sample(names[:i], min(i, r.choice((0, 0, 1, 1, 2))))), int(r.random() < 0.25)
        jobs.append((x, after, status))
        file = here + "/marks"
        if r.random() < 0.5:
            piece = agent(x, f"mark begin {x} {file}", f"mark end {x} {file}", "exit", check=f"exit {status}")
        else:
            piece = {"id": x, "check": f"echo begin {x} $$ >> {file}; echo end {x} $$ >> {file}; exit {status}"}
        pieces.append({**piece, "after": after})
    return jobs, pieces


def check_same_as_make():
    """Intent 2. Source: make. 15 random lists through the whole program: the same pieces run, fail and are left out, each once, never more than N at once by marks, wrappers and panes, and with N = 1 in make's order. Then 2 pieces that stay until a look has seen both."""
    r = random.Random(3)
    most = 0
    for i in range(16):
        here, n = bench.place(), ((1, 2, 1, 2, 3) * 3 + (2,))[i]
        jobs, pieces = random_pieces(r, here) if i < 15 else ([("a", [], 0), ("b", [], 0)], [
            # The random pieces can be over between two looks, so these wait for the look.
            {"id": x, "check": f"echo begin {x} $$ >> {here}/marks; while [ ! -e {here}/seen ]; do sleep 0.1; done; echo end {x} $$ >> {here}/marks"} for x in "ab"])
        give(here, *pieces, all=n, tries=1)
        pid = night.engine(here)

        def over():
            nonlocal most
            wrappers = [c for c in night.ours(here).values() if "wrapper.py" in c]
            most = max(most, len(wrappers))
            if len(wrappers) > 1:
                open(here + "/seen", "w").close()
            assert len(wrappers) <= n and len(bench.panes()) <= n, (n, wrappers)
            return "waiting" not in (s := {p["state"] for p in status(here)[1].values()}) and not s & {"running", "checking"}
        bench.wait_for(over)
        states, theirs = wait_end(here), make(jobs, n)
        marks = bench.marks(here + "/marks")
        ran = [x for what, x, _ in marks if what == "begin"]
        by = lambda state: {x for x in states if states[x] == state}
        assert (by("failed"), by("left-out")) == (theirs["failed"], theirs["left_out"]) and sorted(ran) == sorted(theirs["ran"]), (jobs, states, ran, theirs)
        now = 0
        for what, *_ in marks:
            now += 1 if what == "begin" else -1
            assert now <= n, marks
        if n == 1:
            assert ran == theirs["ran"], (jobs, ran, theirs)
        night.kill(pid, 15)
    assert most > 1, "nothing ever ran beside another"


def check_pause_before_fresh():
    """Intent 3. Source: own rule. The look that finds the words of the limit after a check opens nothing: a piece whose start is written and whose pane is not open does not begin."""
    here = bench.place()
    path = night.gate(here)
    give(here, agent("x", "mark begin x", "say", "state done", "stay", check="touch incheck; while [ ! -e go ]; do sleep 0.1; done; false"), agent("z", "mark begin z", "stay"), all=1)
    with open(here + "/x/say", "w") as f:
        f.write("You have hit your weekly limit\n")
    night.hold(here, "before-z-1")
    night.engine(here, **path)
    bench.wait_for(lambda: os.path.exists(here + "/x/incheck"))
    typed(here, "set", "all=2")
    call = night.reached(here, "before-z-1")
    night.hold(here, "x/go")
    # Not only its end: as long as its wrapper is there the check counts as running, and a look then has not seen the words.
    bench.wait_for(lambda: os.path.exists(here + "/data/runs/x/1/check/exit") and not night.wrapper(here, "x", 1, "check"))
    # The engine hangs in its call for z. The call dies, so the next look is the first one that sees the end of x, and z has not begun. If that look opens z, it is held until z has begun.
    night.hold(here, "after-z-1")
    bench.learn()
    bench.send(call)
    night.release(here, "before-z-1")
    bench.wait_for(lambda: begun(here, "z") or night.log(here, "pause") and ends(here, "z"))
    time.sleep(2)  # nothing to wait for: only time can show what does not happen
    assert not night.ours(here), night.ours(here)
    assert not begun(here, "z") and (ends(here, "x"), ends(here, "z")) == (["limit"], ["stopped"]), night.log(here)


def check_folder_that_cannot_be_written():
    """Intent 8. Source: processes. The data folder cannot be written for a moment, as on a full disk: the wrapper waits until it can say how its job ended, so the job does not run again, and the engine lives on and goes on by itself once it can write."""
    here = bench.place()
    give(here, {"id": "a", "check": "echo begin a $$ >> marks; while [ ! -e go ]; do sleep 0.1; done"}, {"id": "b", "check": "echo begin b $$ >> marks", "after": ["a"]})
    pid, data = night.engine(here), here + "/data"
    job = data + "/runs/a/1/check"
    [program] = bench.wait_for(lambda: begun(here, "a"))
    try:
        os.chmod(job, 0o500)
        night.hold(here, "a/go")
        bench.wait_for(lambda: not night.alive(program))
        time.sleep(3)  # it tries several times while it cannot write
        assert night.wrapper(here, "a", 1, "check") and not os.path.exists(job + "/exit") and status(here)[1]["a"]["state"] == "checking", (night.ours(here), night.log(here))
        os.chmod(data + "/log.jsonl", 0o400)
        os.chmod(data, 0o500)
        os.chmod(job, 0o700)
        bench.wait_for(lambda: os.path.exists(job + "/exit"))
        time.sleep(3)  # it looks several times while it cannot write
        assert night.alive(pid) and not night.log(here, "end"), open(data + "/engine.log").read()
    finally:
        os.chmod(data, 0o700)
        os.chmod(job, 0o700)
        os.chmod(data + "/log.jsonl", 0o600)
    assert wait_end(here) == {"a": "passed", "b": "passed"} and status(here)[0]["pid"] == pid
    assert len(begun(here, "a")) == len(begun(here, "b")) == 1


def check_stop_that_cannot_write():
    """Intent 10. Source: processes. Nothing can be written, as on a full disk, with an engine and without one: stop still ends all that runs, says that it failed, and does its whole work once there is room."""
    for alive in True, False:
        here = bench.place()
        give(here, agent("a", "mark begin a", "stay", check="false"), {"id": "b", "check": "echo begin b $$ >> marks; sleep 600"})
        pid, data = night.engine(here), here + "/data"
        bench.wait_for(lambda: begun(here, "a") and begun(here, "b"))
        if not alive:
            night.kill(pid)
        closed = [data, data + "/log.jsonl", data + "/runs", *(f"{data}/runs/{x}" for x in ("a", "b", "a/1", "b/1", "a/1/agent", "b/1/check"))]
        try:
            for path in closed[::-1]:
                os.chmod(path, 0o500)
            r = bench.conductor(here, "stop")
            assert r.returncode == 1 and r.stderr.count("\n") == 1 and not night.ours(here), (alive, r, night.ours(here))
            assert night.quiet(here), night.ours(here)
        finally:
            for path in closed:
                os.chmod(path, 0o700)
        do(here, "stop")
        assert not night.ours(here) and status(here)[0]["mode"] == "stop", (alive, night.ours(here), night.log(here))
        # An engine may begin them again as soon as there is room, since the first stop could not write its mode.
        assert alive or len(begun(here, "a")) == len(begun(here, "b")) == 1, night.log(here)
        bench.tidy()


def check_folder_of_a_piece():
    """Intent 8. Source: exit status. A piece whose folder is gone or may not be entered fails as any other, and the rest of the list goes on."""
    here = bench.place()
    give(here, {"id": "a", "check": "true"}, {"id": "b", "check": "true"}, agent("c", "mark begin c", "exit", check="true"), {"id": "d", "check": "true", "after": ["b"]}, {"id": "e", "check": "echo begin e $$ >> marks"}, all=1)
    os.rmdir(here + "/a")
    for id in "bc":
        os.chmod(f"{here}/{id}", 0)
    try:
        night.engine(here)
        assert wait_end(here) == {"a": "failed", "b": "failed", "c": "failed", "d": "left-out", "e": "passed"}
    finally:
        for id in "bc":
            os.chmod(f"{here}/{id}", 0o700)
    engine, now = status(here)
    assert not engine["problem"] and len(ends(here, "c")) == 2 and all(here in now[id]["why"] for id in "abc"), now


def check_odd_things():
    """Intent 10. Source: processes. Plain files, links to nowhere and files without sense in runs/ are no attempts: stop still ends all that runs, and the engine goes on beside them."""
    here = bench.place()
    give(here, {"id": "a", "check": "echo begin a $$ >> marks; sleep 600"}, {"id": "b", "check": "true"}, {"id": "c", "check": "true"}, all=1)
    night.engine(here)
    bench.wait_for(lambda: begun(here, "a"))
    runs = here + "/data/runs"
    for folder in ("0", "b", "old/1/check", "old/2/check", "old/3"):
        os.makedirs(f"{runs}/{folder}")
    for name, text in {"0/1": "", ".DS_Store": "", "c": "", "b/1": "", "old/1/check/started": "", "old/2/check/started": "1", "old/2/check/exit": "{", "old/3/agent": ""}.items():
        with open(f"{runs}/{name}", "w") as f:
            f.write(text)
    os.symlink("nowhere", runs + "/old/4")
    r = bench.conductor(here, "stop")
    assert r.returncode == 0 and not night.ours(here), r
    assert status(here)[1]["a"]["state"] == "waiting" and night.log(here, "end")[0]["result"] == "stopped"
    do(here, "rm", "a")
    typed(here, "go")
    assert wait_state(here, "b", "passed")["attempt"] == 2
    # What stands in the place of a piece's folder is not removed: the piece waits, and the status says why.
    bench.wait_for(lambda: "runs/c" in status(here)[0]["problem"])
    os.remove(runs + "/c")
    assert wait_end(here) == {"b": "passed", "c": "passed"} and not status(here)[0]["problem"]


def check_big_output():
    """Intent 6. Source: processes. 100 MB of output of a check that fails cost the engine no memory, and the next try is told the end of it. A brief of 150 KB arrives whole."""
    here = bench.place()
    give(here, agent("a", "told brief", "mark begin a", "long " * 30_000, "exit", check="yes | head -c 100000000; echo the last words; exit 1"))
    pid, most = night.engine(here), 0

    def over():
        nonlocal most
        most = max(most, int(subprocess.run(["/bin/ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout or 0))
        return len(ends(here, "a")) == 2
    bench.wait_for(over)
    assert most < 100_000, f"{most} KB"
    told = open(here + "/a/brief").read()
    assert told.count("long ") == 30_000 and "the last words" in told and "the last words" in status(here)[1]["a"]["why"]


def check_clock_that_jumps():
    """Intent 6. Source: spec. A clock that jumped by three hours, seen in the times of the files, ends no healthy agent and no check; the seconds that count are those of the clock that stands still in sleep, CLOCK_UPTIME_RAW."""
    assert abs(time.monotonic() - time.clock_gettime(time.CLOCK_UPTIME_RAW)) < 1
    here = bench.place()
    give(here, agent("a", "mark begin a", "state working", "wait go", "exit", check="echo begin check $$ >> marks; while [ ! -e on ]; do sleep 0.1; done", timeout=60), tries=1)
    night.engine(here)
    for job, many in (("agent", 1), ("check", 2)):
        bench.wait_for(lambda: len(bench.marks(here + "/a/marks")) == many)
        past = time.time() - 3 * 3600
        for name in os.listdir(f"{here}/data/runs/a/1/{job}"):
            os.utime(f"{here}/data/runs/a/1/{job}/{name}", (past, past))
        time.sleep(2)
        assert night.ours(here) and not os.path.exists(f"{here}/data/runs/a/1/{job}/over"), job
        night.hold(here, "a/" + {"agent": "go", "check": "on"}[job])
    assert wait_end(here) == {"a": "passed"} and ends(here, "a") == ["passed"]
