# Walkthrough

This page leads you through the program in about 25 minutes. Nothing in the tour starts a real agent, changes your own ph or writes to `~/.conductor`. The block of step 1 only asks your ph for its list of panes.

Every block can be pasted into any shell, in any folder. All paths are those of the checkout on this Mac, `run-conductor`. The steps go in order: a later one may look at the work of an earlier one.

## What it is

The conductor is a program in a pane of ph that holds a list of work you have approved, and works through it while you sleep. A piece of work is a brief for an agent and a command that checks the result, or only a command. The next piece starts only when the checks of those it waits for have passed, and the conductor runs these checks itself. It is for you, with more work for agents than you want to watch. It is checked against GNU make for the order of work, against ph for what is open and who asks, and against the exit statuses and processes of the Mac.

## How it is built

![The parts of the conductor: you and the agents write to one list, the engine reads it, ph opens a pane for each job, and a wrapper in the pane writes down how it ended.](docs/walkthrough/00-architecture.svg)

The list is one file, `log.jsonl`, to which each decision is added as a line. It lives in `~/.conductor`, or where `CONDUCTOR_DIR` points. One engine in the background reads it once a second and decides what may start. ph opens a pane for each job. A small wrapper in the pane runs the agent or the check, and writes output and end into `runs/`. So you can kill the engine, the screen or ph, and the next engine reads where things stand.

What is deliberately not there: no database, no server, no network, no account, no plugin and nothing to install. The conductor does not judge work by what an agent says, and it does not change your repositories itself.

## Set up

You need macOS with `git` and `make`, Python 3.11 or newer, and `ph` on your `PATH`. Nothing gets installed.

```sh
make -C run-conductor setup
```

It takes a second and says "all is there".

On another machine, get it with `git clone https://github.com/axsaucedo/run-conductor.git` and put the path of that clone in place of the one here.

## Feature tour

### 1. The screen, over a made-up list

```sh
make -C run-conductor look
```

Press `j` and `k` to move, Enter to open a piece, `q` to go back and `q` again to leave.

![The screen of the conductor with 13 made-up pieces in groups: one asks, one has failed, two run, others wait, are proposed, left out or passed.](docs/walkthrough/01-look.svg)

*`make -C run-conductor look`, 110x32, file `docs/walkthrough/01-look.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** what needs you stands at the top, the bar glides, the half circles turn, and the frame has the purple look of ph.

**Broken:** a torn frame, letters out of line, or colours that do not fit the rest of ph.

### 2. The playground

The rest of the tour needs agents. The playground opens a second ph inside your pane, with an empty list and stand-ins that have the names of the agents and only do what a small script says.

```sh
docs/walkthrough/demo
```

Its window has a shell on the left and the conductor on the right. Paste the blocks to come into the shell on the left, or into any other shell while you watch this window. Each of these blocks starts the playground by itself if it is not there.

Go from one pane to the other with a click of the mouse. The `C-a` keys go to your own ph and not to this one. The playground lives in `tmp/try`. It stays when you close the window, and the same command opens it again. Step 18 ends it and deletes its folder. To do that earlier, run `docs/walkthrough/demo end`.

![A ph window with a shell on the left and the empty screen of the conductor on the right, which says how to begin.](docs/walkthrough/02-playground.svg)

*`docs/walkthrough/demo`, 150x38, file `docs/walkthrough/02-playground.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** the screen on the right says "no engine" and names three commands to begin with.

**Broken:** the command ends at once, or your own tabs show up in the inner line of tabs.

### 3. One piece from start to end

Click the shell on the left. This piece has no agent, only a check.

```sh
docs/walkthrough/demo conductor add tmp/try/one.json
docs/walkthrough/demo conductor approve
```

![The shell shows every field of the piece sums and asks to type yes. The screen beside it has the piece as proposed.](docs/walkthrough/03-approve.svg)

*`docs/walkthrough/demo conductor approve`, 150x38, file `docs/walkthrough/03-approve.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

Read it, type `yes` and press Enter.

Then start the engine:

```sh
docs/walkthrough/demo conductor start
```

![The shell says that the engine runs, and the screen shows sums as passed.](docs/walkthrough/04-passed.svg)

*`docs/walkthrough/demo conductor start`, 150x38, file `docs/walkthrough/04-passed.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** within two or three seconds `sums` turns green and says "passed", without a key pressed on the right.

**Broken:** it passes before you typed `yes`, or stays at "waiting" with an engine that runs.

### 4. Only you can approve

```sh
docs/walkthrough/demo conductor add ship --check 'echo shipped'
echo yes | docs/walkthrough/demo conductor approve
docs/walkthrough/demo conductor approve
```

Answer the last one with `no`.

![A piped yes is refused with the words only a person at a terminal may do this, and after a typed no nothing was approved.](docs/walkthrough/05-only-you.svg)

*`echo yes | docs/walkthrough/demo conductor approve`, 150x38, file `docs/walkthrough/05-only-you.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** the `yes` that comes through a pipe is refused, and after `no` it says "nothing was approved". `ship` stays "proposed" and does not start.

**Broken:** `ship` starts.

### 5. A changed piece needs a new approval

Approve `ship` now with `yes`, and wait until it has passed:

```sh
docs/walkthrough/demo conductor approve
```

Then change it as an agent would, through a pipe:

```sh
echo '[{"id": "ship", "folder": "tmp/try", "check": "echo something else"}]' | docs/walkthrough/demo conductor add -
docs/walkthrough/demo conductor status
```

![The piece ship was passed, was changed through a pipe, and is proposed and not approved again.](docs/walkthrough/06-changed.svg)

*`docs/walkthrough/demo conductor add -`, 150x38, file `docs/walkthrough/06-changed.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** anyone may add, but `ship` is "proposed" again: your yes was for the old text.

**Broken:** the new text runs without a question.

Take the piece away again before you go on:

```sh
docs/walkthrough/demo conductor rm ship
```

### 6. A night in one minute

`docs/walkthrough/night.json` has seven pieces for three projects, with stand-ins for claude, codex and copilot. Agents are off until you say so.

```sh
docs/walkthrough/demo conductor add tmp/try/night.json
docs/walkthrough/demo conductor set agents=on
docs/walkthrough/demo conductor approve
```

Type `yes`, then look at the right.

![Four pieces are under way: one asks for a colour, a long test and two agents run. Three others wait and say for what.](docs/walkthrough/07-night.svg)

*`docs/walkthrough/demo`, 150x38, file `docs/walkthrough/07-night.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** each piece has a pane of its own in the line of tabs. What waits says for what. At most three run, and a fourth only while one asks. `long-test` is first in the file and still starts after the others: it is a filler, for when nothing else can start.

**Broken:** `printer` starts before `lexer` has passed, or two pieces of one project run at once.

### 7. A question waits for you

`pick-a-colour` stands at the top in amber and asks something. The others go on. ph marks the pane of the screen as blocked too, so that it calls you.

![The bar is on pick-a-colour, which asks: Purple or blue for the links? Three others go on meanwhile.](docs/walkthrough/08-asking.svg)

*`docs/walkthrough/demo`, 150x38, file `docs/walkthrough/08-asking.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

Click the right pane, move the bar to `pick-a-colour` with `k` or `j` and press Enter. You are in the agent's own pane. Type `blue` and press Enter.

![The pane of the agent, with its question in the title and the typed answer blue.](docs/walkthrough/09-its-pane.svg)

*Enter on pick-a-colour, then blue, 150x38, file `docs/walkthrough/09-its-pane.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** Enter takes you to the pane that asks. After your answer the pane closes and the piece passes. Click the first tab if you are not back on the screen.

**Broken:** the whole list stands still while one asks, or Enter goes to another pane.

### 8. A failure costs only what hangs on it

If you are not back on the screen, click the first tab and then the right pane.

`old-links` says that all links are fine. Its check finds a dead one. When it is red, move the bar to it with `k` or `j` and press Enter.

![The piece old-links in full: why it failed, its fields, and the output of the check of attempt 2: dead link: /about/team.](docs/walkthrough/10-failed.svg)

*Enter on old-links, 150x38, file `docs/walkthrough/10-failed.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

Press `q` to go back, and wait until nothing runs any more.

![All is done: old-links has failed, new-menu is left out, and the six others have passed.](docs/walkthrough/11-morning.svg)

*`docs/walkthrough/demo`, 150x38, file `docs/walkthrough/11-morning.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** the check decides, not the agent's word. Only `new-menu`, which waits for `old-links`, is left out. All others pass.

**Broken:** `old-links` passes, or the parser pieces are left out too.

### 9. The second try knows why the first failed

The check of `lexer` fails the first time. The conductor starts a new agent and tells it the output. The stand-in writes down what it was told. This is from the night of step 6:

```sh
cat tmp/try/lexer/told.txt
```

![The brief of the second try: the old brief, then You have tried this before, the check, and the end of its output.](docs/walkthrough/12-second-try.svg)

*`cat tmp/try/lexer/told.txt`, 150x38, file `docs/walkthrough/12-second-try.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** below the brief stands "You have tried this before", with the check and the end of its output.

**Broken:** the file has only the brief, or `lexer` was tried more than twice.

### 10. Look back at the night

```sh
docs/walkthrough/demo conductor report
```

![The report: a head with the time worked, idle with work left and empty, then one line for each attempt with its time, length and end.](docs/walkthrough/13-report.svg)

*`docs/walkthrough/demo conductor report`, 150x38, file `docs/walkthrough/13-report.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** one line for each attempt. `lexer` and `old-links` have two. The head says how long work was left lying: a second or two here.

**Broken:** an attempt is missing, or "idle with work left" is large although nothing asked or waited.

### 11. All of it for scripts

```sh
docs/walkthrough/demo conductor report --json | head -c 700
```

![The report as plain JSON, without colours.](docs/walkthrough/14-json.svg)

*`docs/walkthrough/demo conductor report --json | head -c 700`, 150x38, file `docs/walkthrough/14-json.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** plain JSON without colours. `status --json` does the same for the list.

**Broken:** signs of colour in the text, or this complains:

```sh
docs/walkthrough/demo conductor status --json | python3 -m json.tool
```

### 12. Limits, and changing them

Two pieces of one project, in two folders:

```sh
docs/walkthrough/demo conductor add left -c tmp/try/spec --project demo --check 'sleep 60'
docs/walkthrough/demo conductor add right -c tmp/try/site --project demo --check 'sleep 60'
docs/walkthrough/demo conductor approve
```

Type `yes`, then look at the settings:

```sh
docs/walkthrough/demo conductor set
```

![The six settings, and beside them left being checked while right waits: the limit project=1 is reached for demo.](docs/walkthrough/15-limits.svg)

*`docs/walkthrough/demo conductor set`, 150x38, file `docs/walkthrough/15-limits.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

While `left` still runs, let two of one project run:

```sh
docs/walkthrough/demo conductor set project=2
```

When both are done, put it back:

```sh
docs/walkthrough/demo conductor set project=1
```

**Right:** `right` waits and names the limit. After `project=2` it starts within a second or two.

**Broken:** both run at once before you change the limit.

### 13. It tells you when the work runs low

```sh
docs/walkthrough/demo conductor add nap --check 'sleep 120; echo rested'
docs/walkthrough/demo conductor approve
```

Type `yes`, and when `nap` runs:

```sh
docs/walkthrough/demo ph ls
```

![ph ls marks the pane of the screen as blocked with the question 0 left, and the head of the screen says low.](docs/walkthrough/16-low.svg)

*`docs/walkthrough/demo ph ls`, 150x38, file `docs/walkthrough/16-low.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** while something runs or waits and fewer than three approved pieces are left, the head says "low", and the pane of the screen is "blocked" in ph, so ph calls you as it does for an agent. `nap` sleeps for two minutes, and the next step needs it.

**Broken:** the head says "low" and ph does not mark the pane.

### 14. Kill the engine, lose nothing

While `nap` still runs (add and approve it again if it has passed), kill the engine by its number, which the conductor tells:

```sh
kill -9 $(docs/walkthrough/demo conductor status --json | python3 -c 'import json, sys; print(json.load(sys.stdin)["engine"]["pid"])')
```

![The engine was killed. The screen says no engine, and nap is still being checked.](docs/walkthrough/17-killed.svg)

*`kill -9` with the number of the engine, 150x38, file `docs/walkthrough/17-killed.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

Start a new one:

```sh
docs/walkthrough/demo conductor start
```

Wait until `nap` has passed, and look at the report:

```sh
docs/walkthrough/demo conductor report | grep nap
```

![The report has one single line for nap: two minutes, attempt 1, passed.](docs/walkthrough/18-taken-up.svg)

*`docs/walkthrough/demo conductor report | grep nap`, 150x38, file `docs/walkthrough/18-taken-up.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** the screen says "no engine", `nap` goes on in its pane, and the report has one line for it, with attempt 1.

**Broken:** two lines for `nap`, or a second pane for it in the line of tabs.

### 15. Let it finish

```sh
docs/walkthrough/demo conductor add first --check 'sleep 20'
docs/walkthrough/demo conductor add second --after first --check true
docs/walkthrough/demo conductor approve
```

Type `yes`. While `first` runs:

```sh
docs/walkthrough/demo conductor hold
```

![On hold: first has passed, and second waits with the words the mode is hold: conductor go.](docs/walkthrough/19-hold.svg)

*`docs/walkthrough/demo conductor hold`, 150x38, file `docs/walkthrough/19-hold.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

Then let it go on:

```sh
docs/walkthrough/demo conductor go
```

**Right:** `first` finishes, `second` waits and names the command that frees it. After `go` it passes.

**Broken:** `first` is cut off, or `second` starts during the hold.

### 16. Stop at once

```sh
docs/walkthrough/demo conductor add endless --check 'sleep 600'
docs/walkthrough/demo conductor approve
```

Type `yes`. When `endless` runs:

```sh
docs/walkthrough/demo conductor stop
```

![Stopped: nothing runs, and endless waits until conductor go.](docs/walkthrough/20-stop.svg)

*`docs/walkthrough/demo conductor stop`, 150x38, file `docs/walkthrough/20-stop.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** within a few seconds it says "stopped: nothing runs", and the pane of `endless` is gone.

**Broken:** it comes back with something still running.

Clean up before you go on:

```sh
docs/walkthrough/demo conductor rm endless
docs/walkthrough/demo conductor go
```

### 17. A broken list starts nothing

Break the list on purpose, with a copy beside it:

```sh
cp tmp/try/data/log.jsonl tmp/try/saved.jsonl
echo rubbish >> tmp/try/data/log.jsonl
docs/walkthrough/demo conductor status
```

![The status and the screen both say that the list is broken, and in which line of which file.](docs/walkthrough/21-broken.svg)

*`docs/walkthrough/demo conductor status`, 150x38, file `docs/walkthrough/21-broken.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

```sh
cp tmp/try/saved.jsonl tmp/try/data/log.jsonl
sleep 2
docs/walkthrough/demo conductor status
```

**Right:** the shell names the file and the line, and the screen as much of it as fits. With the copy back the message goes, as soon as the engine has looked again. Until then nothing would start.

**Broken:** it goes on as if nothing were wrong, or forgets pieces.

### 18. A small night with kills

This needs no playground. End it, and paste the second block into a shell that is not in its window:

```sh
docs/walkthrough/demo end
```

```sh
make -C run-conductor night T="14 6"
```

It takes about a minute, in a ph of its own. Fourteen pieces run while the script kills parts of the conductor. At the end it compares with what make does with the same pieces. The full night, `make -C run-conductor night`, takes an hour and kills ph itself too.

![Lines with the time of each kill and the state of the pieces, and at the end a summary with wrong: 0.](docs/walkthrough/22-small-night.svg)

*`make -C run-conductor night T="14 6"`, 110x32, file `docs/walkthrough/22-small-night.svg`. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** the last line has `"wrong": 0`.

**Broken:** any other number there. The lines above it say what went wrong.

## Try it on your own things

It was never tried on your repositories, with a real agent, in your own ph, or through a real sleep of the Mac.

These blocks use your own ph, so run them in a shell that is not the one of the playground. The list goes to `tmp/own` and not to `~/.conductor`.

Begin without an agent. This lets the conductor check the writing rules of this repository, which changes nothing in it. To take a repository of your own, put its folder and its command in place of the two after `-c` and `--check`:

```sh
export CONDUCTOR_DIR=tmp/own
bin/conductor add mine -c run-conductor --check 'make lint'
bin/conductor approve
```

Type `yes`. Then start the engine and look:

```sh
export CONDUCTOR_DIR=tmp/own
bin/conductor start
bin/conductor
```

A pane opens in your ph for as long as the check runs, and `mine` passes after a few seconds. The conductor asks git for the name of the repository. It reads nothing else there and writes nothing. Your command does what it always does.

When that works, press `q` and try one small piece with a real agent, in a worktree of this repository that you can throw away. This spends a little of your plan, and the agent has all the rights it has when you start it yourself. It may ask whether you trust the folder, and whether it may write the file. Answer in its pane. Nobody has run this block:

```sh
export CONDUCTOR_DIR=tmp/own
git -C run-conductor worktree add --detach .github/worktrees/first-agent
bin/conductor add small -c .github/worktrees/first-agent --agent claude --model claude-haiku-5-5 --brief 'Write the word hello into a new file hello.txt in this folder. Do nothing else.' --check 'grep -q hello hello.txt'
bin/conductor set agents=on
bin/conductor approve
```

Type `yes`, then watch it. This also starts the engine again if you have stopped it:

```sh
export CONDUCTOR_DIR=tmp/own
bin/conductor start
bin/conductor
```

The conductor starts the program `claude` that it finds on the `PATH`. An alias or a function of your shell with that name does not count.

To undo all of it, press `q` in the screen. First stop what runs and end the engine:

```sh
export CONDUCTOR_DIR=tmp/own
bin/conductor stop
kill $(bin/conductor status --json | python3 -c 'import json, sys; print(json.load(sys.stdin)["engine"]["pid"])')
rm -r tmp/own
unset CONDUCTOR_DIR
```

If you have tried the agent, take its worktree away too:

```sh
git -C run-conductor worktree remove --force .github/worktrees/first-agent
```

## What is not there

- No real agent has run under it. Whether claude, codex and copilot show "done" and "asking" to ph as the stand-ins do is the first thing to find out.
- When the limit of your plan is reached it shall wait for an hour. That was tried only with stand-ins that write such a message.
- It does not start by itself at a set time or after a restart of the Mac. `ph auto` can run `bin/conductor start` for that.
- The approval keeps mistakes out and not an attacker. An agent runs as you do, and could write into the file of the list.
- You cannot write or change a piece on the screen, only approve it there.
- It runs on one Mac, with no page for the phone.
- Only you can judge the look in your own window. The pictures have no shader, and with it the chosen row may glow too much.

## If something looks wrong

Our own checks are in `tests`, and those by workers who never saw the code are in `holdout`. One command runs all of them, in 30 to 45 minutes:

```sh
make -C run-conductor test
```

`make -C run-conductor own T=screen` runs only those of the screen, in half a minute. Read `docs/contract.md` first: it says what the program should do, so you see whether it is a fault or meant so. What happened to a piece stands in the file `log.jsonl` and the folder `runs` of the list: `~/.conductor` for your own, `tmp/try/data` for the playground, `tmp/own` for the first tries above.
