# Forbidden dependencies

What this project may not borrow, so the run cannot import the hard part instead of building it. `make lint` enforces it.

- Any package outside of Python's standard library, in the product and in the checks.
- In the product, started as a program or imported: `make` (it is the judge of the order and may not be the scheduler), `pueue`, `ts`, `at`, `cron`, `launchctl`, `tmux`, `screen`, and Python's `sched`, `graphlib`, `asyncio` and `concurrent`.
- In the checks: starting a real `claude`, `codex` or `copilot`, and the socket of the owner's ph.
