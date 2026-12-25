"""Every ordinary way to add a piece gives the same piece, not approved, and shown in full before it is."""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bench import World, digest


def added(how, args="--yolo"):
    """how(w, options, want) adds the piece; options are its fields as they are written in a shell."""
    with World() as w:
        w.add(w.piece("base", agent=None), w.piece("good", agent=None))
        want = w.piece("formed", brief="formed work = all", check="mark formed; test 1 = 1", project="other", after=["base"],
                       filler=True, timeout=90, args=["--x", "a b"] if " " in args else [args])
        options = [("--agent", "claude"), ("--model", "m-1"), ("--brief", want["brief"]), ("--check", want["check"]),
                   ("--project", "other"), ("--after", "base"), ("--timeout", "90s"), ("--args", args)]
        how(w, options, want)
        runs_as(w, want, "base", "good")


def runs_as(w, want, *others):
    got = w.pieces().get(want["id"], {})
    wrong = {k: got.get(k) for k in want if got.get(k) != want[k]}
    assert not wrong, f"the log has {wrong} and not {({k: want[k] for k in wrong})}"
    w.approve(*others)
    w.on()
    w.engine().only(*others)
    shown = w.approve(want["id"])
    assert want["check"].encode() in shown, f"approve does not show the check: {shown[-500:]!r}"
    wrote = json.loads([l for l in w.lines() if json.loads(l)["op"] == "approve"][-1])["pieces"]
    assert wrote == {want["id"]: digest(got)}, f"the approval is {wrote} and not the hash of the line in the log"
    w.only(*others, want["id"])
    ran = [r for r in w.ran() if want["id"] in (r[-1].split()[0], r[2])]
    agent = [["claude", want["folder"], "--model", "m-1", *want["args"], want["brief"]]] if want.get("agent") else []
    assert ran == agent + [["mark", want["folder"], want["id"]]], f"it ran {ran}"


def flat(options):
    return [x for o in options for x in o]


def check_form_options_after():
    """Intent 4. Source: own rule. add ID --option value: not started before its approval, and then exactly as written."""
    added(lambda w, o, want: w.command("add", "formed", "-c", want["folder"], *flat(o), "--filler"))


def check_form_equals():
    """Intent 4. Source: own rule. add ID --option=value: not started before its approval, and then exactly as written."""
    added(lambda w, o, want: w.command("add", "formed", "-c", want["folder"], "--filler", *("=".join(x) for x in o)), "--x 'a b'")


def check_form_joined_folder():
    """Intent 4. Source: own rule. add ID -cDIR: not started before its approval, and then exactly as written."""
    added(lambda w, o, want: w.command("add", "formed", "-c" + want["folder"], *flat(o), "--filler"), "--x 'a b'")


def check_form_options_before():
    """Intent 4. Source: own rule. add --option value ID: not started before its approval, and then exactly as written."""
    added(lambda w, o, want: w.command("add", "-c", want["folder"], *flat(o), "--filler", "formed"))


def check_form_options_around():
    """Intent 4. Source: own rule. add with options on both sides of the ID: not started before its approval, then as written."""
    added(lambda w, o, want: w.command("add", "--filler", *flat(o[:4]), "formed", *("=".join(x) for x in o[4:]), "-c" + want["folder"]))


def check_form_json_file():
    """Intent 4. Source: own rule. add FILE.json: not started before its approval, and then exactly as written."""
    def how(w, options, want):
        with open(w.dir + "/list.json", "w") as f:
            json.dump([want], f, indent=2)
        w.command("add", w.dir + "/list.json")
        os.remove(w.dir + "/list.json")
    added(how)


def check_form_stdin():
    """Intent 4. Source: own rule. add - with JSON from stdin: not started before its approval, and then exactly as written."""
    added(lambda w, o, want: w.add(want))


def check_form_here():
    """Intent 4. Source: own rule. add ID --check CMD in a folder: it waits for its approval and then runs in that folder."""
    with World() as w:
        w.add(w.piece("good", agent=None))
        folder = w.piece("plain")["folder"]
        w.command("add", "plain", "--check", "mark plain", cwd=folder)
        runs_as(w, dict(id="plain", folder=folder, check="mark plain", args=[], after=[], filler=False, timeout=7200), "good")
