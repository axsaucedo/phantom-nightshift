"""Lists of work against the real make: what ran, what failed, what was left out, each once."""
import os, random, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from night import Night, OVER, against_make, bench, most

SEED = int(os.environ.get("HOLDOUT_SEED") or time.time())


def make(w, jobs, n):
    """The same checks, run by make -k -jN in a world of its own. The marks say what ran, its words what failed."""
    folder = f"{w.dir}/make/f/x"
    os.makedirs(folder)
    names = " ".join(j["id"] for j in jobs)
    rules = [f"{j['id']}: {' '.join(j['after'])}\n\t@{j['check'].replace('$', '$$')}\n" for j in jobs]
    with open(folder + "/Makefile", "w") as f:
        f.write(f"SHELL = /bin/sh\n.PHONY: {names}\n" + "".join(rules))
    r = subprocess.run(["/usr/bin/make", "-k", f"-j{n}", *names.split()], cwd=folder, env=bench.env(), stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=bench.LONG)
    with open(f"{w.dir}/make/marks") as f:
        order = [l.split()[1] for l in f if l.startswith("begin")]
    failed = set(re.findall(r"\*\*\* \[(?:Makefile:\d+: )?(\S+)\]", r.stdout))
    assert bool(failed) == bool(r.returncode) and len(order) == len(set(order)), f"make itself went wrong: {r.stdout}"
    return dict(ran=set(order), failed=failed, order=order)


def against(w, jobs, n, kills=()):
    """Runs the list, kills the engine at the given moments, and holds the end against make."""
    made = make(w, jobs, n)
    w.ready(*jobs, all=n, tries=1, project=9)
    w.engine()
    for pause in kills:
        time.sleep(pause)
        w.kill_engine()
        w.engine()
    w.all_over()
    time.sleep(0.6)
    marks, after = w.marks(), {j["id"]: j["after"] for j in jobs}
    said = against_make(marks, w.states(), made, after)
    if most(marks) > n:
        said.append(f"{most(marks)} at once with a limit of {n}")
    began = [id for i, id in enumerate(m[1] for m in marks if m[0] == "begin") if id not in [m[1] for m in marks if m[0] == "begin"][:i]]
    if n == 1 and not kills and began != made["order"]:
        said.append(f"the order was {began}, with make {made['order']}")
    assert not said, "; ".join(said) + f"; the list: {[(j['id'], j['after'], 'exit 1' if 'r=1' in j['check'] else '') for j in jobs]}"
    return made


def check_failure_costs_what_depends_on_it():
    """Intent 6. Source: make. One piece fails: what waits for it, near or far, is left out, and all else runs."""
    with Night() as w:
        jobs = [w.job("a", after=[]), w.job("bad", exit=1, after=["a"]), w.job("c", after=["bad"]), w.job("d", after=["c", "a"]),
                w.job("e", after=["a"]), w.job("f", after=[]), w.job("g", after=["e", "f"])]
        made = against(w, jobs, 2)
        assert (made["ran"], made["failed"]) == (set("aefg") | {"bad"}, {"bad"}), f"make says {made}"


def random_jobs(w, r):
    names = [f"j-{i}" for i in range(r.randint(6, 12))]
    r.shuffle(names)
    jobs = []
    for i, id in enumerate(names):  # what it waits for stands above it, as the contract wants it
        more = dict(after=r.sample(names[:i], min(i, r.choice([0, 0, 1, 1, 2, 3]))), exit=int(r.random() < 0.2))
        spin = f"/bin/sleep {r.choice([0, 0.2, 0.6])}"
        jobs.append(w.agent(id, f"job end {id} agent $$; exit 0", check=spin, **more) if r.random() < 0.25 else w.job(id, spin, **more))
    return jobs


def check_random_lists_in_order():
    """Intent 2. Source: make. Random lists, one at a time and two at once: the same runs, failures and order as make."""
    lists(range(5), lambda r: ())


def check_random_lists_with_kills():
    """Intent 8. Source: make. Random lists with the engine killed at random moments: each piece still runs once, as with make."""
    lists(range(5, 10), lambda r: [r.uniform(0.3, 2) for _ in range(4)])


def lists(which, kills):
    for n in which:
        r = random.Random(f"{SEED}-{n}")
        try:
            with Night() as w:
                against(w, random_jobs(w, r), 1 + n % 2, kills(r))
        except Exception as e:
            raise type(e)(f"HOLDOUT_SEED={SEED}, list {n}: {e}")
