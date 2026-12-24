"""try.py FAULT [WORD...]: runs the checks of the view against planted.py with that fault, or with none for none."""
import faulthandler, os, runpy, signal, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bench

faulthandler.register(signal.SIGUSR1)  # says where a check hangs
bench.BIN, bench.EXTRA = HERE + "/planted.py", {"PLANTED": sys.argv[1]}
if sys.argv[1] != "none":  # a planted fault is right to run into the limit, so it is short
    bench.LONG, bench.until.__defaults__ = 20, (20, 0.15)
names = [n for f in os.listdir(HERE) if f.startswith("check_") for l in open(f"{HERE}/{f}") if l.startswith("def check_") for n in [l[4:l.index("(")]]]
if missing := [w for w in sys.argv[2:] if not any(w in n for n in names)]:
    sys.exit(f"no check of the view has {' or '.join(missing)} in its name")
sys.argv[1:] = sys.argv[2:] or names
runpy.run_path(os.path.dirname(HERE) + "/run.py", run_name="__main__")
