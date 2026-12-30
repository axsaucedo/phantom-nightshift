"""A stand-in for claude, codex and copilot. The bench installs it under these names: NAME --model MODEL ARGS... BRIEF

It does what the brief says, one step on a line. A line that is no step is passed over, so the text after a brief for a second try does no harm. Since that text could look like a step, a brief that gets a second try ends with 'exit' or 'stay'.

mark begin|end TEXT [FILE]    append 'begin TEXT PID' to FILE, else to 'marks' in its folder
state STATE [MESSAGE]         working, blocked, done, error or idle, told to ph; blocked is a question
ask MESSAGE                   blocked with a question until a line is typed, then working; the line is printed
alone [NAME]                  hold a lock on the file 'alone' in its folder to the end; append 'begin overlap-NAME PID' to 'marks' if another has it
say                           print the file 'say' in its folder, for words that the brief must not have
print TEXT                    TEXT and a new line on the screen
wait FILE                     go on when FILE is there
sleep SECONDS
write FILE TEXT
told FILE                     write the whole brief to FILE
exit [CODE]
stay                          stay open until something ends it
ignore-hup                    a hangup does not end it
child [TEXT]                  leave a sleeping child in its group; its command line has TEXT and the folder, and 'child TEXT PID' is appended to the file 'children'
detach-child [TEXT]           the same, in a session of its own
"""
import base64, fcntl, os, signal, subprocess, sys, time

LONG = 1800  # seconds, so that one that is forgotten ends by itself
locks = []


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
    elif word == "ask" and rest:
        step("state", "blocked " + rest)
        answer = sys.stdin.readline().strip()
        step("state", "working")
        print("answer: " + answer, flush=True)
    elif word == "alone":
        locks.append(open("alone", "a"))
        try:
            fcntl.flock(locks[-1], fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            step("mark", f"begin overlap-{first}")
    elif word == "say" and not rest:
        with open("say") as f:
            print(f.read(), end="", flush=True)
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
    elif word == "told" and rest:
        with open(rest, "w") as f:
            f.write(sys.argv[-1])
    elif word == "exit":
        sys.exit(int(rest or 0))
    elif word == "stay" and not rest:
        time.sleep(LONG)
    elif word == "ignore-hup":
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
    elif word in ("child", "detach-child"):
        # Its name for ps is ours to choose, so a check can find it. Who wants to end it takes the id that we write down.
        child = subprocess.Popen([f"{rest or 'child'} {os.getcwd()}", str(LONG)], executable="/bin/sleep", start_new_session=word == "detach-child",
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with open("children", "a") as f:
            f.write(f"child {rest or 'child'} {child.pid}\n")


for line in sys.argv[-1].splitlines():
    word, _, rest = line.strip().partition(" ")
    try:
        step(word, rest.strip())
    except (OSError, ValueError) as e:
        print(f"stand-in: {line!r}: {e}", flush=True)
