"""Drives app.py in a ph of our own and compares what ph reads back with what should be there.

python3 probe.py   every question; prints a line for each and ends with 1 if one failed"""
import json, os, random, re, signal, sys, traceback
from ownph import PH, Ph, alive, until
from app import cut, first

HERE = os.path.dirname(os.path.abspath(__file__))
TEXTS = ['plain words', '漢字かな交じり文 and more', 'cafe' + chr(0x301) + ' with a combining mark', 'rocket 🚀 done ✅ here',
         'box ├─┤ arrows → ←', 'long ' + 'abcdefghij' * 30, 'wide long ' + '漢字' * 120, 'tab\there \x1b[31mred?']
ROWS = [{'id': i, 'text': TEXTS[i % len(TEXTS)]} for i in range(40)]
failed = 0


def check(name, ok, detail=''):
    global failed
    failed += not ok
    print(('ok   ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail != '' else ''), flush=True)


def put(path, rows):
    with open(path + '.new', 'w') as f:
        json.dump(rows, f)
    os.replace(path + '.new', path)


class Model:
    """What the screen should be, worked out from the keys and the size and never from the screen.
    It shares cut and first with app.py: under test is the way to the screen and back, not these two."""
    def __init__(self, rows, w, h, rev=1):
        self.rows, self.w, self.h, self.rev, self.sel, self.top, self.tail = rows, w, h, rev, 0, 0, ''

    def key(self, k):
        last = len(self.rows) - 1
        self.sel = {'j': min(self.sel + 1, last), 'Down': min(self.sel + 1, last), 'k': max(self.sel - 1, 0),
                    'Up': max(self.sel - 1, 0), 'g': 0, 'G': last}[k]
        self.scroll()

    def size(self, w, h):
        self.w, self.h = w, h
        self.scroll()

    def scroll(self):
        self.top = first(self.top, self.sel, len(self.rows), self.h)

    def lines(self):
        out = [f'conductor {len(self.rows)} pieces']
        for i in range(self.top, self.top + self.h - 2):
            r = self.rows[i] if i < len(self.rows) else None
            out.append(f"{'>' if i == self.sel else ' '} {r['id']:>3} {r['text']}" if r else '')
        out.append(f'rev {self.rev} sel {self.sel} size {self.w}x{self.h}{self.tail}')
        return [cut(s, self.w - (y == self.h - 1)).rstrip() for y, s in enumerate(out)]


def same(ph, pane, model, name, quiet=False):
    got = []

    def look():
        got[:] = ph.read(pane)
        return got == model.lines()
    try:
        until(look, name)
        if not quiet:
            check(name, True)
        return True
    except TimeoutError:
        want = model.lines()
        bad = [y for y in range(max(len(got), len(want))) if got[y:y + 1] != want[y:y + 1]]
        check(name, False, f'{len(bad)} rows differ, row {bad[0]}: got {got[bad[0]:bad[0] + 1]!r} want {want[bad[0]:bad[0] + 1]!r}')
        return False


def resize(ph, w, h):
    """Makes a pane that is alone in its tab w x h: a border, the tab bar and the status line go off."""
    ph.request(op='ui-size', cols=w + 2, rows=h + 4)


def start(ph, name, data, *extra, py=sys.executable, term=None):
    cmd = [py, HERE + '/app.py', data, ph.dir + '/' + name + '.log', PH, *extra]
    if term:
        cmd = ['/usr/bin/env', 'TERM=' + term] + cmd
    ph.run('new', '-n', name, '-c', ph.dir, '--', *cmd)
    return name


def log(ph, name):
    p = f'{ph.dir}/{name}.log'
    return open(p).read().split() if os.path.exists(p) else []


def rows_and_keys(ph, data):
    resize(ph, 80, 24)
    a = start(ph, 'A', data)
    p = ph.pane(a)
    w, h = p['term_w'], p['term_h']
    check('1 size told', (w, h) == (80, 24), f'{w}x{h}')
    m = Model(ROWS, w, h)
    same(ph, a, m, '1 first screen, row by row, wide, combining, long and control characters')
    rnd, good = random.Random(7), 0
    for _ in range(120):
        k = rnd.choice(['j', 'j', 'j', 'Down', 'Down', 'Down', 'k', 'Up', 'g', 'G'])
        ph.run('send', a, *(['--key', k] if len(k) > 1 else [k]))
        m.key(k)
        if not same(ph, a, m, f'1 after {k}', quiet=True):
            break
        good += 1
    check('1 random keys, the whole screen compared after each', good == 120, f'{good} of 120')
    raw = ph.redraw(a)
    sgr = re.findall(rb'\x1b\[[0-9;:]*m', raw)
    check('1 the redraw request has the colours', {b'\x1b[38;5;1m', b'\x1b[38;5;2m', b'\x1b[38;5;3m'} <= set(sgr), f'{len(sgr)} colour codes')
    check('1 and the selected row is reversed there', re.search(rb'\x1b\[(?:[0-9:]*;)*7(?:;[0-9:]*)*m(?:\x1b\[[0-9;:]*m)*>', raw) is not None)
    return a, m


def sizes(ph, a, m):
    def go(w, h):
        resize(ph, w, h)
        side = ph.state().get('side') or 0  # the sidebar takes columns of a wide window
        m.size(w - side, h)
        return side
    for w, h in [(40, 10), (200, 60), (41, 11), (120, 40), (199, 12), (40, 60), (80, 24)]:
        side = go(w, h)
        same(ph, a, m, f'2 {w}x{h}' + (f' less a sidebar of {side}' if side else ''))
    for w, h in [(10, 3), (4, 2), (3, 1)]:
        go(w, h)
        until(lambda: ph.pane(a)['term_w'] == w, f'{w} columns')
        ph.run('send', a, 'x')  # no key of the app: it must live to read it
    go(80, 24)
    same(ph, a, m, '2 whole again after 10x3, 4x2 and 3x1')
    ph.run('new', '--right', a, '-n', 'side')
    ph.run('resize', a, 'right', '7')
    p = ph.pane(a)
    m.size(p['term_w'], p['term_h'])
    same(ph, a, m, f'2 follows a split and ph resize, to {m.w} columns')
    ph.run('close', 'side')
    m.size(80, 24)
    same(ph, a, m, '2 and the split closing')


def asks(ph, a, m):
    ph.run('send', a, 'b')
    ph.run('wait', a, '--state', 'blocked', '--timeout', '90')
    p = ph.ls(a)
    check('3 ls shows blocked, question and the words', (p['state'], p['kind'], p['message']) == ('blocked', 'question', 'merge piece 7? ü'), p['message'])
    m.tail = ' ASKS'
    same(ph, a, m, '3 the screen is whole after it')
    ph.run('send', a, 'j')
    m.key('j')
    same(ph, a, m, '3 and after a move')
    check('3 still blocked', ph.ls(a)['state'] == 'blocked')
    for k, what, want in (('c', 'clear', 'none'), ('b', 'blocked again', 'blocked'), ('i', 'idle', 'idle')):
        ph.run('send', a, k)
        until(lambda: ph.ls(a)['state'] == want, want)
        p = ph.ls(a)
        check(f'3 {what} gives {want}', True, f"kind={p['kind']!r} message={p['message']!r}")
    m.tail = ''
    same(ph, a, m, '3 the screen is whole at the end')


def goes(ph, a, m, data):
    ph.run('new', '-n', 'work', '/bin/sh')
    ph.run('focus', a)
    here = m.rows[m.sel]['id']
    m.rows = [dict(r, pane='work' if r['id'] == here else 'gone') for r in m.rows]
    m.rev += 1
    put(data, m.rows)
    same(ph, a, m, '4 the new file is on the screen')
    client = ph.attach(82, 28)
    until(lambda: ph.state()['clients'] == 1, 'a client')
    ph.run('send', a, '--enter')
    until(lambda: ph.state()['focus'] == 'work', 'focus moved')
    check('4 Enter brings the pane to the front', ph.ls('work')['focused'] and not ph.ls(a)['focused'], f"ls: work={ph.ls('work')['focused']} A={ph.ls(a)['focused']}")
    m.rows = [dict(r, text='changed ' + r['text']) for r in m.rows]
    m.rev += 1
    put(data, m.rows)
    same(ph, a, m, '4 it goes on drawing behind the other tab')
    ph.run('focus', a)
    same(ph, a, m, '4 back in front')

    def drawn():
        rows = [''.join(r) for r in (json.loads(ph.request(op='frames')['text']) or [[]])[0]]
        return all(any(w.replace(' ', '') in r.replace(' ', '') for r in rows) for w in m.lines())
    until(drawn, "every row is in a client's window")
    check("4 every row is in a client's window", True)
    ph.run('send', a, 'g')
    m.key('g')
    same(ph, a, m, '4 to a row whose pane is gone')
    ph.run('send', a, '--enter')
    until(lambda: 'no such pane' in ph.read(a)[-1], 'the error is on the screen')
    check('4 a pane that is gone is said and nothing moves', ph.state()['focus'] == a, ph.read(a)[-1])
    client.close()


def files(ph, a, data):
    os.rename(data, data + '.away')
    until(lambda: 'no file' in ph.read(a)[-1], 'no file')
    check('5 file gone: the last list stays, and it is said', ph.read(a)[0] == 'conductor 40 pieces', ph.read(a)[-1])
    with open(data, 'w') as f:
        f.write('[{"id": 1, "te')
    until(lambda: 'bad file' in ph.read(a)[-1], 'bad file')
    check('5 half a file: the same', ph.read(a)[0] == 'conductor 40 pieces', ph.read(a)[-1])
    put(data, ROWS[:3])
    until(lambda: ph.read(a)[0] == 'conductor 3 pieces', 'short list')
    check('5 a shorter list', 'sel 0' in ph.read(a)[-1], ph.read(a)[-1])
    put(data, [])
    until(lambda: ph.read(a)[0] == 'conductor 0 pieces', 'empty list')
    ph.run('send', a, 'jkG', '--enter')
    put(data, [ROWS[5], ROWS[1], ROWS[0]])
    until(lambda: ph.read(a)[0] == 'conductor 3 pieces', 'list again')
    check('5 an empty list and keys in it', True)
    ph.run('send', a, 'j')
    until(lambda: ph.read(a)[2].startswith('>   1'), 'on piece 1')
    put(data, ROWS)
    until(lambda: ph.read(a)[0] == 'conductor 40 pieces', 'full list')
    until(lambda: ph.read(a)[2].startswith('>   1'), 'still on piece 1')
    check('5 the selection stays on its piece when the list changes', True)
    b = start(ph, 'B', data + '.none')
    until(lambda: 'no file' in ph.read(b)[-1], 'starts without a file')
    check('5 starts without a file', True, ph.read(b)[-1])


def ends(ph, data):
    pid = ph.pane('A')['pid']
    ph.run('close', 'A')
    until(lambda: not alive(pid), 'A ends')
    check('5 ph close: it got SIGHUP and ended by itself', set(log(ph, 'A')) == {'hup'}, f"SIGHUP came {len(log(ph, 'A'))} times")
    os.kill(ph.pane('B')['pid'], signal.SIGHUP)
    until(lambda: ph.pane('B') is None, 'B goes')
    check('5 SIGHUP handled, exit 0: the pane goes', log(ph, 'B') == ['hup'])
    start(ph, 'C', data, '--default-hup')
    until(lambda: 'sel 0' in ph.read('C')[-1], 'C draws')
    os.kill(ph.pane('C')['pid'], signal.SIGHUP)
    until(lambda: ph.pane('C')['exit'], 'C ends')
    check('5 SIGHUP not handled: the pane stays as an error', ph.pane('C')['exit'] == 'sig1' and ph.ls('C')['state'] == 'error', f"exit={ph.pane('C')['exit']} state={ph.ls('C')['state']}")
    ph.run('close', 'C')
    start(ph, 'D', data)
    until(lambda: 'sel 0' in ph.read('D')[-1], 'D draws')
    ph.run('send', 'D', 'b')
    ph.run('wait', 'D', '--state', 'blocked', '--timeout', '90')
    ph.run('send', 'D', 'q')
    until(lambda: ph.pane('D') is None, 'D goes')
    check('5 q: the pane goes, and its question with it', log(ph, 'D') == ['quit'])


def terms(ph, data):
    ph.run('new', '-n', 'keep', '/bin/sh')  # so that a tab is left when the last trial ends
    pythons = [p for p in dict.fromkeys([os.path.realpath(sys.executable), '/usr/bin/python3', '/opt/homebrew/bin/python3']) if os.path.exists(p)]
    n = 0
    for py in pythons:
        for term in (None, 'xterm-ghostty', 'tmux-256color', 'screen-256color', 'vt100', 'dumb'):
            n += 1
            t = start(ph, f'T{n}', data, py=py, term=term)
            m = Model(ROWS, 80, 24)

            def matches(patience):
                try:
                    return until(lambda: ph.read(t) == m.lines(), 'the screen', patience)
                except TimeoutError:
                    return False
            until(lambda: ph.pane(t)['exit'] or any('sel 0' in r for r in ph.read(t)), 'it draws or ends')
            if ph.pane(t)['exit']:
                end = 'does not start: ' + ph.read(t)[-1]
            elif not matches(20 if term else 90):
                end = 'draws something else'
            else:
                ph.run('send', t, '--key', 'Down')
                m.key('Down')
                end = 'same' if matches(20 if term else 90) else 'draws right, arrows do not work'
            print(f"     1 TERM {term or 'as ph sets it'}, {py}: {end}", flush=True)
            if term is None:
                check('1 TERM as ph sets it', end == 'same', py)
            ph.run('close', t)


def main():
    with Ph() as ph:
        data = ph.dir + '/list.json'
        put(data, ROWS)
        a, m = rows_and_keys(ph, data)
        sizes(ph, a, m)
        asks(ph, a, m)
        goes(ph, a, m, data)
        files(ph, a, data)
        ends(ph, data)
        put(data, ROWS)
        terms(ph, data)
        pid, folder = ph.daemon.pid, ph.dir
    check('the daemon and its folder are gone', not alive(pid) and not os.path.exists(folder))


if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
        failed += 1
    print(f'{failed} failed')
    sys.exit(failed > 0)
