"""What the keys do: to the pane of a piece, to its full text, to its approval, and out."""
import os, re, sys, termios

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rig import *


def check_enter_goes_to_the_pane():
    """Intent 9. Source: ph. Enter brings the pane of the selected piece to the front, also after rows have moved."""
    with World() as w:
        night(w)
        with Client(100, 40), Screen(w) as s:
            def goes(id):
                ph("focus", s.name)
                s.go(id)
                s.key("Enter")
                until(f"ph ls says that {id}-1 has the focus", lambda: listed().get(f"{id}-1", {}).get("focused"))
                assert not listed()[s.name]["focused"], "two panes have the focus"
            s.agrees()
            goes("ask-2")
            goes("works")
            ph("focus", s.name)
            s.go("ask-2")
            let(w, "ask-1")
            reach(w, {"ask-1": "passed", "next": "passed"})
            s.agrees("the rows have moved")
            s.at("ask-2")
            s.key("Enter")
            until("ph ls says that ask-2-1 has the focus", lambda: listed()["ask-2-1"]["focused"])
            s.agrees("it goes on behind the other tab")
            assert not listed()[s.name]["focused"], "two panes have the focus"


def check_enter_shows_in_full():
    """Intent 9. Source: own rule. Enter on a piece without a pane shows all of it and its last output, until q or Escape."""
    with World() as w:
        brief = "tell the story of the brief"
        w.add(w.piece("told", brief=brief, project="tales", args=["--slow"], check="echo one; echo the last words; mark told"),
              w.piece("fails", agent=None, check="echo saw 4 and not 3; exit 1"), w.piece("later", agent=None, after=["told"], check="mark later"))
        w.approve("told", "fails")
        w.on("low=0")
        w.engine()
        reach(w, {"told": "passed", "fails": "failed", "later": "proposed"})
        folder = w.pieces()["told"]["folder"]
        with Screen(w, cols=160) as s:
            s.agrees()
            for id, words, back in (("told", (brief, "tales", "--slow", "m-1", "mark told", folder, "the last words"), "q"),
                                    ("fails", ("saw 4 and not 3", "exit 1"), "Escape"), ("later", ("mark later", "told"), "q")):
                s.go(id)
                s.key("Enter")
                lines = s.shows(*words, what=f"{id} in full")
                assert len(rows_of(lines)) < 3, "the list is still there"
                right(judge_frame(lines, 160, 40))
                s.key(back)
                s.agrees(f"back in the list with {back}")
                s.at(id)


def check_a_approves():
    """Intent 9. Source: own rule. The key a asks for yes at the same terminal, for that piece only, and the screen comes back."""
    with World() as w:
        w.add(*(w.piece(i, agent=None) for i in ("one", "two", "three")))
        w.command("hold")
        with Screen(w) as s:
            s.agrees()
            for answer, state in (("no", "proposed"), ("yes", "waiting")):
                s.go("two")
                s.key("a")
                lines = s.shows("mark two", what="approve shows the check of the piece")
                assert "mark one" not in "\n".join(lines) and "mark three" not in "\n".join(lines), "it shows other pieces too"
                assert w.status()["pieces"][1]["state"] == "proposed", "it is approved before the answer"
                ph("send", s.name, answer, "--enter")
                s.agrees(f"back after {answer}", extra=lambda l, st: [f"two is not {state}"] * (st["pieces"][1]["state"] != state))
                s.at("two")
            assert [p["state"] for p in w.status()["pieces"]] == ["proposed", "waiting", "proposed"], "another piece was approved"
            before = w.bytes()
            s.key("a", "j")  # two waits, so a does nothing and j still moves
            s.agrees("a on a piece that waits", extra=lambda l, st: ["the selection did not move"] * (chosen(l) != "one"))
            assert w.bytes() == before, "the key a changed the log for a piece that is not proposed"


def check_leaves_the_shell_as_it_was():
    """Intent 9. Source: ph. After q and after C-c the shell has its old screen, its state is none, and the engine goes on."""
    with World() as w:
        w.add(w.piece("one", agent=None), w.piece("two", agent=None))
        w.engine().looks()
        size(100, 40)
        ph("new", "-n", "shell", "-c", w.dir, "--", "/bin/sh")
        s = Screen.__new__(Screen)
        s.w, s.name = w, "shell"
        for key, id in (("q", "one"), ("C-c", "two")):
            ph("send", "shell", f"echo before-{id}", "--enter")
            s.shows(f"\nbefore-{id}", what="the shell answers")
            before = [l for l in s.lines() if l.strip()]
            ph("send", "shell", f"CONDUCTOR_DIR={w.data} {bench.BIN}; echo left_$?_{id}", "--enter")
            s.agrees("the screen in the shell")
            w.command("hold")
            w.approve(id)
            s.state("low work is said, so that there is something to take back", "blocked", "1 left")
            s.key(key)
            lines = s.shows(f"left_0_{id}", what=f"{key} leaves with 0")
            missing = [l for l in before if l not in lines]
            assert not missing, f"after {key} the shell lost what it had: {missing}"
            assert not any("╭" in l or "╰" in l for l in lines), f"after {key} a part of the frame is still there"
            s.state(f"no question is left after {key}", "none")
            assert w.proc.poll() is None, f"{key} ended the engine"
            w.must("go")
            reach(w, {id: "passed"})
        ph("close", "shell")


def check_leaves_the_terminal_as_it_was():
    """Intent 9. Source: spec. All modes that the screen sets are taken back, and the terminal's settings are the old ones."""
    with World() as w:
        quiet_list(w)
        shell = 'trap : INT; /bin/stty -g > old; "$@"; c=$?; /bin/stty -g > new; exit $c'
        for key in (b"q", b"\x03"):
            with Tty(w, before=["/bin/sh", "-c", shell, "sh"]) as t:
                t.until("the list", lambda vt: judge_rows(vt.lines(), w.status()))
                t.key(b"\r")
                t.until("a piece in full", lambda vt: ["the list is there"] * (len(rows_of(vt.lines())) > 3))
                t.key(b"q")
                t.until("the list again", lambda vt: judge_rows(vt.lines(), w.status()))
                assert not termios.tcgetattr(t.slave)[3] & termios.ICANON, "it reads whole lines and not keys, so this tests nothing"
                t.key(key)
                assert t.ended() == 0, f"after {key!r} it ends with {t.p.returncode}"
                right(judge_left(t.vt()), f"after {key!r}")
                old, new = (open(f"{w.dir}/{n}").read().strip() for n in ("old", "new"))
                # PENDIN is the kernel's own note that typed text waits, which it sets on the way back to whole lines.
                old, new = (re.sub("lflag=([0-9a-f]+)", lambda m: f"lflag={int(m[1], 16) & ~termios.PENDIN:x}", x) for x in (old, new))
                assert old and old == new, f"after {key!r} the terminal has the settings {new} and not {old}"


def check_closed_pane():
    """Intent 9. Source: processes. ph close on the screen ends its program and nothing else: the engine starts the next piece."""
    with World() as w:
        w.add(w.piece("one", agent=None))
        w.engine().looks()
        with Screen(w) as s:
            s.agrees()
            pid = raw(s.name)["pid"]
            ph("close", s.name)
            until("the program of the screen has ended", lambda: pid not in dict(bench.processes()))
            assert w.proc.poll() is None, "the engine ended with the screen"
            w.approve()
            reach(w, {"one": "passed"})
