"""A piece of work: its fields, what they may be, and the hash that an approval names."""
import fcntl, functools, hashlib, json, os, re, subprocess

AGENTS = ("claude", "codex", "copilot")
DEFAULTS = {"agent": None, "model": None, "args": [], "brief": None, "after": [], "filler": False, "timeout": 7200}
KEYS = {"id", "folder", "check", "project", *DEFAULTS}
YEAR = 365 * 86400


def need(ok, text):
    if not ok:
        raise ValueError(text)


def digest(piece):
    return hashlib.sha256(json.dumps(piece, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def is_id(value):
    return isinstance(value, str) and re.fullmatch("[a-z][a-z0-9-]{0,39}", value) and not re.fullmatch("p[0-9]+", value)


def check(piece):
    """Refuses a piece that is not right in itself. It looks at no file: replay uses it long after the folder may be gone."""
    id = piece.get("id")
    need(is_id(id), f"{id!r} is not an id: use small letters, digits and '-', a letter first, 40 at most, not like p7")
    texts = lambda value: isinstance(value, list) and all(isinstance(v, str) for v in value)
    text = lambda key: isinstance(piece[key], str) and piece[key].strip()
    for key in piece:
        need(key in KEYS, f"{id}: there is no key {key!r}")
    for key in sorted(KEYS):
        need(key in piece, f"{id}: {key} is missing")
    need(text("check"), f"{id} has no check: give a command that shows that the work is done")
    need(text("folder") and piece["folder"].startswith("/"), f"{id}: folder must be an absolute path")
    need(text("project"), f"{id}: project must be a name")
    need(texts(piece["args"]), f"{id}: args must be a list of texts")
    need(texts(piece["after"]) and all(map(is_id, piece["after"])) and len(set(piece["after"])) == len(piece["after"]), f"{id}: after must be a list of ids, each once")
    need(type(piece["filler"]) is bool, f"{id}: filler must be true or false")
    need(type(piece["timeout"]) in (int, float) and 0 < piece["timeout"] <= YEAR, f"{id}: timeout must be a time like 90s, 30m or 2h, in a file a number of seconds")
    if piece["agent"] is None:
        # A forgotten agent would else pass by its check alone, and what waits for it would start.
        need(piece["model"] is None and piece["brief"] is None and not piece["args"], f"{id} has a model, args or a brief but no agent: name the agent")
    else:
        need(piece["agent"] in AGENTS, f"{id}: agent must be one of {', '.join(AGENTS)}")
        need(text("model") and re.fullmatch(r"[^\s-]\S*", piece["model"]) and re.search("[0-9]", piece["model"]), f"{id}: model must be the full name of a model, with its number")
        need(text("brief"), f"{id} has an agent but no brief: say what it is to do")
    for value in [*piece.values(), *piece["args"]]:
        need(not isinstance(value, str) or "\0" not in value, f"{id}: a text may not have a zero byte")
    try:
        digest(piece)
    except UnicodeEncodeError:
        raise ValueError(f"{id}: a text is not UTF-8") from None


def real_folder(folder):
    need(isinstance(folder, str), "folder must be a path")
    try:
        fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    except OSError as e:
        raise ValueError(f"the folder {folder!r} cannot be used: {e.strerror}") from None
    try:
        # Not realpath: the disk of a Mac takes X and x for the same folder, and two pieces must not run in one.
        return fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024)).rstrip(b"\0").decode()
    finally:
        os.close(fd)


@functools.cache
def project(folder):
    # Under a git hook these name another repository.
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        out = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=folder, env=clean, stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout
    except OSError:
        out = ""
    return os.path.basename(out.split("\n")[0].removeprefix("worktree ") or folder)


def fill(given):
    """The whole piece from what was given, with the defaults that need the disk."""
    need(isinstance(given, dict), "each piece must be an object with at least an id and a check")
    piece = {"check": None, **DEFAULTS, **given, "folder": real_folder(given.get("folder", "."))}
    piece.setdefault("project", project(piece["folder"]))
    check(piece)
    return piece
