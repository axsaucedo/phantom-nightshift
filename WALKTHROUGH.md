# Walkthrough

This page leads you through the program in about 25 minutes. Nothing in the tour starts a real agent, changes your own ph or writes to `~/.conductor`. The block of step 1 only asks your ph for its list of panes.

The blocks of the set up, of step 1 and from step 18 on are typed in a shell at the root of your clone. Those of steps 3 to 17 are typed in the shell of the playground, which step 2 opens. The steps go in order: a later one may look at the work of an earlier one.

## What it is

The conductor is a program in a pane of ph that holds a list of work you have approved, and works through it while you sleep. A piece of work is a brief for an agent and a command that checks the result, or only a command. The next piece starts only when the checks of those it waits for have passed, and the conductor runs these checks itself. It is for you, with more work for agents than you want to watch. It is checked against GNU make for the order of work, against ph for what is open and who asks, and against the exit statuses and processes of the Mac.

## How it is built

![The parts of the conductor: you and the agents write to one list, the engine reads it, ph opens a pane for each job, and a wrapper in the pane writes down how it ended.](docs/walkthrough/00-architecture.svg)

The list is one file, `log.jsonl`, to which each decision is added as a line. It lives in `~/.conductor`, or where `CONDUCTOR_DIR` points. One engine in the background reads it once a second and decides what may start. ph opens a pane for each job. A small wrapper in the pane runs the agent or the check, and writes output and end into `runs/`. So you can kill the engine, the screen or ph, and the next engine reads where things stand.

What is deliberately not there: no database, no server, no network, no account, no plugin and nothing to install. The conductor does not judge work by what an agent says, and it does not change your repositories itself.

## Set up

You need macOS with `git` and `make`, Python 3.11 or newer, and `ph` on your `PATH`. Nothing gets installed.

```sh
git clone https://github.com/axsaucedo/phantom-nightshift.git
cd phantom-nightshift
make setup
```

`make setup` takes a second and says "all is there".

## Feature tour

### 1. The screen, over a made-up list

```sh
make look
```

Press `j` and `k` to move, Enter to open a piece, `q` to go back and `q` again to leave.

![The screen of the conductor with 13 made-up pieces in groups: one asks, one has failed, two run, others wait, are proposed, left out or passed.](docs/walkthrough/01-look.svg)

*`make look`, 110x32. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** what needs you stands at the top, the bar glides, the half circles turn, and the frame has the purple look of ph.

**Broken:** a torn frame, letters out of line, or colours that do not fit the rest of ph.

### 2. The playground

The rest of the tour needs agents. The playground opens a second ph inside your pane, with an empty list and stand-ins that have the names of the agents and only do what a small script says.

```sh
make try
```

Its window has a shell on the left and the conductor on the right. Paste the blocks of steps 3 to 17 into the shell on the left. There `conductor` and `ph` are those of the playground, with its own list and its own panes, and the shell stands in the playground's folder.

Go from one pane to the other with a click of the mouse. The `C-a` keys go to your own ph and not to this one. The playground lives in `tmp/try` of your clone. It stays when you close the window, and `make try` opens it again. Step 18 ends it and deletes its folder. To do that earlier, run `docs/walkthrough/demo end` at the root of your clone. `demo end` ends every process whose command line names `tmp/try` of your clone, so also an editor or a `tail -f` that you opened on a file of the playground, and every conductor that has a file open there.

![A ph window with a shell on the left and the empty screen of the conductor on the right, which says how to begin.](docs/walkthrough/02-playground.svg)

*`make try`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** the screen on the right says "no engine" and names three commands to begin with.

**Broken:** the command ends at once, or your own tabs show up in the inner line of tabs.

### 3. One piece from start to end

Click the shell on the left. This piece has no agent, only a check.

```sh
conductor add one.json
conductor approve
```

![The shell shows every field of the piece sums and asks to type yes. The screen beside it has the piece as proposed.](docs/walkthrough/03-approve.svg)

*`conductor approve`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

Read it, type `yes` and press Enter.

Then start the engine:

```sh
conductor start
```

![The shell says that the engine runs, and the screen shows sums as passed.](docs/walkthrough/04-passed.svg)

*`conductor start`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** within two or three seconds `sums` turns green and says "passed", without a key pressed on the right.

**Broken:** it passes before you typed `yes`, or stays at "waiting" with an engine that runs.

### 4. Only you can approve

```sh
conductor add ship --check 'echo shipped'
echo yes | conductor approve
conductor approve
```

Answer the last one with `no`.

![A piped yes is refused with the words only a person at a terminal may do this, and after a typed no nothing was approved.](docs/walkthrough/05-only-you.svg)

*`echo yes | conductor approve`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** the `yes` that comes through a pipe is refused, and after `no` it says "nothing was approved". `ship` stays "proposed" and does not start.

**Broken:** `ship` starts.

### 5. A changed piece needs a new approval

Approve `ship` now with `yes`, and wait until it has passed:

```sh
conductor approve
```

Then change it as an agent would, through a pipe:

```sh
echo '[{"id": "ship", "folder": ".", "check": "echo something else"}]' | conductor add -
conductor status
```

![The piece ship was passed, was changed through a pipe, and is proposed and not approved again.](docs/walkthrough/06-changed.svg)

*`conductor add -`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** anyone may add, but `ship` is "proposed" again: your yes was for the old text.

**Broken:** the new text runs without a question.

Take the piece away again before you go on:

```sh
conductor rm ship
```

### 6. A night in one minute

`night.json`, a copy of `docs/walkthrough/night.json`, has seven pieces for three projects, with stand-ins for claude, codex and copilot. Agents are off until you say so.

```sh
conductor add night.json
conductor set agents=on
conductor approve
```

Type `yes`, then look at the right.

![Four pieces are under way: one asks for a colour, a long test and two agents run. Three others wait and say for what.](docs/walkthrough/07-night.svg)

*`make try`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** each piece has a pane of its own in the line of tabs. What waits says for what. At most three run, and a fourth only while one asks. `long-test` is first in the file and still starts after the others: it is a filler, for when nothing else can start.

**Broken:** `printer` starts before `lexer` has passed, or two pieces of one project run at once.

### 7. A question waits for you

`pick-a-colour` stands at the top in amber and asks something. The others go on. ph marks the pane of the screen as blocked too, so that it calls you.

![The bar is on pick-a-colour, which asks: Purple or blue for the links? Three others go on meanwhile.](docs/walkthrough/08-asking.svg)

*`make try`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

Click the right pane, move the bar to `pick-a-colour` with `k` or `j` and press Enter. You are in the agent's own pane. Type `blue` and press Enter.

![The pane of the agent, with its question in the title and the typed answer blue.](docs/walkthrough/09-its-pane.svg)

*Enter on pick-a-colour, then blue, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** Enter takes you to the pane that asks. After your answer the pane closes and the piece passes. Click the first tab if you are not back on the screen.

**Broken:** the whole list stands still while one asks, or Enter goes to another pane.

### 8. A failure costs only what hangs on it

If you are not back on the screen, click the first tab and then the right pane.

`old-links` says that all links are fine. Its check finds a dead one. When it is red, move the bar to it with `k` or `j` and press Enter.

![The piece old-links in full: why it failed, its fields, and the output of the check of attempt 2: dead link: /about/team.](docs/walkthrough/10-failed.svg)

*Enter on old-links, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

Press `q` to go back, and wait until nothing runs any more.

![All is done: old-links has failed, new-menu is left out, and the six others have passed.](docs/walkthrough/11-morning.svg)

*`make try`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** the check decides, not the agent's word. Only `new-menu`, which waits for `old-links`, is left out. All others pass.

**Broken:** `old-links` passes, or the parser pieces are left out too.

### 9. The second try knows why the first failed

The check of `lexer` fails the first time. The conductor starts a new agent and tells it the output. The stand-in writes down what it was told. This is from the night of step 6:

```sh
cat lexer/told.txt
```

![The brief of the second try: the old brief, then You have tried this before, the check, and the end of its output.](docs/walkthrough/12-second-try.svg)

*`cat lexer/told.txt`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** below the brief stands "You have tried this before", with the check and the end of its output.

**Broken:** the file has only the brief, or `lexer` was tried more than twice.

### 10. Look back at the night

```sh
conductor report
```

![The report: a head with the time worked, idle with work left and empty, then one line for each attempt with its time, length and end.](docs/walkthrough/13-report.svg)

*`conductor report`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** one line for each attempt. `lexer` and `old-links` have two. The head says how long work was left lying: a second or two here.

**Broken:** an attempt is missing, or "idle with work left" is large although nothing asked or waited.

### 11. All of it for scripts

```sh
conductor report --json | head -c 700
```

![The report as plain JSON, without colours.](docs/walkthrough/14-json.svg)

*`conductor report --json | head -c 700`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** plain JSON without colours. `status --json` does the same for the list.

**Broken:** signs of colour in the text, or this complains:

```sh
conductor status --json | python3 -m json.tool
```

### 12. Limits, and changing them

Two pieces of one project, in two folders:

```sh
conductor add left -c spec --project demo --check 'sleep 60'
conductor add right -c site --project demo --check 'sleep 60'
conductor approve
```

Type `yes`, then look at the settings:

```sh
conductor set
```

![The six settings, and beside them left being checked while right waits: the limit project=1 is reached for demo.](docs/walkthrough/15-limits.svg)

*`conductor set`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

While `left` still runs, let two of one project run:

```sh
conductor set project=2
```

When both are done, put it back:

```sh
conductor set project=1
```

**Right:** `right` waits and names the limit. After `project=2` it starts within a second or two.

**Broken:** both run at once before you change the limit.

### 13. It tells you when the work runs low

```sh
conductor add nap --check 'sleep 120; echo rested'
conductor approve
```

Type `yes`, and when `nap` runs:

```sh
ph ls
```

![ph ls marks the pane of the screen as blocked with the question 0 left, and the head of the screen says low.](docs/walkthrough/16-low.svg)

*`ph ls`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** while something runs or waits and fewer than three approved pieces are left, the head says "low", and the pane of the screen is "blocked" in ph, so ph calls you as it does for an agent. `nap` sleeps for two minutes, and the next step needs it.

**Broken:** the head says "low" and ph does not mark the pane.

### 14. Kill the engine, lose nothing

While `nap` still runs (add and approve it again if it has passed), kill the engine by its number, which the conductor tells:

```sh
kill -9 $(conductor status --json | python3 -c 'import json, sys; print(json.load(sys.stdin)["engine"]["pid"])')
```

![The engine was killed. The screen says no engine, and nap is still being checked.](docs/walkthrough/17-killed.svg)

*`kill -9` with the number of the engine, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

Start a new one:

```sh
conductor start
```

Wait until `nap` has passed, and look at the report:

```sh
conductor report | grep nap
```

![The report has one single line for nap: two minutes, attempt 1, passed.](docs/walkthrough/18-taken-up.svg)

*`conductor report | grep nap`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** the screen says "no engine", `nap` goes on in its pane, and the report has one line for it, with attempt 1.

**Broken:** two lines for `nap`, or a second pane for it in the line of tabs.

### 15. Let it finish

```sh
conductor add first --check 'sleep 20'
conductor add second --after first --check true
conductor approve
```

Type `yes`. While `first` runs:

```sh
conductor hold
```

![On hold: first has passed, and second waits with the words the mode is hold: conductor go.](docs/walkthrough/19-hold.svg)

*`conductor hold`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

Then let it go on:

```sh
conductor go
```

**Right:** `first` finishes, `second` waits and names the command that frees it. After `go` it passes.

**Broken:** `first` is cut off, or `second` starts during the hold.

### 16. Stop at once

```sh
conductor add endless --check 'sleep 600'
conductor approve
```

Type `yes`. When `endless` runs:

```sh
conductor stop
```

![Stopped: nothing runs, and endless waits until conductor go.](docs/walkthrough/20-stop.svg)

*`conductor stop`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** within a few seconds it says "stopped: nothing runs", and the pane of `endless` is gone.

**Broken:** it comes back with something still running.

Clean up before you go on:

```sh
conductor rm endless
conductor go
```

### 17. A broken list starts nothing

Break the list on purpose, with a copy beside it:

```sh
cp data/log.jsonl saved.jsonl
echo rubbish >> data/log.jsonl
conductor status
```

![The status and the screen both say that the list is broken, and in which line of which file.](docs/walkthrough/21-broken.svg)

*`conductor status`, 150x38. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

```sh
cp saved.jsonl data/log.jsonl
sleep 2
conductor status
```

**Right:** the shell names the file and the line, and the screen as much of it as fits. With the copy back the message goes, as soon as the engine has looked again. Until then nothing would start.

**Broken:** it goes on as if nothing were wrong, or forgets pieces.

### 18. A small night with kills

This needs no playground. Both blocks go into a shell at the root of your clone that is not in the playground's window. The first ends the playground:

```sh
docs/walkthrough/demo end
```

```sh
make night T="14 6"
```

It takes about a minute, in a ph of its own. Fourteen pieces run while the script kills parts of the conductor. At the end it compares with what make does with the same pieces. The full night, `make night`, takes an hour and kills ph itself too.

![Lines with the time of each kill and the state of the pieces, and at the end a summary with wrong: 0.](docs/walkthrough/22-small-night.svg)

*`make night T="14 6"`, 110x32. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** the last line has `"wrong": 0`.

**Broken:** any other number there. The lines above it say what went wrong.

## Try it on your own things

It was never tried on your repositories, with a real agent, in your own ph, or through a real sleep of the Mac.

These blocks use your own ph, so run them in a pane of it, at the root of your clone, and not in the shell of the playground. The list goes to `tmp/own` in the clone and not to `~/.conductor`.

Begin without an agent. This lets the conductor check the writing rules of this repository, which changes nothing in it. To take a repository of your own, put its folder and its command in place of the two after `-c` and `--check`:

```sh
export CONDUCTOR_DIR=$PWD/tmp/own
bin/conductor add mine -c . --check 'make lint'
bin/conductor approve
```

Type `yes`. Then start the engine and look:

```sh
export CONDUCTOR_DIR=$PWD/tmp/own
bin/conductor start
bin/conductor
```

A pane opens in your ph for as long as the check runs, and `mine` passes after a few seconds. The conductor asks git for the name of the repository. It reads nothing else there and writes nothing. Your command does what it always does.

When that works, press `q` and try one small piece with a real agent, in a worktree of this repository that you can throw away. This spends a little of your plan, and the agent has all the rights it has when you start it yourself. It may ask whether you trust the folder, and whether it may write the file. Answer in its pane. Nobody has run this block:

```sh
export CONDUCTOR_DIR=$PWD/tmp/own
git worktree add --detach .github/worktrees/first-agent
bin/conductor add small -c .github/worktrees/first-agent --agent claude --model claude-haiku-5-5 --brief 'Write the word hello into a new file hello.txt in this folder. Do nothing else.' --check 'grep -q hello hello.txt'
bin/conductor set agents=on
bin/conductor approve
```

Type `yes`, then watch it. This also starts the engine again if you have stopped it:

```sh
export CONDUCTOR_DIR=$PWD/tmp/own
bin/conductor start
bin/conductor
```

The conductor starts the program `claude` that it finds on the `PATH`. An alias or a function of your shell with that name does not count.

To undo all of it, press `q` in the screen. First stop what runs and end the engine:

```sh
export CONDUCTOR_DIR=$PWD/tmp/own
bin/conductor stop
kill $(bin/conductor status --json | python3 -c 'import json, sys; print(json.load(sys.stdin)["engine"]["pid"])')
rm -r tmp/own
unset CONDUCTOR_DIR
```

If you have tried the agent, take its worktree away too:

```sh
git worktree remove --force .github/worktrees/first-agent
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

The checks of those who built the program are in `tests`, and those that were written from the contract alone, without a look at the code, are in `holdout`. One command runs all of them, in 30 to 45 minutes:

```sh
make test
```

`make own T=screen` runs only those of the screen, in half a minute. Read [docs/contract.md](docs/contract.md) first: it says what the program should do, so you see whether it is a fault or meant so. What happened to a piece stands in the file `log.jsonl` and the folder `runs` of the list: `~/.conductor` for your own, `tmp/try/data` for the playground, `tmp/own` for the first tries above.
