"""Question 3: what ph starts by itself when it comes back with 'restore'. restarts.py [ROUNDS]

Six pieces: a stand-in that runs, one that runs and ignores the hangup, one that failed, one that was stopped (its agent killed by the engine), and a program named
claude that runs, and one that failed. Each with and without '--session-id X' in the wrapper's command.
"""
import collections, json, os, signal, subprocess, sys, time, uuid
import ph as P

N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
KINDS = ("runs", "runs-ignores-hangup", "failed", "stopped", "claude-runs", "claude-failed")
FORMS = {"proposed, no id": ([], False), "proposed, id": ([], True),
         "changed, no id": (["--once", "--catch-hup"], False), "changed, id": (["--once", "--catch-hup"], True)}
STARTS = P.ROOT + "/claude/starts"

P.start()
subprocess.run(["/usr/bin/cc", "-o", P.ROOT + "/bin/claude", P.HERE + "/claude.c"], check=True)
for how, sig in (("SIGKILL", signal.SIGKILL), ("SIGTERM, as ph restart", signal.SIGTERM)):
    for form, (opts, with_id) in FORMS.items():
        seen = collections.Counter()
        for r in range(N):
            ps = {}
            for k in KINDS:
                n = f"{k}-{uuid.uuid4().hex[:6]}"
                sid = str(uuid.uuid4())
                d = P.attempt(n, *{"failed": ["--exit", "3"], "runs-ignores-hangup": ["--ignore-hup"]}.get(k, []))
                if k.startswith("claude"):
                    with open(d + "/argv.json", "w") as f:
                        json.dump([P.ROOT + "/bin/claude", "--session-id", sid], f)
                P.new(n, d, *opts, *(["--session-id", sid] if with_id else []), pane="conductor")
                ps[k] = (n, d, sid)
                if k.startswith("claude"):
                    P.until("ph knows the session", lambda: P.raw()[n]["session"] == sid)
                else:
                    P.until("begins", lambda: P.marks(d, "begin"))
            P.touch(ps["failed"][1] + "/release")
            os.kill(P.marks(ps["stopped"][1], "begin")[0], signal.SIGTERM)
            P.touch(P.ROOT + "/claude/fail-" + ps["claude-failed"][2])
            P.until("three have ended", lambda: all(P.raw()[ps[k][0]]["exit"] for k in ("failed", "stopped", "claude-failed")))
            old = {k: len(P.lines(ps[k][1] + "/events")) for k in KINDS}
            starts = len(P.lines(STARTS))
            P.stop(sig)
            P.start(restore=True)
            # Nothing says "ph has started all it will start", so: long enough, and then until it is quiet.
            time.sleep(5)
            P.until("quiet", lambda: (lambda a: (time.sleep(2), a == (P.lines(STARTS), P.ls().keys()))[1])((P.lines(STARTS), P.ls().keys())))
            now = P.raw()
            for k in KINDS:
                n, d, sid = ps[k]
                ev = [l.split()[0] for l in P.lines(d + "/events")[old[k]:]]
                bare = [l.split()[2:] for l in P.lines(STARTS)[starts:] if l.split()[0] == sid]
                pane = "no pane" if n not in now else f"pane has {os.path.basename(now[n]['argv'][0])}" + (", ended " + now[n]["exit"] if now[n]["exit"] else "")
                seen[f"{k}: {pane}; wrapper {ev or 'not started'}; claude started {bare or 'no'}; files say: {P.truth(d)}"
                     + (f"; began {len(P.marks(d, 'begin'))}, beside a living one {len(P.marks(d, 'overlap'))}" if not k.startswith("claude") else "")] += 1
            for p in P.ls():
                P.ph("close", p, ok=False)
            for p in P.ours():  # an agent that ignores the hangup and has no pane
                if p != P.daemon.pid:
                    os.kill(p, signal.SIGKILL)
            P.until("all gone", lambda: P.ours() == [P.daemon.pid])
        print(f"== ph ended by {how}; {form}; {N} rounds, load {os.getloadavg()[0]:.0f}")
        for k, v in sorted(seen.items()):
            print(f"  {v:3} {k}", flush=True)
