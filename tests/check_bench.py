"""Checks of the bench itself. Intent 0 is the bench."""
import os, signal, subprocess, sys, time

import bench
from make_reference import make


def brief(*steps):
    return "\n".join(steps)


def check_stand_in_states():
    """Intent 0. Source: ph. A stand-in is seen working, blocked with its message, and done."""
    here = bench.place()
    bench.ph("new", "-n", "states", "-c", here, "--", "claude", "--model", "m-1", brief(
        "no step at all", "mark begin s", "state working", "wait 1", "state blocked which colour?", "wait 2", "state done", "mark end s", "stay"))
    pane = lambda: bench.panes()["states"]
    bench.wait_for(lambda: pane()["state"] == "working")
    open(here + "/1", "w").close()
    bench.wait_for(lambda: pane()["state"] == "blocked")
    assert (pane()["kind"], pane()["message"]) == ("question", "which colour?"), pane()
    open(here + "/2", "w").close()
    bench.wait_for(lambda: pane()["state"] == "done")
    assert [m[:2] for m in bench.marks(here + "/marks")] == [("begin", "s"), ("end", "s")]


def check_exit_status():
    """Intent 0. Source: exit status. A stand-in ends as its brief says, and does nothing after that."""
    here = bench.place()
    agent = f"{bench.ROOT}/bin/{bench.AGENTS[1]}"
    run = lambda *steps: subprocess.run([agent, "--model", "m-1", brief(*steps)], cwd=here, env=bench.env(), stdout=subprocess.DEVNULL).returncode
    assert run("exit 3", "write late x") == 3
    assert run("sleep well", "wait", "the check said: 2 of 3 failed", "write a.txt some text") == 0
    assert open(here + "/a.txt").read() == "some text\n"
    assert not os.path.exists(here + "/late")


def check_children():
    """Intent 0. Source: processes. A child stays in the group of its stand-in, a detached one does not, and tidy ends both."""
    here = bench.place()
    bench.ph("new", "-n", "parent", "-c", here, "--", "copilot", "--model", "m-1", brief("ignore-hup", "child near", "detach-child far", "mark begin c", "stay"))
    pid = bench.wait_for(lambda: bench.marks(here + "/marks"))[0][2]
    group = lambda name: [g for g, command in bench.processes(f"{name} {here}").values()]
    parent = bench.processes(bench.ROOT + "/bin/copilot")[pid][0]
    assert group("near") == [parent] and len(group("far")) == 1 and group("far") != [parent]
    bench.tidy()
    assert not bench.processes(here) and "parent" not in bench.panes()


def fails():
    """What tidy says when it fails."""
    try:
        bench.tidy()
    except RuntimeError as e:
        return str(e)
    raise AssertionError("tidy found nothing left over")


def check_stranger_is_named_and_lives():
    """Intent 0. Source: processes. A process that left its group and lost its parent is not known: tidy fails with its id and command and does not end it, also when its number was known with another start time. Its own word on its id is what ends it."""
    here = bench.place()
    bench.ph("new", "-n", "parent", "-c", here, "--", "copilot", "--model", "m-1", brief("detach-child far", "exit"))
    [(_, _, pid)] = bench.wait_for(lambda: bench.marks(here + "/children"))
    bench.wait_for(lambda: bench.table()[pid][0] == 1, what="the end of its parent")
    said = fails()
    assert f"{pid} far {here}" in said and os.getpgid(pid) == pid, said
    bench.known[pid] = "Thu Jan  1 00:00:00 1970"
    bench.tidy()  # one stray fails one check and not all that follow
    try:
        bench.send(pid)
    except ProcessLookupError:
        pass
    assert pid in bench.processes(f"far {here}")
    bench.own(here + "/children")
    bench.tidy()
    assert not bench.processes(f"far {here}")


def check_number_of_a_stranger():
    """Intent 0. Source: processes. A file of the program has the number of the bench or of one of its parents, or 1, 0 or a negative one, which would end far more than the check: nothing of it becomes ours, also when they are as young as the bench."""
    here = bench.place()
    os.makedirs(here + "/data/runs/a/1/check")
    files = here + "/data/runs/a/1/check/started", here + "/data/engine.json"
    line = bench.parents(bench.table())
    assert line[:2] == [os.getpid(), os.getppid()] and 1 in line, line
    made = os.stat(bench.MARK).st_mtime
    os.utime(bench.MARK, (0, 0))  # as if the bench were older than all of them, so that only the number can tell
    # Only learned and not ended, so that this check does no harm when it fails.
    try:
        for pid in {*line, 1, 0, -1}:
            for path, text in zip(files, (str(pid), '{"pid": %d, "problem": ""}' % pid)):
                with open(path, "w") as f:
                    f.write(text)
            ours = bench.learn()
            assert not {*line, 1, 0, -1} & (set(ours) | set(bench.known)), (pid, ours)
    except AssertionError:
        bench.known.clear()  # before tidy() ends what was taken for ours. A daemon is known by its file
        raise
    finally:
        os.utime(bench.MARK, (made, made))
        for path in files:
            os.remove(path)


def check_time_of_a_stranger():
    """Intent 0. Source: processes. A number in a file counts only for a process that was born after the bench and before the file."""
    path = bench.place() + "/number"
    open(path, "w").close()
    made = os.stat(bench.MARK).st_mtime
    p = subprocess.Popen(["/bin/sleep", "600"])
    try:
        rows, now = bench.table(), time.time()
        took = []
        for mark, file in ((made, now + 5), (now + 5, now + 5), (made, made - 5)):
            os.utime(bench.MARK, (mark, mark))
            os.utime(path, (file, file))
            took.append(bench.note(rows, p.pid, path))
        assert took == [True, False, False], took
    finally:
        os.utime(bench.MARK, (made, made))
        p.kill()
        p.wait()


def check_end_in_its_own_pane():
    """Intent 0. Source: ph. A bench that runs in a pane of the daemon, as 'demo end' does in the playground, knows the daemon, which is a parent of it, and does not count itself."""
    here = bench.place()
    program = f"""if True:
        import atexit, os, sys
        sys.path.insert(0, {bench.TESTS!r})
        import bench
        atexit.unregister(bench.at_exit)
        ours = bench.learn()
        with open({here!r} + "/new", "w") as f:
            print(*ours, "me", os.getpid(), file=f)
        os.rename({here!r} + "/new", {here!r} + "/ours")"""
    bench.ph("new", "-n", "inside", "-c", here, "--", "/usr/bin/env", "BENCH_ROOT=" + bench.ROOT, sys.executable, "-c", program)
    bench.wait_for(lambda: os.path.exists(here + "/ours"))
    with open(here + "/ours") as f:
        *ours, _, me = f.read().split()
    assert str(bench.daemons[bench.MAIN].pid) in ours and me not in ours, (ours, me)


def check_no_real_agent():
    """Intent 0. Source: own rule. A pane finds only our stand-ins, and no other socket or PATH is taken."""
    here = bench.place()
    bench.ph("new", "-n", "path", "-c", here, "--", "/bin/sh", "-c",
             'for a in claude codex copilot ph; do type -a $a; done > found; echo "$PATH" | tr : "\\n" > path; echo "$PH_SOCK" > sock; mv sock done')
    bench.wait_for(lambda: os.path.exists(here + "/done"))
    found = [l.split(" is ")[1] for l in open(here + "/found").read().splitlines()]
    assert found == [f"{bench.ROOT}/bin/{a}" for a in ("claude", "codex", "copilot", "ph")], found
    assert open(here + "/path").read().split() == [bench.ROOT + "/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    assert open(here + "/done").read().strip() == bench.MAIN + "/s"
    real = here + "/claude"
    open(real, "w").close()
    os.chmod(real, 0o700)
    for bad in ({"PH_SOCK": os.path.dirname(bench.ROOT) + "/other/s"}, {"PH_SOCK": bench.ROOT + "/../other/s"}, {"PATH": here + ":/usr/bin"}):
        try:
            bench.env(**bad)
        except RuntimeError:
            continue
        raise AssertionError(f"taken: {bad}")


def check_nothing_is_left():
    """Intent 0. Source: processes. After the end of a bench, and after SIGTERM and SIGINT, no process and no folder of it is left."""
    bench.stop()  # one daemon at a time: the program below has its own
    program = """if True:
        import bench, sys
        here = bench.place()
        bench.ph("new", "-n", "x", "-c", here, "--", "claude", "--model", "m-1", "ignore-hup\\ndetach-child\\nmark begin x\\nstay")
        bench.wait_for(lambda: bench.marks(here + "/marks"))
        print(bench.ROOT, len(bench.processes(bench.ROOT + "/")), flush=True)
        sys.stdin.read()"""
    for how in (None, signal.SIGTERM, signal.SIGINT):
        p = subprocess.Popen([sys.executable, "-c", program], cwd=bench.TESTS, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        root, many = p.stdout.readline().split()
        assert int(many) >= 3 and os.path.exists(root), (root, many)  # the daemon, the stand-in and its child were there
        if how:
            p.send_signal(how)
        p.communicate("")
        assert not bench.processes(root) and not os.path.exists(root), (how, bench.processes(root))


def check_foreign_root():
    """Intent 0. Source: processes. A BENCH_ROOT that the bench did not make is refused: nothing that names it is killed, and it is not deleted."""
    root = bench.place() + "/foreign"
    os.makedirs(root)
    open(root + "/kept", "w").close()
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)", root + "/x"])
    program = """if True:
        import bench
        for use in bench.place, bench.start, bench.install, bench.tidy, bench.stop:
            try:
                use()
            except (RuntimeError, FileExistsError) as e:
                print(use.__name__, e, flush=True)"""
    try:
        p = subprocess.run([sys.executable, "-c", program], cwd=bench.TESTS, env=dict(os.environ, BENCH_ROOT=root), capture_output=True, text=True)
        assert [l.split()[0] for l in p.stdout.splitlines()] == ["place", "start", "install", "tidy", "stop"], p
        assert "is not a folder that the bench made" in p.stdout, p
        assert other.poll() is None and os.listdir(root) == ["kept"], (other.poll(), os.listdir(root))
    finally:
        other.kill()
        other.wait()


def check_running_a_program():
    """Intent 0. Source: exit status. A small script in place of the conductor is run plainly and at a terminal. What it leaves behind has only a file of ours open: tidy names it and lets it live, and ends it by the id that the script wrote down."""
    here, real = bench.place(), bench.CONDUCTOR
    bench.CONDUCTOR = here + "/conductor"
    with open(bench.CONDUCTOR, "w") as f:
        f.write("""#!/bin/sh
trap "" HUP
[ -t 0 ] && [ -t 1 ] && echo terminal && echo "Type yes to approve"
read answer
echo "$1 $answer in $CONDUCTOR_DIR"
(cd /; exec /bin/sh -c 'sleep 600; : conductor') 9> "$CONDUCTOR_DIR.lock" > /dev/null 2>&1 < /dev/null &
echo "child sleeper $!" >> children
exit 5
""")
    os.chmod(bench.CONDUCTOR, 0o700)
    try:
        plain = bench.conductor(here, "x", stdin="no\n")
        assert (plain.returncode, plain.stdout) == (5, f"x no in {here}/data\n"), plain
        typed = bench.at_terminal(here, "yes", "approve")
        assert typed.returncode == 5 and "terminal\n" in typed.stdout and f"approve yes in {here}/data\n" in typed.stdout, typed
        pids = [pid for *_, pid in bench.marks(here + "/children")]
        both = lambda: len(pids) == 2 and set(pids) <= set(bench.processes("sleep 600; : conductor"))
        bench.wait_for(both, limit=20)
        said = fails()
        assert both() and all(str(pid) in said for pid in pids), said
        bench.own(here + "/children")
        bench.tidy()
        assert not bench.processes("sleep 600; : conductor")
    finally:
        bench.CONDUCTOR = real


def check_second_daemon():
    """Intent 0. Source: ph. A second daemon can be killed and brought back, with the pane that has a session id run again."""
    here = bench.place()
    home = bench.second()
    bench.ph("new", "-n", "again", "-c", here, "--", "claude", "--session-id", "s-1", "--model", "m-1", "mark begin r\nstay", home=home)
    begun = lambda n: len(bench.marks(here + "/marks")) == n
    bench.wait_for(lambda: begun(1))
    bench.kill(home)
    assert bench.ph("ls", home=home, ok=False).returncode == 1
    bench.start(home, restore=True)
    bench.wait_for(lambda: begun(2))
    assert "again" in bench.panes(home)


def check_make_by_hand():
    """Intent 0. Source: make. Three lists with an answer worked out by hand from what a makefile means."""
    for pieces, order, failed, left_out in (
        ([("a", [], 0), ("b", ["a"], 1), ("c", ["b"], 0), ("d", ["c"], 0)], "ab", "b", "cd"),
        ([("a", [], 0), ("b", ["a"], 1), ("c", ["a"], 0), ("d", ["b", "c"], 0)], "abc", "b", "d"),
        ([("a", [], 1), ("b", [], 0), ("c", [], 1), ("d", ["b"], 0), ("e", ["b", "c"], 0)], "abcd", "ac", "e"),
    ):
        for n in 1, 2:
            r = make(pieces, n)
            assert (set(r["ran"]), r["failed"], r["left_out"]) == (set(order), set(failed), set(left_out)), (n, r)
            assert len(r["ran"]) == len(order) and r["most"] <= n, (n, r)
        assert make(pieces, 1)["ran"] == list(order)


def check_make_ignores_outer_flags():
    """Intent 0. Source: make. The flags of 'make -n test' do not reach the make that judges."""
    os.environ["MAKEFLAGS"] = "n"
    try:
        assert make([("a", [], 0)], 1)["ran"] == ["a"]
    finally:
        del os.environ["MAKEFLAGS"]
