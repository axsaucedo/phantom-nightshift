"""Two things probe.py does not ask: characters made of several code points, and a read in the middle of a draw.

python3 extra.py   prints what it sees; there is no pass or fail"""
import re
from ownph import Ph, until
from probe import ROWS, Model, put, resize, start

J = chr(0x200D)
HARD = {'family, joined': '👩' + J + '👩' + J + '👧', 'flag': '🇩🇪', 'heart + VS16': '❤' + chr(0xFE0F), 'skin tone': '👍🏽',
        'combining': 'e' + chr(0x301), 'hangul jamo': 'ᄒ' + 'ᅡ' + 'ᆫ', 'ambiguous': '●○◐✓'}

with Ph() as ph:
    data = ph.dir + '/list.json'
    put(data, [{'id': i, 'text': f'[{t}] end of {n}'} for i, (n, t) in enumerate(HARD.items())])
    resize(ph, 80, 24)
    start(ph, 'H', data)
    until(lambda: 'sel 0' in ph.read('H')[-1], 'it draws')
    ph.run('send', 'H', 'j')
    until(lambda: 'sel 1' in ph.read('H')[-1], 'it moves')
    for (n, t), got in zip(HARD.items(), ph.read('H')[1:]):
        print(f"{'same   ' if got[6:] == f'[{t}] end of {n}' else 'differs'} {n}: {got!r}")
    # curses now sends only the word that changed, at the column where it believes that word to be.
    put(data, [{'id': i, 'text': f'[{t}] END of {n}'} for i, (n, t) in enumerate(HARD.items())])
    until(lambda: 'rev 2' in ph.read('H')[-1], 'one word changed')
    for (n, t), got in zip(HARD.items(), ph.read('H')[1:]):
        print(f"one word changed: {'same   ' if got[6:] == f'[{t}] END of {n}' else 'differs'} {n}: {got!r}")
    put(data, [{'id': i, 'text': 'plain ' * 3 + str(i)} for i in range(len(HARD))])
    until(lambda: 'rev 3' in ph.read('H')[-1], 'plain rows')
    left = [r for i, r in enumerate(ph.read('H')[1:-1]) if r and r[6:] != 'plain ' * 3 + str(i)]
    print(f'after plain rows are drawn over them, rows with something left: {left}')
    print('colour codes in redraw:', sorted(set(re.findall(rb'\x1b\[[0-9;:]*m', ph.redraw('H')))))

    put(data, ROWS)
    resize(ph, 200, 60)
    start(ph, 'M', data)
    until(lambda: 'sel 0' in ph.read('M')[-1], 'it draws')
    m = Model(ROWS, ph.pane('M')['term_w'], ph.pane('M')['term_h'])
    until(lambda: ph.read('M') == m.lines(), 'the model')
    torn = reads = old = 0
    for i in range(150):
        before = m.lines()
        k = 'gG'[i % 2 == 0]
        ph.run('send', 'M', k)
        m.key(k)
        while (got := ph.read('M')) != m.lines():
            reads += 1
            old += got == before
            torn += got != before
    print(f'{reads} reads before the new screen was there: {old} still the old one, {torn} a mixture')
