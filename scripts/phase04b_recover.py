"""Preserve a watchdog interruption that was reported as a failed closure.

The frozen worker supervisor wraps its heartbeat InterruptedError in
RuntimeError. Confirm that exact cause before releasing only the terminal
pointer. The frozen runner then validates and resumes the original allocation.
"""

import argparse
import fcntl
import json
from pathlib import Path
import socket
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import phase04b_run as run


REASON = "InterruptedError: clock jumped or supervisor heartbeat went stale"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approval")
    parser.add_argument("custody")
    args = parser.parse_args()
    for name in run.THREADS:
        run.os.environ[name] = "1"
    with (run.RUN / ".lock").open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        frozen, register, _ = run.protected_registration(args.approval, args.custody)
        monitor = run.Production(run.RUN.resolve(), None)
        allocation = run.io.read_json(run.RUN / "allocation.json")
        terminal = run.RUN / "closure.json"
        closure = run.io.read_json(terminal)
        events = [json.loads(line) for line in (run.RUN / "events.jsonl").read_text().splitlines()]
        end = events[-1]
        run.con.require(closure["status"] == "failed" and closure["reason"] == "RuntimeError: " + REASON
                        and closure["end"] == end, "closure is not the registered watchdog interruption")
        run.con.require(allocation["boot"] == monitor.clock.boot and allocation["host"] == socket.gethostname()
                        and allocation["source_revision"] == frozen["source_revision"], "allocation identity changed")
        exits = {e["path"]: e for e in events if e["kind"] == "worker_end"}
        workers = {e["path"]: e for e in events if e["kind"] == "worker_start"}
        run.con.require(set(exits) == set(workers), "a prior worker has an unknown terminal state")
        last = events[-2]
        run.con.require(last["kind"] == "worker_end" and last["reason"] == REASON and last["status"] == -15
                        and monitor.clock.usage(workers[last["path"]]["pid"]) == (0, 0), "interrupted worker still active")
        verified = [e for e in events if e["kind"] == "case_verified"]
        checkpoints = set(run.RUN.glob("cells/*/*/result.json"))
        run.con.require(len(verified) == len(checkpoints), "unexpected checkpoint outside verified roster")
        for event in verified:
            parent = run.RUN / "cells" / event["draw"] / f'{event["width"]}-{event["family"]}-{event["mode"]}'
            marker = parent / "result.json"
            run.verify_one(parent, register, allocation["fingerprint"])
            run.con.require(marker in checkpoints and run.con.sha(marker) == event["record_sha256"],
                            "checkpoint and watchdog disagree")
        monitor.state = allocation
        monitor.baseline = run.io.read_json("reports/PHASE_04A_REHEARSAL.json")["resource"]["rehearsal_actual_disk_bound_bytes"] + run.DISK_MARGIN
        monitor.guard()
        label = f'closure-heartbeat-{end["continuous_ns"]}.json'
        preserved = run.RUN / label
        run.con.require(not preserved.exists(), "interruption record already retained")
        sha = run.con.sha(terminal)
        terminal.rename(preserved)
        preserved.chmod(0o400)
        monitor.event("heartbeat_recovery_review", preserved_closure=label, closure_sha256=sha,
                      checkpoints_verified=len(checkpoints), interrupted_attempt=last["path"],
                      original_deadline_ns=allocation["execution_deadline_ns"])
        print(f"Verified {len(checkpoints)} completed checkpoints and preserved the original closure {sha}")


if __name__ == "__main__":
    main()
