"""How the engine comes up and goes."""
import json, os, signal, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from night import STAY, Night, bench, lives, table, until


def check_start_twice():
    """Intent 8. Source: processes. start called again, and twice at once, gives one engine, and each piece runs once."""
    with Night() as w:
        w.ready(w.job("one", "/bin/sleep 1"), w.job("two"), all=1)
        w.start()
        pid = w.pid()
        assert pid and pid in table(), "start came back and no engine runs"
        r = w.start()
        assert (r.stdout + r.stderr).strip() and w.pid() == pid, f"a second start said {r.stdout + r.stderr!r} and the engine is {w.pid()}, not {pid}"
        w.came_to(one=("passed", "check"), two=("passed", "check"))
        w.end_started()
        w.add(w.job("three", "/bin/sleep 1"), w.job("four"))
        w.approve()
        both = [subprocess.Popen([bench.BIN, "start"], env=bench.env(CONDUCTOR_DIR=w.data), stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _ in range(2)]
        assert [p.wait(bench.LONG) for p in both] == [0, 0], "one of two starts at once failed"
        w.came_to(three=("passed", "check"), four=("passed", "check"))
        w.end_started()
        for _ in range(5):  # a second engine would now show itself
            assert w.pid() is None, "a second engine was there"
            time.sleep(0.2)


def check_start_from_a_pipe():
    """Intent 8. Source: processes. conductor start | cat comes back at once, since the engine does not keep the pipe open."""
    with Night() as w:
        w.ready(w.job("one"), all=1)
        w.started = True
        try:
            r = subprocess.run(["/bin/sh", "-c", '"$0" start 2>&1 | /bin/cat', bench.BIN], env=bench.env(CONDUCTOR_DIR=w.data), cwd=w.dir,
                               stdin=subprocess.PIPE, capture_output=True, timeout=30)
        except subprocess.TimeoutExpired:
            raise AssertionError("start in a pipe did not come back in 30 s: something keeps the pipe open")
        assert r.returncode == 0 and w.pid() in table(), f"no engine after start in a pipe: {r.stdout!r}"
        w.came_to(one=("passed", "check"))


def check_start_by_ph_auto():
    """Intent 8. Source: ph. A real run of ph auto starts the engine, the run is over with ok, and the engine lives on."""
    with Night() as w:
        w.ready(w.job("one", "/bin/sleep 2"), all=1)
        w.started = True
        bench.ph("auto", "add", "night", "--when", "weekly sat 09:00", "-c", w.dir, "--cmd", f"CONDUCTOR_DIR={w.data} {bench.BIN} start")
        try:
            bench.ph("auto", "run", "night")
            run = until("the run of ph auto is over", lambda: [x for x in json.loads(bench.ph("auto", "log", "night", "--json").stdout) if x["outcome"]])
            assert (run[-1]["outcome"], run[-1]["exit"]) == ("ok", 0), f"ph says {run[-1]}"
            pid = w.pid()
            time.sleep(3)  # ph ends what is left of a closed pane after a second
            assert pid and w.pid() == pid and pid in table(), "the engine did not outlive the run"
            w.came_to(one=("passed", "check"))
        finally:
            bench.ph("auto", "rm", "night", ok=False)


def check_engine_ends_politely():
    """Intent 8. Source: processes. SIGTERM and SIGINT end the engine, the agent works on, and the next engine takes it up."""
    with Night() as w:
        wait = "until [ -e go ]; do /bin/sleep 0.1; done; job end {0} agent $$; state done; " + STAY
        w.ready(w.agent("a", wait.format("a")), w.agent("b", wait.format("b")), all=1)
        for id, sig in (("a", signal.SIGTERM), ("b", signal.SIGINT)):
            pid = w.engine().begun(id, "agent")
            w.proc.send_signal(sig)
            w.proc.wait(30)
            assert w.status()["engine"]["running"] is False, "the status says that the engine still runs"
            time.sleep(1)
            assert lives(pid), f"the agent ended with the engine on {sig!r}"
            w.touch(id, "go")
        w.engine().came_to(a=("passed", "agent", "check"), b=("passed", "agent", "check"))


def check_broken_list_leaves_what_runs():
    """Intent 8. Source: processes. While the list is broken what runs is left alone, and it is taken up when the list is right."""
    with Night() as w:
        w.ready(w.agent("a", "until [ -e go ]; do /bin/sleep 0.1; done; job end a agent $$; state done; " + STAY), w.job("b", after=["a"]), all=1)
        pid = w.engine().begun("a", "agent")
        w.append(b"broken\n")
        w.problem()
        w.nothing_new()
        assert lives(pid), "a broken line ended the agent"
        w.replace(w.bytes().replace(b"broken\n", b""))
        w.touch("a", "go")
        w.came_to(a=("passed", "agent", "check"), b=("passed", "check"))
