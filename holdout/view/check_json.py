"""Everything as JSON, so that an agent can read the list and fill another one."""
import json, os, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rig import *


def check_fill_a_list_from_another():
    """Intent 14. Source: own rule. The pieces of one status, given to add -, make a list with the same hashes, all proposed."""
    with World() as a, World() as b:
        a.add(a.piece("plain", agent=None), a.piece("first", agent=None, timeout=90), a.piece("agent", args=["--x", "a b", ""], brief="agent work\n\"two\" \\ lines \N{SNOWMAN}"),
              a.piece("after", agent=None, after=["first", "agent"], filler=True, project="other"))
        a.command("hold")
        a.approve("plain", "agent")
        taken = [{k: p[k] for k in PIECE} for p in a.status()["pieces"]]
        b.command("add", "-", input=json.dumps(taken))
        one, two = ({i: digest(p) for i, p in w.pieces().items()} for w in (a, b))
        assert list(one) == list(two) and one == two, f"the hashes are {two} and not {one}"
        assert [{k: p[k] for k in PIECE} for p in b.status()["pieces"]] == taken, "the second status has other pieces"
        assert [p["state"] for p in b.status()["pieces"]] == ["proposed"] * 4, "an approval came along"


def check_shape_of_status():
    """Intent 14. Source: own rule. status --json has the keys and types of the contract, empty, at rest, broken and in a night."""
    with World() as w:
        def shaped(what, s):
            right(judge_shape(s, STATUS, "status"), what)
            for p in s["pieces"]:
                on = p["state"] in RUNS
                assert (p["pane"] is None) != on, f"{what}: {p['id']} is {p['state']} and its pane is {p['pane']}"
                assert (p["why"] == "") == (p["state"] in ("running", "checking", "passed")), f"{what}: {p['id']} is {p['state']} and why is {p['why']!r}"
                begun = p["state"] in (*RUNS, "passed", "failed")
                assert (p["attempt"] is None, p["started"] is None) == (not begun,) * 2, f"{what}: {p['id']} is {p['state']}: {p}"
                assert (p["ended"] is None) == (p["state"] not in ("passed", "failed")), f"{what}: {p['id']} is {p['state']} and ended is {p['ended']}"
        s = w.status()
        shaped("no list", s)
        assert (s["pieces"], s["left"], s["low"], s["engine"]["mode"]) == ([], 0, False, "go"), f"no list gives {s}"
        night(w)
        s = w.status()
        shaped("a night", s)
        assert s["engine"]["pid"] == w.proc.pid, f"the pid is {s['engine']['pid']} and not {w.proc.pid}"
        there = listed()
        assert all(p["pane"] in there for p in s["pieces"] if p["pane"]), "a pane of the status is not in ph ls"
        w.append(line("pause", until=time.time() + 600))
        s = w.status()
        shaped("a pause", s)
        assert abs(s["engine"]["paused_until"] - time.time() - 600) < LONG, f"paused_until is {s['engine']['paused_until']}"
        w.append(b"no JSON\n")
        s = w.status()
        shaped("a broken list", s)
        assert s["engine"]["problem"], "no problem is named"
    with World() as w:
        quiet_list(w)
        shaped("at rest", w.status())


def check_other_values_come_through():
    """Intent 14. Source: spec. The JSON is one document in UTF-8 that another reader takes, with any text in it."""
    with World() as w:
        odd = "a \"quote\" \\ and \t tab \N{SNOWMAN} \N{ROCKET} \N{LINE SEPARATOR} \x1b[31m \x7f end"
        w.add(w.piece("odd", brief="odd " + odd, check="mark odd # " + odd))
        for args in (("status", "--json"), ("report", "--json")):
            text = w.command(*args).stdout
            reader = subprocess.run(["/usr/bin/plutil", "-convert", "xml1", "-o", "-", "-"], input=text.replace("null", "0"), text=True, capture_output=True)
            assert json.loads(text) and reader.returncode == 0, f"{args}: plutil says {reader.stderr or reader.stdout}"
        p = w.status()["pieces"][0]
        assert (p["brief"], p["check"]) == ("odd " + odd, "mark odd # " + odd), f"the text came back as {p['brief']!r}"
