"""The log: every decision is a line of JSON, and the list is what comes out when it is read from the top."""
import fcntl, json, os, re, time

from conductor import pieces, rules
from conductor.pieces import need

DEFAULTS = {"all": 3, "project": 1, "tries": 2, "starts": 40, "low": 3, "agents": "off"}
FIELDS = {"add": {"piece": dict}, "rm": {"id": str}, "approve": {"pieces": dict}, "set": {"settings": dict}, "mode": {"mode": str},
          "start": {"id": str, "attempt": int, "hash": str}, "end": {"id": str, "attempt": int, "result": str, "why": str}, "pause": {"until": float}}
RESULTS = ("passed", "failed", "cut-off", "stopped", "limit")


def folder():
    return os.path.abspath(os.environ.get("CONDUCTOR_DIR") or os.path.expanduser("~/.conductor"))


def path():
    return folder() + "/log.jsonl"


def parse(text):
    """JSON, without what Python lets through: NaN, a key given twice, text that is not UTF-8."""
    def pairs(found):
        need(len(dict(found)) == len(found), "a key is given twice")
        return dict(found)

    def constant(name):
        raise ValueError(f"{name} is not JSON")
    try:
        value = json.loads(text, object_pairs_hook=pairs, parse_constant=constant)
        json.dumps(value, ensure_ascii=False).encode()
        return value
    except RecursionError:
        raise ValueError("it is nested too deep") from None


def is_setting(key, value):
    if key == "agents":
        return value in ("on", "off")
    return key in DEFAULTS and type(value) is int and (key == "tries") <= value < 10**6


def empty():
    return {"pieces": {}, "settings": dict(DEFAULTS), "mode": "go", "paused_until": None, "starts": [], "attempts": {}}


def apply(state, line):
    """Puts one line into the state, or refuses it and leaves the state as it was. Every line goes through here before it is written and when it is read."""
    need(isinstance(line, dict) and isinstance(line.get("op"), str) and line["op"] in FIELDS, "it is not a line of the conductor")
    fields = {"t": float, "op": str, **FIELDS[line["op"]]}
    need(line.keys() == fields.keys(), f"the keys of {line['op']} are not right")
    for key, kind in fields.items():
        need(type(line[key]) is kind or kind is float and type(line[key]) is int, f"{key} is not right")
        need(kind is not float or 0 <= line[key] < 1e12, f"{key} is not a time")
    op, all, id = line["op"], state["pieces"], line.get("id")
    need(id is None or id in all, f"there is no piece {id}")
    entry = all.get(id)
    if op == "add":
        piece = line["piece"]
        pieces.check(piece)
        id, ids = piece["id"], list(all)
        need(id not in all or not all[id]["running"], f"{id} runs and cannot be replaced now")
        above = ids[:ids.index(id)] if id in all else ids
        for a in piece["after"]:
            need(a in above, f"{id} waits for {a}, which does not stand above it in the list")
        # A dict keeps the place of a key that it has already.
        all[id] = {"piece": piece, "hash": pieces.digest(piece), "approved": False, "running": False, "over": False, "attempt": None, "started": None,
                   "ended": None, "result": None, "why": "", "failed": None, "ends": dict.fromkeys(RESULTS, 0)}
    elif op == "rm":
        need(not entry["running"], f"{id} runs and cannot be taken out now")
        waiting = [i for i, e in all.items() if id in e["piece"]["after"]]
        need(not waiting, f"{', '.join(waiting)} waits for {id}: name both to take them out")
        del all[id]
    elif op == "approve":
        need(line["pieces"], "it approves nothing")
        for i, digest in line["pieces"].items():
            need(i in all and all[i]["hash"] == digest, f"it approves {i} as it does not stand in the list")
        for i in line["pieces"]:
            all[i]["approved"] = True
    elif op == "set":
        need(line["settings"], "it sets nothing")
        for key, value in line["settings"].items():
            need(key in DEFAULTS, f"there is no setting {key}: the settings are {', '.join(DEFAULTS)}")
            need(is_setting(key, value), f"{key}={value} cannot be: agents is on or off, tries is a number from 1, the others a number from 0")
        state["settings"].update(line["settings"])
    elif op == "mode":
        need(line["mode"] in ("go", "hold", "stop"), f"there is no mode {line['mode']}")
        state["mode"] = line["mode"]
    elif op == "start":
        need(entry["approved"] and entry["hash"] == line["hash"], f"{id} is started but not approved as it stands")
        need(not entry["running"] and not entry["over"], f"{id} is started but runs or is over")
        need(line["attempt"] > state["attempts"].get(id, 0), f"the attempt {line['attempt']} of {id} was used before")
        # Kept apart from the piece, so that a piece that is replaced or taken out does not make them forgotten.
        state["attempts"][id] = line["attempt"]
        if entry["piece"]["agent"]:
            state["starts"].append(line["t"])
        entry.update(running=True, attempt=line["attempt"], started=line["t"], ended=None, result=None, why="")
    elif op == "end":
        need(entry["running"] and entry["attempt"] == line["attempt"], f"the attempt {line['attempt']} of {id} ends but does not run")
        need(line["result"] in RESULTS and (line["result"] != "limit" or entry["piece"]["agent"]), f"{id} cannot end as {line['result']}")
        entry["ends"][line["result"]] += 1
        if line["result"] == "failed":
            entry["failed"] = line["attempt"]  # the next try is told what its check said
        entry.update(running=False, ended=line["t"], result=line["result"], why=line["why"])
        # Settled now: tries that are raised later do not bring a failed piece back.
        entry["over"] = line["result"] == "passed" or rules.used_up(entry, state["settings"])
    elif op == "pause":
        state["paused_until"] = max(line["until"], state["paused_until"] or 0)


def replay(data):
    """(state, problem). After a line that is wrong only the mode is still followed, since hold and stop work with a broken list too."""
    state, problem = empty(), ""
    for n, raw in enumerate(data.split(b"\n")[:-1], 1):
        try:
            line = parse(raw.decode())
            if not problem or isinstance(line, dict) and line.get("op") == "mode":
                apply(state, line)
        except ValueError as e:
            problem = problem or f"the list is broken: line {n} of {path()}: {e}"
    return state, problem


def not_a_file():
    # A folder, a pipe or a link to nowhere must not look like a list with nothing in it.
    return os.path.lexists(path()) and not os.path.isfile(path())


def read():
    """(state, problem), without the lock: a line that is being written has no end yet and does not count."""
    try:
        need(not not_a_file(), f"{path()} is not a file")
        with open(path(), "rb") as f:
            return replay(f.read())
    except FileNotFoundError:
        return empty(), ""
    except (OSError, ValueError) as e:
        return empty(), f"the list cannot be read: {e}"


def lock(f, limit):
    end = time.monotonic() + limit
    while True:
        try:
            return fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            need(time.monotonic() < end, f"another program has held the lock of {path()} for {limit} s")
            time.sleep(0.02)


def change(decide, broken=False, limit=30):
    """Under the lock of the log: reads to its end and appends the lines that decide(state) gives, all or none. Returns the new state."""
    need(not not_a_file(), f"the list cannot be read: {path()} is not a file")
    os.makedirs(folder(), mode=0o700, exist_ok=True)
    fd = os.open(path(), os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
    with open(fd, "r+b", buffering=0) as f:
        lock(f, limit)
        data = f.read()
        state, problem = replay(data)
        need(broken or not problem, problem)
        lines = [{"t": time.time(), **line} for line in decide(state)]
        for line in lines:
            apply(state, line)
        if lines:
            size = data.rfind(b"\n") + 1
            new = b"".join(json.dumps(line, ensure_ascii=False).encode() + b"\n" for line in lines)
            f.truncate(size)
            try:
                need(f.write(new) == len(new), "the disk is full")
                os.fsync(f)
            except BaseException:
                f.truncate(size)
                raise
        return state
