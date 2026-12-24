"""The look, as far as a machine can judge it: the exact colours in the bytes that the program writes, and none where none belong."""
import os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rig import *


def in_colour(w, **where):
    """The picture of a list in all its states, once it says what the status says, and then its colours."""
    in_ph = "PH_PANE" in where
    with Tty(w, **where) as t:
        def judge(vt):
            s = w.status()
            return judge_head(vt.lines(), s) + judge_rows(vt.lines(), s) + judge_stream(vt)[:2] + judge_colours(vt, in_ph) + judge_keys(vt, in_ph)
        t.until("the list in its colours", judge)
        t.key(b"jj")
        t.until("the third row is selected", lambda vt: [] if (r := rows_of(vt.lines())) and r[2:] and r[2]["chosen"] else ["it is not"])
        vt = t.until("its colours after a move", judge)
        t.key(b"q")
        assert t.ended() == 0, f"q ends it with {t.p.returncode}"
        right(judge_stream(t.vt()))
        return vt


def check_colours_in_ph():
    """Intent 9. Source: own rule. With PH_PANE each state has its mark and colour, and what glows has the one neon of ph."""
    with World() as w:
        night(w)
        in_colour(w, PH_PANE="bench")


def check_colours_without_ph():
    """Intent 9. Source: own rule. Without PH_PANE what glows turns through purple, blue and pink by its place."""
    with World() as w:
        night(w)
        in_colour(w)


def ticks(vt):
    """The letters that may be written while a time counts: those of its row."""
    rows = {y for y, _ in ticking(vt)}
    return {c[0] for y in rows for c in vt.grid[y]} | set("0123456789dhms") if rows else set()


def turning(vt):
    return [(r["y"], x) for r in rows_of(vt.lines()) if r["state"] in ("running", "checking")
            for x, c in enumerate(vt.grid[r["y"]]) if c[0] and c[0] in "◐◓◑◒"]


def ticking(vt):
    """The places at which the time of a piece that runs stands, in the room of the why."""
    lines, out = vt.lines(), []
    for r in rows_of(lines):
        if r["state"] in ("running", "checking"):
            cells = "".join(c[0] or "\0" for c in vt.grid[r["y"]])
            out += [(r["y"], x) for x in range(cells.index(r["state"], cells.index(r["id"]) + len(r["id"])) + len(r["state"]), vt.w - 1)]
    return out


def settle(t, w):
    """The picture is right, and its last frame is over."""
    t.until("the list", lambda vt: judge_rows(vt.lines(), w.status()))
    end = time.time() + LONG
    while time.time() < end:
        at = len(t.data)
        time.sleep(1.5)
        vt = t.vt() if t.read() else None
        if vt and not vt.modes.get("2026") and not (set(Vt.TOKEN.sub(lambda m: m[0] if len(m[0]) == 1 else "", t.data[at:].decode(errors="replace"))) - set("◐◓◑◒") - ticks(vt)):
            return vt
    raise TimeoutError("the screen never comes to rest")


def check_nothing_is_drawn_for_nothing():
    """Intent 9. Source: own rule. With nothing going on not one byte is written, on a list and on an empty one."""
    with World() as w:
        for fill in (lambda: None, lambda: quiet_list(w)):
            fill()
            with Tty(w, PH_PANE="bench") as t:
                before, at = settle(t, w), len(t.data)
                time.sleep(20 * TICK)
                t.read()
                right(judge_quiet(before.grid, t.vt().grid, t.data[at:], []))


def check_only_the_mark_turns():
    """Intent 9. Source: own rule. While a piece runs only its mark and its time are written: the mark turns, and not faster than it should."""
    with World() as w:
        w.add(w.piece("works"), w.piece("still", agent=None))
        behave(w, "works")
        w.approve("works")
        w.on("low=0")
        w.engine()
        reach(w, {"works": "running"})
        with Tty(w, PH_PANE="bench") as t:
            before, at, began = settle(t, w), len(t.data), time.time()
            time.sleep(4)
            t.read()
            after = t.until("a whole frame", lambda vt: [])
            took = time.time() - began
            right(judge_quiet(before.grid, after.grid, t.data[at:], turning(before), ticking(before)))
            steps = [c for c in t.data[at:].decode(errors="replace") if c in "◐◓◑◒"]
            assert len(set(steps)) > 1, f"the mark does not turn: {steps}"
            assert len(steps) <= 7.5 * took, f"{len(steps)} marks in {took:.1f} s are more than five a second"
            circle = "◐◓◑◒"
            back = [a + b for a, b in zip(steps, steps[1:]) if circle[(circle.index(a) + 3) % 4] == b]
            assert len(back) <= len(steps) / 3, f"the mark turns the wrong way round: {''.join(steps)}"


def check_a_key_is_answered_at_once():
    """Intent 9. Source: own rule. The first frame after a key has changed between the old row and the new one, and it arrives."""
    with World() as w:
        quiet_list(w)
        with Tty(w, PH_PANE="bench") as t:
            settle(t, w)
            for key, step in ((b"j", 1), (b"j", 1), (b"\x1b[B", 1), (b"k", -1), (b"\x1b[A", -1)):
                old = t.vt()
                rows = rows_of(old.lines())
                n = next(i for i, r in enumerate(rows) if r["chosen"])
                a, b = rows[n]["y"], rows[n + step]["y"]
                at = t.key(key)
                until("the answer to a key", lambda: b"\x1b[?2026l" in t.read()[at:])
                first = t.vt(t.data.index(b"\x1b[?2026l", at) + 8)
                way = range(min(a, b), max(a, b) + 1)
                assert any(old.grid[y] != first.grid[y] for y in way), f"the first frame after {key!r} changes nothing between the rows {a} and {b}"
                t.until("the selection arrives", lambda vt: [] if chosen(vt.lines()) == rows[n + step]["id"] else ["not yet"])
                settle(t, w)


def check_screen_without_colour():
    """Intent 9. Source: own rule. With NO_COLOR the screen has all but the colours; with TERM=dumb conductor prints the status."""
    with World() as w:
        night(w)
        with Tty(w, NO_COLOR="1") as t:
            def judge(vt):
                s = w.status()
                return judge_head(vt.lines(), s) + judge_rows(vt.lines(), s) + judge_frame(vt.lines(), t.cols, t.rows)
            t.until("the list", judge)
            t.key(b"j")
            t.until("the selection moves", lambda vt: [] if (r := rows_of(vt.lines()))[1:] and r[1]["chosen"] else ["not yet"])
            t.key(b"q")
            assert t.ended() == 0, f"q ends it with {t.p.returncode}"
            right(judge_no_colour(t.data) + judge_stream(t.vt()) + judge_left(t.vt()), "NO_COLOR")
        with Tty(w, TERM="dumb") as t:
            assert t.ended() == 0, f"with TERM=dumb it ends with {t.p.returncode}"
            right(judge_plain(t.data), "TERM=dumb")
            text = t.data.decode().replace("\r\n", "\n")
            assert text == w.command("status").stdout, f"with TERM=dumb it prints {text!r} and not the status"


def outputs(w):
    return [("status",), ("status", "--json"), ("report", "--since", "2h"), ("report", "--since", "2h", "--json")]


def check_plain_in_a_pipe():
    """Intent 14. Source: own rule. Into a pipe there is no colour, escape or mark, only ASCII, also in a pane of ph, and the columns stand."""
    with World() as w:
        quiet_list(w)
        for more in ({}, dict(PH_PANE="bench")):
            for args in ((), *outputs(w)):
                r = w.command(*args, **more)
                assert r.stdout, f"{args} prints nothing"
                right(judge_plain(r.stdout.encode()), f"{args} into a pipe")
                assert r.stdout.isascii(), f"{args} into a pipe has {sorted(c for c in set(r.stdout) if not c.isascii())}, and the list is all ASCII"
        status = w.command("status").stdout
        assert w.command().stdout == status, "conductor without a terminal does not print what status prints"
        s = w.status()
        right(judge_head(status.split("\n"), s, plain=True) + judge_columns(status, [(p["id"], p["state"]) for p in s["pieces"]]), "status")
        rows = rows_of(status.split("\n"))
        assert [r["id"] for r in rows] == [p["id"] for p in s["pieces"]], f"status is not in the order of the list: {[r['id'] for r in rows]}"


def check_plain_at_a_terminal():
    """Intent 14. Source: own rule. NO_COLOR and TERM=dumb take colour and escapes away at a terminal, and --json has none ever."""
    with World() as w:
        quiet_list(w)
        for args in outputs(w):
            for more in (dict(NO_COLOR="1"), dict(TERM="dumb"), *([dict(PH_PANE="bench")] if "--json" in args else [])):
                with Tty(w, *args, **more) as t:
                    assert t.ended() == 0, f"{args} ends with {t.p.returncode}: {t.data[-200:]!r}"
                    assert t.data, f"{args} prints nothing"
                    right(judge_plain(t.data), f"{args} with {more}")


def check_status_and_report_in_colour():
    """Intent 13. Source: own rule. At a terminal status and report have the marks and colours of the look, in ph and without."""
    with World() as w:
        quiet_list(w)
        for more in (dict(PH_PANE="bench"), {}):
            for args in outputs(w)[::2]:
                with Tty(w, *args, cols=140, **more) as t:
                    assert t.ended() == 0, f"{args} ends with {t.p.returncode}: {t.data[-200:]!r}"
                    vt = t.vt()
                    right(judge_stream(vt, screen=False) + ["a colour stays on"] * vt.styled, str(args))
                    if args == ("status",):
                        assert len(rows_of(vt.lines())) == len(QUIET), f"status shows {vt.lines()}"
                        right(judge_colours(vt, bool(more), screen=False), "status")
                        continue
                    for state in ("passed", "failed"):
                        for n in (1, 2):
                            row = next((r for r in vt.grid if f"{state[:4]}-{n}" in "".join(c[0] for c in r)), None)
                            assert row, f"no row for {state[:4]}-{n} in the report"
                            mark = [c[1] for c in row if c[0] == MARKS[state][0]]
                            assert mark == [MARKS[state][1]], f"the mark of {state[:4]}-{n} in the report is {mark}"


def check_marks_of_all_results():
    """Intent 13. Source: own rule. In report cut-off, stopped and limit have the grey ring, and a run that goes on the turning mark."""
    want = {"passed": "passed", "failed": "failed", "cut-off": "waiting", "stopped": "waiting", "limit": "waiting", None: "running"}
    with World() as w:
        p, t = Past(w), time.time() - 3000
        p.put(t - 1, "set", settings={"agents": "on"})
        for n in range(len(want)):
            p.add(t + n / 10, f"r{n}", agent="claude", model="m-1", brief="work")
        p.approve(t + 1, *(f"r{n}" for n in range(len(want))))
        for n, result in enumerate(want):
            p.start(t + 100 * n + 10, f"r{n}")
            if result:
                p.end(t + 100 * n + 60, f"r{n}", result=result, why="" if result == "passed" else "for a reason")
        p.write()
        for more in (dict(PH_PANE="bench"), {}):
            with Tty(w, "report", cols=140, **more) as t:
                assert t.ended() == 0, f"report ends with {t.p.returncode}: {t.data[-200:]!r}"
                for n, (result, state) in enumerate(want.items()):
                    row = next((r for r in t.vt().grid if f" r{n} " in "".join(c[0] for c in r)), None)
                    assert row, f"no row for r{n}, which is {result}: {t.vt().lines()}"
                    marks, colour = MARKS[state]
                    got = [c[:2] for c in row if c[0] and c[0] in "◐◓◑◒▲●✕○"]
                    assert len(got) == 1 and got[0][0] in marks and got[0][1] == colour, f"the mark of a run that is {result} is {got}"


EVIL = "tame \x1b]0;WORDA\x07 \x1b[2J\x1b[1;1HWORDB \x9b31mWORDC \x1b[?1049l \x07\r\x08 \N{RIGHT-TO-LEFT OVERRIDE}WORDD"


def tame(data, what):
    """Nothing of EVIL has come through as it was."""
    text = data.decode(errors="replace")
    for bad in ("\x1b]0;", "\x1b[1;1HWORDB", "\x9b", "\N{RIGHT-TO-LEFT OVERRIDE}", "\x07", "\x08"):
        assert bad not in text, f"{what}: {bad!r} reaches the terminal"


def check_text_cannot_draw():
    """Intent 9. Source: own rule. Escapes in a question, a why, a brief and the output of a check never reach the terminal."""
    with World() as w:
        with open(w.dir + "/evil", "w") as f:
            f.write(EVIL + "\n")
        w.add(w.piece("asks"), w.piece("fails", agent=None, check=f"cat {w.dir}/evil; exit 1"),
              w.piece("prop", brief="work " + EVIL, check="mark prop # " + EVIL))
        behave(w, "asks", "tame \N{RIGHT-TO-LEFT OVERRIDE}WORDD")  # ph drops a whole report that has a control character in it
        w.approve("asks", "fails")
        w.on("low=0")
        w.engine()
        reach(w, {"asks": "asking", "fails": "failed"})
        why = w.status()["pieces"][0]["why"]
        assert "tame" in why, f"the question is {why!r}"
        with Tty(w, cols=180) as t:  # wide enough that no line of the brief is cut
            def rows(vt):
                got = {r["id"]: r for r in rows_of(vt.lines())}
                return judge_frame([[c[0] for c in r] for r in vt.grid], t.cols, t.rows) + [f"no row {i}" for i in ("asks", "fails", "prop") if i not in got]
            vt = t.until("the rows are whole", rows)
            shown = next(r for r in rows_of(vt.lines()) if r["id"] == "asks")["why"]
            assert re.search(r"tame [!-~]+WORDD", shown), f"the turning character is not shown as an escape: {shown!r}"
            for id, words in (("fails", ["tame", "WORDA", "WORDB", "WORDC", "WORDD"]), ("prop", ["work tame", "WORDA", "WORDB", "WORDC", "WORDD"])):
                while (now := chosen(t.until("the list", rows).lines())) != id:
                    t.key(b"j")
                    t.until("the selection moves", lambda vt: [] if chosen(vt.lines()) not in (None, now) else ["not yet"])
                t.key(b"\r")
                vt = t.until(f"{id} in full", lambda vt: [f"no {x}" for x in words if x not in "\n".join(vt.lines())] + ["the list"] * bool(len(rows_of(vt.lines())) > 2))
                right(judge_frame([[c[0] for c in r] for r in vt.grid], t.cols, t.rows), f"{id} in full")
                t.key(b"q")
            t.until("the list again", rows)
            tame(t.data, "the screen")
        for args in (("status",), ("report",)):
            with Tty(w, *args) as t:
                assert t.ended() == 0
                tame(t.data, args[0])
            right(judge_plain(w.command(*args).stdout.encode()), args[0])
