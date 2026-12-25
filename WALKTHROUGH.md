# Walkthrough

This page leads you through the program in about 25 minutes. Nothing in the tour starts a real agent, touches your own ph or writes to `~/.conductor`.

## What it is

The conductor is a program in a pane of ph that holds a list of work you have approved, and works through it while you sleep. A piece of work is a brief for an agent and a command that checks the result, or only a command. The next piece starts only when the checks of those it waits for have passed, and the conductor runs these checks itself. It is for you, with more work for agents than you want to watch. It is checked against GNU make for the order of work, against ph for what is open and who asks, and against the exit statuses and processes of the Mac.

## How it is built

![The parts of the conductor: you and the agents write to one list, the engine reads it, ph opens a pane for each job, and a wrapper in the pane writes down how it ended.](docs/walkthrough/00-architecture.svg)

The list is one file, `log.jsonl`, to which each decision is added as a line. It lives in `~/.conductor`, or where `CONDUCTOR_DIR` points. One engine in the background reads it once a second and decides what may start. ph opens a pane for each job. A small wrapper in the pane runs the agent or the check, and writes output and end into `runs/`. So you can kill the engine, the screen or ph, and the next engine reads where things stand.

What is deliberately not there: no database, no server, no network, no account, no plugin and nothing to install. The conductor does not judge work by what an agent says, and it does not change your repositories itself.

## Set up

You need macOS with `git` and `make`, Python 3.11 or newer, and `ph` on your `PATH`. Nothing gets installed.

```sh
git clone https://github.com/axsaucedo/run-conductor.git     # 3 seconds
cd run-conductor
make setup                                                   # 1 second, says "all is there"
```

All commands of this page start from that folder, until step 2 opens a shell of its own.

## Feature tour

