"""The trial screen: a list from a JSON file, a selection, a scroll and a status line.

app.py DATA LOG PH   j k arrows g G move, Enter goes to the row's pane, b asks the owner, c and i take it back, q ends"""
import base64, curses, json, locale, os, signal, subprocess, sys, unicodedata


def width(c):
    if unicodedata.category(c) in ('Mn', 'Me', 'Cf'):
        return 0
    return 2 if unicodedata.east_asian_width(c) in 'WF' else 1


def cut(s, w):
    """s in at most w cells. curses cuts by characters and not by cells, and wraps what is left over."""
    s = ''.join(c if c.isprintable() or width(c) == 0 else '?' for c in s)
    if sum(map(width, s)) <= w:
        return s
    out, n = '', 0
    for c in s:
        if n + width(c) > w - 1:
            break
        out, n = out + c, n + width(c)
    return out + '…' if w > 0 else ''


def first(top, sel, count, h):
    """The first row to show: as before, but with the selection in view and no empty space below the end."""
    room = max(h - 2, 1)
    return max(min(top, sel, count - room), sel - room + 1, 0)


def say(state):
    # Straight to the terminal and not through curses, which would count it as text. Only after a
    # refresh, when curses has nothing left in its buffer.
    os.write(1, f'\x1b]7501;{state}\x1b\\'.encode())


def main(scr, data, log, ph):
    curses.curs_set(0)
    curses.use_default_colors()
    for i, c in enumerate((curses.COLOR_GREEN, curses.COLOR_RED, curses.COLOR_YELLOW), 1):
        curses.init_pair(i, c, -1)
    scr.timeout(200)  # the longest wait before a changed file is seen
    rows, sel, top, note, stamp, rev, blocked = [], 0, 0, '', None, 0, False
    while True:
        try:
            st = os.stat(data)
            new = (st.st_mtime_ns, st.st_ino, st.st_size)
            if new != stamp:
                stamp = new
                fresh = json.load(open(data))
                at = rows[sel]['id'] if rows else None
                rows, note, rev = fresh, '', rev + 1
                sel = next((i for i, r in enumerate(rows) if r['id'] == at), min(sel, max(len(rows) - 1, 0)))
        except FileNotFoundError:
            stamp, note = None, 'no file'
        except (ValueError, KeyError):
            note = 'bad file'
        h, w = scr.getmaxyx()
        top = first(top, sel, len(rows), h)
        scr.erase()

        def put(y, s, attr=0):
            # The last cell of the last row cannot be written without a scroll, so that row is one shorter.
            s = cut(s, w - (y == h - 1))
            if 0 <= y < h and s:
                try:
                    scr.addstr(y, 0, s, attr)
                except curses.error:
                    pass  # the window shrank between getmaxyx and here; KEY_RESIZE follows
        put(0, f'conductor {len(rows)} pieces', curses.A_BOLD)
        for y, r in enumerate(rows[top:top + max(h - 2, 0)], 1):
            i = top + y - 1
            put(y, f"{'>' if i == sel else ' '} {r['id']:>3} {r['text']}", curses.color_pair(i % 3 + 1) | (curses.A_REVERSE if i == sel else 0))
        if h > 1:
            put(h - 1, f"rev {rev} sel {sel} size {w}x{h}{' ASKS' if blocked else ''}{' ' + note if note else ''}")
        scr.refresh()
        k = scr.getch()
        if k in (ord('j'), curses.KEY_DOWN):
            sel = min(sel + 1, max(len(rows) - 1, 0))
        elif k in (ord('k'), curses.KEY_UP):
            sel = max(sel - 1, 0)
        elif k == ord('g'):
            sel = 0
        elif k == ord('G'):
            sel = max(len(rows) - 1, 0)
        elif k == ord('b'):
            blocked = True
            say('state=blocked:kind=question:msg=' + base64.b64encode('merge piece 7? ü'.encode()).decode())
        elif k in (ord('c'), ord('i')):
            blocked = False
            say('state=clear' if k == ord('c') else 'state=idle')
        elif k in (10, 13, curses.KEY_ENTER) and rows and rows[sel].get('pane'):
            # A pane's program inherits the socket of its own daemon.
            if '/.ph-conductor-' not in os.environ.get('PH_SOCK', ''):
                raise SystemExit('refused: not our own daemon')
            r = subprocess.run([ph, 'focus', rows[sel]['pane']], stdin=subprocess.DEVNULL, capture_output=True, text=True)
            note = 'went' if r.returncode == 0 else r.stderr.strip()
        elif k == ord('q'):
            return


if __name__ == '__main__':
    locale.setlocale(locale.LC_ALL, '')
    data, log, ph = sys.argv[1:4]

    def hup(*_):
        # ph close brings it twice, and a second exit would cut the first one's clean-up short.
        first_time = not os.path.exists(log)
        open(log, 'a').write('hup\n')
        if first_time:
            raise SystemExit(0)
    if '--default-hup' not in sys.argv:
        signal.signal(signal.SIGHUP, hup)
    curses.wrapper(main, data, log, ph)
    open(log, 'a').write('quit\n')
