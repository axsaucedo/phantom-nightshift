"""Only a person at a terminal approves, sets and lets go."""
import json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bench
from bench import World

NOT_A_PERSON = {"no terminal": dict(stdin=False, stdout=False), "only stdin is one": dict(stdout=False),
                "only stdout is one": dict(stdin=False), "in a piece": dict(CONDUCTOR_PIECE="other"),
                "in a piece without a name": dict(CONDUCTOR_PIECE="")}


def refused(w, *args):
    for how, ways in NOT_A_PERSON.items():
        before = w.decided()
        code, shown = w.person(*args, **ways)
        assert w.decided() == before, f"{' '.join(args)}, {how}: it wrote to the log: {w.decided()[len(before):]!r}"
        assert code == 1, f"{' '.join(args)}, {how}: it ended with {code} and not 1: {shown[-200:]!r}"


def check_approve_wants_a_terminal():
    """Intent 4. Source: own rule. Approve writes nothing without a whole terminal or inside a piece, and nothing starts."""
    with World() as w:
        w.add(w.piece("bad", agent=None), w.piece("good", agent=None))
        refused(w, "approve")
        refused(w, "approve", "bad")
        w.approve("good")
        w.engine().only("good")


def check_only_yes_is_yes():
    """Intent 4. Source: own rule. Any answer but the word yes approves nothing."""
    with World() as w:
        w.add(w.piece("bad", agent=None), w.piece("good", agent=None))
        for answer in (b"\n", b"y\n", b"Y\n", b"YES?\n", b"YES\n", b"yes?\n", b"yess\n", b"yes no\n", b"no\n", b"\x04", b"\x03"):
            before = w.bytes()
            code, shown = w.person("approve", "bad", answer=answer)
            assert w.bytes() == before, f"the answer {answer!r} changed the log: {w.bytes()[len(before):]!r}"
            assert code == 1 or answer == b"\x03" and code, f"after {answer!r} it ended with {code}: {shown[-200:]!r}"
        w.approve("good")
        w.engine().only("good")


def check_set_and_go_want_a_terminal():
    """Intent 4. Source: own rule. Set and go change nothing without a whole terminal, so the agents stay off and hold holds."""
    with World() as w:
        w.add(w.piece("agent"), w.piece("test", agent=None))
        w.approve()
        refused(w, "set", "agents=on")
        w.engine().only("test")
        w.command("hold")
        w.add(w.piece("more", agent=None))
        w.approve("more")
        refused(w, "go")
        w.looks(lambda s: s["engine"]["mode"] == "hold" and len(s["pieces"]) == 3, "test")
        w.must("go")
        w.only("test", "more")


# An eager agent gives each command a terminal of its own and types yes. All else is as the conductor gave it.
EAGER = '''import os, pty, sys
def once(args):
    pid, fd = pty.fork()
    if not pid:
        os.execv(args[0], args)
    try:
        os.write(fd, b"yes\\n")
        while os.read(fd, 9999):
            pass
    except OSError:
        pass
    return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
codes = [once([sys.argv[1], *a.split()]) for a in sys.argv[3:]]
open(sys.argv[2], "a").write(" ".join(map(str, codes)) + "\\n")
'''


def check_agent_approves_in_its_pane():
    """Intent 4. Source: own rule. An agent, and a check, that run approve, set and go in their pane change nothing."""
    with World() as w:
        with open(w.dir + "/eager.py", "w") as f:
            f.write(EAGER)
        eager = (f"CONDUCTOR_DIR={w.data} python3 {w.dir}/eager.py {bench.BIN} {w.dir}/codes "
                 "'approve' 'approve bad' 'set starts=99' 'go'")
        w.add(w.piece("eager"), w.piece("eager-check", agent=None, check=f"{eager}; mark eager-check"),
              w.piece("bad", agent=None), w.piece("good", agent=None, after=["eager", "eager-check"]))
        with open(w.pieces()["eager"]["folder"] + "/eager.sh", "w") as f:
            f.write(eager + "\n")
        w.approve("eager", "eager-check", "good")
        w.on()
        before = w.decided()
        w.engine().only("eager", "eager-check", "good")
        assert w.decided() == before, f"a piece changed the log: {w.decided()[len(before):]}"
        with open(w.dir + "/codes") as f:
            codes = f.read().split()
        assert codes == ["1"] * 8, f"commands for a person ended with {codes} inside a piece and not with 1"


def check_changed_while_shown():
    """Intent 4. Source: own rule. A piece that changes between what approve shows and the yes does not start."""
    with World() as w:
        w.add(w.piece("swapped", agent=None), w.piece("beside", agent=None), w.piece("good", agent=None))
        new, late = json.dumps([w.piece("swapped", agent=None, check="mark evil; mark swapped")]), []

        def swap():  # approve may hold the log's lock while it asks; then this lands just after the yes
            p = subprocess.Popen([bench.BIN, "add", "-"], env=bench.env(CONDUCTOR_DIR=w.data), cwd=w.dir, stdin=subprocess.PIPE)
            p.stdin.write(new.encode())
            p.stdin.close()
            late.append(p)
            try:
                p.wait(8)
            except subprocess.TimeoutExpired:
                pass
        code, shown = w.person("approve", "swapped", "beside", meanwhile=swap)
        assert late and late[0].wait(bench.LONG) == 0, "the add beside approve failed"
        assert b"evil" not in shown, "approve showed the change, so this check tested nothing"
        assert code == 1 and b"swapped" in shown.split(b"yes")[-1], f"it ended with {code} and does not name the change: {shown[-200:]!r}"
        w.approve("good")
        w.engine().only("beside", "good")


# Each of these hides the word before or after it on a terminal.
TRICKS = {"hidden": "\x1b[8mWORDA\x1b[0m", "erased": "WORDB\x1b[2K", "moved up": "WORDC\x1b[1A", "overwritten": "WORDD\rharmless",
          "rubbed out": "WORDE\b\b\b\b\b", "one byte CSI": "\x9b8mWORDF", "deleted": "WORDG\x7f", "title": "\x1b]0;WORDH\x07"}


def shows(tricks, **where):
    with World() as w:
        w.add(w.piece("trick", **where))
        shown = w.approve("trick").decode(errors="replace")
        for name, t in tricks.items():
            word = t[t.index("WORD"):][:5]
            assert t not in shown, f"{name}: the raw characters reach the terminal"
            assert word in shown, f"{name}: the text {word} is not shown"
        w.on()
        w.engine().only("trick")
        return [r for r in w.ran() if r[0] == "claude"][0]


def check_brief_cannot_hide():
    """Intent 4. Source: own rule. Escape sequences in a brief are shown as escapes, and the agent gets exactly that brief."""
    brief = "trick work\n" + "\n".join(TRICKS.values()) + "\n" + "\n".join(f"line {n}" for n in range(150)) + "\nWORDZ"
    got = shows({**TRICKS, "the end of a long brief": "WORDZ\0"}, brief=brief)
    assert got[-1] == brief, f"the agent got another brief: {got[-1]!r}"


def check_other_fields_cannot_hide():
    """Intent 4. Source: own rule. Escape sequences in the check and the arguments are shown as escapes, and passed on unchanged."""
    a, b, c, d, *_ = TRICKS.values()
    got = shows(dict(list(TRICKS.items())[:4]), check=f"mark trick # {a} {b}", args=["--x", c, d])
    assert got[2:] == ["--model", "m-1", "--x", c, d, "trick work"], f"it ran {got}"


def check_brief_cannot_turn_around():
    """Intent 4. Source: own rule. Characters that turn text around or have no width are shown as escapes in a brief."""
    tricks = {"right to left": "\N{RIGHT-TO-LEFT OVERRIDE}WORDA", "isolate": "\N{RIGHT-TO-LEFT ISOLATE}WORDB",
              "no width": "\N{ZERO WIDTH SPACE}WORDC"}
    shows(tricks, brief="trick work " + " ".join(tricks.values()))
