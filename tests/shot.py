"""Shows the screen over a list with a piece in every state, without an engine.

python3 tests/shot.py --live              opens it here: make look
python3 tests/shot.py [WxH] [KEYS] [ph]   runs it at a pseudo terminal, types KEYS and writes its last frame to tmp/shot.svg; 'ph' has the one neon colour that ph's shader finds
"""
import hashlib, html, json, os, re, shutil, sys, time

TESTS = os.path.dirname(os.path.abspath(__file__))
HERE = os.path.dirname(TESTS) + "/tmp/look"
BRIEF = "Read ADR-004 and make the parser take nested blocks.\n\nKeep the old form working. The checks in tests/parser say what counts.\nCommit each step."
# id, project, agent, after, state, attempts as (minutes ago, minutes long, result, why)
LIST = [
    ("read-the-adrs", "phactory", "claude", [], "passed", [(341, 12, "passed", "")]),
    ("lexer", "phactory", "claude", ["read-the-adrs"], "passed", [(329, 47, "failed", "exit 2"), (282, 31, "passed", "")]),
    ("bench-idle", "phactory", None, ["lexer"], "passed", [(250, 58, "passed", "")]),
    ("parser", "phactory", "claude", ["lexer"], "running", [(17, None, "", "")]),
    ("index-pages", "agentmap", "codex", [], "asking", [(26, None, "", "")]),
    ("fuzz-an-hour", "agentmap", None, [], "checking", [(8, None, "", "")]),
    ("old-imports", "website", "copilot", [], "failed", [(190, 22, "failed", "exit 1"), (166, 35, "failed", "exit 1: 3 of 41 checks failed: links, feed, 漢字 titles")]),
    ("new-front-page", "website", "claude", ["old-imports"], "left-out", []),
    ("printer", "phactory", "claude", ["parser"], "waiting", []),
    ("notes-of-the-week", "website", "claude", [], "waiting", []),
    ("tidy-the-changelog", "phactory", "codex", ["printer"], "waiting", []),
    ("rename-the-crate", "phactory", "codex", [], "proposed", []),
    ("try-arm-runners", "agentmap", None, [], "proposed", []),
]


def digest(piece):
    return hashlib.sha256(json.dumps(piece, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def prepare():
    shutil.rmtree(HERE, ignore_errors=True)
    os.makedirs(HERE + "/data")
    now, lines, plant = time.time(), [], {"engine": {"running": True, "pid": 1}, "pieces": {}}
    for id, project, agent, after, state, attempts in LIST:
        os.makedirs(f"{HERE}/{id}")
        piece = {"id": id, "folder": f"{HERE}/{id}", "project": project, "agent": agent, "model": agent and "a-model-5", "args": [], "brief": agent and BRIEF, "check": "make test", "after": after,
                 "filler": id == "fuzz-an-hour", "timeout": 7200}
        lines.append({"t": now - 30000, "op": "add", "piece": piece})
        if state != "proposed":
            lines.append({"t": now - 22000, "op": "approve", "pieces": {id: digest(piece)}})
        for n, (ago, long, result, why) in enumerate(attempts, 1):
            lines.append({"t": now - ago * 60, "op": "start", "id": id, "attempt": n, "hash": digest(piece)})
            if long:
                lines.append({"t": now - (ago - long) * 60, "op": "end", "id": id, "attempt": n, "result": result, "why": why})
                os.makedirs(f"{HERE}/data/runs/{id}/{n}/check")
                with open(f"{HERE}/data/runs/{id}/{n}/check/output", "w") as f:
                    f.write("ok      links\nok      feed\nFAILED  漢字 titles: \x1b[31mexpected 41, got 38\x1b[0m\nmake: *** [test] Error 1\n" if result == "failed" else "41 checks passed\n")
        if state in ("asking", "checking"):
            plant["pieces"][id] = {"state": state, "why": "permission: Bash: make index" if state == "asking" else ""}
        # No pane here is real, so Enter shows the piece and never asks the owner's ph.
        plant["pieces"].setdefault(id, {})["pane"] = None
    lines.insert(0, {"t": now - 40000, "op": "set", "settings": {"agents": "on"}})
    lines.sort(key=lambda l: l["t"])
    with open(HERE + "/data/log.jsonl", "w") as f:
        f.writelines(json.dumps(l, ensure_ascii=False) + "\n" for l in lines)
    with open(HERE + "/plant.json", "w") as f:
        json.dump(plant, f)
    return {"CONDUCTOR_DIR": HERE + "/data", "PLANT": HERE + "/plant.json"}


def svg(t):
    """The cells as a picture, each letter at the place of its cell."""
    W, H = 9.03, 20
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{t.w * W + 20:.0f}" height="{t.h * H + 20}" font-family="Menlo" font-size="15"><rect width="100%" height="100%" fill="#0b0810"/>']
    for y, row in enumerate(t.cells):
        for x, c in enumerate(row):
            if c.ground:
                out.append(f'<rect x="{10 + x * W:.2f}" y="{10 + y * H}" width="{W + 0.4:.2f}" height="{H}" fill="rgb{c.ground}"/>')
        for x, c in enumerate(row):
            if c.text.strip():
                out.append(f'<text x="{10 + x * W:.2f}" y="{10 + y * H + 15}" fill="rgb{c.ink or (230, 230, 230)}">{html.escape(c.text)}</text>')
    return "\n".join(out + ["</svg>"])


def main(args):
    env = prepare()
    if args == ["--live"]:
        os.execve(sys.executable, [sys.executable, TESTS + "/planted.py"], {**os.environ, **env})
    from terminal import Terminal
    size = [int(n) for a in args for n in re.findall("[0-9]+", a) if re.fullmatch("[0-9]+x[0-9]+", a)] or [110, 32]
    keys = "".join(a for a in args if not re.fullmatch("[0-9]+x[0-9]+|ph", a)).replace("ENTER", "\r")
    env.update(PATH="/usr/bin:/bin", HOME=HERE, TERM="xterm-256color", LANG="en_US.UTF-8", **({"PH_PANE": "p1"} if "ph" in args else {}))
    t = Terminal([sys.executable, TESTS + "/planted.py"], env, HERE, *size)
    try:
        t.see("conductor")
        t.type(keys)
        end = time.monotonic() + 1.5
        while time.monotonic() < end:
            t.read()
    finally:
        t.close()
    with open(os.path.dirname(HERE) + "/shot.svg", "w") as f:
        f.write(svg(t))
    print(t.text())


if __name__ == "__main__":
    main(sys.argv[1:])
