"""A stand-in for claude, codex and copilot. The bench installs it under these names: NAME --model MODEL ARGS... BRIEF

It does what the brief says, one step on a line. A line that is no step is passed over, so the text after a brief for a second try does no harm. Since that text could look like a step, a brief that gets a second try ends with 'exit' or 'stay'.

mark begin|end TEXT [FILE]    append 'begin TEXT PID' to FILE, else to 'marks' in its folder
state STATE [MESSAGE]         working, blocked, done, error or idle, told to ph; blocked is a question
print TEXT                    TEXT and a new line on the screen
wait FILE                     go on when FILE is there
sleep SECONDS
write FILE TEXT
exit [CODE]
stay                          stay open until something ends it
ignore-hup                    a hangup does not end it
child [TEXT]                  leave a sleeping child in its group; its command line has TEXT and the folder
detach-child [TEXT]           the same, in a session of its own
"""
import base64, os, signal, subprocess, sys, time

LONG = 1800  # seconds, so that one that is forgotten ends by itself


def step(word, rest):
    first, _, more = rest.partition(" ")
    if word == "mark" and first in ("begin", "end"):
        text, _, name = more.partition(" ")
        # One write to a file opened for appending: the place in the file is the order in time, also between processes.
        f = os.open(name or "marks", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        os.write(f, f"{first} {text} {os.getpid()}\n".encode())
        os.close(f)
    elif word == "state" and first in ("working", "blocked", "done", "error", "idle"):
        kind = ":kind=question" if first == "blocked" else ""
        message = ":msg=" + base64.b64encode(more.encode()).decode() if more else ""
        print(f"\x1b]7501;state={first}{kind}{message}\x1b\\", end="", flush=True)
    elif word == "print":
        print(rest, flush=True)
    elif word == "wait" and rest:
        end = time.time() + LONG
        while not os.path.exists(rest):
            if time.time() > end:
                sys.exit(f"stand-in: {rest} never came")
            time.sleep(0.05)
    elif word == "sleep":
        time.sleep(float(rest))
    elif word == "write" and first:
        with open(first, "w") as f:
            f.write(more + "\n")
    elif word == "exit":
        sys.exit(int(rest or 0))
    elif word == "stay" and not rest:
        time.sleep(LONG)
    elif word == "ignore-hup":
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
    elif word in ("child", "detach-child"):
        # Its name for ps is ours to choose, so a check and the bench can find it.
        subprocess.Popen([f"{rest or 'child'} {os.getcwd()}", str(LONG)], executable="/bin/sleep", start_new_session=word == "detach-child",
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


for line in sys.argv[-1].splitlines():
    word, _, rest = line.strip().partition(" ")
    try:
        step(word, rest.strip())
    except (OSError, ValueError) as e:
        print(f"stand-in: {line!r}: {e}", flush=True)
