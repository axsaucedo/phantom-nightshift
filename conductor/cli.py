"""The commands. docs/contract.md says what each does."""
import json, os, re, shlex, sys, termios, time

from conductor import engine, log, look, ph, pieces, report, rules, screen
from conductor.look import visible
from conductor.pieces import need

USAGE = """conductor                          the screen
conductor add ID [-c DIR] [--agent NAME --model MODEL --brief TEXT | --brief-file FILE] [--args "..."] --check CMD
              [--after A,B] [--project NAME] [--filler] [--timeout 2h]
conductor add FILE.json | -        many pieces, all or none
conductor rm ID...
conductor approve [ID...]          at a terminal
conductor set [KEY=VALUE...]       at a terminal; without arguments it prints the settings
conductor start                    the engine, without a terminal
conductor run                      the engine in the foreground
conductor stop                     ends all that runs, now
conductor hold                     what runs finishes, nothing more starts
conductor go                       at a terminal
conductor status [--json]
conductor report [--since 12h] [--json]"""
OPTIONS = {"-c": "folder", "--brief-file": "brief-file", **{"--" + k: k for k in ("agent", "model", "args", "brief", "check", "after", "project", "timeout")}}
UNITS = {"s": 1, "m": 60, "h": 3600}


class Wrong(Exception):
    """A wrong use: exit status 2."""


def person(command):
    need("CONDUCTOR_PIECE" not in os.environ and sys.stdin.isatty() and sys.stdout.isatty(), f"only a person at a terminal may do this: type 'conductor {command}' there yourself")


def none(args):
    if args:
        raise Wrong(f"what is {args[0]!r}?")


def read_text(name):
    with open(name, encoding="utf-8", newline="") as f:
        return f.read()


def options(args):
    """The words that are no option, and the fields of a piece from the options. Not argparse: it takes '--args --verbose' for two options."""
    words, given, args = [], {}, list(args)
    while args:
        arg = args.pop(0)
        if arg == "-" or not arg.startswith("-"):
            words.append(arg)
            continue
        name, equals, value = ("-c", arg[2:], arg[2:]) if arg.startswith("-c") else arg.partition("=")
        key = "filler" if name == "--filler" and not equals else OPTIONS.get(name)
        if not key or key in given:
            raise Wrong(f"{name} is given twice" if key else f"add has no option {name}")
        if key != "filler" and not equals:
            if not args:
                raise Wrong(f"{name} needs a value")
            value = args.pop(0)
        given[key] = value if key != "filler" else True
    if "brief" in given and "brief-file" in given:
        raise Wrong("give --brief or --brief-file, not both")
    if "brief-file" in given:
        given["brief"] = read_text(given.pop("brief-file"))
    if "args" in given:
        given["args"] = shlex.split(given["args"])
    if "after" in given:
        given["after"] = given["after"].split(",")
    if "timeout" in given:
        time = re.fullmatch("([0-9]{1,9})([smh])", given["timeout"])
        need(time, "timeout must be a time like 90s, 30m or 2h")
        given["timeout"] = int(time[1]) * UNITS[time[2]]
    return words, given


def add(args):
    words, given = options(args)
    if not words:
        raise Wrong("add needs an ID, a FILE.json or -")
    none(words[1:])
    if words[0] == "-" or words[0].endswith(".json"):
        if given:
            raise Wrong("options go with an ID, not with a file")
        given = log.parse(sys.stdin.buffer.read().decode() if words[0] == "-" else read_text(words[0]))
        need(isinstance(given, list) and given, "give a JSON list with at least one piece")
    else:
        given = [{"id": words[0], **given}]
    new = [pieces.fill(g) for g in given]
    ids = [p["id"] for p in new]
    need(len(set(ids)) == len(ids), "an id is there twice")
    log.change(lambda state: [{"op": "add", "piece": p} for p in new])
    print(f"added {', '.join(ids)}, to be approved")


def rm(args):
    if not args:
        raise Wrong("rm needs an ID")

    def decide(state):
        for id in args:
            need(id in state["pieces"], f"there is no piece {id}")
        # From the bottom, so that what waits goes before what it waits for.
        return [{"op": "rm", "id": id} for id in reversed(state["pieces"]) if id in args]
    log.change(decide)
    print(f"took out {', '.join(args)}")


def show(piece):
    # Wrapped here and not by the terminal, which goes on in the first column: there a part of a long value could pass for a field.
    room = (os.get_terminal_size(1).columns or 80) - 11
    need(room > 10, "the terminal is too narrow to show the pieces")
    print("\n" + look.paint([(piece["id"], "text")]))
    for key, text in look.fields(piece):
        quoted = key in ("brief", "") and text.startswith("| ")
        if quoted or look.cells(text) > room:
            rows = ["| " + row for row in look.wrap(text[2:] if quoted else text, room - 2)]
        else:
            rows = [text]
        for i, row in enumerate(rows):
            print(look.paint([(f"  {'' if i else key:8} ", "faint"), (row, "text")]))


def approve(args):
    person("approve")
    state, problem = log.read()
    need(not problem, problem)
    for id in args:
        need(id in state["pieces"], f"there is no piece {id}")
        need(not state["pieces"][id]["approved"], f"{id} is approved already")
    shown = {id: e["hash"] for id, e in state["pieces"].items() if not e["approved"] and (not args or id in args)}
    need(shown, "there is nothing to approve")
    for id in shown:
        show(state["pieces"][id]["piece"])
    sys.stdout.flush()
    termios.tcflush(0, termios.TCIFLUSH)  # what was typed before all this was on the screen is no answer to it
    print(f"\nType yes to approve {len(shown)}: ", end="", flush=True)
    need(sys.stdin.readline().strip() == "yes", "nothing was approved")
    changed = []

    def decide(state):
        now = {id: e["hash"] for id, e in state["pieces"].items()}
        changed.extend(id for id in shown if now.get(id) != shown[id])
        same = {id: digest for id, digest in shown.items() if id not in changed}
        return [{"op": "approve", "pieces": same}] if same else []
    log.change(decide)
    need(not changed, f"not approved, since they changed while you read: {', '.join(changed)}")
    print(f"approved {', '.join(shown)}")


def set_(args):
    if args:
        person("set")
        new = {}
        for arg in args:
            key, equals, value = arg.partition("=")
            if not equals or key in new:
                raise Wrong(f"set takes KEY=VALUE, each key once, and not {arg!r}")
            new[key] = int(value) if re.fullmatch("[0-9]{1,9}", value) else value
        settings = log.change(lambda state: [{"op": "set", "settings": new}])["settings"]
    else:
        state, problem = log.read()
        need(not problem, problem)
        settings = state["settings"]
    for key, value in settings.items():
        print(f"{key}={value}")


def hold(args):
    none(args)
    log.change(lambda state: [{"op": "mode", "mode": "hold"}], broken=True)
    print("on hold: what runs finishes, nothing more starts")


def go(args):
    none(args)
    person("go")
    log.change(lambda state: [{"op": "mode", "mode": "go"}])
    print("go")


def run(args):
    none(args)
    engine.run()


def start(args):
    none(args)
    pid, before = engine.start()
    print(f"the engine runs {'already' if before else 'now'}, process {pid}")


def stop(args):
    none(args)
    engine.stop()
    print("stopped: nothing runs, and nothing starts until conductor go")


def live(state, problem):
    """(process id of the engine or None, facts for rules.look), as ph and the files say now."""
    pid, told = engine.alive()
    panes = None
    try:
        panes = ph.panes()
    except ValueError as e:
        problem = problem or str(e)
    return pid, engine.facts(state, panes, problem or told)


def view():
    """What status --json prints."""
    (state, problem), now = log.read(), time.time()
    pid, facts = live(state, problem)
    begin, seen = rules.look(state, facts, now)
    left = sum(s == "waiting" for s, _ in seen.values())
    paused = state["paused_until"]
    rows = []
    for id, e in state["pieces"].items():
        name, why = seen[id]
        pane = f"{id}-{e['attempt']}" + ("-check" if name == "checking" else "") if e["running"] else None
        rows.append({"id": id, "state": name, "why": "next, but no engine runs" if id in begin and not pid else why, "approved": e["approved"], "pane": pane,
                     "attempt": e["attempt"], "started": e["started"], "ended": e["ended"], **e["piece"]})
    return {"engine": {"running": pid is not None, "pid": pid, "mode": state["mode"], "paused_until": paused if paused and paused > now else None, "problem": facts["problem"]},
            "settings": state["settings"], "left": left,
            "low": left < state["settings"]["low"] and any(s in ("waiting", *rules.RUNS) for s, _ in seen.values()), "pieces": rows}


def status(args):
    none(args[1:] if args[:1] == ["--json"] else args)
    seen = view()
    if args:
        print(json.dumps(seen, ensure_ascii=False))
        return
    report.status(seen)


def screen_(args):
    screen.Screen(view).run() if screen.usable() else status([])


def report_(args):
    report.report(args, Wrong)


def help_(args):
    print(USAGE)


COMMANDS = {None: screen_, "add": add, "rm": rm, "approve": approve, "set": set_, "start": start, "run": run, "stop": stop, "hold": hold, "go": go, "status": status, "report": report_, "help": help_, "--help": help_, "-h": help_}


def main(args):
    name = args[0] if args else None
    try:
        if name not in COMMANDS:
            raise Wrong(f"there is no command {name!r}: conductor help lists them")
        COMMANDS[name](args[1:])
        return 0
    except KeyboardInterrupt:
        error, code = "interrupted", 1
    except (Wrong, ValueError, OSError) as e:
        error, code = e, 2 if isinstance(e, Wrong) else 1
    print(f"conductor: {visible(error)}", file=sys.stderr)
    return code
