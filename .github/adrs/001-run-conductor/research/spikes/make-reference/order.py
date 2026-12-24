# Question 3: which order make starts things in. usage: order.py [LISTS] [SEED]
import random, sys
from makeref import Run, random_list, schedule

lists, seed = int(sys.argv[1]) if len(sys.argv) > 1 else 40, int(sys.argv[2]) if len(sys.argv) > 2 else 2
rng = random.Random(seed)


def depth_first(jobs):
    """What we think make does with one job at a time: walk the goals, and for each walk its dependencies first."""
    by, seen, bad, order = {j[0]: j for j in jobs}, set(), set(), []

    def visit(name):
        if name in seen:
            return
        seen.add(name)
        _, deps, status = by[name]
        for d in deps:
            visit(d)
        if bad & set(deps):
            bad.add(name)
        else:
            order.append(name)
            if status:
                bad.add(name)

    for j in jobs:
        visit(j[0])
    return order


print(f"N = 1, {lists} random lists each: starts exactly as the rule says, and exactly depth first")
for listed in "earlier", "anywhere":
    some = [random_list(rng, listed) for _ in range(lists)]
    for form in ("goals", "one goal 'all'", "rules reversed", "goals reversed") if listed == "earlier" else ("goals",):
        got = [Run(jobs, 1, form).launched for jobs in some]
        rule = sum(g == schedule(jobs, 1)[0] for g, jobs in zip(got, some))
        deep = sum(g == depth_first(jobs) for g, jobs in zip(got, some))
        print(f"  dependencies listed {listed}, {form}: rule {rule}, depth first {deep if form != 'goals reversed' else 'not asked'}")

# b holds until a third job has started, so a always ends first and frees c, which stands before d in the list.
jobs = [("a", [], 0), ("b", [], 0), ("c", ["a"], 0), ("d", [], 0)]
got = ["".join(Run(jobs, 2, extra={"b": 3}).launched) for _ in range(20)]
print(f"N = 2, a ends first and frees c: the rule says abcd, make says {({g: got.count(g) for g in set(got)})}")

runs = swapped = broke = 0
for n, count in (2, lists // 2), (4, 10):
    some = [random_list(rng) for _ in range(count)]
    varied = same = 0
    for jobs in some:
        orders = set()
        for _ in range(3):
            r = Run(jobs, n, spin=rng.choice([0, 1000]))
            runs += 1
            orders.add(tuple(r.launched))
            same += r.launched == schedule(jobs, 1)[0]
            swapped += r.launched != r.starts
            at = {name: i for i, name in enumerate(r.launched)}
            broke += any(at[y[0]] > at[x[0]] for i, y in enumerate(jobs) if not y[1] for x in jobs[i + 1:] if x[0] in at)
        varied += len(orders) > 1
    print(f"N = {n}, {len(some)} lists, 3 runs each: {varied} lists changed their order between runs, {same} of {len(some) * 3} runs kept the order of N = 1")
print(f"of these {runs} runs, in {swapped} the start marks are in another order than make launched the jobs")
print(f"of these {runs} runs, in {broke} a piece that waits for nothing was launched after a piece that stands later in the list")
