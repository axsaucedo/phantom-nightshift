# Proposed ADRs

Two ADRs. The options, with the one that is taken first.

**Where the truth is kept.** One append-only log file: nothing can disagree with it, a crash costs at most a torn last line. A file for each piece, as the research page has it: easy to edit by hand, but the approval, the state and the text can come apart. SQLite: solid, but not readable and more than is needed.

**Who starts and watches.** A detached engine of our own that looks once a second and works through files and `ph` commands. The screen itself as the engine: one program less, but closing the pane stops the night. `ph auto` once a minute with no engine: nothing to keep alive, but a minute of nothing after each piece, and two runs could overlap.

**How work is started.** In a pane, under a wrapper with a lock. As a child of the engine: simpler to wait for, but it dies or is orphaned with the engine and the owner cannot see it.

**What a second try is.** A new attempt with a new pane, the brief and the output of the check. Typing the output into the agent that is still open: it keeps its memory, but it is a second way to start work and cannot be made safe against a crash in the middle.

**Who approves.** A person at a terminal, by typing yes after seeing what will run. A flag for scripts: an agent would use it.

**Language.** Python 3.11 or newer with the standard library. Rust gains nothing for a program that waits.
