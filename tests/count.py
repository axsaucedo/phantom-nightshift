"""Counts the commits that changed the product, its checks and the records, and the lines that each has now."""
import collections, pathlib, subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
KINDS = ("product", "checks", "records")


def kind(path):
    return {"bin": "product", "conductor": "product", "tests": "checks", "holdout": "checks"}.get(path.split("/")[0], "records")


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


commits, lines = collections.Counter(), collections.Counter()
# A merge repeats the commits of its branch, so it is not counted.
for commit in git("log", "--no-merges", "--name-only", "--format=tformat:commit:").split("commit:\n")[1:]:
    # One commit counts once, for the most important thing that it touches.
    commits[min((kind(p) for p in commit.split("\n") if p), key=KINDS.index, default="records")] += 1
for name in git("ls-files").splitlines():
    path = ROOT / name
    if path.is_file() and not path.is_symlink():
        lines[kind(name)] += path.read_bytes().count(b"\n")
for k in KINDS:
    print(f"{k:8} {commits[k]:5} commits {lines[k]:7} lines")
