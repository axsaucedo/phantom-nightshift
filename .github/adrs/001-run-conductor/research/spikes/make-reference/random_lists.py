# Question 2: the naive scheduler against make -k -jN on random lists. usage: random_lists.py [LISTS] [SEED]
# Half of the lists name dependencies that stand earlier in the list, half name them anywhere.
# All lists run with N = 1 and 2, and only one in ten with N = 3 and 4, because the machine is shared.
import collections, random, sys
from makeref import Run, judge, random_list, schedule

lists, seed = int((sys.argv + [300])[1]) if len(sys.argv) > 1 else 300, int(sys.argv[2]) if len(sys.argv) > 2 else 1
rng = random.Random(seed)
total, caught, full, wrong = collections.Counter(), collections.Counter(), collections.Counter(), 0
for i in range(lists):
    jobs = random_list(rng, "earlier" if i % 2 else "anywhere")
    for n in (1, 2, 3, 4) if i % 20 < 2 else (1, 2):
        order, failed, left = schedule(jobs, n, rng)
        # Pieces that wait for nothing hold until as many as can have started, so jobs really overlap in every run.
        free = [j[0] for j in jobs if not j[1]]
        most = min(n, len(free))
        r = Run(jobs, n, extra={x: most for x in free})
        bad = judge(jobs, n, r, failed, left) + ([] if r.most >= most else ["too few at once"])
        total["left out without a word from make"] += len(left - r.said_left)
        if bad:
            wrong += 1
            print("WRONG", n, jobs, bad, r.out, sep="\n")
        full[n] += r.most == n
        total[f"runs with N={n}"] += 1
        for b in "failure passes", "stops at a failure":
            _, f, l = schedule(jobs, n, rng, broken=b)
            caught[b] += bool(judge(jobs, n, r, f, l))
    total.update({"jobs": len(jobs), "failed": len(failed), "left out": len(left), "lists with some left out": bool(left),
                  "left out only behind a left out one": sum(j[0] in left and not set(j[1]) & failed for j in jobs)})
print(f"seed {seed}, {lists} lists, {dict(total)}")
print(f"runs in which N at once was reached: {dict(full)}")
print(f"planted faults in the scheduler, runs in which make disagrees: {dict(caught)}")
print(f"{wrong} disagreements")
raise SystemExit(bool(wrong))
