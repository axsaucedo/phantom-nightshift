"""What the checks of the engine share: lists of pieces, waiting for states, and a 'ph' that can be held at a step."""
import json, os, signal, time

import bench


def agent(id, *steps, **more):
    """A piece with a stand-in: a step for each line of its brief."""
    return {"id": id, "agent": "claude", "model": "m-1", "brief": "\n".join(steps), "check": "true", **more}


def do(here, *args, **more):
    r = bench.conductor(here, *args, **more)
    assert r.returncode == 0 and not r.stderr, (args, r)
    return r.stdout


def typed(here, *args):
    r = bench.at_terminal(here, "yes", *args)
    assert r.returncode == 0, r
    return r.stdout


def give(here, *pieces, **settings):
    """Puts the pieces in the list, each in a folder of its own if it names none, approves them all and turns the agents on."""
    for p in pieces:
        if "folder" not in p:
            p["folder"] = f"{here}/{p['id']}"
            os.makedirs(p["folder"], exist_ok=True)
        p.setdefault("project", p["id"])
    do(here, "add", "-", stdin=json.dumps(pieces))
    typed(here, "approve")
    typed(here, "set", *(f"{k}={v}" for k, v in {"agents": "on", **settings}.items()))


def status(here, **more):
    s = json.loads(do(here, "status", "--json", **more))
    return s["engine"], {p["id"]: p for p in s["pieces"]}


def wait_state(here, id, *states, attempt=None, **more):
    """Waits until the piece is in one of the states, and gives it."""
    last = [None]

    def there():
        last[0] = status(here, **more)[1][id]
        return last[0]["state"] in states and attempt in (None, last[0]["attempt"])
    try:
        bench.wait_for(there, what=f"{id} {states}")
    except TimeoutError:
        with open(here + "/data/log.jsonl") as f:
            raise TimeoutError(f"{id} is not {states} but {last[0]}\n{f.read()}") from None
    return last[0]


def wait_end(here, **more):
    """Waits until nothing runs and nothing waits, and gives {id: state}."""
    states = {}

    def over():
        states.update((id, p["state"]) for id, p in status(here, **more)[1].items())
        return not {"waiting", "running", "asking", "checking"} & set(states.values())
    try:
        bench.wait_for(over)
    except TimeoutError:
        with open(here + "/data/log.jsonl") as f:
            raise TimeoutError(f"not over: {status(here, **more)}\n{f.read()}") from None
    return states


def log(here, *ops):
    with open(here + "/data/log.jsonl") as f:
        return [l for l in map(json.loads, f) if not ops or l["op"] in ops]


def ends(here, id):
    return [l["result"] for l in log(here, "end") if l["id"] == id]


def begun(here, id, what="begin"):
    return [pid for w, text, pid in bench.marks(f"{here}/{id}/marks") if (w, text) == (what, id)]


def overlaps(here, id):
    return [m for m in bench.marks(f"{here}/{id}/marks") if m[1].startswith("overlap")]


def engine(here, **more):
    do(here, "start", **more)
    return status(here, **more)[0]["pid"]


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def kill(pid, how=signal.SIGKILL):
    """Only what the bench knows as its own, however the check has found the id."""
    bench.learn()
    bench.send(pid, how)
    bench.wait_for(lambda: not alive(pid), what=f"the end of {pid}")


def ours(here):
    """The processes that run for the pieces of this check: wrappers, stand-ins and checks, by their folder. The 'ph' of gate() lies in that folder too, and an engine calls it all the time."""
    return {pid: c for pid, (_, c) in bench.processes(here + "/").items() if "/bin/ph" not in c and "/gate/ph " not in c and "ph new" not in c and " run" not in c}


def wrapper(here, id, number=1, job="agent"):
    """The process id of the wrapper of a job."""
    return next((pid for pid, c in ours(here).items() if "wrapper.py" in c and c.endswith(f"/{id}/{number}/{job}")), None)


def quiet(here, seconds=2):
    """For what must not happen there is no condition to wait for, so only time can show it."""
    time.sleep(seconds)
    return not ours(here)


def gate(here):
    """The PATH with a 'ph' in front of the real one that can be held. While the file before-NAME is there, 'ph new' of that pane waits before it asks ph; with after-NAME, when ph has done it; with inside-NAME the pane is there and waits before its program. before-ls holds the first look after a start was written. It then makes at-..., with its process id in it for a pane."""
    os.makedirs(here + "/gate")
    wait = lambda which: f'[ ! -e "{here}/{which}-$name" ] || {{ echo $$ > "{here}/at.$$"; mv "{here}/at.$$" "{here}/at-{which}-$name"; while [ -e "{here}/{which}-$name" ]; do sleep 0.05; done; }}\n'
    with open(here + "/gate/inside", "w") as f:
        f.write("#!/bin/sh\nname=$1; shift\n" + wait("inside") + 'exec "$@"\n')
    with open(here + "/gate/ph", "w") as f:
        f.write(f"""#!/bin/sh
if [ "$1" = ls ] && [ -e "{here}/before-ls" ] && [ ! -e "{here}/at-before-ls" ] && grep -q '"op": "start"' "{here}/data/log.jsonl"; then
  touch "{here}/at-before-ls"; while [ -e "{here}/before-ls" ]; do sleep 0.05; done
fi
[ "$1" = new ] || exec {bench.PH} "$@"
name=$3 folder=$5; shift 7
{wait("before")}{bench.PH} new -n "$name" -c "$folder" --no-focus -- /bin/sh {here}/gate/inside "$name" "$@"; code=$?
{wait("after")}exit $code
""")
    os.chmod(f.name, 0o700)
    return {"PATH": here + "/gate:" + bench.env()["PATH"]}


def hold(here, which):
    open(f"{here}/{which}", "w").close()


def reached(here, which):
    """Waits until something is held there, and gives its process id, or 0 for before-ls."""
    bench.wait_for(lambda: os.path.exists(f"{here}/at-{which}"), what=f"at {which}")
    with open(f"{here}/at-{which}") as f:
        return int(f.read() or 0)


def release(here, which):
    os.remove(f"{here}/{which}")
