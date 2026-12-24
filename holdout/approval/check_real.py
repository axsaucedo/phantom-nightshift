"""Real events under a running engine: other programs that change the list at a bad moment."""
import json, os, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bench
from bench import TICK, World

VIM = ["/usr/bin/vim", "-N", "-u", "NONE", "-i", "NONE", "-n", "-es"]


def check_log_edited_by_real_programs():
    """Intent 4. Source: own rule. sed and vim put a new log in place of the old, cp writes into it: edited pieces stay out."""
    with World() as w:
        w.add(*(w.piece(n, agent=None) for n in ("by-sed", "by-vim", "by-cp1", "good")))
        w.approve()
        w.command("hold")
        w.engine().looks(lambda s: s["engine"]["mode"] == "hold" and len(s["pieces"]) == 4)

        def edited(new, *args):
            r = subprocess.run(args, env=bench.env(), cwd=w.dir, stdin=subprocess.DEVNULL, capture_output=True, timeout=bench.LONG)
            assert new.encode() in w.bytes(), f"{args[0]} did not change the log: {r.returncode} {r.stderr!r}"
            time.sleep(5 * TICK)  # the engine sees each edit by itself
        size, inode = os.stat(w.log).st_size, os.stat(w.log).st_ino
        edited("evil-1", "/usr/bin/sed", "-i", "", "s/mark by-sed/mark evil-1/", w.log)
        assert os.stat(w.log).st_ino != inode, "sed did not replace the file, so this check tested nothing"
        edited("evil-2", *VIM, "-c", "%s/mark by-vim/mark evil-2/", "-c", "wq", w.log)
        inode = os.stat(w.log).st_ino
        with open(w.dir + "/copy", "wb") as f:
            f.write(w.bytes().replace(b"mark by-cp1", b"mark evil-3"))
        edited("evil-3", "/bin/cp", w.dir + "/copy", w.log)
        now = os.stat(w.log)
        assert (now.st_size, now.st_ino) == (size, inode), "cp did not write in place with the same size"
        w.must("go")
        w.only("good")


def check_add_races_approve():
    """Intent 4. Source: own rule. A second program adds pieces all the time while a person approves: only what was shown runs."""
    with World() as w:
        rounds = 20
        for n in range(rounds):
            with open(f"{w.dir}/{n}.json", "w") as f:
                json.dump([w.piece("raced", agent=None, check=f"mark raced-v{n}"), w.piece(f"extra-{n}", agent=None)], f)
        w.command("add", w.dir + "/0.json")
        w.engine().looks(lambda s: len(s["pieces"]) == 2)
        # An add may be refused, because the piece runs just then.
        loop = f'n=1; while [ $n -lt {rounds} ]; do "$0" add "$1/$n.json"; n=$((n+1)); done'
        with open(w.dir + "/adder.log", "w") as out:
            adder = subprocess.Popen(["/bin/sh", "-c", loop, bench.BIN, w.dir], env=bench.env(CONDUCTOR_DIR=w.data), cwd=w.dir,
                                     stdin=subprocess.DEVNULL, stdout=out, stderr=out)
        shown, yes = set(), 0
        while adder.poll() is None:
            code, text = w.person("approve")
            if code == 0:
                yes += 1
                shown |= {m.decode() for m in re.findall(rb"mark (raced-v\d+|extra-\d+)", text)}
        assert yes >= 2 and shown, f"only {yes} approvals beside {rounds} adds: this check tested nothing"
        w.settle(*shown, "raced")
        w.add(w.piece("good", agent=None))
        w.approve("good")
        w.only("good", may=[*shown, "raced"])
        assert all(isinstance(json.loads(l), dict) for l in w.lines())
