"""The screen in a pane of a real ph: what it shows, in which order, and what it does when the list or the pane changes."""
import os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rig import *


def check_open_on_an_empty_list():
    """Intent 9. Source: own rule. The screen opens without a list, no key hurts it, and the first piece appears and runs."""
    with World() as w, Screen(w) as s:
        s.agrees("an empty list")
        s.key("j", "k", "a", "Enter", "Down", "Up")
        s.agrees("an empty list after some keys")
        w.add(w.piece("first", agent=None))
        s.agrees("the first piece", extra=lambda l, st: [] if chosen(l) == "first" else ["it is not selected"])
        w.approve()
        w.command("set")  # printing is for anyone and changes nothing
        w.engine()
        reach(w, {"first": "passed"})
        s.agrees("the piece has passed")
        assert rows_of(s.lines())[0]["state"] == "passed"


def check_real_night():
    """Intent 9. Source: ph. A real night with all kinds of pieces: the screen says what ph ls and the status say, to its end."""
    with World() as w:
        night(w)
        with Screen(w) as s:
            lines = s.agrees("the night on the screen")
            right(judge_frame(lines, 100, 40))
            shown, there = {r["id"]: r for r in rows_of(lines)}, listed()
            asks = {p[:-2]: q["message"] for p, q in there.items() if q["state"] == "blocked" and p != "screen"}
            assert asks == {"ask-1": "which colour?", "ask-2": "may I go on?"}, f"ph ls has the questions {asks}"
            assert {i for i, r in shown.items() if r["state"] == "asking"} == set(asks), f"these ask on the screen: {shown}"
            wrong = {i: shown[i]["why"] for i, m in asks.items() if m not in shown[i]["why"]}
            assert not wrong, f"the question of ph ls is not in the row: {wrong}"
            assert "works-1" in there and shown["works"]["state"] == "running", "works runs in ph and not on the screen"
            assert "proves-1-check" in there and shown["proves"]["state"] == "checking", "the check of proves runs in ph and not on the screen"
            assert "4 run" in head_of(lines), f"four pieces run in ph, and the first row says {head_of(lines)}"
            assert "ask-1" in shown["next"]["why"], f"next does not say that it waits for ask-1: {shown['next']['why']!r}"
            assert "bad" in shown["out"]["why"], f"out does not say that bad has failed: {shown['out']['why']!r}"
            for i in ("ask-1", "ask-2", "works", "proves"):
                let(w, i)
            reach(w, {"ask-1": "passed", "next": "passed", "ask-2": "passed", "works": "passed", "proves": "passed"})
            s.agrees("the end of the night", extra=lambda l, st: [] if "0 run" in head_of(l) else ["something runs"])


def check_groups_and_order():
    """Intent 9. Source: own rule. Pieces in all states stand in their groups, each in the order of the list, with a blank row."""
    with World() as w:
        quiet_list(w)
        with Screen(w) as s:
            lines = s.agrees(extra=lambda l, st: [f"{chosen(l)} is selected at the start and not the first"] * (chosen(l) != QUIET[0]))
            assert [r["id"] for r in rows_of(lines)] == QUIET, f"the order is {[r['id'] for r in rows_of(lines)]} and not {QUIET}"
            right(judge_frame(lines, 100, 40))


def check_first_row():
    """Intent 9. Source: own rule. The first row follows the engine, hold, go, stop and a pause."""
    with World() as w:
        w.add(w.piece("one", agent=None), w.piece("two", agent=None))
        w.command("hold")
        w.approve()
        with Screen(w) as s:
            s.agrees("on hold without an engine", extra=lambda l, st: [] if {"hold", "no engine", "2 left"} <= set(head_of(l)) else ["not so"])
            w.engine()
            s.agrees("the engine is there", extra=lambda l, st: ["no engine"] * (not st["engine"]["running"]))
            os.killpg(w.proc.pid, 9)
            w.proc.wait()
            s.agrees("the engine was killed", extra=lambda l, st: ["it runs"] * st["engine"]["running"])
            w.command("stop")
            s.agrees("stopped", extra=lambda l, st: [] if "stop" in head_of(l) else ["not stopped"])
            till = time.time() + 7200
            w.append(line("pause", until=till))
            w.must("go")
            clock = time.strftime("%H:%M", time.localtime(till))
            s.agrees("a pause", paused=clock, extra=lambda l, st: [] if "go" in head_of(l) else ["not go"])
            w.engine()
            s.agrees("a pause with an engine", paused=clock, extra=lambda l, st: ["no engine"] * (not st["engine"]["running"]))


def check_broken_list():
    """Intent 9. Source: own rule. A broken list is named in a row of its own, the pieces before it stay, and it heals."""
    with World() as w:
        quiet_list(w)
        with Screen(w) as s:
            s.agrees()
            s.go("wait-2")
            whole = w.bytes()
            w.append(b"this is no JSON\n" + line("mode", mode="stop"))
            assert problem(w.status()), "the status names no problem, so this check tests nothing"
            s.agrees("a broken list", extra=lambda l, st: judge_problem(l, problem(st)))
            s.at("wait-2")
            s.key("j")
            s.at("wait-3")
            w.write(whole)
            s.agrees("the list is whole again", extra=lambda l, st: ["the problem is still there"] * any("JSON" in r for r in l))
            os.remove(w.log)
            s.agrees("the log is gone", extra=lambda l, st: ["there are rows"] * bool(rows_of(l)))
            w.write(whole)
            s.agrees("the log is back")


def check_scroll():
    """Intent 9. Source: own rule. A list longer than the screen scrolls with the selection, key by key and with many at once."""
    with World() as w:
        p, ids = Past(w), [f"piece-{n:02}" for n in range(40)]
        p.put(1, "mode", mode="hold")
        for n, i in enumerate(ids):
            p.add(2 + n, i)
        p.approve(50, *ids[::2])
        p.write()
        w.must("set", "low=0")
        want = ids[::2] + ids[1::2]
        with Screen(w, rows=16) as s:
            def seen(id):
                return lambda l, st: [f"{chosen(l)} is selected and not {id}"] * (chosen(l) != id) + judge_frame(l, 100, 16)
            s.go(want[0])
            s.key("k")
            s.agrees("it stops at the first", whole=False, extra=seen(want[0]))
            at = 0
            for step in [1] * 14 + [-1] * 3:
                at += step
                s.key("j" if step > 0 else "k")
                s.agrees(f"the selection on {want[at]}", whole=False, extra=seen(want[at]))
            ph("send", s.name, "j" * 60)
            s.agrees("the last piece", whole=False, extra=seen(want[-1]))
            s.key("Up", "Up", "Down")
            s.agrees("the last but one, with arrows", whole=False, extra=seen(want[-2]))
            ph("send", s.name, "k" * 60)
            s.agrees("the first piece", whole=False, extra=seen(want[0]))


def check_selection_stays():
    """Intent 9. Source: own rule. The selection stays on its piece when rows come, go and change their group."""
    with World() as w:
        quiet_list(w)
        with Screen(w) as s:
            s.agrees()
            s.go("prop-1")
            stays = lambda l, st: [f"{chosen(l)} is selected and not prop-1"] * (chosen(l) != "prop-1")
            w.command("rm", "wait-1", "wait-3")
            s.agrees("two rows above it are gone", extra=stays)
            w.approve("prop-2")
            s.agrees("a row from below goes above it", extra=stays)
            w.add(*(w.piece(f"new-{n}", agent=None) for n in range(4)))
            w.approve("new-1", "new-2")
            s.agrees("new rows on both sides", extra=stays)
            w.approve("prop-1")
            s.agrees("it changes its own group", extra=stays)
            w.add(w.piece("prop-1", agent=None, check="mark other"))
            s.agrees("it goes back", extra=stays)
            w.command("rm", "prop-1")
            s.agrees("the selected piece is gone and another is selected")


def check_sizes():
    """Intent 9. Source: ph. The frame fills the pane at every size that ph gives, lives through tiny ones and is whole after."""
    with World() as w:
        quiet_list(w)
        with Screen(w) as s:
            s.agrees()
            s.go("wait-3")
            pid = raw(s.name)["pid"]

            def fits(l, st):
                p = raw(s.name)
                return judge_frame(l, p["term_w"], p["term_h"]) + [f"{chosen(l)} is selected"] * (chosen(l) != "wait-3")
            for cols, rows in ((70, 12), (180, 50), (52, 24), (100, 9)):
                size(cols, rows)
                until("ph gives the size", lambda: raw(s.name)["term_h"] == rows)
                s.agrees(f"{cols}x{rows}", whole=rows > 20, extra=fits)
            for cols, rows in ((10, 3), (4, 2), (3, 1), (1, 1), (20, 1), (2, 40)):
                size(cols, rows)
                until(f"ph gives {cols}x{rows}", lambda: (raw(s.name)["term_w"], raw(s.name)["term_h"]) == (cols, rows))
                s.key("j", "k")
                assert raw(s.name)["pid"] == pid and not raw(s.name).get("exit"), f"the screen did not live through {cols}x{rows}"
            size(100, 40)
            s.agrees("whole again", extra=fits)
            size(160, 40)
            ph("new", "--right", s.name, "-n", "beside", "--", "/bin/sleep", "600")
            until("the split is there", lambda: 50 < raw(s.name)["term_w"] < 90)
            s.agrees("half of the window", extra=fits)
            before = raw(s.name)["term_w"]
            ph("resize", s.name, "right", "9")
            until("ph moves the line", lambda: raw(s.name)["term_w"] == before + 9)
            s.agrees("after ph resize", extra=fits)
            ph("close", "beside")
            until("the split is gone", lambda: raw(s.name)["term_w"] > 100)
            s.agrees("alone again", extra=fits)


WIDE = {"chinese": "\N{CJK UNIFIED IDEOGRAPH-8272}\N{CJK UNIFIED IDEOGRAPH-5B57}" * 60, "accent": "cafe\N{COMBINING ACUTE ACCENT} " * 30,
        "family": "\N{WOMAN}\N{ZERO WIDTH JOINER}\N{WOMAN}\N{ZERO WIDTH JOINER}\N{GIRL} then words", "flag": "\N{REGIONAL INDICATOR SYMBOL LETTER D}\N{REGIONAL INDICATOR SYMBOL LETTER E} then words",
        "heart": "\N{HEAVY BLACK HEART}\N{VARIATION SELECTOR-16} then words", "thumb": "\N{THUMBS UP SIGN}\N{EMOJI MODIFIER FITZPATRICK TYPE-4} then words",
        "korean": "\N{HANGUL SYLLABLE HAN}\N{HANGUL SYLLABLE GEUL} then words", "long": "abcdefghij" * 40}


def check_wide_text():
    """Intent 9. Source: ph. Wide characters, accents and joined emoji in a why: ph draws the frame's right line in one column."""
    with World() as w:
        p, t = Past(w), time.time() - 999
        for n, (id, words) in enumerate(WIDE.items()):
            p.add(t + n, id)
            p.approve(t + 20 + n, id)
            p.start(t + 40 + 2 * n, id)
            p.end(t + 41 + 2 * n, id, result="failed", why="saw " + words)
        p.write()
        w.must("set", "low=0")
        with Client(70, 24) as c, Screen(w, cols=70, rows=24) as s:
            ph("focus", s.name)

            def whole(lines):
                cells = c.cells(s.name)
                got = {r["id"]: r for r in rows_of(lines)}
                bad = judge_frame([[x or " " for x in r[:1]] + r[1:-1] + [x or " " for x in r[-1:]] for r in cells], raw(s.name)["term_w"], 24)
                bad += [f"no row for {i}" for i in WIDE if i not in got]
                return bad + [f"{i} does not show its words: {r['why']!r}" for i, r in got.items() if not r["why"].startswith("saw ")
                              or "then words" in WIDE[i] and "then words" not in r["why"]]
            s.until("the frame is whole", whole)
            for _ in range(len(WIDE)):  # each row is drawn anew when the selection passes it
                s.key("j")
            s.at("long")
            s.until("the frame is whole after all rows were drawn anew", whole)
            size(69, 24)
            s.until("the frame is whole one column smaller", whole)
