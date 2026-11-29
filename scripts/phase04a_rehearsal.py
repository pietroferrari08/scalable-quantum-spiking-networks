"""Guarded, resumable, full-size rehearsal of the independent replication."""

import argparse
from collections import Counter
import fcntl
import json
import os
from pathlib import Path
import platform
import signal
import socket
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.phase03a_watchdog import THREADS, signal_group
from scripts.phase03b_watchdog import GIB, Supervisor
from sqsn import confirmatory as con, extension_records as io

BASELINE_DISK = 3656290304 + 64*2**20
DEVELOPMENT_ALLOWANCE = 8448.533
RESERVE_FOR_AUDIT = 600
TRACKED = ("sqsn/confirmatory.py","scripts/phase04a_rehearsal.py","MECHANISTIC_PROTOCOL.md","requirements.txt")


class Rehearsal(Supervisor):
    def disk(self):
        return BASELINE_DISK+sum(p.stat().st_blocks*512 for p in self.root.rglob("*") if p.is_file())

    def open(self):
        import h5py
        import numpy as np
        import scipy
        paths = sorted(set(TRACKED)|{str(p) for p in Path("sqsn").glob("*.py")}
                       |{"scripts/phase03a_watchdog.py","scripts/phase03b_watchdog.py"})
        inputs={str(p):con.sha(p) for p in paths}
        environment={"os":platform.platform(),"processor":platform.machine(),
                     "python":platform.python_version(),"python_binary_sha256":con.sha(Path(sys.executable).resolve()),
                     "numpy":np.__version__,"scipy":scipy.__version__,"h5py":h5py.__version__,
                     "hdf5":h5py.version.hdf5_version,"numeric_runtime":{"numpy_build":np.show_config(mode="dicts"),
                                                                            "scipy_build":scipy.show_config(mode="dicts")},
                     "thread_requests":{key:os.environ[key] for key in THREADS}}
        env_for_hash=json.loads(json.dumps(environment))
        fingerprint=con.canonical({"inputs":inputs,"environment":env_for_hash,"scope":con.MOCK})
        launch=self.root/"allocation.json"
        if launch.exists():
            self.state=io.read_json(launch)
            con.require(self.state["fingerprint"]==fingerprint and self.state["boot"]==self.clock.boot
                        and self.state["host"]==socket.gethostname(),"source, runtime, boot or host changed on resume")
            con.require(not (self.root/"closure.json").exists(),"rehearsal already closed")
            self.event("supervisor_resume")
        else:
            start=self.clock.sample()
            self.state={"start":start,"fingerprint":fingerprint,"boot":self.clock.boot,"host":socket.gethostname(),
                        "environment":env_for_hash,"inputs":inputs,
                        "baseline_disk_bytes":BASELINE_DISK,
                        "development_allowance_s":DEVELOPMENT_ALLOWANCE,
                        "execution_deadline_ns":start["continuous_ns"]+round(
                            (DEVELOPMENT_ALLOWANCE-RESERVE_FOR_AUDIT)*1e9)}
            io.write_json(launch,self.state)
            self.event("allocation_start",**self.guard())
        registry=con.make_registry()
        target=self.root/"registry.json"
        if target.exists():
            con.require(con.canonical(io.read_json(target))==con.canonical(registry),"registration changed")
        else:
            io.write_json(target,registry)
            self.event("mock_registered",registry_sha256=con.sha(target),draws=len(registry),cells=544)
        return registry

    def run(self):
        registry=self.open()
        fingerprint=self.state["fingerprint"]
        reason=None
        status="incomplete"
        try:
            for draw in con.DRAWS:
                # A stopped supervisor may leave a completed case or partial scratch payload.
                # The worker verifies each complete case and only reruns the incomplete case.
                batch=self.root/f"worker-{draw}"
                batch.mkdir(exist_ok=True)
                for prior in sorted(batch.glob("attempt-*")):
                    self.existing_attempt(prior)
                # Reuse the old worker's batch identifier only after ruling out an active PID.
                pointer=batch/"completed.json"
                if not pointer.exists():
                    attempt=batch/f"attempt-{len(list(batch.glob('attempt-*')))+1:03d}"
                    # The worker reports progress into the supervisor-owned attempt directory.
                    self.work(attempt,(sys.executable,"-m","sqsn.confirmatory",attempt,draw,fingerprint),progress=True)
                cases=[io.read_json(item) for item in sorted((self.root/"cells"/draw).glob("*/result.json"))]
                con.require(len(cases)==34,"an incomplete draw cannot close")
                keys=set()
                for row in cases:
                    con.validate_cell(row,registry,fingerprint)
                    k=con.cell_key(row)
                    con.require(k not in keys,"duplicate draw checkpoint")
                    keys.add(k)
                durable=sum(row["compressed_bytes"] for row in cases)
                if not pointer.exists():
                    io.write_json(pointer,{"cells":len(cases),"archive_bytes":durable})
                    self.event("draw_completed",draw=draw,cells=len(cases),
                               archive_bytes=durable,**self.guard())
                    print(f"Completed disposable draw {draw} with {len(cases)} cells",flush=True)
                if draw==con.DRAWS[0]:
                    temp=max(row["evidence"]["bytes"]+row["compressed_bytes"] for row in cases)
                    first_estimate=BASELINE_DISK+2*16*(durable+sum(
                        p.stat().st_size for p in (self.root/"cells"/draw).glob("*/result.json")))+2*temp+64*2**20
                    con.require(first_estimate<6*GIB,"first-draw same-schema retained storage exceeds cap")
            rows=[io.read_json(p) for p in sorted((self.root/"cells").glob("*/*/result.json"))]
            timings=Counter()
            for row in rows:
                timings[row["identity"]["family"]]+=row["stage_wall_s"]
            con.require(all(t<5400 for t in timings.values()),"family allowance exceeded")
            analysis=con.infer(rows,registry,fingerprint)
            io.write_json(self.root/"analysis.json",analysis)
            status="complete"
        except BaseException as err:
            reason=f"{type(err).__name__}: {err}"
        finally:
            if self.active and self.active.poll() is None:
                signal_group(self.active,signal.SIGKILL)
                self.event("emergency_kill",pid=self.active.pid,status=self.active.wait(timeout=1))
            ending=self.event("allocation_end",status=status,reason=reason,**self.resources())
            elapsed=(ending["continuous_ns"]-self.state["start"]["continuous_ns"])/1e9
            io.write_json(self.root/"closure.json",{"status":status,"reason":reason,"wall_s":elapsed,"end":ending})
            print(f"Phase 04A {status} after {elapsed:.3f} s" + (f": {reason}" if reason else ""),flush=True)
        if reason:
            raise RuntimeError(reason)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    args=parser.parse_args()
    root=args.root.resolve()
    con.require(root.parent==Path(".phase04a").resolve() and root.name.startswith("rehearsal"),
                "rehearsal output must use a dedicated project-relative directory")
    for name in THREADS:
        os.environ[name]="1"
    root.mkdir(parents=True,exist_ok=True)
    with (root/".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        monitor=Rehearsal(root,None)
        for name in (signal.SIGINT,signal.SIGTERM,signal.SIGHUP):
            signal.signal(name,lambda n,_:setattr(monitor,"stop_signal",n))
        monitor.run()


if __name__=="__main__":
    main()
