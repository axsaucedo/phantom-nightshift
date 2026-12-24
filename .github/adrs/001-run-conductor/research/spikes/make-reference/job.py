# One piece of work: write a start mark, sleep a little, write an end mark, exit as told.
# usage: job.py NAME EXIT_STATUS SLEEP_MS LOG [K], where K holds the job until K jobs have started.
import os, sys, time

name, status, ms, path = sys.argv[1:5]
log = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)


def mark(kind):
    os.write(log, f"{time.monotonic_ns()} {kind} {name}\n".encode())


mark("start")
time.sleep(int(ms) / 1000)
if len(sys.argv) > 5:
    while open(path).read().count(" start ") < int(sys.argv[5]):
        time.sleep(0.005)
mark("end")
sys.exit(int(status))
