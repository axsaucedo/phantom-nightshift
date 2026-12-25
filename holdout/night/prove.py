"""prove.py: shows with made up marks, and with two real processes, that each judge of the night can say yes and no.

The checks themselves are shown to say no by planted.py. Here it is only their judging part, without ph and without a conductor.
"""
import os, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import night
from night import bench


def marks(text):
    """begin/end, id, kind as b:a:check."""
    words = {"b": "begin", "e": "end", "o": "overlap"}
    return [(words[w], i, k, "1", "0") for w, i, k in (x.split(":") for x in text.split())]


wrong = 0


def show(what, got, want):
    global wrong
    wrong += got != want
    print(f"{'ok   ' if got == want else 'WRONG'} {what}: {got}")


good = "b:a:check e:a:check b:c:agent e:c:agent b:c:check e:c:check"
show("story in order", night.story(marks(good), "c"), ["agent", "check"])
show("story of a double", night.story(marks("b:c:agent " + good), "c"), ["agent", "agent", "check"])
show("one at once", night.most(marks(good)), 1)
show("two at once", night.most(marks("b:a:check b:c:agent e:a:check b:c:check e:c:check")), 2)
show("two at once, between agent and check", night.most(marks("b:c:agent e:c:agent b:a:check e:a:check b:c:check e:c:check")), 2)
show("nothing too early", night.too_early(marks(good), {"c": ["a"]}), [])
show("too early", night.too_early(marks("b:a:check b:c:agent e:a:check"), {"c": ["a"]}), [("c", "a")])

made = dict(ran={"a", "c"}, failed={"c"}, order=["a", "c"])
states, after = {"a": "passed", "c": "failed", "d": "left-out"}, {"c": ["a"], "d": ["c"]}
cases = {"right": (good, states, 0), "one is lost": ("b:a:check e:a:check", states, 1), "one twice": (good + " b:c:check e:c:check", states, 1),
         "an agent twice": ("b:c:agent " + good.replace("b:a:check e:a:check ", "b:a:check e:a:check "), states, 2),
         "cut in the middle": (good[:-10], states, 1), "one too many": (good + " b:d:check e:d:check", states, 1),
         "a wrong state": (good, {**states, "c": "passed"}, 1), "not left out": (good, {**states, "d": "waiting"}, 1),
         "beside itself": (good + " o:c:check", states, 1)}
for name, (text, s, least) in cases.items():
    said = night.against_make(marks(text), s, made, after)
    show(f"against make, {name}", len(said) >= least if least else said, True if least else [])

# The begin mark looks for a living earlier job. One that lives must be seen, one that ended must not.
os.makedirs(bench.ROOT + "/w1/f/a")
os.makedirs(bench.ROOT + "/bin")
bench.script(bench.ROOT + "/bin/job", night.JOB)
job = lambda pid: subprocess.run([bench.ROOT + "/bin/job", "begin", "a", "check", str(pid)], cwd=bench.ROOT + "/w1/f/a", env=bench.env())


def seen():
    with open(bench.ROOT + "/w1/marks") as f:
        return [l.split()[0] for l in f]


p = subprocess.Popen(["/bin/sh", "-c", "sleep 60; : # " + bench.ROOT + "/w1"])
job(p.pid)
job(1)
show("an earlier job that lives is seen", seen(), ["begin", "overlap", "begin"])
p.kill()
p.wait()
job(1)
show("one that ended is not", seen(), ["begin", "overlap", "begin", "begin"])
show("a stranger with an old number is not ours", night.lives(1), False)
bench.shutil.rmtree(bench.ROOT)
print(f"{wrong} wrong")
sys.exit(bool(wrong))
