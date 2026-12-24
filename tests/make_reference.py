"""What real make does with a list of pieces: the judge of which run, fail and are left out, and with n = 1 of the order.

A piece is (name, [names it waits for], exit status). The spike make-reference shows where make is right: it says nothing about the exact order with n > 1, or when a piece waits for one that stands after it.
"""
import os, pathlib, re, subprocess, tempfile

TMP = pathlib.Path(__file__).resolve().parent.parent / "tmp"
# Flags of an outer make reach an inner one through these and change what it does: under 'make -n' nothing would run.
OUTER = ("MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEFILES")


def make(pieces, n):
    """{"ran": names in the order of their starts, "failed": set, "left_out": set, "marks": [(begin or end, name)], "most": how many at once}"""
    names = [p[0] for p in pieces]
    # make takes a double or a strange name without a word and then answers another question.
    if len(set(names)) != len(names) or not all(re.fullmatch("[a-z][a-z0-9-]*", x) for x in names):
        raise ValueError(f"names make would misread: {names}")
    TMP.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TMP) as d:
        # One append for each mark, all to one file: the place in the file is the time, so no clock is needed.
        rules = [f"{x}: {' '.join(after)}\n\t@echo begin {x} >> log; echo end {x} >> log; exit {status}\n" for x, after, status in pieces]
        pathlib.Path(d, "Makefile").write_text(f".PHONY: {' '.join(names)}\n" + "".join(rules))
        r = subprocess.run(["/usr/bin/make", "-k", f"-j{n}", *names], cwd=d, env={k: v for k, v in os.environ.items() if k not in OUTER},
                           stdin=subprocess.DEVNULL, capture_output=True, text=True)
        log = pathlib.Path(d, "log")
        marks = [tuple(l.split()) for l in log.read_text().splitlines()] if log.exists() else []
    ran = [x for what, x in marks if what == "begin"]
    failed = set(re.findall(r"\*\*\* \[(\S+)\] Error", r.stderr))
    if r.returncode != (2 if failed else 0):
        raise RuntimeError(f"make ended with {r.returncode}: {r.stderr}")
    now = most = 0
    for what, _ in marks:
        now += 1 if what == "begin" else -1
        most = max(most, now)
    return {"ran": ran, "failed": failed, "left_out": set(names) - set(ran), "marks": marks, "most": most}
