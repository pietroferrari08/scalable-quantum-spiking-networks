"""External, single-worker supervisor for the released Phase 03A extension."""

import argparse
import ctypes
import fcntl
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import socket
import struct
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqsn import extension_records as records

CAP = 1800
CASE = 150
CLOSURE = 60
SUSTAIN = 600
GIB = 2**30
BASE = "c54f3e51fd98655907f86ad5790d39588cc77da7"
FAMILIES = ("C", "D", "nonlinear", "adaptive", "lif", "echo")
MIX = ("cycle-64-D-dense", "cycle-128-C-csr", "cycle-128-nonlinear-csr", "cycle-128-echo-dense")
JOBS = ("preflight", *(f"csr-{f}" for f in FAMILIES[1:]),
        *(f"panel-{f}" for f in FAMILIES), "open-C", "open-D")


class Clocks:
    def __init__(self):
        system = ctypes.CDLL(None, use_errno=True)
        timebase = (ctypes.c_uint32 * 2)()
        if system.mach_timebase_info(ctypes.byref(timebase)) or not timebase[1]:
            raise RuntimeError("continuous clock conversion unavailable")
        system.mach_continuous_time.restype = ctypes.c_uint64
        self.continuous = lambda: system.mach_continuous_time() * timebase[0] // timebase[1]
        self.proc = ctypes.CDLL("/usr/lib/libproc.dylib")
        value = ctypes.create_string_buffer(256)
        size = ctypes.c_size_t(len(value))
        if system.sysctlbyname(b"kern.bootsessionuuid", value, ctypes.byref(size), None, 0):
            raise OSError(ctypes.get_errno(), "boot identity unavailable")
        self.boot = value.value.decode()

    def sample(self):
        return {"utc": records.utc(), "continuous_ns": self.continuous(),
                "monotonic_ns": time.monotonic_ns()}

    def usage(self, pid):
        data = ctypes.create_string_buffer(256)
        count = self.proc.proc_pidinfo(pid, 4, ctypes.c_uint64(0), data, len(data))
        if count < 32:
            if count == 0:
                return (0, 0)
            raise RuntimeError("invalid process resource sample")
        _, rss, user, system = struct.unpack_from("=QQQQ", data)
        return rss, user + system


def discontinuity(old, new, allowance=8.0):
    continuous = (new["continuous_ns"] - old["continuous_ns"]) / 1e9
    monotonic = (new["monotonic_ns"] - old["monotonic_ns"]) / 1e9
    return continuous < 0 or monotonic < 0 or continuous > allowance or abs(continuous-monotonic) > 1


def signal_group(process, signum):
    try:
        os.killpg(process.pid, signum)
    except ProcessLookupError:
        pass


class Watchdog:
    def __init__(self, root, clock):
        self.root, self.clock = root, clock
        self.log = root / "events.jsonl"
        self.last_sample = self.clock.sample()
        self.max_rss = 0
        self.max_bytes = 0
        self.min_free = shutil.disk_usage(root).free
        self.active = None
        self.stop_signal = None

    def event(self, kind, **data):
        sample = self.clock.sample()
        records.append(self.log, {"kind": kind, **sample, **data})
        return sample

    def resources(self, pid=None):
        supervisor_rss, supervisor_cpu = self.clock.usage(os.getpid())
        worker_rss, worker_cpu = self.clock.usage(pid) if pid else (0, 0)
        rss = supervisor_rss + worker_rss
        used = sum(os.stat(path).st_blocks * 512 for path in self.root.rglob("*") if path.is_file())
        free = shutil.disk_usage(self.root).free
        self.max_rss = max(self.max_rss, rss)
        self.max_bytes = max(self.max_bytes, used)
        self.min_free = min(self.min_free, free)
        return {"tree_rss_bytes": rss, "supervisor_rss_bytes": supervisor_rss,
                "worker_rss_bytes": worker_rss, "worker_cpu_ns": worker_cpu,
                "supervisor_cpu_ns": supervisor_cpu, "new_disk_allocated_bytes": used,
                "free_bytes": free}

    def guard(self, pid=None):
        sample = self.clock.sample()
        stale = discontinuity(self.last_sample, sample)
        self.last_sample = sample
        res = self.resources(pid)
        if self.stop_signal:
            raise InterruptedError(f"supervisor received signal {self.stop_signal}")
        if stale:
            raise InterruptedError("clock discontinuity or stale watchdog heartbeat")
        if res["tree_rss_bytes"] >= 3*GIB or res["new_disk_allocated_bytes"] > 6*GIB or res["free_bytes"] < 12*GIB:
            raise MemoryError("tree RSS or disk limit")
        return res

    def execute(self, directory, command, case_seconds, expected_timeout=False):
        directory.mkdir(parents=True, exist_ok=False)
        identity = {"attempt": str(directory.relative_to(self.root)),
                    "command": list(map(str, command)), "case_cap_s": case_seconds}
        records.write_json(directory / "launch.json", identity)
        start = self.event("attempt_start", **identity)
        hard_end = min(self.state["deadline_ns"]-2_000_000_000,
                       start["continuous_ns"]+int(case_seconds*1e9))
        reason = None
        with (directory / "worker.log").open("wb") as output:
            process = subprocess.Popen(command, start_new_session=True, stdout=output, stderr=subprocess.STDOUT)
            self.active = process
            records.write_json(directory / "pid.json", {"pid": process.pid, "boot": self.clock.boot})
            self.event("worker_start", attempt=identity["attempt"], pid=process.pid,
                       case_deadline_ns=hard_end, **self.guard(process.pid))
            next_heartbeat = start["continuous_ns"]+5_000_000_000
            last_cpu = 0
            last_heartbeat = start["continuous_ns"]
            try:
                while process.poll() is None:
                    now = self.clock.continuous()
                    if now >= hard_end-750_000_000:
                        raise TimeoutError("external case deadline")
                    if now >= next_heartbeat:
                        sample = self.guard(process.pid)
                        cpu = sample["worker_cpu_ns"]
                        self.event("heartbeat", attempt=identity["attempt"], pid=process.pid, **sample,
                                   wall_delta_ns=now-last_heartbeat, worker_cpu_delta_ns=cpu-last_cpu)
                        last_heartbeat, last_cpu = now, cpu
                        next_heartbeat = now+5_000_000_000
                    time.sleep(.2)
            except BaseException as exc:
                reason = f"{type(exc).__name__}: {exc}"
                self.event("terminate", attempt=identity["attempt"], pid=process.pid, reason=reason)
                signal_group(process, signal.SIGTERM)
                try:
                    process.wait(timeout=.5)
                except subprocess.TimeoutExpired:
                    self.event("force_kill", attempt=identity["attempt"], pid=process.pid)
                    signal_group(process, signal.SIGKILL)
                    process.wait(timeout=.5)
            finally:
                output.flush()
                os.fsync(output.fileno())
                self.active = None
        ended = self.event("worker_end", attempt=identity["attempt"], pid=process.pid,
                           exit_status=process.returncode, reason=reason,
                           elapsed_s=(self.clock.continuous()-start["continuous_ns"])/1e9)
        records.write_json(directory / "exit.json", {"exit_status": process.returncode,
                           "reason": reason, "start": start, "end": ended})
        if expected_timeout:
            if not reason or not reason.startswith("TimeoutError") or process.returncode != -signal.SIGKILL:
                raise RuntimeError("disposable watchdog force-kill test failed")
            return
        self.guard()
        if process.returncode or reason:
            raise RuntimeError(f"{identity['attempt']}: {reason or f'worker exit {process.returncode}'}")

    def run_case(self, key, reserve):
        case = self.root / "cases" / key
        case.mkdir(parents=True, exist_ok=True)
        attempts = sorted(case.glob("attempt-*"))
        for directory in attempts:
            exit_path = directory / "exit.json"
            done = directory / "result.json"
            if not exit_path.exists():
                pid_path = directory / "pid.json"
                if pid_path.exists():
                    pid = records.read_json(pid_path)["pid"]
                    if self.clock.usage(pid) != (0, 0):
                        raise RuntimeError(f"unreconciled worker PID {pid}; dispatch blocked")
                else:
                    # The parent may have disappeared between spawning and recording the PID.
                    raise RuntimeError(f"unknown worker identity in {directory.name}; dispatch blocked")
                records.write_json(directory / "exit.json", {"exit_status": None,
                                   "reason": "abrupt supervisor exit, OS status unavailable"})
                self.event("recovered_interruption", attempt=str(directory.relative_to(self.root)))
            if done.exists() and records.read_json(exit_path)["exit_status"] in (0, None):
                result = self.verify_result(directory)
                self.event("verified_completion", key=key, attempt=str(directory.relative_to(self.root)),
                           result_sha256=records.digest(done))
                return result
        if self.remaining() < CASE+reserve:
            raise TimeoutError(f"insufficient original time allowance for {key}")
        directory = case / f"attempt-{len(attempts)+1:03d}"
        command = (sys.executable, "-m", "sqsn.scaling_extension", key, directory,
                   self.state["manifest"])
        self.execute(directory, command, CASE)
        result = self.verify_result(directory)
        self.event("verified_completion", key=key, attempt=str(directory.relative_to(self.root)),
                   result_sha256=records.digest(directory / "result.json"))
        return result

    def verify_result(self, directory):
        result = records.read_json(directory / "result.json")
        if result["manifest"] != self.state["manifest"] or result["key"] != directory.parent.name:
            raise ValueError("result manifest or case key differs")
        for name, expected in result["artifacts"].items():
            if records.digest(directory / name) != expected:
                raise ValueError(f"invalid completed artifact {name}")
        return result

    def remaining(self):
        return (self.state["deadline_ns"]-self.clock.continuous())/1e9

    def run(self):
        state_path = self.root / "allocation.json"
        start = self.clock.sample()
        manifest_paths = sorted((*Path("sqsn").glob("*.py"), Path(__file__),
                                 Path("requirements.txt"), Path("reports/PHASE_03A_TIMINGS.jsonl"),
                                 Path("reports/PHASE_03A_REVIEW.md"), Path(sys.executable).resolve()))
        manifest_data = {str(path): records.digest(path) for path in manifest_paths}
        import hashlib
        manifest = hashlib.sha256(json.dumps(manifest_data, sort_keys=True).encode()).hexdigest()
        if state_path.exists():
            self.state = records.read_json(state_path)
            if (self.state["boot"] != self.clock.boot or self.state["host"] != socket.gethostname()
                    or self.state["manifest"] != manifest):
                raise RuntimeError("cannot establish same boot, host and inputs; original allocation closed")
            if (self.root / "closure.json").exists():
                raise RuntimeError("allocation already closed")
            if self.remaining() <= CLOSURE:
                raise TimeoutError("original allocation has expired or entered closure reserve")
            self.event("resume")
        else:
            self.state = {"start": start, "deadline_ns": start["continuous_ns"]+CAP*10**9,
                          "boot": self.clock.boot, "host": socket.gethostname(),
                          "platform": platform.platform(), "base_commit": BASE,
                          "manifest": manifest, "inputs": manifest_data,
                          "worker_threads": {key: os.environ.get(key) for key in THREADS}}
            records.write_json(state_path, self.state)
            self.event("allocation_start", **self.guard())
        state = "incomplete"
        reason = None
        try:
            self.run_case("preflight", CLOSURE+SUSTAIN)
            self.selftest()
            for key in JOBS[1:]:
                self.run_case(key, CLOSURE+SUSTAIN)
            self.sustain()
            state = "complete"
        except BaseException as err:
            reason = f"{type(err).__name__}: {err}"
        finally:
            if self.active and self.active.poll() is None:
                signal_group(self.active, signal.SIGKILL)
                status = self.active.wait(timeout=.5)
                self.event("emergency_kill", pid=self.active.pid, exit_status=status)
            self.close(state, reason)
        if reason:
            raise RuntimeError(reason)

    def selftest(self):
        test = self.root / "selftest"
        done = test / "attempt-002" / "exit.json"
        proof = test / "verified.json"
        if proof.exists():
            stored = records.read_json(proof)
            for name, checksum in stored.items():
                if records.digest(test / name) != checksum:
                    raise RuntimeError("watchdog self-test evidence changed")
            return
        if test.exists():
            raise RuntimeError("interrupted watchdog preflight requires review")
        test.mkdir()
        checkpoint = test / "payload.bin"
        script = ("from pathlib import Path; import sys, signal, time;"
                  "from sqsn.extension_records import checkpoint;"
                  "p=Path(sys.argv[1]); used=p.exists();"
                  "checkpoint(p,{'test':1},lambda f:f.write(b'first stage'));"
                  "signal.signal(signal.SIGTERM,signal.SIG_IGN);"
                  "time.sleep(0 if used else 60)")
        self.execute(test / "attempt-001", (sys.executable, "-c", script, checkpoint), 2.5, True)
        before = records.digest(checkpoint)
        self.execute(test / "attempt-002", (sys.executable, "-c", script, checkpoint), 5)
        if before != records.digest(checkpoint):
            raise RuntimeError("resumed checkpoint was not preserved")
        records.write_json(proof, {str(p.relative_to(test)): records.digest(p) for p in (
            checkpoint, checkpoint.with_suffix(".bin.json"), done, test / "attempt-001" / "exit.json")})
        self.event("watchdog_selftest_passed", checkpoint_sha256=before)

    def sustain(self):
        if self.remaining() < CLOSURE+SUSTAIN+10:
            raise TimeoutError("uninterrupted stage and closure do not fit in original allowance")
        # Any prior series remains evidence, but elapsed from before a restart never counts.
        stage = 1+sum(1 for line in self.log.read_text().splitlines()
                      if json.loads(line)["kind"] == "sustain_start")
        start = self.event("sustain_start", series=stage)
        sequence = 0
        active_seconds = 0.
        # Require 600 seconds of worker execution as well as continuous supervisor coverage.
        while active_seconds < SUSTAIN:
            key = f"{MIX[sequence % len(MIX)]}-s{stage:02d}-{sequence+1:04d}"
            result = self.run_case(key, CLOSURE)
            active_seconds += result["timing"]["worker_elapsed_s"]
            sequence += 1
        self.event("sustain_complete", series=stage, cases=sequence, worker_active_s=active_seconds,
                   elapsed_s=(self.clock.continuous()-start["continuous_ns"])/1e9)

    def close(self, state, reason):
        finished = sorted(str(p.relative_to(self.root)) for p in self.root.glob("cases/*/attempt-*/result.json"))
        sample = self.event("allocation_end", status=state, reason=reason, completed_result_paths=finished,
                            max_sampled_tree_rss_bytes=self.max_rss, max_sampled_disk_bytes=self.max_bytes,
                            min_sampled_free_bytes=self.min_free)
        elapsed = (sample["continuous_ns"]-self.state["start"]["continuous_ns"])/1e9
        records.write_json(self.root / "closure.json", {"status": state, "reason": reason, "end": sample,
                           "elapsed_s": elapsed, "within_cap": elapsed <= CAP})
        print(f"{state}: {elapsed:.3f}s inclusive ({len(finished)} checkpoints)", flush=True)


THREADS = ("OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OMP_NUM_THREADS",
           "MKL_NUM_THREADS", "BLIS_NUM_THREADS", "NUMEXPR_NUM_THREADS")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    if subprocess.check_output(("git", "rev-parse", "HEAD"), text=True).strip() != BASE:
        raise SystemExit("wrong source commit")
    for key in THREADS:
        os.environ[key] = "1"
    root = args.destination.resolve()
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        monitor = Watchdog(root, Clocks())
        for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(signum, lambda value, _: setattr(monitor, "stop_signal", value))
        monitor.run()


if __name__ == "__main__":
    main()
