"""Real events under a running engine: other programs that change the list at a bad moment."""
import json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bench
from bench import World, problem

VIM = ["/usr/bin/vim", "-N", "-u", "NONE", "-i", "NONE", "-n", "-es"]


def check_log_edited_by_real_programs():
    """Intent 4. Source: own rule. sed and vim put a new log in place of the old, cp writes into it with the same size: each breaks it.

    Each edited piece waits for a gate of its own, a check that ends when a file is there. So the engine has read the
    list before the edit, and could start the piece after it.
    """
    with World() as w:
        names = ("by-sed", "by-vim", "by-cp1")
        for n in names:
            w.add(w.piece("gate-" + n, agent=None, check=f"mark gate-{n}; until [ -e {w.dir}/{n} ]; do sleep 0.1; done"),
                  w.piece(n, agent=None, after=["gate-" + n]))
        w.add(w.piece("good", agent=None, after=list(names)))
        w.approve()
        gates = ["gate-" + n for n in names]
        w.engine().only(*gates)

        def run(*args):
            r = subprocess.run(args, env=bench.env(), cwd=w.dir, stdin=subprocess.DEVNULL, capture_output=True, timeout=bench.LONG)
            return f"{args[0]} ended with {r.returncode}: {r.stderr!r}"

        def cp(old, new, log):
            with open(w.dir + "/copy", "wb") as f:
                f.write(w.bytes().replace(old.encode(), new.encode()))
            return run("/bin/cp", w.dir + "/copy", log)
        edit = {"by-sed": lambda old, new, log: run("/usr/bin/sed", "-i", "", f"s/{old}/{new}/", log),
                "by-vim": lambda old, new, log: run(*VIM, "-c", f"%s/{old}/{new}/", "-c", "wq", log), "by-cp1": cp}
        ran = list(gates)
        for n in names:
            old, new, was = f'"mark {n}"', '"mark evil-1"', os.stat(w.log)
            said = edit[n](old, new, w.log)
            now = os.stat(w.log)
            assert new.encode() in w.bytes(), f"the log was not changed: {said}"
            assert now.st_size == was.st_size and (now.st_ino == was.st_ino) == (n == "by-cp1"), f"{n} wrote in another way than meant"
            open(f"{w.dir}/{n}", "w").close()
            w.looks(problem, *ran)
            edit[n](new, old, w.log)
            ran.append(n)
            w.only(*ran, may=["good"])  # it waits for all three
        w.only(*ran, "good")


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
        shown = set()  # approve ends with 1 if one of the pieces changed, and approves the others all the same
        while adder.poll() is None:
            shown |= {m.decode() for m in re.findall(rb"mark (raced-v\d+|extra-\d+)", w.person("approve")[1])}
        yes = sum(json.loads(l)["op"] == "approve" for l in w.lines())
        assert yes >= 2 and shown, f"only {yes} approvals beside {rounds} adds: this check tested nothing"
        w.settle(*shown, "raced")
        w.add(w.piece("good", agent=None))
        w.approve("good")
        w.only("good", may=[*shown, "raced"])
        assert not problem(w.status()), f"the two left a broken list: {problem(w.status())}"
