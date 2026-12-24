# Question 1: small lists whose answer is worked out by hand from the GNU make manual, before any scheduler is used.
# man make, -k: "While the target that failed, and those that depend on it, cannot be remade, the other dependencies of
# these targets can be processed all the same." -j: the number of jobs to run at once.
# That dependencies come first, and each target is made once, is what a makefile means; the full manual is not installed.
from makeref import Run, judge

# name, list, failed, left out, order with one job at a time
CASES = [
    ("chain", [("a", [], 0), ("b", ["a"], 0), ("c", ["b"], 0)], "", "", "abc"),
    ("chain, middle fails", [("a", [], 0), ("b", ["a"], 1), ("c", ["b"], 0), ("d", ["c"], 0)], "b", "cd", "ab"),
    ("diamond", [("a", [], 0), ("b", ["a"], 0), ("c", ["a"], 0), ("d", ["b", "c"], 0)], "", "", "abcd"),
    ("diamond, one side fails", [("a", [], 0), ("b", ["a"], 1), ("c", ["a"], 0), ("d", ["b", "c"], 0)], "b", "d", "abc"),
    ("failure beside a free branch", [("a", [], 1), ("b", ["a"], 0), ("c", [], 0), ("d", ["c"], 0)], "a", "b", "acd"),
    ("shared dependency", [("a", [], 0), ("b", ["a"], 0), ("c", ["a"], 0), ("d", ["a"], 0)], "", "", "abcd"),
    ("shared dependency fails", [("a", [], 1), ("b", ["a"], 0), ("c", ["a"], 0), ("d", [], 0)], "a", "bc", "ad"),
    ("dependency listed later", [("b", ["a"], 0), ("a", [], 0)], "", "", "ab"),
    ("several goals, two fail", [("a", [], 1), ("b", [], 0), ("c", [], 1), ("d", ["b"], 0), ("e", ["b", "c"], 0)], "ac", "e", "abcd"),
    ("wide", [(x, [], 0) for x in "abcdef"], "", "", "abcdef"),
]

wrong = 0
for name, jobs, failed, left, order in CASES:
    for n in 1, 2, 3, 4:
        r = Run(jobs, n)
        bad = judge(jobs, n, r, set(failed), set(left))
        if n == 1 and r.launched != list(order):
            bad.append(f"order {r.launched}")
        wrong += bool(bad)
        print(f"{'WRONG' if bad else 'ok':5} N={n} {name}: started {''.join(r.starts)}, at most {r.most} at once {bad or ''}")
print(f"{len(CASES)} lists by hand, N = 1 to 4, {len(CASES) * 4} runs, {wrong} wrong")

# The limit. A tiny job can end before the next one has begun, so here each job holds until K have started:
# the run can only end if make really runs K at once, and a make that ran more would show it in the marks.
wide = [(x, [], 0) for x in "abcdefgh"]
hold = lambda k: {j[0]: k for j in wide}
for n in 1, 2, 3, 4:
    r = Run(wide, n, extra=hold(n))
    bad = judge(wide, n, r, set(), set()) + ([] if r.most == n else ["limit not reached"])
    wrong += bool(bad)
    print(f"limit N={n}: {r.most} at once {bad or 'ok'}")
for n in 1, 2, 3:
    bad = judge(wide, n, Run(wide, n + 1, extra=hold(n + 1)), set(), set())
    wrong += bad != [f"{n + 1} at once"]
    print(f"planted fault, -j{n + 1} judged as N={n}: noticed {bad}")
raise SystemExit(bool(wrong))
