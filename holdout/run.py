"""run.py [-l] [--fault NAME | --night-fault NAME] [WORD...]: runs the holdout checks one after the other.

WORD picks the checks with that word in FOLDER/FILE.py NAME, such as night/. --fault runs them
against approval/planted.py, --night-fault against night/planted.py, with that fault or with none for none. It is our own small runner, for as long as tests/run.py is not there.
"""
import collections, glob, importlib.util, os, re, sys, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bench

args = sys.argv[1:]
for flag, folder in (("--fault", "approval"), ("--night-fault", "night")):
    if flag in args:
        i = args.index(flag)
        bench.BIN, bench.EXTRA = f"{HERE}/{folder}/planted.py", {"PLANTED": args[i + 1]}
        del args[i:i + 2]
words = [a for a in args if a != "-l"]
sources, failed, began = collections.Counter(), [], time.time()
for path in sorted(glob.glob(HERE + "/*/check_*.py")):
    spec = importlib.util.spec_from_file_location(os.path.basename(path)[:-3], path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name, check in list(vars(module).items()):
        where = path[len(HERE) + 1:] + " " + name  # as night/check_stop.py check_stop_in_the_gaps
        if not name.startswith("check_") or words and not any(w in where for w in words):
            continue
        first = check.__doc__.splitlines()[0]
        m = re.match(r"Intent \d+\. Source: (make|ph|processes|exit status|spec|own rule)\. \S", first)
        assert m, f"{name}: the first line must name an intent and a source"
        sources[m[1]] += 1
        if "-l" in args:
            print(f"{name}: {first}")
            continue
        t = time.time()
        try:
            check()
            print(f"ok    {name}  {time.time() - t:.0f} s", flush=True)
        except Exception as e:
            failed.append(name)
            print(f"FAIL  {name}  {time.time() - t:.0f} s\n      {type(e).__name__}: {str(e)[:1200]}", flush=True)
            if not isinstance(e, (AssertionError, RuntimeError, TimeoutError)):
                traceback.print_exc()
if not sources:
    sys.exit(f"no check fits {words}")
print(f"{sum(sources.values())} checks, {len(failed)} failed, {time.time() - began:.0f} s. Sources: {dict(sources)}")
sys.exit(bool(failed))
