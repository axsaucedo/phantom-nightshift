"""Enforces FORBIDDEN.md and the rules of writing: python3 tests/lint.py [FOLDER]. It reads the syntax tree, so a comment or a plain word is never taken for a program."""
import ast, pathlib, re, subprocess, sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent.parent).resolve()
PRODUCT, CHECKS = ("bin", "conductor"), ("tests", "holdout")
MODULES = {"sched", "graphlib", "asyncio", "concurrent"}
PROGRAMS = {"make", "gmake", "pueue", "pueued", "ts", "at", "cron", "crontab", "launchctl", "tmux", "screen"}
AGENTS = {"claude", "codex", "copilot"}
STARTS = re.compile(r"run|Popen|call|check_call|check_output|getoutput|getstatusoutput|system|popen|exec[lv]p?e?|spawn\w*|posix_spawnp?")
# The em-dash and the four curly quotes, as numbers so that this file passes its own rule.
SIGNS = re.compile("[" + "".join(map(chr, (0x2014, 0x2018, 0x2019, 0x201C, 0x201D))) + "]")


def words(node):
    found = [n for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    return [n.value for n in sorted(found, key=lambda n: (n.lineno, n.col_offset))]


def programs(text):
    """The names in the places of a shell line where a program stands: at its start and after ; & | ( and a new line."""
    return {part.split()[0].rsplit("/", 1)[-1] for part in re.split(r"[;&|(\n]", text) if part.split()}


def look(tree, product, local):
    forbidden = PROGRAMS if product else AGENTS
    for node in ast.walk(tree):
        modules = []
        if isinstance(node, ast.Import):
            modules = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            modules = [node.module]
        elif isinstance(node, ast.Call):
            name = getattr(node.func, "attr", getattr(node.func, "id", ""))
            texts = [w for a in [*node.args, *(k.value for k in node.keywords)] for w in words(a)]
            started = set()
            if name in ("import_module", "__import__"):
                modules = texts[:1]
            elif STARTS.fullmatch(name):
                started = {p for text in texts for p in programs(text)}
            elif product:
                # The product starts programs through ph too: what follows '--' there is one.
                started = {p for before, text in zip(texts, texts[1:]) if before == "--" for p in programs(text)}
            for p in sorted(started & forbidden):
                yield node.lineno, f"starts {p}"
        for m in (m.split(".")[0] for m in modules):
            if m not in sys.stdlib_module_names and m not in local:
                yield node.lineno, f"imports {m}, which is not in the standard library"
            elif product and m in MODULES:
                yield node.lineno, f"imports {m}"


def main():
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    files = [p for p in (ROOT / name for name in listed.splitlines()) if p.is_file() and not p.is_symlink()]
    local = {p.stem for p in files if p.relative_to(ROOT).parts[0] in PRODUCT + CHECKS} | set(PRODUCT)
    found = []
    for path in files:
        name = path.relative_to(ROOT)
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        lines, product, check = text.splitlines(), name.parts[0] in PRODUCT, name.parts[0] in CHECKS
        for i, line in enumerate(lines, 1):
            if SIGNS.search(line) and name.name != "the research page":
                found.append((name, i, "has an em-dash or a curly quote"))
            if check and re.search(r"\bph[.]sock\b", line):
                found.append((name, i, "names the socket of the owner's ph"))
        if (product or check) and (path.suffix == ".py" or re.match("#!.*python", text)):
            try:
                compile(text, str(name), "exec")
                found += [(name, line, what) for line, what in look(ast.parse(text), product, local)]
            except (SyntaxError, ValueError) as e:
                found.append((name, getattr(e, "lineno", 0), f"does not compile: {e}"))
    for name, line, what in found:
        print(f"{name}:{line}: {what}")
    print(f"lint: {len(files)} files, {len(found)} found")
    return 1 if found else 0


sys.exit(main())
