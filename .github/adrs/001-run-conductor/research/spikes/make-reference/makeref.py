# Shared by the scripts: write a list as a makefile, run make on it, read back what happened, judge it.
# A list is [(name, [names it waits for], exit status), ...] in the order of the list.
import os, pathlib, random, re, subprocess, tempfile

HERE = pathlib.Path(__file__).resolve().parent
TMP = HERE.parents[5] / "tmp"
TMP.mkdir(exist_ok=True)
MAKE = "/usr/bin/make"
JOB = f"/bin/sh {HERE / 'job.sh'}"
# Flags of an outer make reach an inner one through the environment and change what it does.
CLEAN = {k: v for k, v in os.environ.items() if k not in ("MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEFILES")}


def schedule(jobs, n, rng=random, broken=None):
    """The naive scheduler: start the first piece in the order of the list that may start, while there is room.
    Returns the order of starts, the failed and the left out. broken plants a fault, to show that make notices."""
    order, passed, failed, running = [], set(), set(), []
    while True:
        done = {None: passed, "failure passes": passed | failed, "stops at a failure": passed}[broken]
        ready = [j for j in jobs if j[0] not in order and set(j[1]) <= done]
        if broken == "stops at a failure" and failed:
            ready = []
        if ready and len(running) < n:
            running.append(ready[0])
            order.append(ready[0][0])
        elif running:
            name, _, status = running.pop(rng.randrange(len(running)))
            (failed if status else passed).add(name)
        else:
            return order, failed, {j[0] for j in jobs} - set(order)


def makefile(jobs, log, form="goals", spin=0, extra={}):
    names = " ".join(j[0] for j in jobs)
    rules = [f"{n}: {' '.join(d)}\n\t{JOB} {n} {s} {spin} {log} {extra.get(n, '')}\n" for n, d, s in jobs]
    if form == "rules reversed":
        rules.reverse()
    head = f"all: {names}\n" if form == "one goal 'all'" else ""
    return f".PHONY: all {names}\n{head}" + "".join(rules)


class Run:
    """One run of make. launched comes from make's own echo, starts and ends from the marks of the jobs."""

    def __init__(self, jobs, n, form="goals", flags=("-k",), env=CLEAN, change=lambda text: text, files=(), **kw):
        with tempfile.TemporaryDirectory(dir=TMP) as d:
            log = pathlib.Path(d, "log")
            pathlib.Path(d, "Makefile").write_text(change(makefile(jobs, log, form, **kw)))
            for f in files:
                pathlib.Path(d, f).touch()
            goals = ["all"] if form == "one goal 'all'" else [j[0] for j in jobs]
            if form == "goals reversed":
                goals.reverse()
            p = subprocess.run([MAKE, *flags, f"-j{n}", *goals], cwd=d, env=env, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            marks = [l.split() for l in log.read_text().splitlines()] if log.exists() else []
        self.out, self.code = p.stdout, p.returncode
        self.launched = re.findall(r"job\.sh (\S+)", self.out)
        self.said_failed = set(re.findall(r"\*\*\* \[(\S+)\]", self.out))
        self.said_left = set(re.findall(r"Target `(\S+)' not remade", self.out)) - {"all"}
        self.starts = [name for kind, name in marks if kind == "start"]
        self.ends = [name for kind, name in marks if kind == "end"]
        self.start = {name: t for t, (kind, name) in enumerate(marks) if kind == "start"}
        self.end = {name: t for t, (kind, name) in enumerate(marks) if kind == "end"}
        now = self.most = 0
        for kind, _ in marks:
            now += 1 if kind == "start" else -1
            self.most = max(self.most, now)


def judge(jobs, n, r, failed, left):
    """Everything that must hold for any N. Returns the list of what did not."""
    bad = []
    if set(r.starts) != {j[0] for j in jobs} - left: bad.append("ran")
    if len(r.starts) != len(set(r.starts)) or sorted(r.starts) != sorted(r.ends): bad.append("not exactly once")
    if r.said_failed != failed: bad.append("make's words on failed")
    # make says "not remade" only for a goal it reaches as a goal, not for one it already met as a dependency.
    if not r.said_left <= left: bad.append("make's words on left out")
    if r.code != (2 if failed else 0): bad.append(f"exit code {r.code}")
    if r.most > n: bad.append(f"{r.most} at once")
    if any(d not in r.end or r.end[d] > r.start[j] for j, deps, _ in jobs if j in r.start for d in deps):
        bad.append("precedence")
    return bad


def random_list(rng, listed="earlier"):
    """3 to 20 jobs, up to 3 dependencies each, about one in five fails."""
    names = [f"j{i}" for i in range(rng.randint(3, 20))]
    rng.shuffle(names)
    jobs = [(name, rng.sample(names[:i], min(i, rng.choice([0, 0, 1, 1, 2, 3]))), int(rng.random() < 0.2))
            for i, name in enumerate(names)]
    if listed == "anywhere":
        rng.shuffle(jobs)
    return jobs
