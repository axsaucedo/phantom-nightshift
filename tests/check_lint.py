"""Checks of make lint. Intent 0 is what the checks stand on."""
import os, re, subprocess, sys

import bench

PLANTED = {
    "bin/conductor": "#!/usr/bin/env python3\nimport requests\n",
    "conductor/a.py": "import sched\n",
    "conductor/b.py": "from concurrent import futures\n",
    "conductor/c.py": "__import__('graphlib')\n",
    "conductor/d.py": "import subprocess\nsubprocess.run(['/usr/bin/make', 'x'])\n",
    "conductor/e.py": "import os\nos.system('cd x && tmux new')\n",
    "conductor/f.py": "def g(ph):\n    ph('new', '--', 'screen')\n",
    "conductor/g.py": "def (:\n",
    "tests/a.py": "import subprocess\nsubprocess.Popen(['claude', 'x'])\n",
    "tests/b.py": "# ~/.ph/ph" + ".sock\n",
    "holdout/x/c.py": "import numpy\n",
    "docs/a.md": f"one {chr(0x2014)} two\n",
    "docs/b.md": f"{chr(0x201C)}one{chr(0x201D)}\n",
}
FINE = {
    "conductor/__init__.py": "",
    "conductor/ok.py": "# make, tmux and at\nimport json\nfrom conductor import other\nfrom . import other\nprint('make a screen')\nx = {}.get('at')\n",
    "conductor/other.py": "",
    "tests/ok.py": "import subprocess, ok2\nsubprocess.run(['make', '-k'])\nok2.conductor('add', '--agent', 'claude')\n",
    "tests/ok2.py": "",
    "the research page": f"one {chr(0x2014)} two\n",
}


def check_planted():
    """Intent 0. Source: own rule. Each planted file is found by lint, and none of the fine ones; without the planted files it passes."""
    here, e = bench.place(), bench.env()
    subprocess.run(["git", "init", "-q"], cwd=here, env=e, check=True)
    lint = lambda: subprocess.run([sys.executable, bench.TESTS + "/lint.py", here], env=e, capture_output=True, text=True)
    for name, text in {**PLANTED, **FINE}.items():
        os.makedirs(os.path.dirname(f"{here}/{name}"), exist_ok=True)
        with open(f"{here}/{name}", "w") as f:
            f.write(text)
    r = lint()
    assert r.returncode == 1 and set(re.findall(r"^(\S+):\d+: ", r.stdout, re.M)) == set(PLANTED), r.stdout + r.stderr
    for name in PLANTED:
        os.remove(f"{here}/{name}")
    r = lint()
    assert r.returncode == 0, r.stdout + r.stderr
