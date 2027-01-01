"""Calls of the program ph. Each has a time limit; whatever goes wrong comes back as a ValueError with the reason in one line."""
import json, os, signal, subprocess

LIMIT = 10  # seconds; ph answers in milliseconds, but the machine may be busy


class Refused(ValueError):
    """It ended with an error: it said no, or it does not run at all."""


def call(*args, limit=LIMIT, program="ph"):
    # No pane of ph: the engine has left the pane that it was started in, and ph refuses one that still names it.
    env = {**os.environ, "PH_PANE": "conductor"}
    try:
        p = subprocess.Popen([program, *args], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    except OSError as e:
        raise ValueError(f"ph cannot be started: {e.strerror}") from None
    try:
        out, err = p.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        raise ValueError(f"no answer from ph within {limit} s") from None
    finally:
        # The group and not only ph: a child of it that lives on would keep the pipes open.
        if p.returncode is None:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass  # it has just ended. An error from here would take the place of the exit that a signal has asked for
            p.communicate()
    if p.returncode:
        said = err.decode(errors="replace").strip() or f"it ended with {p.returncode}"
        raise (Refused if p.returncode > 0 else ValueError)(f"no answer from ph {args[0]}: {said.splitlines()[-1]}")
    return out.decode(errors="replace")


def panes():
    """{name: {"state", "kind", "message", ...}} of every pane."""
    try:
        return {p["pane"]: {"state": p["state"], "kind": p.get("kind") or "", "message": p.get("message") or ""} for p in json.loads(call("ls", "--json"))}
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
        raise ValueError("no answer from ph that can be read") from None


def program(name):
    """(the command that the pane was opened with, whether it has ended, its process id), or None without such a pane. 'ph ls' has neither."""
    sock = os.environ.get("PH_SOCK") or os.path.expanduser("~/.ph/ph.sock")
    try:
        tabs = json.loads(json.loads(call("do", sock, '{"op":"state"}'))["text"])["tabs"] or []
        return next(((p["argv"] or [""], bool(p["exit"]), p["pid"]) for t in tabs for p in t["panes"] if p["name"] == name), None)
    except (KeyError, TypeError, json.JSONDecodeError):
        raise ValueError("no answer from ph that can be read") from None
