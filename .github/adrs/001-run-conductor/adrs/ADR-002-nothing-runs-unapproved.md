# ADR-002: Nothing runs that was not approved

Status: accepted

An approval is a line in the log with the SHA-256 of each piece as it was shown. The hash covers every field of the piece: folder, project, agent, model, arguments, the text of the brief, check, what it waits for, filler, time limit. A brief from a file is copied in when the piece is added. A piece may start only if an approval that stands after the piece's last change names exactly its hash. The engine starts what is in the log and reads no other file for it. An unapproved piece also holds back everything that waits for it.

Only a person approves. `conductor approve` shows each piece in full and wants the word `yes` typed at a terminal. Control characters are shown as escapes, so that a brief cannot hide a part of itself. It refuses without a terminal, and inside a pane that the conductor started. The same holds for `set` and `go`, since they can loosen a limit. Agents may add, remove and read, and may hold and stop.

Real agents are off until the owner says `conductor set agents=on` once. There is a limit on starts in any 24 hours. The arguments of an agent, with its permissions, are passed on as they are written and are shown before approval. The conductor never adds, changes or chooses one. It never merges or pushes.

## What this does not stop

An agent runs with the owner's rights. It could write a forged line into the log, or type into a pane. This rule stops accidents, broken lists and eager agents, not an attacker. The hash does not cover files that a check calls, such as a Makefile in the folder, because the work itself may change them.
