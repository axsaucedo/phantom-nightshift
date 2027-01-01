"""The engine: starts what may start, sees how it ends, and writes both into the log. Its memory is the log and the files of the attempts, so an engine that was killed is followed by one that does the same."""
import fcntl, json, os, re, shutil, signal, subprocess, sys, time, traceback

from conductor import log, ph, rules, wrapper
from conductor.pieces import need
from conductor.wrapper import held, put, read, signal_group

CHECKS = ("check", "check-2", "check-3")
SETTLED = 2  # seconds that an agent must be done
PAUSE = 3600  # seconds that nothing starts after the plan's limit
END = 100_000  # bytes of an output that are read, for a check can write any amount
TOLD = 4000  # letters of the check's output that the next try is told


def runs():
    return log.folder() + "/runs"


def attempt(id, entry):
    return f"{runs()}/{id}/{entry['attempt']}"


def numbers(id):
    try:
        return [int(n) for n in os.listdir(f"{runs()}/{id}") if re.fullmatch("[1-9][0-9]{0,8}", n)]
    except OSError:
        return []


def attempts():
    """The folders of all attempts. Anything else that lies in runs/ is none of ours."""
    try:
        found = [f"{runs()}/{id}/{n}" for id in sorted(os.listdir(runs())) for n in sorted(numbers(id))]
    except (FileNotFoundError, NotADirectoryError):
        return []
    return [folder for folder in found if os.path.isdir(folder)]


def jobs(folder):
    return [f"{folder}/{name}" for name in ("agent", *CHECKS) if os.path.isdir(f"{folder}/{name}")]


def pane(job):
    folder, name = os.path.split(job)
    id, number = folder.rsplit("/", 2)[1:]
    return f"{id}-{number}" + ("" if name == "agent" else "-check")


def written(path):
    try:
        return os.stat(path).st_mtime
    except FileNotFoundError:
        return 0


def group(job):
    """The process group of a job, 0 if its file does not say. 0 and 1 are no groups of ours: a signal to them would reach us or everybody."""
    text = read(job + "/started") or ""
    return int(text) if re.fullmatch("[0-9]{1,9}", text) and int(text) > 1 else 0


def load(path, default):
    """What a file of a job says. One without sense, as a power cut can leave it, counts as none."""
    try:
        found = json.loads(read(path) or "")
        return found if isinstance(found, dict) and found.keys() >= default.keys() else default
    except ValueError:
        return default


def standing(job):
    """new: it never began. runs: its wrapper lives. orphan: only its program does. cut: both are gone without a word. over: it has ended."""
    started = read(job + "/started")  # first, for a wrapper that begins between two of these questions has the lock by the last
    if held(job + "/wrapper"):
        return "runs"
    if os.path.exists(job + "/exit"):
        return "over"
    if started is None:
        return "new"
    # A process that has left the group may keep the lock for ever, and without the lock the number of the group may belong to a stranger.
    return "orphan" if held(job + "/alive") and group(job) and signal_group(group(job)) else "cut"


def ended(job):
    return load(job + "/exit", {"status": None, "why": "hangup"})


def living(folder):
    """The jobs of an attempt that still have a process. One whose program lives without its wrapper is ended here: nobody else would."""
    found = []
    for job in jobs(folder):
        state = standing(job)
        if state == "orphan":
            signal_group(group(job), signal.SIGKILL)
        if state in ("runs", "orphan"):
            found.append(job)
    return found


# Words in 'over' that end the attempt without a look at a check.
ENDS = {"limit": ("limit", "the plan's limit was reached"), "stopped": ("stopped", "stopped"), "taken": ("cut-off", "its name was taken by another pane")}


def give_up(job, why):
    """Ends a job that has not begun, for good: a wrapper that comes late finds 'over'. False if one was faster."""
    put(job + "/over", why)
    return standing(job) == "new"


def limit_words(brief, *texts):
    """Whether a text says that the plan's limit is reached, in words that are not from the brief. Only letters and digits count, since a screen breaks lines and draws frames."""
    plain = lambda text: re.sub(r"[\W_]+", "", text or "").lower()
    asked = plain(brief)
    return any(m[0] not in asked for text in texts for m in re.finditer("hityour(?:(?!hityour).){0,40}?limit|limitreached", plain(text)))


def brief(id, entry):
    text = entry["piece"]["brief"]
    if text.startswith("-"):
        text = "\n" + text  # else the agent may refuse it
    if entry["failed"]:
        folder = f"{runs()}/{id}/{entry['failed']}"
        said = next((read(f"{folder}/{c}/output", END) for c in reversed(CHECKS) if os.path.exists(f"{folder}/{c}/output")), None) or ""
        said = "".join(c for c in said if c.isprintable() or c in "\n\t")[-TOLD:]
        text += f"\n\nYou have tried this before, and the check said no: {entry['piece']['check']}\nThe end of its output:\n{said}"
    return text


def open_pane(id, entry, job):
    piece, agent = entry["piece"], job.endswith("/agent")
    argv = [piece["agent"], "--model", piece["model"], *piece["args"], brief(id, entry)] if agent else ["/bin/sh", "-c", piece["check"]]
    put(job + "/job.json", json.dumps({"id": id, "argv": argv, "folder": piece["folder"], "screen": agent, "ph": shutil.which("ph")}))
    # ph types a resume command into a pane that comes back after a restart, unless its command has a session id.
    new = lambda folder: ph.call("new", "-n", pane(job), "-c", folder, "--no-focus", "--", sys.executable, os.path.realpath(wrapper.__file__), "--session-id", f"conductor-{pane(job)}", job)
    try:
        new(piece["folder"])
    except ph.Refused:
        # If ph still answers and the name is free, the folder is at fault. The wrapper then fails to enter it, and so the piece fails and not the whole list.
        if pane(job) not in ph.panes():
            new("/")


def close(job, panes):
    """Closes the pane that a killed wrapper left behind; the others close by themselves. True if it was there."""
    name = pane(job)
    there = panes and name in panes and ph.program(name)
    if there and there[0][-1] == job:
        ph.call("close", name)
        return True


def watch(job, id, entry, shown, quiet):
    """Looks after a job that runs, and says so in 'over' if it is to end. shown is its pane in ph, None if ph does not say."""
    if os.path.exists(job + "/over") or not os.path.exists(job + "/started"):
        return
    # All in the seconds that the wrapper counts. asked: how long it asked. since: when the question that is open began.
    now = float(read(job + "/wrapper") or 0)
    notes = load(job + "/notes", {"worked": False, "asked": 0, "since": None, "message": ""})
    old, state = dict(notes), shown and shown["state"]
    if job.endswith("/agent") and shown:
        if state == "blocked":
            notes["since"] = now if notes["since"] is None else notes["since"]
        elif notes["since"] is not None:
            notes["asked"] += now - notes["since"]
            notes["since"] = None
        notes["worked"] = notes["worked"] or state == "working"
        notes["message"] = shown["message"]
        if state in ("done", "error") or state == "idle" and notes["worked"]:
            quiet.setdefault(job, time.monotonic())
        else:
            quiet.pop(job, None)
    if notes != old:
        put(job + "/notes", json.dumps(notes))
    if state == "blocked" and limit_words(brief(id, entry), shown["message"], ph.call("read", pane(job))):
        put(job + "/over", "limit")
    elif job in quiet and time.monotonic() - quiet[job] >= SETTLED:
        put(job + "/over", "done")
    elif (now if notes["since"] is None else notes["since"]) - notes["asked"] > entry["piece"]["timeout"]:
        put(job + "/over", "time")


def still_open(folder, panes):
    """Whether ph has a pane with a job of this attempt: all that can be asked when its files are gone. Its wrapper ends it, and then the pane goes."""
    for name in (pane(folder + "/agent"), pane(folder + "/check")):
        there = name in panes and ph.program(name)
        if there and os.path.dirname(there[0][-1]) == folder:
            if there[1]:
                ph.call("close", name)
            return True
    return False


def begin(id, entry, job, state, panes, now):
    """A job that has not begun: opens its pane, or gives (result, why) if it may not begin any more."""
    piece, first = entry["piece"], os.path.basename(job) == ("agent" if entry["piece"]["agent"] else "check")
    if not os.path.isdir(job):
        os.mkdir(job, 0o700)  # not its parents: an attempt whose folder is gone must not look like one that is new
    over = read(job + "/over")
    if not over and os.path.exists(os.path.dirname(job) + "/stop"):
        over = "stopped"
    # What was decided at the start may not hold any more if an engine died in between. A check after its agent is no start.
    if not over and first and (state["mode"] != "go" or now < (state["paused_until"] or 0) or piece["agent"] and state["settings"]["agents"] != "on"):
        over = "stopped"
    if not over and panes and pane(job) in panes:
        there = ph.program(pane(job))
        if there and there[0][-1] == job:
            if there[1]:
                close(job, panes)
            return None
        # None: it has gone since. Another job of this attempt: it is about to go.
        if not there or os.path.dirname(there[0][-1]) == os.path.dirname(job):
            return None
        over = "taken"
    if over:
        return ENDS[over] if give_up(job, over) else None
    if panes is not None:
        open_pane(id, entry, job)
    return None


def judge(entry, folder, job, cut):
    """(result, why) after a check that is over."""
    piece, how = entry["piece"], ended(job)
    if how["why"] == "itself" and how["status"] == 0:
        return "passed", ""
    said = (read(job + "/output", END) or "").strip().splitlines()[-1:]
    if how["why"] == "time":
        why = f"its check was over its time of {piece['timeout']} s"
    elif how["why"] == "hangup":
        why = "its check was cut off three times"
    else:
        why = f"its check ended with {how['status']}" + "".join(": " + line[:200] for line in said)
    if piece["agent"]:
        message = load(folder + "/agent/notes", {"message": ""})["message"]
        if limit_words(brief(piece["id"], entry), message, read(folder + "/agent/output", END)):
            return "limit", "the plan's limit was reached"
        if cut:
            return "cut-off", f"it was cut off, and {why}"
    return "failed", why


def advance(id, entry, state, panes, now, quiet):
    """The next step of an attempt that runs. Gives (result, why) once it is over."""
    folder, cut = attempt(id, entry), False
    if not os.path.isdir(folder):
        return None if panes is None or still_open(folder, panes) else ("cut-off", "its files in runs/ are gone")
    for name in (("agent", *CHECKS) if entry["piece"]["agent"] else CHECKS):
        job = f"{folder}/{name}"
        stands = standing(job)
        if stands == "new":
            return begin(id, entry, job, state, panes, now)
        if stands == "orphan":
            living(folder)
            return None
        if stands == "runs":
            watch(job, id, entry, panes and panes.get(pane(job)), quiet)
            return None
        if close(job, panes):
            return None
        how, over = ended(job)["why"], read(job + "/over")
        if over in ENDS:
            return ENDS[over]
        if name == "agent":
            cut = how == "hangup"
        elif how in ("itself", "time"):
            return judge(entry, folder, job, cut)
        elif os.path.exists(folder + "/stop"):
            return "stopped", "stopped"
        elif name == CHECKS[-1]:
            return judge(entry, folder, job, cut)


def write_ends(ends):
    """Appends the ends {id: (attempt, result, why)}, with the pause that goes with the plan's limit."""
    def decide(state):
        lines = []
        for id, (number, result, why) in ends.items():
            entry = state["pieces"].get(id)
            if not entry or not entry["running"] or entry["attempt"] != number:
                continue  # 'conductor stop' and the engine may both have seen it
            folder = attempt(id, entry)
            # When the last job ended, not when we saw it: a dead engine must not make a night look busy.
            last = max([entry["started"], *(written(job + "/exit") or written(job + "/wrapper") for job in jobs(folder))])
            if result == "limit" and read(folder + "/agent/over") != "limit":
                lines.append({"op": "pause", "until": time.time() + PAUSE})
            lines.append({"op": "end", "id": id, "attempt": number, "result": result, "why": why, "t": last})
        return lines
    if ends:
        log.change(decide)


def running(state):
    return {id: e for id, e in state["pieces"].items() if e["running"]}


def facts(state, panes, problem):
    """What rules.look wants to know, from ph and the files."""
    found = {"problem": problem, "asking": {}, "checking": []}
    for id, entry in running(state).items():
        job = attempt(id, entry) + "/agent"
        shown = (panes or {}).get(pane(job))
        if os.path.exists(os.path.dirname(job) + "/check"):
            found["checking"].append(id)
        elif shown and shown["state"] == "blocked" and held(job + "/wrapper") and not os.path.exists(job + "/over"):
            found["asking"][id] = ": ".join(filter(None, (shown["kind"], shown["message"])))
    return found


def look(quiet):
    """One look at everything. Returns (whether to look again at once, whether there is work, the problem)."""
    state, problem = log.read()
    need(not problem, problem)
    panes, ends, now = None, {}, time.time()
    try:
        panes = ph.panes()
    except ValueError as e:
        problem = str(e)
    fresh = [id for id, e in running(state).items() if not any(os.path.exists(job + "/started") for job in jobs(attempt(id, e)))]
    # Those that have not begun come last, so that a pause that another one brings holds for them.
    for some in ([id for id in running(state) if id not in fresh], fresh):
        for id in some:
            entry = state["pieces"][id]
            try:
                if state["mode"] == "stop" and os.path.isdir(attempt(id, entry)):
                    put(attempt(id, entry) + "/stop", "")
                if over := advance(id, entry, state, panes, now, quiet):
                    ends[id] = (entry["attempt"], *over)
            except (ValueError, OSError) as e:
                problem = problem or str(e)
        # From the files and in each look, so it is not lost with an engine that dies before this line.
        until = max([written(attempt(id, e) + "/agent/over") + PAUSE for id, e in running(state).items() if read(attempt(id, e) + "/agent/over") == "limit"], default=0)
        if until > max(now, state["paused_until"] or 0):
            state = log.change(lambda _: [{"op": "pause", "until": until}])
        if ends:
            # Before the others too: an end can bring a pause.
            write_ends(ends)
            return True, True, problem
    known = facts(state, panes, problem)
    start, seen = rules.look(state, known, time.time())
    if start:
        # A log that was put aside or changed by hand may not know of something that lives.
        strays = [pane(job) for folder in attempts() if folder not in [attempt(*e) for e in running(state).items()] for job in jobs(folder) if standing(job) in ("runs", "orphan")]
        need(not strays, f"{', '.join(strays)} still runs, but the list does not have it as started: conductor stop ends it")

    begun = []

    def decide(state):
        nonlocal problem
        lines = []
        for id in rules.look(state, known, time.time())[0]:
            number = max([state["attempts"].get(id, 0), *numbers(id)]) + 1
            # The folder comes before the line: 'conductor stop' finds every attempt that the log has as started.
            try:
                os.makedirs(f"{runs()}/{id}/{number}", mode=0o700)
            except (FileExistsError, NotADirectoryError) as e:
                problem = f"{id} cannot start, since something else is in the place of its folder: {e.filename}"
                continue
            begun.append(id)
            lines.append({"op": "start", "id": id, "attempt": number, "hash": state["pieces"][id]["hash"]})
        return lines
    if start:
        log.change(decide)
    return bool(begun), any(s in ("waiting", *rules.RUNS) for s, _ in seen.values()), problem


def awake(work, holder):
    """Keeps the Mac from sleeping while there is work; it ends with us."""
    if work and not holder:
        return subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not work and holder:
        holder.terminate()
        holder.wait()
        return None
    return holder


def run():
    """The engine in the foreground, until a signal ends it."""
    os.makedirs(log.folder(), mode=0o700, exist_ok=True)
    tick = float(os.environ.get("CONDUCTOR_TICK") or 1)
    need(0 < tick < 3600, "CONDUCTOR_TICK must be a number of seconds")
    lock = open(log.folder() + "/engine.lock", "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise ValueError(f"an engine runs already, process {alive()[0]}") from None
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: sys.exit(0))
    told, holder, quiet = None, None, {}
    try:
        while True:
            again = False
            try:
                again, work, problem = look(quiet)
                holder = awake(work, holder)
            except (ValueError, OSError) as e:
                problem = str(e)
            except Exception as e:  # a mistake of ours must not end the night without a word
                problem = f"the engine made a mistake: {e!r}\n{traceback.format_exc()}"
            if problem != told:
                try:
                    put(log.folder() + "/engine.json", json.dumps({"pid": os.getpid(), "problem": problem.split("\n")[0]}))
                    print(time.strftime("%F %T"), problem or "all is well", flush=True)
                    told = problem
                except OSError:
                    pass  # a disk that is full, perhaps: said again in the next look
            if not again:
                time.sleep(tick)
    finally:
        awake(False, holder)


def alive():
    """(process id of the engine or None, its problem)"""
    if not held(log.folder() + "/engine.lock"):
        return None, ""
    said = json.loads(read(log.folder() + "/engine.json") or "{}")
    return said.get("pid"), said.get("problem", "")


def start():
    """Starts the engine away from the caller's terminal and waits until it is up. Returns (process id, whether it ran already)."""
    os.makedirs(log.folder(), mode=0o700, exist_ok=True)
    if held(log.folder() + "/engine.lock"):
        return alive()[0], True
    program = os.path.dirname(os.path.dirname(os.path.realpath(__file__))) + "/bin/conductor"
    with open(log.folder() + "/engine.log", "a") as out:
        # A session of its own before we return, for the end of the caller's terminal ends all that is in its session.
        p = subprocess.Popen([sys.executable, program, "run"], env={**os.environ, "CONDUCTOR_DIR": log.folder()}, cwd="/", stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)
    end = time.monotonic() + 60
    while alive()[0] != p.pid:
        if p.poll() is not None:
            need(held(log.folder() + "/engine.lock"), f"the engine ended at once: {log.folder()}/engine.log says why")
            return alive()[0], True  # another start was faster
        need(time.monotonic() < end, "the engine did not come up within 60 s")
        time.sleep(0.05)
    return p.pid, False


def close_unbegun(closed):
    """Closes the panes whose wrapper has not begun, and gives those that are not gone yet. closed keeps their processes, for ph takes a pane away before its program has ended."""
    fresh = [job for folder in attempts() for job in jobs(folder) if standing(job) == "new"]
    try:
        panes = ph.panes() if fresh else {}
    except ValueError:
        panes = {}  # no ph: the file 'stop' ends such a wrapper too
    for job in fresh:
        try:
            there = pane(job) in panes and ph.program(pane(job))
            if there and there[0][-1] == job:
                closed[pane(job)] = there[2]
                ph.call("close", pane(job))
        except ValueError:
            pass  # this pane has just gone, the others are still looked at
    return [name for name, pid in closed.items() if pid > 1 and signal_group(pid)]


def stop():
    """Ends everything that runs. It needs neither an engine nor a list that can be read."""
    end, trouble, closed = time.monotonic() + 30, None, {}
    try:
        log.change(lambda state: [{"op": "mode", "mode": "stop"}], broken=True, limit=10)
    except (ValueError, OSError) as e:
        trouble = e
    gone = lambda: [folder for id, e in running(log.read()[0]).items() if not os.path.isdir(folder := attempt(id, e))]
    while True:
        # After the mode, so all that was ever started has its folder by now.
        for folder in attempts():
            if not any(os.path.exists(f"{folder}/{c}/exit") and ended(f"{folder}/{c}")["why"] in ("itself", "time") for c in CHECKS) and not os.path.exists(folder + "/stop"):
                try:
                    put(folder + "/stop", "")
                except OSError:
                    # No room for the mark, as on a full disk. A wrapper ends its program too when ph closes its pane.
                    try:
                        panes = ph.panes()
                        for job in jobs(folder):
                            close(job, panes)
                    except ValueError:
                        pass  # ph does not answer: tried again until the time is up
        left = [pane(job) for folder in attempts() for job in living(folder)] or [folder for folder in gone() if still_open(folder, ph.panes())] or close_unbegun(closed)
        if not left:
            break
        need(time.monotonic() < end, f"still runs after 30 s: {', '.join(left)}")
        time.sleep(0.1)
    if trouble:
        raise ValueError(f"nothing runs now, but it may start again: {trouble}")
    state, problem = log.read()
    if not problem:
        # Without an engine nobody else would write that they are over.
        found = {id: (e["attempt"], advance(id, e, state, None if os.path.isdir(attempt(id, e)) else {}, time.time(), {})) for id, e in running(state).items()}
        write_ends({id: (number, *over) for id, (number, over) in found.items() if over})
