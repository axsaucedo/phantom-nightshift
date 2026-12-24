"""Checks of the runner. Intent 0 is what the checks stand on."""
import os, shutil, subprocess, sys

import bench

PLANTED = '''
def check_good():
    """Intent 4. Source: make. It passes."""
def check_raises():
    """Intent 4. Source: ph. It raises."""
    assert 1 == 2, "one is not two"
def check_leaves():
    """Intent 4. Source: spec. It ends the program as if all were well."""
    raise SystemExit(0)
def check_no_line(): pass
def check_wrong_source():
    """Intent 4. Source: me. It names no source that we know."""
'''


def check_runner():
    """Intent 0. Source: exit status. The runner goes on after each kind of failure, counts them, and exits with 1 if one failed or none was found."""
    here = bench.place()
    for d in ("tests", "holdout/deep"):
        os.makedirs(f"{here}/{d}")
    shutil.copy(bench.TESTS + "/run.py", here + "/tests")
    run = lambda *names: subprocess.run([sys.executable, here + "/tests/run.py", *names], capture_output=True, text=True, env=bench.env())
    nothing = run()
    assert nothing.returncode == 1 and "no check was found" in nothing.stdout, nothing
    for name, text in (("tests/check_a.py", PLANTED), ("tests/check_b.py", "import no_such_module"), ("holdout/deep/check_a.py", PLANTED)):
        with open(f"{here}/{name}", "w") as f:
            f.write(text)
    every = run()
    assert every.returncode == 1 and "\n2 passed, 9 failed\n" in every.stdout, every.stdout
    assert "AssertionError: one is not two" in every.stdout and "No module named 'no_such_module'" in every.stdout
    assert "sources: make 2, ph 2, processes 0, exit status 0, spec 2, own rule 1\n6 of 7 have a source that is not us\n" in every.stdout, every.stdout
    own = run("--own")
    assert own.returncode == 1 and "\n1 passed, 5 failed\n" in own.stdout and "leaves" in own.stdout, own.stdout
    some = run("check_good")
    assert some.returncode == 0 and "\n2 passed, 0 failed\n" in some.stdout, some.stdout
