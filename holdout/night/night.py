"""What the checks of the night share: pieces that leave begin and end marks, the judges that read them, and the killers.

The judges are functions of plain lists, so prove.py can show with made up marks that each of them can say no.
"""
import json, os, re, signal, subprocess, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bench
from bench import ROOT, TICK, World, until

# begin looks if an earlier job of the same piece, or a child of one, still lives. That is an overlap.
JOB = """#!/bin/sh
# job begin|end|child ID KIND PID: one line in the marks of this world. The folder of a piece is WORLD/f/NAME.
w=${PWD%/f/*}
if [ "$1" = begin ]; then
  for p in $(/bin/cat "$w/pids-$2" 2>/dev/null); do
    case "$(/bin/ps -o stat=,command= -p "$p")" in Z*) ;; *ROOT/*) echo "overlap $2 $3 $p 0" >> "$w/marks" ;; esac
  done
fi
[ "$1" = end ] || echo "$4" >> "$w/pids-$2"
echo "$1 $2 $3 $4 $(/bin/date +%s)" >> "$w/marks"
"""
SAY = """state() { printf '\\033]7501;state=%s\\033\\\\' "$1"; }
ask() { state "blocked:kind=question:msg=$(printf %s "$1" | /usr/bin/base64)"; }
"""
STAY = "while :; do /bin/sleep 1; done"  # as a real agent that has finished and waits for the next prompt
OVER = ("passed", "failed", "left-out")


# The judges. A mark is (what, id, kind, pid, second), in the order in which they were written.

def story(marks, id):
    return [m[2] for m in marks if m[0] == "begin" and m[1] == id]


def overlaps(marks):
    return [m for m in marks if m[0] == "overlap"]


def most(marks, ids=None):
    """How many pieces ran at once, from the begin of a job to the end of its check. Only for jobs that end by themselves."""
    now, top = set(), 0
    for what, id, kind, *_ in marks:
        if ids is None or id in ids:
            if what == "begin":
                now.add(id)
            elif what == "end" and kind == "check":
                now.discard(id)
            top = max(top, len(now))
    return top


def too_early(marks, after):
    """Pieces that began before the check of one they wait for had ended."""
    ended, bad = set(), []
    for what, id, kind, *_ in marks:
        if what == "end" and kind == "check":
            ended.add(id)
        elif what == "begin":
            bad += [(id, a) for a in after.get(id, []) if a not in ended]
    return bad


def against_make(marks, states, made, after):
    """All that make can judge: what ran, once, what failed, what was left out, and that what comes before ends before."""
    said, checks = [], [m[1] for m in marks if m[0] == "begin" and m[2] == "check"]
    ends = [m[1] for m in marks if m[0] == "end" and m[2] == "check"]
    if set(checks) != made["ran"]:
        said.append(f"ran {sorted(checks)}, with make {sorted(made['ran'])}")
    if len(checks) != len(set(checks)) or sorted(checks) != sorted(ends):
        said.append(f"not each once: began {sorted(checks)}, ended {sorted(ends)}")
    agents = [m[1] for m in marks if m[0] == "begin" and m[2] == "agent"]
    if len(agents) != len(set(agents)):
        said.append(f"an agent began twice: {sorted(agents)}")
    want = {i: "failed" if i in made["failed"] else "passed" if i in made["ran"] else "left-out" for i in states}
    if states != want:
        said.append(f"states {({i: (states[i], want[i]) for i in states if states[i] != want[i]})}, ours and make's")
    if early := too_early(marks, after):
        said.append(f"began before the end of what it waits for: {early}")
    if overlaps(marks):
        said.append(f"beside its living self: {overlaps(marks)}")
    return said


# Processes

def table():
    out = subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,stat=,command="], capture_output=True, text=True, errors="replace").stdout
    rows = [l.split(None, 3) for l in out.splitlines()]
    return {int(r[0]): (int(r[1]), r[3]) for r in rows if len(r) == 4 and not r[2].startswith("Z")}


def lives(pid):
    """Is it there, and is it still ours? A number can be given to a stranger."""
    return ROOT + "/" in table().get(pid, (0, ""))[1]


def wrapper_of(pid):
    """The first process of the pane: the one that ph itself started."""
    ps, daemon = table(), bench.daemon.pid
    while pid in ps and ps[pid][0] != daemon:
        pid = ps[pid][0]
    assert pid in ps and pid > 1, "the job does not run in a pane of our ph"
    return pid


def kill(pid):
    """SIGKILL, and only for what our own ph or our own engine has started."""
    ps, up = table(), pid
    while up in ps and up != bench.daemon.pid and ROOT + "/" not in ps[up][1]:
        up = ps[up][0]
    assert up in ps, f"{pid} is not ours"
    os.kill(pid, signal.SIGKILL)


class Night(World):
    def __init__(self, log=None):
        super().__init__(log)
        bench.script(ROOT + "/bin/job", JOB)
        self.started = False

    def __exit__(self, *error):
        if bench.daemon.poll() is not None:
            bench.up()
        if self.started:
            self.end_started()
        super().__exit__(*error)

    # pieces

    def check(self, id, body="", exit=0):
        """The comment at the end is there so that ps shows whose process it is."""
        return f"job begin {id} check $$; {body or ':'}; r={exit}; job end {id} check $$; exit $r # {self.dir}"

    def job(self, id, body="", exit=0, **more):
        """A piece with only a check."""
        return self.piece(id, agent=None, check=self.check(id, body, exit), **more)

    def agent(self, id, body=None, check="", exit=0, silent=False, **more):
        """A piece with an agent. Without a body it works for a moment, says done and stays, as real ones do."""
        # A long time limit, so that an engine that waits for the time in place of the state does not pass.
        p = self.piece(id, check=self.check(id, check, exit), **{"timeout": 600, **more})
        body = f"/bin/sleep 0.3; job end {id} agent $$; state done; {STAY}" if body is None else body
        with open(f"{p['folder']}/{id}.sh", "w") as f:
            f.write(SAY + ("" if silent else "state working\n") + f"job begin {id} agent $$\n{body}\n")
        return p

    def ready(self, *pieces, **settings):
        self.add(*pieces)
        self.approve()
        self.must("set", "agents=on", *(f"{k}={v}" for k, v in settings.items()))
        return self

    def path(self, id, name):
        return f"{self.dir}/f/{id}/{name}"

    def touch(self, id, name):
        open(self.path(id, name), "w").close()

    # what happened

    def marks(self):
        try:
            with open(self.dir + "/marks") as f:
                return [tuple(l.split()) for l in f.read().splitlines()]
        except FileNotFoundError:
            return []

    def states(self):
        return {p["id"]: p["state"] for p in self.status()["pieces"]}

    def wait(self, what, look, limit=bench.LONG, step=0.1):
        def alive():
            assert not self.proc or self.proc.poll() is None, f"the engine ended by itself: {self.said()}"
            return look()
        try:
            return until(what, alive, limit, step)
        except TimeoutError as e:
            raise TimeoutError(f"{e}; marks: {[m[:3] for m in self.marks()]}; status: {json.dumps(self.status())[:1500]}")

    def begun(self, id, kind, n=1):
        """Waits for the nth begin of this job and gives its process."""
        def look():
            pids = [int(m[3]) for m in self.marks() if m[:3] == ("begin", id, kind)]
            looks[0] += 1
            if len(pids) < n and looks[0] % 200 == 0:  # no use to wait for one that is over
                assert self.states().get(id) not in OVER, f"{id} is {self.states()[id]}, and its {kind} began {len(pids)} times and not {n}"
            return pids[n - 1] if len(pids) >= n else 0
        looks = [0]
        return self.wait(f"{kind} of {id} began {n} times", look, step=0.02)

    def ended(self, id, kind, n=1):
        self.wait(f"{kind} of {id} ended", lambda: sum(m[:3] == ("end", id, kind) for m in self.marks()) >= n, step=0.02)

    def in_log(self, op, id):
        """Waits for a line in the log, and looks often: the gap after it is short."""
        self.wait(f"{op} of {id} in the log", lambda: any((o := json.loads(l))["op"] == op and o["id"] == id for l in self.lines()
                                                          if b'"%s"' % id.encode() in l), step=0.005)

    def all_over(self, *ids):
        """Waits until all is over. A list in which nothing runs and nothing changes for long will not come to its end."""
        last = [None, 0]

        def look():
            s = self.states()
            if s != last[0] or {"running", "asking", "checking"} & set(s.values()):
                last[:] = s, time.time()
            assert time.time() - last[1] < 40, f"it stands still: {s}; marks: {[m[:3] for m in self.marks()]}; {self.status()['engine']}"
            return s and all(s[i] in OVER for i in ids or s)
        self.wait("all is over", look, limit=300, step=0.3)

    def came_to(self, **want):
        """The states, and for each piece the jobs that began, in order. An id has _ in place of - here."""
        want = {k.replace("_", "-"): v for k, v in want.items()}
        self.all_over(*want)
        time.sleep(3 * TICK)
        states, marks = self.states(), self.marks()
        for id, (state, *jobs) in want.items():
            assert states[id] == state, f"{id} is {states[id]} and not {state}; its jobs: {story(marks, id)}"
            assert story(marks, id) == jobs, f"{id}: these began: {story(marks, id)}, and not {jobs}"
        assert not overlaps(marks), f"began beside its living self: {overlaps(marks)}"

    def nothing_new(self, looks=6):
        """Nothing begins for some ticks."""
        before = [m for m in self.marks() if m[0] == "begin"]
        time.sleep(looks * TICK)
        now = [m for m in self.marks() if m[0] == "begin"]
        assert now == before, f"began although nothing may: {now[len(before):]}"

    def nothing_lives(self):
        """No process that left a begin mark, and no child of one, is there."""
        pids, ps = set(), table()
        for name in os.listdir(self.dir):
            if name.startswith("pids-"):
                with open(f"{self.dir}/{name}") as f:
                    pids |= {(int(p), name[5:]) for p in f.read().split()}
        left = [(id, p) for p, id in pids if ROOT + "/" in ps.get(p, (0, ""))[1]]
        assert not left, f"still there: {left}"

    # the engine and ph

    def start(self):
        self.started = True
        return self.command("start")

    def pid(self):
        s = self.status()["engine"]
        return s["pid"] if s["running"] else None

    def end_started(self, sig=signal.SIGTERM):
        pid = self.pid()
        if pid:
            command = table().get(pid, (0, ""))[1]
            assert "conductor" in command or "planted" in command, f"the status names {pid}, which is not an engine"
            os.kill(pid, sig)
            until("the engine is gone", lambda: pid not in table(), 30)

    def kill_engine(self):
        self.proc.kill()
        self.proc.wait()
        self.proc = None

    def problem(self):
        self.wait("the engine names a problem", lambda: (e := self.status()["engine"])["running"] and e["problem"])
