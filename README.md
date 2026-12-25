# run-conductor

A run conductor for [phactory](https://github.com/axsaucedo/phactory), the terminal multiplexer for agents. It is a program in a pane that holds a list of work you have approved. It starts the next piece only after the check of the one before has passed, within your limits, through the night.

A piece of work is a brief for an agent and a command that checks the result, or only a command. The conductor starts the agent in a pane of its own, waits until it is done, and runs the check itself. What the agent says about its own work does not count.

## Try it

You need macOS, Python 3.11 or newer and `ph`. There is nothing to install. `make setup` looks whether all is there, `make look` opens the screen over a made-up list. `WALKTHROUGH.md` leads you through every feature with pictures, in a playground with stand-ins (`make try`).

```sh
bin/conductor add hello --check 'make --version'     # put a piece in the list
bin/conductor add world --after hello --check true   # this one waits for the first
bin/conductor approve                                # read them, then type yes
bin/conductor start                                  # the engine, in the background
bin/conductor                                        # the screen
bin/conductor report                                 # what happened
```

A piece for an agent names the agent, the model and the brief:

```sh
bin/conductor add parser -c ~/work/parser --agent claude --model FULL-MODEL-NAME --brief-file brief.md --check 'make test'
bin/conductor set agents=on      # once: until then no agent starts
```

Agents can fill the list themselves with `conductor add FILE.json` or `conductor add -`. They cannot approve.

## What it holds to

- Only what you approved starts. An approval names the exact text of a piece, so a piece that changes afterwards has to be approved again. `approve`, `set` and `go` work only for a person at a terminal.
- When a check fails, the agent gets one more try with the output of the check. If that fails too, only the work that waits for it is left out.
- A piece that asks something waits for you, and one other goes on in its place.
- `conductor hold` lets what runs finish. `conductor stop` ends everything at once. `conductor go` starts again.
- Kill the engine, a pane or ph itself, and nothing is lost or done twice after `conductor start`.
- When the list cannot be read or ph does not answer, nothing starts, and the status says why.

The approval keeps mistakes out, and not an attacker. An agent runs as you do and could write into the list's file by hand.

## Settings

| | Default | |
|---|---|---|
| `all` | 3 | how many run at once |
| `project` | 1 | how many of one project |
| `tries` | 2 | how often an agent may try a piece |
| `starts` | 40 | most starts of agents in 24 hours |
| `low` | 3 | the screen calls you when fewer approved pieces are left |
| `agents` | off | whether agents may start at all |

To begin at a set time, or to come back after a restart of the Mac, let `ph auto` run `conductor start`.

## For those who change it

`docs/contract.md` says what the program does, `docs/look.md` how it looks, and `.github/adrs/001-run-conductor/` why it is built this way. The list is one file, `~/.conductor/log.jsonl`, to which every decision is added as a line. One engine reads it once a second, and one small wrapper in each pane writes down how its job ended.

`make test` runs all checks and takes about 45 minutes on a busy machine, `make own` about 12. `make night` lets a night of an hour run with stand-ins while its parts are killed. No check starts a real agent or touches your own ph.

This repository was built by an autonomous run. `RUN.md` is its brief and `REPORT.md` its report.
