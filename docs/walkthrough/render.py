"""Makes the pictures of WALKTHROUGH.md: python3 docs/walkthrough/render.py. It takes about eight minutes.

It opens the playground of 'make try' in a pseudo terminal, types what the walkthrough says, and draws the cells of that terminal as they are at that moment. Nothing in the pictures is written by hand.
"""
import html, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO + "/tests")
import bench, playground
from terminal import Cell, Terminal

DEMO = HERE + "/demo"
CONDUCTOR = DEMO + " conductor"

ESCAPE = re.compile(r"\x1b\[([?>=<]?)([0-9;:]*)[ -/]*([@-~])|\x1b[\]P_^].*?(?:\x1b\\|\x07)|\x1b[^\[\]P_^]|[\x00-\x1f\x7f]|[^\x00-\x1f\x7f]", re.S)
CUT = re.compile(r"\x1b(?:\[[?>=<]?[0-9;:]*[ -/]*|[\]P_^](?:(?!\x1b\\|\x07).)*)?\Z", re.S)


class Screen(Terminal):
    """The terminal of the checks knows only what the conductor writes. This one also passes over all else that ph writes."""

    def take(self, data):
        data = self.rest + data
        for back in range(4):  # a letter may be cut in two
            try:
                text = data[:len(data) - back].decode()
                break
            except UnicodeDecodeError:
                pass
        else:
            text = data.decode(errors="replace")
            back = 0
        cut = CUT.search(text)
        keep = text[cut.start():] if cut else ""
        self.rest, text = keep.encode() + data[len(data) - back:], text[:len(text) - len(keep)]
        for m in ESCAPE.finditer(text):
            private, numbers, letter = m.groups()
            sign = m.group()
            if letter:
                self.control(private, [int(n or 0) for n in re.split("[;:]", numbers)], letter)
            elif sign == "\b":
                self.x = max(self.x - 1, 0)
            elif sign in "\r\n":
                self.x, self.y = (0, self.y) if sign == "\r" else (self.x, min(self.y + 1, self.h - 1))
            elif sign >= " " and sign != "\x7f":
                self.put(sign)

    def control(self, private, n, letter):
        if private and letter in "hl" and n[0] != 1049:
            self.modes[n[0]] = letter == "h"
        elif private:
            return
        elif letter == "G":
            self.x = min(max(n[0], 1), self.w) - 1
        elif letter == "m":
            while n:
                code = n.pop(0)
                if code == 0:
                    self.ink = self.ground = None
                elif code in (38, 48) and n and n[0] == 2:
                    rgb, n = tuple(n[1:4]), n[4:]
                    self.ink, self.ground = (rgb, self.ground) if code == 38 else (self.ink, rgb)
                elif code == 39:
                    self.ink = None
                elif code == 49:
                    self.ground = None
        elif letter in "HJK":
            self.escape(private, n, letter)


def svg(t):
    """The cells as a picture. Letters of one colour in a row are one text, and each sign that is no ASCII stands alone at its cell, since its width is not sure."""
    W, H = 9.03, 20
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{t.w * W + 20:.0f}" height="{t.h * H + 20}" font-family="Menlo, monospace" font-size="15" xml:space="preserve"><rect width="100%" height="100%" fill="#0b0810"/>']
    for y, row in enumerate(t.cells):
        x = 0
        while x < t.w:
            end = x + 1
            while end < t.w and row[end].ground == row[x].ground:
                end += 1
            if row[x].ground:
                out.append(f'<rect x="{10 + x * W:.1f}" y="{10 + y * H}" width="{(end - x) * W + 0.4:.1f}" height="{H}" fill="#{bytes(row[x].ground).hex()}"/>')
            x = end
    for y, row in enumerate(t.cells):
        for part in re.finditer("[!-~](?:[ -~]*[!-~])?|[^ -~]", "".join(c.text[:1] or "\0" for c in row)):
            at, end = part.span()
            while at < end:
                ink, to = row[at].ink, at + 1
                while to < end and (row[to].ink == ink or row[to].text == " "):
                    to += 1
                text = "".join(c.text for c in row[at:to]).rstrip()
                if text and text != "\0":
                    fit = f' textLength="{len(text) * W:.1f}"' if len(text) > 1 else ""
                    out.append(f'<text x="{10 + at * W:.1f}" y="{10 + y * H + 15}"{fit} fill="#{bytes(ink or (230, 230, 230)).hex()}">{html.escape(text)}</text>')
                at = to
    return "\n".join(out + ["</svg>\n"])


def save(t, name):
    with open(f"{HERE}/{name}.svg", "w") as f:
        f.write(svg(t))
    print(f"--- {name}\n{t.text()}", flush=True)


class Tour:
    def __init__(self, w=150, h=38):
        self.here = playground.HERE
        self.t = Screen([DEMO], {"PATH": os.path.dirname(sys.executable) + ":/usr/bin:/bin", "HOME": os.path.expanduser("~"), "TERM": "xterm-256color", "COLORTERM": "truecolor", "LANG": "en_US.UTF-8"}, "/", w, h)
        self.t.see("$", "conductor add hello")
        self.rest(2)

    def rest(self, seconds=1):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.t.read()

    def type(self, text):
        self.t.type(text)
        self.rest(0.3)

    def run(self, command, *texts):
        """A command in the shell, and what must be on the screen after it."""
        self.type(command + "\r")
        self.rest()
        if texts:
            self.t.see(*texts)
        self.rest()

    def shot(self, name):
        self.rest(0.5)
        self.t.wait(lambda: True)
        save(self.t, name)

    def click(self, text, last=False):
        """A click with the mouse on a text."""
        found = [(x, y) for y, row in enumerate(self.t.rows()) for x in [row.find(text)] if x >= 0]
        assert found, f"{text!r} is not there to click:\n{self.t.text()}"
        x, y = found[-1 if last else 0]
        # str.find counts signs and not cells, but no wide sign stands left of what we click.
        self.t.type(f"\x1b[<0;{x + 1};{y + 1}M\x1b[<0;{x + 1};{y + 1}m")
        self.rest()

    def shell(self):
        self.click("bash · ")

    def screen(self):
        self.click("conductor · ", last=True)

    def approve(self, command=CONDUCTOR + " approve"):
        self.run("clear")  # else the question before is taken for this one, and the yes comes too early
        self.run(command, "Type yes to approve")
        self.run("yes", "approved ")

    def until(self, what):
        """Waits for what the program itself says in 'status --json'."""
        def look():
            self.t.read()
            now = {p["id"]: p["state"] for p in json.loads(subprocess.run([DEMO, "conductor", "status", "--json"], capture_output=True, text=True).stdout)["pieces"]}
            return all(now.get(k) == v for k, v in what.items())
        bench.wait_for(look, what=str(what))
        self.rest(1.5)

    def pick(self, id):
        """Moves the selection of the screen to a piece, from the top down."""
        self.type("k" * 15)
        self.rest(0.6)
        for _ in range(15):
            if any(re.search(f"▌. {id} ", row) for row in self.t.rows()):
                return
            self.type("j")
            self.rest(0.4)
        raise AssertionError(f"{id} cannot be selected:\n{self.t.text()}")


def look():
    """make look at a terminal that is no pane of ph. It asks ph for its panes, so it gets ours."""
    bench.start()
    t = Screen(["/usr/bin/make", "-C", REPO, "look"], bench.env(), REPO, 110, 32)
    t.see("rename-the-crate")
    end = time.monotonic() + 1.5
    while time.monotonic() < end:
        t.read()
    save(t, "01-look")
    t.type("q")
    t.end()


def small_night():
    """make night T="14 6", which has a ph of its own too."""
    env = {"PATH": os.path.dirname(sys.executable) + ":" + os.path.dirname(bench.PH) + ":/usr/bin:/bin:/usr/sbin:/sbin", "HOME": os.path.expanduser("~"), "TERM": "xterm-256color", "LANG": "en_US.UTF-8"}
    t = Screen(["/usr/bin/make", "-C", REPO, "night", "T=14 6"], env, REPO, 110, 32)
    end = time.monotonic() + 600
    while t.code is None and time.monotonic() < end:
        t.read()
    t.end()
    save(t, "22-small-night")


def tour():
    t = Tour()
    t.shot("02-playground")

    t.shell()
    t.run("clear")
    t.run(f"{CONDUCTOR} add {t.here}/one.json", "added sums")
    t.run(f"{CONDUCTOR} approve", "Type yes to approve 1")
    t.shot("03-approve")
    t.run("yes", "approved sums")
    t.run(f"{CONDUCTOR} start", "the engine runs now")
    t.until({"sums": "passed"})
    t.shot("04-passed")

    t.run("clear")
    t.run(f"{CONDUCTOR} add ship --check 'echo shipped'", "added ship")
    t.run(f"echo yes | {CONDUCTOR} approve", "only a person")
    t.run(f"{CONDUCTOR} approve", "Type yes to approve 1")
    t.run("no", "nothing was approved")
    t.shot("05-only-you")
    t.approve()
    t.until({"ship": "passed"})
    t.run("clear")
    t.run(f"""echo '[{{"id": "ship", "folder": "{t.here}", "check": "echo something else"}}]' | {CONDUCTOR} add -""", "to be approved")
    t.run(f"{CONDUCTOR} status", "not approved")
    t.shot("06-changed")
    t.run(f"{CONDUCTOR} rm ship")

    t.run("clear")
    t.run(f"{CONDUCTOR} add {t.here}/night.json", "to be approved")
    t.run(f"{CONDUCTOR} set agents=on", "agents=on")
    t.approve()
    t.run("clear")
    t.screen()
    t.until({"pick-a-colour": "asking"})
    t.shot("07-night")
    t.pick("pick-a-colour")
    t.until({"lexer": "running"})
    t.shot("08-asking")
    t.type("\r")
    t.t.see("Two colours fit the page.")
    t.type("blue")
    t.shot("09-its-pane")
    t.type("\r")
    t.until({"pick-a-colour": "passed"})
    t.until({"old-links": "failed", "new-menu": "left-out"})
    t.pick("old-links")
    t.type("\r")
    t.t.see("dead link: /about/team")
    t.shot("10-failed")
    t.type("q")
    t.until({"printer": "passed", "long-test": "passed"})
    t.shot("11-morning")

    t.shell()
    t.run("clear")
    t.run(f"cat {t.here}/lexer/told.txt", "You have tried this before")
    t.shot("12-second-try")
    t.run("clear")
    t.run(f"{CONDUCTOR} report", "long-test")
    t.shot("13-report")
    t.run("clear")
    t.run(f"{CONDUCTOR} report --json | head -c 700", "idle_with_work")
    t.shot("14-json")

    t.run("clear")
    t.run(f"{CONDUCTOR} add left -c {t.here}/spec --project demo --check 'sleep 60'", "added left")
    t.run(f"{CONDUCTOR} add right -c {t.here}/site --project demo --check 'sleep 60'", "added right")
    t.approve()
    t.until({"left": "checking"})
    t.run("clear")
    t.run(f"{CONDUCTOR} set", "project=1")
    t.shot("15-limits")
    t.run(f"{CONDUCTOR} set project=2", "project=2")
    t.until({"right": "checking"})
    t.until({"left": "passed", "right": "passed"})
    t.run(f"{CONDUCTOR} set project=1", "project=1")

    t.run("clear")
    t.run(f"{CONDUCTOR} add nap --check 'sleep 120; echo rested'", "added nap")
    t.approve()
    t.until({"nap": "checking"})
    t.run("clear")
    t.run(DEMO + " ph ls", "nap-1")
    t.shot("16-low")
    t.run("clear")
    t.run(f"""kill -9 $({CONDUCTOR} status --json | python3 -c 'import json, sys; print(json.load(sys.stdin)["engine"]["pid"])')""", "no engine")
    t.shot("17-killed")
    t.run(f"{CONDUCTOR} start", "runs now")
    t.until({"nap": "passed"})
    t.run("clear")
    t.run(f"{CONDUCTOR} report | grep nap", "passed")
    t.shot("18-taken-up")

    t.run("clear")
    t.run(f"{CONDUCTOR} add first --check 'sleep 20'", "added first")
    t.run(f"{CONDUCTOR} add second --after first --check true", "added second")
    t.approve()
    t.run("clear")
    t.run(f"{CONDUCTOR} hold")
    t.until({"first": "passed", "second": "waiting"})
    t.shot("19-hold")
    t.run(f"{CONDUCTOR} go")
    t.until({"second": "passed"})
    t.run("clear")
    t.run(f"{CONDUCTOR} add endless --check 'sleep 600'", "added endless")
    t.approve()
    t.until({"endless": "checking"})
    t.run("clear")
    t.run(f"{CONDUCTOR} stop", "stopped: nothing runs")
    t.shot("20-stop")
    t.run(f"{CONDUCTOR} rm endless")
    t.run(f"{CONDUCTOR} go")

    t.run("clear")
    t.run(f"cp {t.here}/data/log.jsonl {t.here}/saved.jsonl")
    t.run(f"echo rubbish >> {t.here}/data/log.jsonl")
    t.run(f"{CONDUCTOR} status")
    t.shot("21-broken")
    t.run(f"cp {t.here}/saved.jsonl {t.here}/data/log.jsonl")
    t.run(f"{CONDUCTOR} status")
    subprocess.run([DEMO, "end"], check=True)
    t.t.end()


def main():
    """All pictures, or some: render.py tour, and look and small_night for the first and the last."""
    if os.path.exists(playground.HERE):
        sys.exit("the playground is open; end it first: " + DEMO + " end")
    for name in sys.argv[1:] or ("look", "tour", "small_night"):
        globals()[name]()
        bench.stop()


if __name__ == "__main__":
    main()
