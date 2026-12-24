"""status and report: what a person reads after the night, and the sums of 'report --json'."""
import json, os, re, time

from conductor import log, look, rules
from conductor.look import visible
from conductor.pieces import need

UNITS = {"s": 1, "m": 60, "h": 3600}


def status(seen):
    if look.coloured():
        lines = [look.title(look.head(seen))]
        if seen["engine"]["problem"]:
            lines.append([("✕ " + visible(seen["engine"]["problem"]), "failed")])
        width = max((len(p["id"]) for p in seen["pieces"]), default=0)
        show(lines + [[]] + [look.row(p, width, time.time()) for p in seen["pieces"]])
    else:
        print(", ".join(look.head(seen)))
        if seen["engine"]["problem"]:
            print(visible(seen["engine"]["problem"]))
        table([(p["id"], p["state"], p["why"]) for p in seen["pieces"]])


def show(lines):
    for y, runs in enumerate(lines):
        print(look.paint(runs, y=y))


def table(rows):
    """For a pipe: columns under each other, and nothing else."""
    rows = [[visible(v) for v in r] for r in rows]
    widths = [max(map(look.cells, column)) for column in zip(*rows)]
    for r in rows:
        print("  ".join(v + " " * (w - look.cells(v)) for v, w in zip(r, widths)).rstrip())


def history():
    """(runs, events, the last approval). An event is (t, {id: its entry from then on, or None}, the settings)."""
    state, problem = log.read()
    need(not problem, problem)
    runs, events, approved, latest, last = {}, [], None, 0, {}
    data = b""
    if os.path.exists(log.path()):
        with open(log.path(), "rb") as f:
            data = f.read()
    state = log.empty()
    for raw in data.split(b"\n")[:-1]:
        line = log.parse(raw.decode())
        log.apply(state, line)
        op, t = line["op"], line["t"]
        ids = line["pieces"] if op == "approve" else [line["piece"]["id"]] if op == "add" else [line["id"]] if "id" in line else []
        if op == "approve":
            approved = t
        elif op == "start":
            runs[line["id"], line["attempt"]] = {"id": line["id"], "attempt": line["attempt"], "start": t, "end": None, "result": None, "why": ""}
        elif op == "end":
            runs[line["id"], line["attempt"]].update(end=t, result=line["result"], why=line["why"])
        # An end has the time at which the job ended, and the engine may write it hours later. All else stays in the order of the log, also when the clock was set back.
        t = max([t] + [last.get(id, 0) for id in ids] + [latest] * (op != "end"))
        latest = max(latest, t) if op != "end" else latest
        last.update(dict.fromkeys(ids, t))
        entries = {id: {**state["pieces"][id], "ends": dict(state["pieces"][id]["ends"])} if id in state["pieces"] else None for id in ids}
        events.append((t, entries, dict(state["settings"])))
    return list(runs.values()), sorted(events, key=lambda e: e[0]), approved


def night(since=None):
    """What 'report --json' prints. since is in seconds before now, else it is the last approval."""
    runs, events, approved = history()
    until = time.time()
    begin = until - since if since else min(until if approved is None else approved, until)
    sums, state, before = {"busy": 0.0, "idle_with_work": 0.0, "idle_empty": 0.0}, log.empty(), begin
    for t, entries, settings in [*events, (until, {}, None)]:
        t = min(t, until)
        if t > before:
            states = [s for s, _ in rules.look(state, {"problem": "", "asking": {}, "checking": []}, t)[1].values()]
            sums["busy" if "running" in states else "idle_with_work" if "waiting" in states else "idle_empty"] += t - before
            before = t
        for id, entry in entries.items():
            state["pieces"].pop(id, None) if entry is None else state["pieces"].update({id: entry})
        state["settings"] = settings
    return {"since": begin, "until": until, **sums, "runs": [r for r in runs if r["end"] is None or r["end"] > begin or r["start"] >= begin]}


def report(args, wrong):
    args, since, as_json = list(args), None, False
    while args:
        name, equals, value = args.pop(0).partition("=")
        if name == "--json" and not equals and not as_json:
            as_json = True
        elif name == "--since" and since is None:
            if not equals and not args:
                raise wrong("--since needs a value")
            value = value if equals else args.pop(0)
            number = re.fullmatch(r"([0-9]{1,9}(?:\.[0-9]{1,9})?)([smh])", value)
            need(number and float(number[1]), "--since must be a time above 0 like 90s, 30m or 12h")
            since = float(number[1]) * UNITS[number[2]]
        else:
            raise wrong(f"report has no {name!r}, or it is there twice")
    seen = night(since)
    if as_json:
        print(json.dumps(seen, ensure_ascii=False))
        return
    words = [f"worked {look.span(seen['busy'])}", f"idle with work left {look.span(seen['idle_with_work'])}", f"empty {look.span(seen['idle_empty'])}"]
    began = lambda r: time.strftime("%m-%d %H:%M", time.localtime(r["start"]))
    took = lambda r: look.span((r["end"] or seen["until"]) - r["start"])
    if not look.coloured():
        print(", ".join(words))
        table([(began(r), took(r), r["id"], r["attempt"], r["result"] or "running", r["why"]) for r in seen["runs"]])
        return
    lines, width = [look.title(["conductor", *words]), []], max((len(r["id"]) for r in seen["runs"]), default=0)
    for r in seen["runs"]:
        result = r["result"] or "running"
        lines.append([(look.mark(result) + " ", result), (began(r) + "  ", "faint"), (f"{took(r):>7}  ", "dim"), (f"{r['id']:{width}}  ", "text"), (f"{r['attempt']:>3}  ", "faint"),
                      (f"{result:8}  ", result), (visible(r["why"]), "text" if result == "failed" else "dim")])
    show(lines)
