"""Finds and runs the checks: python3 tests/run.py [--own] [NAME...]. A name is a part of 'check_file.check_function'. --own leaves holdout/ out: a builder never runs it.

A check is a function check_*() in a file check_*.py under tests/ or holdout/. It fails by raising. Its docstring begins with a line like
Intent 4. Source: own rule. What it checks.
Intent 0 is the bench itself.
"""
import collections, importlib.util, pathlib, re, sys, time, traceback

REPO = pathlib.Path(__file__).resolve().parent.parent
SOURCES = ("make", "ph", "processes", "exit status", "spec", "own rule")
FIRST_LINE = re.compile(rf"Intent \d+\. Source: ({'|'.join(SOURCES)})\. \S.*")


def load(path):
    spec = importlib.util.spec_from_file_location("_".join(path.relative_to(REPO).with_suffix("").parts), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def checks(names, folders):
    """(label, function) of each check that is wanted. A file that cannot be loaded is a check that fails."""
    for path in sorted(p for d in folders for p in (REPO / d).rglob("check_*.py")):
        try:
            found = [(f"{path.stem}.{n}", f) for n, f in vars(load(path)).items() if n.startswith("check_") and callable(f)]
        except (Exception, SystemExit) as e:
            def broken(error=e):
                raise error
            broken.__doc__ = "Intent 0. Source: own rule. The file can be loaded."
            found = [(path.stem, broken)]
        yield from ((label, f) for label, f in found if not names or any(n in label for n in names))


def run(check, sources):
    line = (check.__doc__ or "").split("\n")[0].strip()
    source = FIRST_LINE.fullmatch(line)
    if not source:
        raise ValueError(f"its first line must be 'Intent N. Source: S. What it checks.', S one of {', '.join(SOURCES)}: {line!r}")
    sources[source[1]] += 1
    try:
        check()
    finally:
        # What one check leaves behind must not reach the next. Only if a check has loaded the bench.
        if "bench" in sys.modules:
            sys.modules["bench"].tidy()


def main(args):
    own, names = "--own" in args, [a for a in args if a != "--own"]
    sources, failed, passed = collections.Counter(), [], 0
    for label, check in checks(names, ("tests",) if own else ("tests", "holdout")):
        begin, word = time.monotonic(), "ok"
        try:
            run(check, sources)
            passed += 1
        # SystemExit too: a check that calls sys.exit must not end the run as if all were well.
        except (Exception, SystemExit):
            word = "FAILED"
            failed.append((label, traceback.format_exc()))
        print(f"{word:6} {time.monotonic() - begin:6.1f} s  {label}", flush=True)
    for label, error in failed:
        print(f"\n--- {label}\n{error}")
    print(f"\n{passed} passed, {len(failed)} failed")
    print("sources: " + ", ".join(f"{s} {sources[s]}" for s in SOURCES))
    print(f"{sum(sources.values()) - sources['own rule']} of {sum(sources.values())} have a source that is not us")
    if not passed and not failed:
        print("no check was found")
    return 1 if failed or not passed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
