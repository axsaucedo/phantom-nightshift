"""What may start: one function of the list, the facts and the time. It touches no file, no clock and no process."""
DAY = 86400
RUNS = ("running", "asking", "checking")


def used_up(entry, settings):
    """Whether its attempts leave no other one."""
    ends = entry["ends"]
    if not entry["piece"]["agent"] and ends["failed"]:
        return True
    return ends["failed"] >= settings["tries"] or ends["cut-off"] > 3 or ends["limit"] > 6


def standing(entry, seen, facts, settings):
    """(state, why) of a piece. 'seen' has all that stand above it, and so all that it waits for."""
    piece = entry["piece"]
    if entry["running"]:
        if piece["id"] in facts["asking"]:
            return "asking", facts["asking"][piece["id"]] or "it asks something"
        return ("checking" if piece["id"] in facts["checking"] else "running"), ""
    if entry["result"] == "passed":
        return "passed", ""
    if entry["over"] or used_up(entry, settings):
        return "failed", entry["why"] or "its check failed"
    if not entry["approved"]:
        return "proposed", "not approved"
    lost = [f"{a} {'has failed' if seen[a][0] == 'failed' else 'is left out'}" for a in piece["after"] if seen[a][0] in ("failed", "left-out")]
    if lost:
        return "left-out", ", ".join(lost)
    return "waiting", ""


def look(state, facts, now):
    """The ids to start now, in order, and {id: (state, why)} for every piece.

    state is what log.py reads. facts is {"problem": why nothing can start or "", "asking": {id: what it asks}, "checking": ids whose check runs}. What runs is known from the list: a start without an end.
    """
    entries, settings, seen = state["pieces"], state["settings"], {}
    for id, entry in entries.items():
        seen[id] = standing(entry, seen, facts, settings)
    busy = [id for id in seen if seen[id][0] in RUNS]
    begun = sum(t > now - DAY for t in state["starts"])

    def full(ids, limit):
        # Those that ask leave their place to one other, and only to one.
        return sum(seen[i][0] != "asking" for i in ids) >= limit or len(ids) > limit

    def hindrance(piece):
        waits = [a + (" (not approved)" if seen[a][0] == "proposed" else "") for a in piece["after"] if seen[a][0] != "passed"]
        if waits:
            return "waits for " + ", ".join(waits)
        if piece["agent"] and settings["agents"] != "on":
            return "agents are off: conductor set agents=on"
        if facts["problem"]:
            return facts["problem"]
        if state["mode"] != "go":
            return f"the mode is {state['mode']}: conductor go"
        if state["paused_until"] and now < state["paused_until"]:
            return f"the plan's limit was reached: paused for {(state['paused_until'] - now) / 60:.0f} min"
        for i in busy:
            if entries[i]["piece"]["folder"] == piece["folder"]:
                return f"{i} runs in its folder"
        if full(busy, settings["all"]):
            return f"the limit all={settings['all']} is reached"
        if full([i for i in busy if entries[i]["piece"]["project"] == piece["project"]], settings["project"]):
            return f"the limit project={settings['project']} is reached for {piece['project']}"
        if piece["agent"] and begun >= settings["starts"]:
            return f"the limit starts={settings['starts']} in 24 hours is reached"
        return ""

    start = []
    # The sort keeps the order of the list. When a filler has its turn, all others that can start have been taken.
    for id in sorted((i for i in seen if seen[i][0] == "waiting"), key=lambda i: entries[i]["piece"]["filler"]):
        why = hindrance(entries[id]["piece"])
        seen[id] = ("waiting", why or "next")
        if not why:
            start.append(id)
            busy.append(id)
            begun += entries[id]["piece"]["agent"] is not None
    return start, seen
