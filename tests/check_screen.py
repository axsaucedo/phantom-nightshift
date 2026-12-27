"""Checks of the screen: in a pane of a real ph, and at a pseudo terminal that keeps the colours. States that need an engine are planted in the dictionary it takes: see planted.py."""
import json, os, random, re, shutil, signal, sys, termios, time, unicodedata

import bench
from check_list import approve, do, lines, plant
from check_look import CHOSEN, DEEP, HOSTILE, NEON, STATES, WORDS, is_place, night
from terminal import Terminal

PLANTED = bench.TESTS + "/planted.py"
ORDER = (("asking",), ("failed",), ("running", "checking"), ("waiting",), ("proposed",), ("left-out",), ("passed",))


def put(here, **what):
    """Plants a part of the dictionary, whole at once."""
    with open(here + "/plant.new", "w") as f:
        json.dump(what, f)
    os.rename(here + "/plant.new", here + "/plant")


def pane(here):
    """The screen with planted states in a pane of ph, started by a shell as a person does; the shell stays."""
    bench.ph("new", "-n", "screen", "-c", here, "--", "/bin/sh")
    bench.ph("send", "screen", f"CONDUCTOR_DIR={here}/data CONDUCTOR_TICK=0.2 PLANT={here}/plant {sys.executable} {PLANTED}", "--enter")
    sees("╰")


def read():
    return json.loads(bench.ph("read", "screen", "--json").stdout)["text"]


def sees(text):
    bench.wait_for(lambda: text in read(), what=f"{text!r} on the screen")


def bar(text):
    """The id of the row that has the bar."""
    found = [l.split("▌")[1].split()[1:2] for l in text.split("\n") if "▌" in l]
    return found[0][0] if len(found) == 1 and found[0] else None


def terminal(here, w=100, h=30, planted=False, **more):
    e = bench.conductor_env(here, **more, **({"PLANT": here + "/plant"} if planted else {}))
    t = Terminal([sys.executable, PLANTED] if planted else [bench.CONDUCTOR], e, here, w, h)
    t.see("╰")
    return t


def check_a_person_at_the_screen():
    """Intent 9. Source: ph. In a pane of ph: the list, moving, a piece that comes in from outside, approving with a, and q, after which the shell has its text back."""
    here = bench.place()
    bench.ph("new", "-n", "screen", "-c", here, "--", "/bin/sh")
    bench.ph("send", "screen", f"echo be''fore; CONDUCTOR_DIR={here}/data CONDUCTOR_TICK=0.2 {bench.CONDUCTOR}; echo aft''er", "--enter")
    sees("conductor add hello")
    do(here, "add", "-", stdin=json.dumps([{"id": "one", "check": "true"}, {"id": "two", "check": "make test"}]))
    sees("two")
    text = read()
    rows = text.rstrip("\n").split("\n")
    assert rows[0].startswith("╭─ conductor · go · 0 run · 0 left") and rows[0].endswith("╮") and rows[-1].startswith("╰") and rows[-1].endswith("╯"), text
    assert "before" not in text and bar(text) == "one" and all(r[0] + r[-1] == "││" for r in rows[1:-1]), text
    bench.ph("send", "screen", "j")
    bench.wait_for(lambda: bar(read()) == "two")
    bench.ph("send", "screen", "a")
    sees("Type yes to approve 1:")
    assert "make test" in read() and "╭" not in read(), read()
    bench.ph("send", "screen", "yes", "--enter")
    bench.wait_for(lambda: bar(read()) == "two" and "1 left" in read())
    assert lines(here)[-1]["op"] == "approve" and list(lines(here)[-1]["pieces"]) == ["two"]
    assert re.search("two +waiting", read()) and re.search("one +proposed", read())
    bench.ph("send", "screen", "a")  # it is approved, so nothing happens
    bench.ph("send", "screen", "k")
    bench.ph("send", "screen", "k")
    bench.ph("send", "screen", "--key", "Down")
    bench.wait_for(lambda: bar(read()) == "one")  # proposed stands below waiting
    bench.ph("send", "screen", "a")
    bench.wait_for(lambda: read().rstrip().endswith("Type yes to approve 1:"))  # the first question, with its answer, is still there
    bench.ph("send", "screen", "no", "--enter")
    sees("one was not approved")
    bench.ph("send", "screen", "q")
    sees("after")
    assert "before" in read() and "╭" not in read() and "▌" not in read(), read()


def check_question_in_ph():
    """Intent 12. Source: ph. While a piece asks, and while approved work is low, ph shows the pane of the screen as blocked with the words of the contract; else, and when it ends, as none."""
    here = bench.place()
    do(here, "add", "-", stdin=json.dumps([{"id": x, "check": "true"} for x in "abcd"]))
    approve(here, "a", "b", "c")
    put(here)
    pane(here)
    shown = lambda: tuple(bench.panes()["screen"][k] for k in ("state", "kind", "message"))
    told = lambda *want: bench.wait_for(lambda: shown() == want or shown()[0] == want[0] == "none", what=f"{want} in ph")
    told("none")
    ask = lambda why: {"state": "asking", "why": why}
    put(here, pieces={"b": ask("permission: Bash: make")}, low=True)
    told("blocked", "question", "b asks: permission: Bash: make")
    put(here, pieces={"c": ask("question: which?"), "b": ask("question: a\nb \x1b[2J" + "漢" * 300), "d": ask("x")})
    told("blocked", "question", (r"b asks: question: a\nb \x1b[2J" + "漢" * 300)[:188] + ", 2 more ask")
    put(here, low=True, left=2)
    told("blocked", "question", "2 left")
    put(here)
    told("none")
    put(here, low=True, left=1)
    told("blocked", "question", "1 left")
    bench.ph("send", "screen", "q")
    told("none")


def check_enter_goes_to_the_pane():
    """Intent 9. Source: ph. Enter brings the pane of the piece to the front, as ph ls says; a pane that is gone is told in the screen, which goes on."""
    here = bench.place()
    do(here, "add", "a", "--check", "true")
    do(here, "add", "b", "--check", "true")
    put(here, pieces={"a": {"state": "running", "why": "", "pane": "a-1", "started": time.time()}, "b": {"state": "running", "why": "", "pane": "gone-1", "started": time.time()}})
    bench.ph("new", "-n", "a-1", "-c", here, "--", "/bin/sh")
    pane(here)
    front = lambda: [n for n, p in bench.panes().items() if p["focused"]]
    bench.ph("focus", "screen")
    assert front() == ["screen"], bench.panes()
    bench.ph("send", "screen", "--key", "Enter")
    bench.wait_for(lambda: front() == ["a-1"])
    bench.ph("send", "screen", "j")
    bench.wait_for(lambda: bar(read()) == "b")
    bench.ph("send", "screen", "--key", "Enter")
    sees("gone-1")
    assert front() == ["a-1"] and bar(read()) == "b"
    bench.ph("close", "screen")
    bench.wait_for(lambda: not bench.processes(PLANTED), what="the end of the screen after ph close")


def check_screen_colours():
    """Intent 9. Source: own rule. Each cell has exactly a colour of docs/look.md: the frame, the name, the keys and the bar glow, the selected row has its ground, and a state its own colour."""
    here = bench.place()
    night(here)
    put(here, pieces={"next": {"state": "asking", "why": "question: x"}, "new": {"state": "checking", "why": "", "started": 1e9}})
    for more in {}, {"PH_PANE": "p1"}:
        t = terminal(here, planted=True, **more)
        try:
            t.type("j")
            t.wait(lambda: bar(t.text()) == "bad")
            glows = [(x, y) for y in range(t.h) for x in range(t.w) if t.cells[y][x].text and t.cells[y][x].text in "╭╮╰╯│─▌"]
            assert len(glows) > 2 * t.h + t.w and {(x, y) for x in (0, t.w - 1) for y in range(t.h)} <= set(glows), t.text()
            for word in ("conductor", "j k", "Enter", "a approve", "q leave"):
                x, y = t.at(word)
                glows += [(x + i, y) for i, c in enumerate(word.replace(" approve", "").replace(" leave", "")) if c != " "]
            for x, y in glows:
                assert t.cells[y][x].ink == NEON if more else is_place(t.cells[y][x].ink, x, y), (x, y, t.cells[y][x])
            rest = {c.ink for y, row in enumerate(t.cells) for x, c in enumerate(row) if c.text.strip() and (x, y) not in glows}
            assert rest <= WORDS | {s[1] for s in STATES.values()}, rest
            assert {c.ground for c in t.cells[0]} == {None, DEEP}
            y = t.at("▌")[1]
            assert {c.ground for c in t.cells[y][1:-1]} == {CHOSEN} and {c.ground for n, row in enumerate(t.cells) if n not in (0, y) for c in row} == {None}
            for id, state in {"done": "passed", "bad": "failed", "runs": "running", "next": "asking", "new": "checking", "lost": "left-out"}.items():
                x, y = t.at(f" {id} ")
                sign, colour = STATES[state]
                assert t.cells[y][2].text in sign and t.cells[y][2].ink == colour and t.look(f"  {state}  ")[0][0] == colour, (id, t.text())
        finally:
            t.close()


def check_no_colour_and_silence():
    """Intent 9. Source: own rule. With NO_COLOR no byte sets a colour. When nothing changes nothing is written, while something runs only its row is, five times a second, and a key redraws only what moved."""
    here = bench.place()
    do(here, "add", "-", stdin=json.dumps([{"id": f"piece-{n}", "check": "true"} for n in range(9)]))
    put(here)
    t = terminal(here, planted=True, NO_COLOR="1")
    try:
        t.type("j")
        t.wait(lambda: bar(t.text()) == "piece-1")

        def written(seconds=1.5):
            begin, end = len(t.raw), time.monotonic() + seconds
            while time.monotonic() < end:
                t.read()
            return t.raw[begin:]
        written()  # the last frames of the move
        assert written() == "" and not re.search("\x1b\\[[0-9;]*m", t.raw), t.raw
        t.type("k")
        assert set(re.findall("\x1b\\[([0-9]+);1H", written())) == {str(t.at(f"piece-{n}")[1] + 1) for n in (0, 1)}
        put(here, pieces={"piece-3": {"state": "running", "why": "", "started": time.time()}})
        t.wait(lambda: "running" in t.text())
        written()
        turning = written(3)
        assert set(re.findall("\x1b\\[([0-9]+);1H", turning)) == {str(t.at("piece-3")[1] + 1)} and set("◐◓◑◒") <= set(turning), turning
        assert 4 <= turning.count("\x1b[?2026h") <= 17, turning
    finally:
        t.close()


def check_without_a_terminal():
    """Intent 9. Source: own rule. In a pipe, and with TERM=dumb, conductor alone prints what status prints."""
    here = bench.place()
    night(here)
    plain = do(here, "status")
    assert do(here) == plain and plain in bench.at_terminal(here, "", TERM="dumb").stdout


def check_every_end():
    """Intent 9. Source: own rule. However it ends, by q, C-c, SIGTERM, SIGHUP, a signal during the question or a fault, the terminal is as it was: its modes, its text, its cursor, and ph is told that nothing asks."""
    here = bench.place()
    do(here, "add", "a", "--check", "true")
    for how in "q", "\x03", signal.SIGTERM, signal.SIGHUP, signal.SIGINT, "asks", "fault", "full":
        put(here, low=True, left=1)
        t = terminal(here, planted=True, PYTHON_COLORS="0")  # or Python colours its own report of the fault
        try:
            t.wait(lambda: len(t.told) == 1)
            assert termios.tcgetattr(t.fd)[3] & (termios.ICANON | termios.ECHO | termios.ISIG) == 0 and t.modes == {1049: True, 25: False, 7: False, 2026: False}, t.modes
            assert t.told[0].startswith("7501;state=blocked:kind=question"), t.told
            if how == "fault":
                put(here, pieces={"a": {"started": "x", "why": ""}})
            elif how == "asks":
                t.type("a")
                t.see("Type yes to approve")
                os.kill(t.pid, signal.SIGTERM)
            elif how == "full":
                t.type("\r")
                t.see("no output yet")
                t.type("\x03")
            elif isinstance(how, str):
                t.type(how)
            else:
                os.kill(t.pid, how)
                if how == signal.SIGHUP:
                    os.kill(t.pid, how)  # ph close hangs up twice
            code = t.end()
            assert code == (1 if how == "fault" else 0), (how, code, t.text())
            assert termios.tcgetattr(t.fd) == t.before and t.modes == {1049: False, 25: True, 7: True, 2026: False}, (how, t.modes)
            assert t.told[-1] == "7501;state=clear" and "╭" not in t.text() and (t.ink, t.ground) == (None, None), (how, t.told, t.text())
            assert how == "fault" or "Traceback" not in t.text(), t.text()
        finally:
            t.close()
    assert not [p for p, (_, command) in bench.processes(PLANTED).items() if command.endswith(" approve a")]


def expected(pieces):
    """The rows of the list in the order of the contract, None between two groups."""
    groups = [[p["id"] for p in pieces if p["state"] in g] for g in ORDER]
    return [x for g in groups if g for x in [None, *g]][1:]


def shows(t, want, at):
    """Whether the screen is right for a list with a selected piece: a frame, one bar, and a part of the list without a gap that has the bar in it."""
    rows = t.rows()
    if t.w < 50 or t.h < 9:
        return True
    if not (rows[0].startswith("╭─ conductor") and len(rows[0]) == t.w and rows[0][-1] == "╮" and rows[-1][:1] + rows[-1][-1:] == "╰╯" and all(r[:1] + r[-1:] == "││" for r in rows[1:-1])):
        return False
    seen = [r[2:-1].split()[1] if r[2:-1].strip() else None for r in rows[1:-1]]
    while seen and seen[0] is None:
        seen.pop(0)
    while seen and seen[-1] is None:
        seen.pop()
    part = any(want[i:i + len(seen)] == seen for i in range(len(want)))
    return part and len(seen) >= min(len(want), t.h - 2 - (t.h >= 12) - 2) and bar(t.text()) == at


def check_keys_and_sizes():
    """Intent 9. Source: own rule. After each of 80 random keys and new sizes, down to one cell, the screen shows the part of a long list that has the selected piece, in a whole frame."""
    here, rng = bench.place(), random.Random(9)
    do(here, "add", "-", stdin=json.dumps([{"id": f"piece-{n}", "check": "true"} for n in range(40)]))
    kinds = [s for g in ORDER for s in g]
    planted = {f"piece-{n}": {"state": rng.choice(kinds), "why": "because " * 20} for n in range(40)}
    put(here, pieces=planted)
    want = expected([{"id": id, **p} for id, p in planted.items()])
    ids, at = [x for x in want if x], 0
    t = terminal(here, planted=True)
    try:
        t.wait(lambda: shows(t, want, ids[at]))
        for n in range(80):
            if rng.random() < 0.25:
                t.resize(*rng.choice([(100, 30), (50, 9), (51, 12), (200, 60), (80, 24), (10, 3), (4, 2), (1, 1), (20, 5), (19, 5), (49, 40)]))
            else:
                keys = rng.choice(["j", "k", "\x1b[A", "\x1b[B", "\x1bOB", "jjj", "k" * 7, "j" * 30, "kj\x1b[Bx?A", "\x1b"])
                t.type(keys)
                for key in re.findall("\x1b[\\[O][AB]|.", keys, re.S):
                    at = max(min(at + {"j": 1, "k": -1}.get(key, {"A": -1, "B": 1}.get(key[2:], 0)), 39), 0)
            t.wait(lambda: shows(t, want, ids[at]), f"step {n}, {ids[at]} at {t.w}x{t.h}")
        t.resize(100, 30)
        t.wait(lambda: shows(t, want, ids[at]))
        assert all("…" in r for r in t.rows() if "because" in r), t.text()
    finally:
        t.close()


def check_list_that_changes():
    """Intent 9. Source: own rule. The selection stays on its piece while rows move, goes to a neighbour when it is taken out, and a list that breaks or comes back is shown as it is."""
    here = bench.place()
    do(here, "add", "-", stdin=json.dumps([{"id": x, "check": "true"} for x in "abcde"]))
    t = terminal(here)
    try:
        t.type("jj")
        t.wait(lambda: bar(t.text()) == "c")
        approve(here, "e", "c")
        t.wait(lambda: shows(t, ["c", "e", None, "a", "b", "d"], "c"))
        do(here, "rm", "c")
        t.wait(lambda: shows(t, ["e", None, "a", "b", "d"], "e"))
        with open(here + "/data/log.jsonl", "rb") as f:
            whole = f.read()
        plant(here, b"nonsense\n")
        t.see("the list is broken: line 8")
        assert bar(t.text()) == "e" and t.rows()[1].startswith("│ ✕ the list is broken"), t.text()
        with open(here + "/data/new", "wb") as f:
            f.write(whole)
        os.rename(here + "/data/new", here + "/data/log.jsonl")
        t.wait(lambda: "broken" not in t.text())
        shutil.rmtree(here + "/data")
        t.see("conductor add hello")
        t.type("j\ra")
        do(here, "add", "new", "--check", "true")
        t.wait(lambda: bar(t.text()) == "new")
        until = time.time() + 7200
        plant(here, {"op": "pause", "until": until})
        t.see("paused until " + time.strftime("%H:%M", time.localtime(until)))
    finally:
        t.close()


def check_full_view():
    """Intent 9. Source: own rule. Enter on a piece without a pane shows all its fields and the output of its last job, wrapped and not cut; it scrolls, and q or Escape go back to the list."""
    here = bench.place()
    night(here)
    long = "word " * 60 + "the-end-of-it"
    plant(here, {"op": "end", "id": "runs", "attempt": 1, "result": "failed", "why": long, "t": time.time()})
    for name, text in (("agent", "from the agent\n"), ("check", "from check 1\n"), ("check-2", HOSTILE + "\n" + "x" * 300 + "Z\n" + "".join(f"row {n}\n" for n in range(100)))):
        os.makedirs(f"{here}/data/runs/runs/1/{name}")
        with open(f"{here}/data/runs/runs/1/{name}/output", "w") as f:
            f.write(text)
    t = terminal(here, 60, 45)
    try:
        t.type("j")
        t.wait(lambda: bar(t.text()) == "runs")
        t.type("\r")
        t.see("output of attempt 1, check-2")
        for key in ("why", "folder", "project", "agent", "model", "args", "brief", "check", "after", "filler", "timeout"):
            assert re.search(f"^│ {key} ", t.text(), re.M), (key, t.text())
        flat = "".join(r[1:-2] for r in t.rows()[1:-1]).replace(" ", "")
        assert long.replace(" ", "") in flat and "x" * 300 + "Z" in flat and r"\x1b[31mred" in flat, t.text()
        assert "from" not in t.text(), t.text()
        t.type("j" * 200)
        t.see("row 99")
        t.type("k" * 200)
        t.see("why")
        for back in "q", "\x1b":
            t.type(back)
            t.wait(lambda: bar(t.text()) == "runs")
            t.type("\r")
            t.see("output of")
    finally:
        t.close()


def check_hostile_text_in_ph():
    """Intent 9. Source: ph. A reason with escapes, joined emoji, accents and wide letters stays in its row: ph shows the right line of the frame in one column, also after a part of the row has changed."""
    here = bench.place()
    do(here, "add", "-", stdin=json.dumps([{"id": x, "check": "true"} for x in "ab"]))
    put(here, pieces={"a": {"state": "asking", "why": HOSTILE}, "b": {"state": "asking", "why": "漢" * 200}})
    pane(here)

    def right():
        rows = read().rstrip("\n").split("\n")
        ends = {sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in r) for r in rows}
        assert len(ends) == 1 and all(r[-1] in "╮│╯" for r in rows), "\n".join(rows)
        return "\n".join(rows)
    first = right()
    assert r"\x1b[31mred\x1b]0;t\x07 \r\x9b2J \u202eback" in first and "…" in first, first
    put(here, pieces={"a": {"state": "failed", "why": "\u2764\ufe0f " + HOSTILE}, "b": {"state": "asking", "why": "x"}})
    bench.wait_for(lambda: re.search("a +failed", read()))
    assert "\u2764\\ufe0f" in right()


def check_motion():
    """Intent 9. Source: own rule. The selection and a row that changes its place go to their new place through the rows between, never back, fast first and then slower, and keys that come on the way all count."""
    here = bench.place()
    do(here, "add", "-", stdin=json.dumps([{"id": f"piece-{n}", "check": "true"} for n in range(25)]))
    put(here)
    t = terminal(here, 80, 40, planted=True)

    def path(sign, act, done):
        """The rows in which a sign was drawn, one for each frame that moved it."""
        begin = len(t.raw)
        act()
        t.wait(done)
        found = [re.search(r"\x1b\[([0-9]+);1H(?:(?!\x1b\[[0-9]+;1H).)*?" + sign, frame, re.S) for frame in t.raw[begin:].split("\x1b[?2026h")]
        return [int(m[1]) for m in found if m]
    try:
        t.wait(lambda: bar(t.text()) == "piece-0")
        smooth = 0
        for n in range(6):
            down = path("▌", lambda: t.type("j" * 20 + "k"), lambda: bar(t.text()) == "piece-19")
            up = path("▌", lambda: t.type("k" * 30), lambda: bar(t.text()) == "piece-0")
            assert down == sorted(down) and up == sorted(up, reverse=True), (down, up)
            # A frame may be late on a full machine, so not every try has steps to look at.
            smooth += len(down) > 4 and down[1] - down[0] > down[-1] - down[-2]
        assert smooth >= 2, (down, up)
        smooth, all = 0, []
        for n in range(6):
            rows = path("▲", lambda: put(here, pieces={"piece-24": {"state": "asking", "why": "x"}}), lambda: "▲" in t.text() and t.at("▲")[1] == 2)
            assert rows == sorted(rows, reverse=True), rows
            all.append(rows)
            smooth += len(rows) > 2 and rows[0] > 5
            put(here)
            t.wait(lambda: "▲" not in t.text())
        assert smooth >= 2, all
    finally:
        t.close()


def check_names_of_the_screen():
    """Intent 9. Source: own rule. Pieces may be called what the screen calls its own moving parts, and all numbers and rows stay as 'status --json' has them."""
    here = bench.place()
    names = ["zero", "run", "left", "top", "bar", "scroll"]
    do(here, "add", "-", stdin=json.dumps([{"id": n, "check": "true"} for n in names]))
    approve(here)
    t = terminal(here)
    t.see("scroll")
    for _ in names:
        t.type("j")
    t.wait(lambda: bar(t.text()) == "scroll", "the bar at the end")
    end = time.monotonic() + 1  # what moves has come to rest by then
    while time.monotonic() < end:
        t.read()
    left = json.loads(do(here, "status", "--json"))["left"]
    assert left == 6 and f"0 run · {left} left" in t.rows()[0], t.text()
    assert re.findall(r"(\w+) +waiting", t.text()) == names, t.text()
    t.type("q")
    t.end()


def check_typed_ahead():
    """Intent 4. Source: own rule. A yes that came together with the a, so before the piece was shown, approves nothing."""
    here = bench.place()
    do(here, "add", "a", "--check", "true")
    t = terminal(here)
    try:
        t.type("ayes\r")
        t.see("Type yes to approve 1:")
        t.type("no\r")
        t.see("a was not approved")
        assert [l["op"] for l in lines(here)] == ["add"], t.text()
    finally:
        t.close()
