<h1 align="center"><img src="docs/banner.png" alt="phantom-nightshift: approved work, run through the night" width="820"></h1>

A conductor for a night of coding agents. `conductor` is a program in a pane of [phactory](https://github.com/axsaucedo/phactory) that holds a list of work you have approved, starts each piece in a pane of its own, and starts the next piece only after it has run the check of the one before itself. What an agent says about its own work does not count.

![A film of a night in the playground: seven pieces are put in the list and approved, the engine starts three at once, one asks a question and gets its answer, one fails its check so that only the piece that waits for it is left out, and the report says what happened.](docs/film.svg)

**This is an experiment, and it is not developed further.** No real agent has run under it. Every check and every picture uses stand-ins that have the names of the agents and do what a small script says. How Claude Code, Codex and Copilot CLI behave under it is not known.

**One known fault, found by reading the code and not yet played through:** when an agent ends its turn while a test or a helper of its own still runs behind it, ph shows the pane as done. The conductor takes two seconds of done for the end of the piece, stops the agent and its process group, and runs the check. So an agent that waits for a long test would be ended in the middle. It also adds no sandbox and no limit on money: each agent runs as you.

**A second one, also found by reading:** after a failed check, or in a question, an agent whose last screen holds "limit reached" in any form, such as "rate limit reached" or "recursion limit reached", counts as having hit the limit of your plan. Then nothing starts for an hour, and one piece can do that six times.

## What you need

- macOS. It was built and tested on macOS 27 on Apple silicon only.
- Python 3.11 or newer. It was tested with 3.13.6. Nothing outside the standard library is used.
- `git` and `make`, which Apple's command line tools have.
- [phactory](https://github.com/axsaucedo/phactory) with `ph` on your `PATH`. It was tested with ph 0.1.0.

There is nothing to install: the program runs from the clone.

## Try it

```sh
git clone https://github.com/axsaucedo/phantom-nightshift.git
cd phantom-nightshift
make setup    # looks whether python3, ph and make are there, and installs nothing
make try      # opens the playground
```

The playground is a second ph inside your terminal, with a list of its own and stand-ins for the agents. It starts no real agent and touches neither your own ph nor `~/.conductor`. It has a shell on the left and the screen of the conductor on the right. Type this in the shell, one line at a time, and watch the right:

```sh
conductor add night.json     # seven pieces for three agents, from a file
conductor set agents=on      # once: until then no agent starts
conductor approve            # read them, then type yes
conductor start              # the engine, in the background
conductor report             # when nothing runs any more: what happened
```

One piece asks a question: click the right pane, move to it with `j` and `k`, press Enter and answer in its pane. To end the playground, run `docs/walkthrough/demo end` in another shell at the root of the clone.

[WALKTHROUGH.md](WALKTHROUGH.md) shows every feature in 18 steps, with pictures of the real program.

## On your own work

Outside the playground the program is `bin/conductor`. It opens its panes in your own ph and keeps its list in `~/.conductor`, or where `CONDUCTOR_DIR` points.

```sh
bin/conductor add hello --check 'make --version'     # a piece with only a check
bin/conductor add parser -c ~/work/parser --after hello --agent claude --model FULL-MODEL-NAME --brief-file brief.md --check 'make test'
bin/conductor approve
bin/conductor start
bin/conductor                                        # the screen
```

A piece is a brief for an agent and a command that checks the result, or only a command. Agents can fill the list themselves with `conductor add FILE.json` or `conductor add -`. They cannot approve. The last part of the walkthrough leads through a first try with a real agent.

## What works

- Only what you approved starts. An approval names the exact text of a piece, so a piece that changes afterwards has to be approved again. `approve`, `set` and `go` work only for a person at a terminal.
- A piece waits for the checks of the pieces that it names, and the conductor runs each check itself.
- Limits: how many run at once, how many of one project, and how many agents start in 24 hours.
- When a check fails, a new agent gets one more try, with the output of the check. If that fails too, only the work that waits for it is left out.
- A piece that asks something waits for you, and one other goes on in its place. Enter on the screen takes you to its pane.
- `conductor hold` lets what runs finish. `conductor stop` ends everything at once. `conductor go` starts again.
- Kill the engine, a pane or ph itself, and nothing is lost or done twice after `conductor start`.
- When the list cannot be read or ph does not answer, nothing starts, and the status says why.
- `conductor report` says what ran in the night and how it ended. `status` and `report` give JSON with `--json`.

| Setting | Default | |
|---|---|---|
| `all` | 3 | how many run at once |
| `project` | 1 | how many of one project |
| `tries` | 2 | how often an agent may try a piece |
| `starts` | 40 | most starts of agents in 24 hours |
| `low` | 3 | the screen calls you when fewer approved pieces are left |
| `agents` | off | whether agents may start at all |

## What is missing on purpose

- It does not judge work. The check that you give decides, and a weak check passes weak work.
- It never merges, pushes or changes your repositories itself. Agents and checks do what you let them do.
- A time limit holds only while an engine runs. The engine is what ends an agent or a check that is over its time, so with the engine dead nothing is ended until `conductor start`.
- It has no clock. To begin at a set time, or to come back after a restart of the Mac, let `ph auto` run `conductor start`.
- You cannot write or change a piece on the screen, only approve it there.
- It runs on one Mac, with no server, no account and no page for the phone.
- Linux and other terminals than ph are not supported.

**The approval keeps mistakes out, and not an attacker.** An agent runs as you do and could write into the file of the list by hand.

## How it is checked

The checks drive the real program from outside, in a ph daemon of their own, and say where each expected answer comes from: GNU make for the order of work, ph for what is open and who asks, the process list, an exit status, or only our own rule. `holdout/` holds the checks that were written from [the contract](docs/contract.md) without a look at the code.

On 27 December 2026 `make test` ran in a fresh clone, on a Mac under heavy load and at low priority, with ph 0.1.0 as built on 26 December:

- 88 of the 89 checks of `tests/` and 121 of the 123 of `holdout/` passed. 93 of the 212 have a source that is not our own rule. Two checks were added to `tests/` after that run, so it has 91 now.
- `check_wide_text` in `holdout/` fails every time with this ph. It reads the cells that ph draws through ph's own `frames` request, and ph answers it in another shape than on 25 December. So that wide text does not tear the frame was not checked on that day.
- `check_motion` measures steps of 200 ms on the screen. It fails at low priority and passed when run alone at normal priority.
- `check_typed_before_the_question` ran into its limit of 90 seconds in the full run and passed when run alone.
- `make night T="14 6"` ended with nothing wrong: 14 pieces, 17 starts, 5 kills of the engine and 1 of a wrapper, and the same pieces failed and were left out as with make.

On 25 December 2026 all 211 checks of that day passed, and a night of 53 minutes with 100 pieces, 138 starts and 28 kills of the engine, of wrappers and of ph ended as make said it should, with no piece run twice and the unapproved piece never started.

```sh
make lint                # forbidden dependencies and the rules of writing, a second
make own T=rules         # some of the checks of tests/
make test                # all of them, about half an hour
make night T="14 6"      # a night of a minute, in which parts of the conductor are killed
make night               # the same for an hour, with kills of ph itself
```

What is not known: how a real agent behaves under it, time limits over a real sleep of the Mac, `stop` on a disk that is really full, and whether the look is right in a window with the shader of ph. An agent that leaves its process group is not followed. An agent runs as you do, so one that means harm can write into the list by hand: the approval keeps out mistakes only.

## For those who change it

[adrs/README.md](adrs/README.md) is the architecture as it is now, in four short files. [docs/contract.md](docs/contract.md) says what the program does and [docs/look.md](docs/look.md) how it looks. The list is one file, `log.jsonl`, to which every decision is added as a line. One engine reads it once a second, and one small wrapper in each pane writes down how its job ended. The program is about 1,900 lines of Python.

## License

[Apache-2.0](LICENSE). [NOTICE](NOTICE) says what comes from where.
