# Question 4: cases where make is surprising. Each line says what we expect of 3.81 now, so a rerun shows a change.
import os
from makeref import CLEAN, Run

wrong = 0


def case(title, r, starts, code, words=""):
    global wrong
    ok = sorted(r.starts) == sorted(starts) and r.code == code and words in r.out
    wrong += not ok
    print(f"{'ok' if ok else 'WRONG':5} {title}: started {r.starts}, exit code {r.code}" + ("" if ok else "\n" + r.out))


two = [("a", [], 0), ("b", ["a"], 0)]
free = [("a", [], 3), ("b", ["a"], 0), ("c", [], 0)]
case("a job that exits 3 gives exit code 2, and 3 stands only in the words", Run(free, 1), ["a", "c"], 2, "[a] Error 3")
case("without -k all stops", Run(free, 1, flags=()), ["a"], 2)
kill = lambda t: t.replace("\nb: a", "\n\tkill -9 $$$$\nb: a", 1)
case("a job killed by a signal counts as failed", Run([("a", [], 0), *free[1:]], 1, change=kill), ["a", "c"], 2, "[a] Killed: 9")
case("a circle is cut and all of it runs, exit code 0", Run([("a", ["b"], 0), ("b", ["a"], 0)], 1), ["a", "b"], 0, "dependency dropped")
case("an unknown dependency leaves its piece out", Run([("a", ["x"], 0), ("b", [], 0)], 1), ["b"], 2, "No rule to make target")
case("the same dependency named twice runs once", Run([("a", [], 0), ("b", ["a", "a"], 0)], 1), ["a", "b"], 0)
case("two pieces with one name: only the last runs, exit code 0", Run([("a", [], 1), ("a", [], 0)], 1), ["a"], 0, "overriding commands")
case("a file with the name of a piece, no .PHONY: the piece does not run, exit code 0",
     Run(two, 1, files=["a"], change=lambda t: t.split("\n", 1)[1]), ["b"], 0)
case("a name with '=' is read as a variable: the piece does not run, exit code 0", Run([("a", [], 0), ("x=1", [], 0)], 1), ["a"], 0)
case("inside an outer make -n nothing runs, exit code 0", Run(two, 1, env=CLEAN | {"MAKEFLAGS": "n"}), [], 0)

wide = [(x, [], 0) for x in "abcdefgh"]
r = Run([("c", ["b"], 0), ("b", ["a"], 0), ("a", [], 1)], 1)
case(f"b and c are left out, make's words name only {sorted(r.said_left)}", r, ["a"], 2)
wrong += r.said_left != {"c"}
print(f"load average {os.getloadavg()[0]:.0f}")
r = Run(wide, 4, extra={x: 4 for x in "abcdefgh"})
case(f"-j4 does not look at the load, {r.most} at once", r, "abcdefgh", 0)
r = Run(wide, 4, flags=("-k", "-l", "1"), spin=2000)
case(f"-j4 -l 1 does, {r.most} at once", r, "abcdefgh", 0)
print(f"{wrong} not as expected")
raise SystemExit(bool(wrong))
