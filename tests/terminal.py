"""A terminal of our own: it runs a program at a pseudo terminal of a given size and keeps what it draws, with the colours, which 'ph read' does not give.

It knows only what the conductor may write and raises on anything else, so a stray escape is a finding.
"""
import collections, fcntl, os, pty, re, select, signal, struct, termios, time, unicodedata

import bench

Cell = collections.namedtuple("Cell", "text ink ground", defaults=(" ", None, None))
PIECE = re.compile(r"\x1b\[(\??)([0-9;]*)([A-Za-z])|\x1b\](.*?)(?:\x1b\\|\x07)|([\r\n])|([^\x00-\x1f\x7f-\x9f])", re.S)


def size(fd, w, h):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", h, w, 0, 0))


class Terminal:
    def __init__(self, argv, env, cwd, w=100, h=30):
        self.w, self.h, self.raw, self.rest, self.told, self.modes, self.code = w, h, "", b"", [], {}, None
        self.clear()
        self.main = None
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            try:
                size(0, w, h)
                os.chdir(cwd)
                os.execve(argv[0], argv, env)
            finally:
                os._exit(127)
        size(self.fd, w, h)
        self.before = termios.tcgetattr(self.fd)

    def clear(self):
        self.cells, self.x, self.y, self.ink, self.ground = [[Cell()] * self.w for _ in range(self.h)], 0, 0, None, None

    def resize(self, w, h):
        # The text stays, as in a real terminal: a program that is told no new size draws nothing new.
        self.cells = [(row + [Cell()] * w)[:w] for row in (self.cells + [[Cell()] * w] * h)[:h]]
        self.w, self.h = w, h
        size(self.fd, w, h)

    def type(self, text):
        os.write(self.fd, text.encode())

    def rows(self):
        return ["".join(c.text for c in row).rstrip() for row in self.cells]

    def text(self):
        return "\n".join(self.rows())

    def at(self, text):
        """(x, y) of the first cell of a text."""
        for y, row in enumerate(self.cells):
            for x in range(self.w):
                if "".join(c.text for c in row[x:x + len(text)]) == text:
                    return x, y
        raise AssertionError(f"{text!r} is not on the screen:\n{self.text()}")

    def look(self, text):
        """The colours of each of its letters."""
        x, y = self.at(text)
        return [(c.ink, c.ground) for c, t in zip(self.cells[y][x:], text) if t != " "]

    def read(self, wait=0.05):
        """Takes in what is there. False once the program has ended and all of it is read."""
        if select.select([self.fd], [], [], wait)[0]:
            try:
                data = os.read(self.fd, 65536)
            except OSError:
                data = b""
            if data:
                self.take(data)
                return True
        if self.code is None:
            done, status = os.waitpid(self.pid, os.WNOHANG)
            if done:
                self.code = os.waitstatus_to_exitcode(status)
                return True
        return self.code is None

    def wait(self, condition, what="the condition"):
        end = time.monotonic() + bench.LIMIT
        # Not in the middle of a frame, as a terminal with synchronised output would not show it either.
        while self.modes.get(2026) and self.code is None or not condition():
            if not self.read() and not condition():
                raise AssertionError(f"it ended with {self.code} before {what}:\n{self.text()}\n{self.raw[-500:]!r}")
            if time.monotonic() > end:
                raise TimeoutError(f"{what} did not hold:\n{self.text()}")

    def see(self, *texts):
        self.wait(lambda: all(t in self.text() for t in texts), f"{texts} on the screen")

    def end(self):
        """Reads to its end and gives its exit status."""
        self.wait(lambda: self.code is not None, "its end")
        while self.read(0):
            pass
        return self.code

    def close(self):
        if self.code is None:
            os.kill(self.pid, signal.SIGKILL)
            os.waitpid(self.pid, 0)
        os.close(self.fd)

    def take(self, data):
        # A character or an escape may be cut in two between two reads.
        data = self.rest + data
        keep = re.search(rb"(\x1b(\[[?0-9;]*|\][^\x07\x1b]*\x1b?)?|[\xc0-\xff][\x80-\xbf]{0,2})\Z", data)
        self.rest = b""
        if keep:
            tail = keep.group()
            whole = tail[0] != 0x1b and len(tail) == (2 if tail[0] < 0xe0 else 3 if tail[0] < 0xf0 else 4)
            if not whole:
                data, self.rest = data[:keep.start()], tail
        text = data.decode()
        self.raw += text
        at = 0
        while at < len(text):
            m = PIECE.match(text, at)
            assert m, f"an escape or a control character that is not ours: {text[at:at + 40]!r}"
            at = m.end()
            private, numbers, letter, told, move, sign = m.groups()
            if sign:
                self.put(sign)
            elif move:
                self.x, self.y = (0, self.y) if move == "\r" else (self.x, self.y + 1)
                if self.y == self.h:
                    self.cells, self.y = self.cells[1:] + [[Cell()] * self.w], self.h - 1
            elif told is not None:
                self.told.append(told)
            else:
                self.escape(private, [int(n or 0) for n in numbers.split(";")], letter)

    def escape(self, private, n, letter):
        if private and letter in "hl":
            on = letter == "h"
            if n[0] == 1049 and on != self.modes.get(1049, False):
                if on:
                    self.main = self.cells, self.x, self.y
                    self.cells = [[Cell()] * self.w for _ in range(self.h)]
                else:
                    self.cells, self.x, self.y = self.main
            self.modes[n[0]] = on
        elif letter == "H":
            n += [1] * (2 - len(n))
            # A real terminal keeps the cursor on the screen. A frame for the old size can arrive after the size has changed.
            self.y, self.x = min(max(n[0], 1), self.h) - 1, min(max(n[1], 1), self.w) - 1
        elif letter == "J" and n == [2]:
            self.cells = [[Cell()] * self.w for _ in range(self.h)]
        elif letter == "K":
            first = 0 if n == [2] else self.x
            self.y = min(self.y, self.h - 1)
            self.cells[self.y][first:] = [Cell(" ", None, self.ground)] * (self.w - first)
        elif letter == "m":
            while n:
                code = n.pop(0)
                if code == 0:
                    self.ink = self.ground = None
                elif code in (38, 48):
                    assert n.pop(0) == 2, "a palette number, and not 24 bits"
                    rgb, n = tuple(n[:3]), n[3:]
                    self.ink, self.ground = (rgb, self.ground) if code == 38 else (self.ink, rgb)
                else:
                    assert code == 1, f"the style {code}"
        else:
            raise AssertionError(f"the escape {private}{n}{letter}")

    def put(self, sign):
        wide = 2 if unicodedata.east_asian_width(sign) in "WF" else 1
        if unicodedata.category(sign) in ("Mn", "Me"):
            if self.x and self.y < self.h:
                old = self.cells[self.y][self.x - 1]
                self.cells[self.y][self.x - 1] = old._replace(text=old.text + sign)
            return
        if self.x + wide > self.w and self.modes.get(7, True):
            self.x, self.y = 0, self.y + 1
            if self.y == self.h:
                self.cells, self.y = self.cells[1:] + [[Cell()] * self.w], self.h - 1
        if self.y < self.h and self.x + wide <= self.w:
            self.cells[self.y][self.x] = Cell(sign, self.ink, self.ground)
            if wide == 2:
                self.cells[self.y][self.x + 1] = Cell("", self.ink, self.ground)
            self.x += wide
