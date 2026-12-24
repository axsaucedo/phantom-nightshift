# Phase 2 learnings

- 2026-12-24. The disk of a Mac takes `Main` and `main` for one folder, and `os.path.realpath` keeps the letters as they were typed. Two pieces could so run in one folder beside each other. `fcntl.F_GETPATH` gives the name as the disk has it.
- 2026-12-24. `git rev-parse --show-toplevel` names the worktree and not the main folder. The first line of `git worktree list --porcelain` names the main one from anywhere in the repository.
- 2026-12-24. argparse takes `--args --verbose` for two options and stops. Arguments for an agent nearly always begin with a dash, so the options are read by hand.
- 2026-12-24. The same function checks a line before it is written and when it is read. A command can so never write a line that breaks the list, and most refusals of the commands are the rules of the replay.
- 2026-12-24. The 3000 random lists did not notice a second pause that ends before the first, because all pauses in them had one length. A generated case only tries what its generator varies.
- 2026-12-24. A planted fault that nothing notices can be a mistake of the planting: three times the name of the check was wrong and no check ran at all. Look for 'no check was found' first.
- 2026-12-24. 60 runs of make took 147 s at a load of 150, 3000 lists through `rules.py` alone 7 to 10 s.
