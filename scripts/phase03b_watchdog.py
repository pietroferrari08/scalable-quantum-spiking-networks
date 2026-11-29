"""External wall, progress, resource and archive supervisor for Phase 03B."""

import argparse
from collections import defaultdict
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import socket
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.phase03a_watchdog import Clocks, THREADS, discontinuity, signal_group
from sqsn import extension_records as records

BASE = "f580d47e8c314c18abedbcfe3593835d543153da"
GIB = 2**30
PHASE_BUDGET_S = 9720-129.213
QA_RESERVE_S = 1200
FAMILY_CAP_S = 5400
STALL_S = 180
DISK_BASE = int(1.25*GIB)+682_754_048
WIDER = (256,512,1024)


def read_results(destination):
    return [records.read_json(p) for p in sorted(Path(destination).glob("*/completed.json"))]


def mark_result(directory, result):
    path = directory / "evidence.h5"
    if path.stat().st_size!=result["evidence"]["bytes"] or records.digest(path)!=result["evidence"]["sha256"]:
        raise ValueError("completed scientific evidence digest differs")


class Supervisor:
    def __init__(self, root, prior):
        self.clock = Clocks()
        self.root = root
        self.prior = prior
        self.budget = PHASE_BUDGET_S
        self.ledger = root / "events.jsonl"
        self.active = None
        self.stop_signal = None
        self.last_check = self.clock.sample()
        self.family_wall = defaultdict(float)
        self.previous_capacity = None

    def event(self, kind, **data):
        row = {"kind":kind, **self.clock.sample(), **data}
        records.append(self.ledger, row)
        return row

    def disk(self):
        return DISK_BASE+sum(p.stat().st_blocks*512 for p in self.root.rglob("*") if p.is_file())

    def resources(self, pid=None):
        ours, own_cpu = self.clock.usage(os.getpid())
        other, cpu = self.clock.usage(pid) if pid else (0,0)
        return {"supervisor_rss":ours,"worker_rss":other,"tree_rss":ours+other,
                "cpu_ns":own_cpu+cpu,"project_disk_bytes":self.disk(),
                "free_bytes":shutil.disk_usage(self.root).free}

    def guard(self, pid=None):
        now = self.clock.sample()
        disrupted = discontinuity(self.last_check,now,15)
        self.last_check = now
        if self.stop_signal:
            raise InterruptedError(f"supervisor signal {self.stop_signal}")
        if disrupted:
            raise InterruptedError("clock jumped or supervisor heartbeat went stale")
        space = self.resources(pid)
        if space["project_disk_bytes"]>6*GIB or space["free_bytes"]<12*GIB or space["tree_rss"]>=3*GIB:
            raise MemoryError("RSS or disk guard")
        if self.remaining()<3:
            raise TimeoutError("study run allowance elapsed")
        return space

    def remaining(self):
        return (self.state["execution_deadline_ns"]-self.clock.continuous())/1e9

    def work(self, path, argv, family=None, progress=False):
        path.mkdir(parents=True,exist_ok=False)
        self.guard()
        identity = str(path.relative_to(self.root))
        start = self.event("attempt",path=identity,command=list(map(str,argv)),family=family)
        records.write_json(path/"launch.json",start)
        status, reason = None, None
        with (path/"worker.log").open("wb") as output:
            proc = subprocess.Popen(argv,start_new_session=True,stdout=output,stderr=subprocess.STDOUT)
            self.active = proc
            records.write_json(path/"worker.json",{"pid":proc.pid,"boot":self.clock.boot})
            self.event("worker_start",path=identity,pid=proc.pid,**self.guard(proc.pid))
            last_change = self.clock.continuous()
            progress_number = None
            try:
                while True:
                    status = proc.wait(timeout=5)
                    break
            except subprocess.TimeoutExpired:
                try:
                    while proc.poll() is None:
                        now = self.clock.continuous()
                        space = self.guard(proc.pid)
                        if family and self.family_wall[family]+(now-start["continuous_ns"])/1e9>FAMILY_CAP_S:
                            raise TimeoutError(f"family limit reached: {family}")
                        progress_path = path/"progress.json"
                        p = records.read_json(progress_path) if progress_path.exists() else {}
                        n = p.get("counter")
                        if n!=progress_number:
                            progress_number, last_change = n, now
                        if now-last_change>STALL_S*1e9:
                            raise TimeoutError("worker progress stalled" if progress else "validation process stalled")
                        self.event("heartbeat",path=identity,progress=p,**space)
                        try:
                            proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            continue
                    status = proc.returncode
                except BaseException as exc:
                    reason = f"{type(exc).__name__}: {exc}"
                    self.event("terminate",path=identity,pid=proc.pid,reason=reason)
                    signal_group(proc,signal.SIGTERM)
                    try:
                        status = proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        signal_group(proc,signal.SIGKILL)
                        status = proc.wait(timeout=1)
            finally:
                output.flush()
                os.fsync(output.fileno())
            self.active = None
        elapsed = (self.clock.continuous()-start["continuous_ns"])/1e9
        ended = self.event("worker_end",path=identity,status=status,reason=reason,elapsed_s=elapsed,family=family)
        records.write_json(path/"exit.json",ended)
        if family:
            self.family_wall[family]+=elapsed
        self.guard()
        if status or reason:
            raise RuntimeError(reason or f"{identity} returned {status}")

    def existing_attempt(self, attempt):
        if not (attempt/"exit.json").exists():
            path = attempt/"worker.json"
            if not path.exists():
                raise RuntimeError(f"unknown worker for interrupted attempt {attempt}")
            pid = records.read_json(path)["pid"]
            if self.clock.usage(pid)!=(0,0):
                raise RuntimeError(f"still-active worker {pid}; recovery stopped")
            self.event("recovered_interruption",path=str(attempt.relative_to(self.root)),
                       reason="prior supervisor exit, OS status unknown")
            records.write_json(attempt/"exit.json",{"status":None,"reason":"abrupt supervisor exit"})
        return (attempt/"result.json").exists() and records.read_json(attempt/"exit.json")["status"] in (0,None)

    def cell(self,purpose,draw,width,family,mode):
        case = self.root/purpose/f"{draw}-{width}-{family}-{mode}"
        case.mkdir(parents=True,exist_ok=True)
        pointer = case/"completed.json"
        if pointer.exists():
            completed = records.read_json(pointer)
            mark_result(case/completed["attempt"],completed)
            return completed
        old = sorted(case.glob("attempt-*"))
        for attempt in old:
            if self.existing_attempt(attempt):
                data = records.read_json(attempt/"result.json")
                mark_result(attempt,data)
                break
        else:
            attempt = case/f"attempt-{len(old)+1:03d}"
            argv = (sys.executable,"-m","sqsn.population",attempt,purpose,draw,str(width),family,mode,self.state["source"])
            self.work(attempt,argv,family if purpose!="rehearsal" else None,progress=True)
            data = records.read_json(attempt/"result.json")
            mark_result(attempt,data)
        wanted = (draw,width,family,mode,purpose,self.state["source"])
        actual = tuple(data["identity"][name] for name in ("draw","width","family","mode","purpose","manifest"))
        if actual!=wanted:
            raise RuntimeError("resumed checkpoint identity differs")
        data["attempt"] = attempt.name
        records.write_json(pointer,data)
        self.event("verified_completion",case=str(case.relative_to(self.root)),
                   result_sha=records.digest(pointer),evidence_sha=data["evidence"]["sha256"])
        return data

    def call(self, key, snippet):
        case = self.root/"fixtures"/key
        case.mkdir(parents=True,exist_ok=True)
        checked = case/"verified.json"
        if checked.exists():
            return records.read_json(checked)
        attempts = sorted(case.glob("attempt-*"))
        for attempt in attempts:
            self.existing_attempt(attempt)
        path = case/f"attempt-{len(attempts)+1:03d}"
        self.work(path,(sys.executable,"-c",snippet))
        output = json.loads((path/"worker.log").read_text())
        records.write_json(checked,output)
        return output

    def initial(self):
        sample = self.clock.sample()
        selected = [*(Path("sqsn").glob("*.py")),Path(__file__),Path("MECHANISTIC_PROTOCOL.md"),
                    Path("requirements.txt"),*Path("tests").glob("test_*.py")]
        data = {str(path):records.digest(path) for path in sorted(selected)}
        source = sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
        prior_event = None
        if self.prior:
            closed = records.read_json(self.prior/"closure.json")
            previous = records.read_json(self.prior/"allocation.json")
            if closed["status"]!="incomplete" or (self.prior/"science").exists():
                raise ValueError("prior allocation must be closed with no development scores")
            self.budget -= closed["elapsed_s"]
            unchanged = {key:val for key,val in previous["inputs"].items()
                         if not key.endswith("phase03b_watchdog.py")}
            if any(data.get(key)!=value for key,value in unchanged.items()):
                raise ValueError("fixture source differs from closed allocation")
            fixture = self.prior/"fixtures/normal-core/attempt-001"
            output = json.loads((fixture/"worker.log").read_text())
            status = records.read_json(fixture/"exit.json")
            if status["status"]!=0 or sorted(output)!=["128","16","32","64"]:
                raise ValueError("prior independent normal fixture did not finish")
            case = self.root/"fixtures/normal-core"
            case.mkdir(parents=True,exist_ok=True)
            records.write_json(case/"verified.json",output)
            prior_event = {"directory":str(self.prior), "charge_s":closed["elapsed_s"],
                           "reason":closed["reason"],"fixture_sha":records.digest(fixture/"worker.log")}
        state = self.root/"allocation.json"
        if state.exists():
            self.state = records.read_json(state)
            if self.state["source"]!=source or self.state["boot"]!=self.clock.boot or self.state["host"]!=socket.gethostname():
                raise RuntimeError("resume requires the original boot, host and registered source")
            if (self.root/"closure.json").exists():
                raise RuntimeError("phase allocation already closed")
            for line in self.ledger.read_text().splitlines():
                event = json.loads(line)
                if event["kind"]=="worker_end" and event["family"]:
                    self.family_wall[event["family"]]+=event["elapsed_s"]
            self.event("resume")
        else:
            self.state = {"start":sample, "source":source,"inputs":data,"host":socket.gethostname(),
                          "boot":self.clock.boot,"platform":platform.platform(),"base":BASE,
                          "phase_budget_s":self.budget,"qa_reserve_s":QA_RESERVE_S,"prior":prior_event,
                          "execution_deadline_ns":sample["continuous_ns"]+round((self.budget-QA_RESERVE_S)*1e9),
                          "requested_threads":{key:os.environ[key] for key in THREADS}}
            records.write_json(state,self.state)
            self.event("allocation_start",**self.guard())
            if prior_event:
                self.event("prior_fixture_recovery",**prior_event)

    def run(self):
        self.initial()
        from sqsn.population import DRAWS, MODES, ROSTER, WIDTHS, make_split
        from sqsn import tasks, mechanistic, reservoir, scaling
        from sqsn.population_stats import expected,fixed_contrasts,matched,optional_checks
        import h5py
        import numpy as np
        import scipy
        self.event("environment",python=platform.python_version(),numpy=np.__version__,
                   scipy=scipy.__version__,h5py=h5py.__version__)
        reason = None
        status = "incomplete"
        try:
            self.call("normal-core","import json; from sqsn.scaling_pilot import path_check; "
                      "print(json.dumps({n:path_check(n) for n in (16,32,64,128)}))")
            self.call("independent-oracle","import io,json,unittest; "
                      "t=unittest.TextTestRunner(stream=io.StringIO()).run("
                      "unittest.TestLoader().discover('tests',pattern='test_scaling.py')); "
                      "assert t.wasSuccessful(); print(json.dumps({'tests':t.testsRun}))")
            self.cell("rehearsal","Q01",128,"C","closed")
            self.cell("rehearsal","Q01",128,"D","closed")
            self.call("audit-rehearsal","import json; from pathlib import Path; "
                      "from sqsn.population_stats import rehearsal; "
                      f"print(json.dumps(rehearsal(Path({str(self.root)!r}))))")
            registry_path = self.root/"registered_splits.json"
            registry = {}
            for draw in DRAWS:
                address, train, val, nested = make_split(draw,"science")
                registry[draw] = {"address":address,"fit":train.checksum,"validation":val.checksum,
                    "nested":tasks.digest(nested),"graphs": {
                        str(w):mechanistic.network_digest(reservoir.make_network("xor",address[0],draw,w,2))
                        for w in WIDTHS},"mask_sha":{str(w):{str(m):[tasks.digest(a) for a in masks]
                          for m,masks in scaling.nested_masks(w,(*address,w)).items()} for w in WIDTHS}}
            if registry_path.exists() and records.read_json(registry_path)!=json.loads(json.dumps(registry)):
                raise ValueError("pre-result registry differs on resume")
            records.write_json(registry_path,registry)
            self.event("registered_study",sha256=records.digest(registry_path))
            for draw in DRAWS:
                for width,family,mode in ROSTER:
                    row = self.cell("science",draw,width,family,mode)
                    fingerprints = registry[draw]
                    if (row["fit_split"]!=fingerprints["fit"] or row["validation_split"]!=fingerprints["validation"]
                            or row["nested_sha"]!=fingerprints["nested"] or
                            row["graph"]!=fingerprints["graphs"][str(width)]):
                        raise ValueError("result differs from preregistered study inputs")
                self.event("core_draw_complete",draw=draw)
                print(f"completed core {draw}",flush=True)
            data = read_results(self.root/"science")
            grid = matched([r for r in data if r["identity"]["width"]<=128],expected(None))
            decision = fixed_contrasts(grid)
            records.write_json(self.root/"core_decision.json",decision)
            previous = 128
            saturation, floors = 0,0
            for width in WIDER:
                if not any(s["pass"] for s in decision["lag1_p"].values()):
                    self.event("ladder_stop",width=width,reason="probability signal floor in both 128 arms")
                    break
                if saturation>=2 or floors>=2:
                    self.event("ladder_stop",width=width,reason="two successive paired saturation or floor checks")
                    break
                prior = self.previous_capacity if self.previous_capacity else self.prior_width_cost(grid)
                forecast = 2*prior*max(2., (width/previous)**2)
                if self.remaining() < forecast:
                    self.event("ladder_stop",width=width,reason="full representative rehearsal exceeds allowance",
                               remaining_s=self.remaining(),forecast_s=forecast)
                    break
                try:
                    self.call(f"normal-{width}","import json; from sqsn.scaling_pilot import path_check; "
                              f"print(json.dumps(path_check({width})))")
                    rows = [self.cell("bench","W01",width,f,m) for f,m in MODES]
                except (MemoryError,TimeoutError,RuntimeError) as exc:
                    self.event("ladder_stop",width=width,reason=f"feasibility stop: {exc}")
                    break
                self.previous_capacity = sum(row["timing"]["elapsed_s"] for row in rows)
                wall = self.previous_capacity
                storage = sum(row["evidence"]["bytes"] for row in rows)
                rss = max(row["timing"]["peak_rss_bytes"] for row in rows)
                time_need = 2*len(DRAWS)*(wall+.5*len(rows))
                disk_need = self.disk()+2*len(DRAWS)*storage
                by_family = {f:2*len(DRAWS)*sum(r["timing"]["elapsed_s"]+.5 for r in rows
                             if r["identity"]["family"]==f) for f,_ in MODES}
                admitted = (time_need<self.remaining() and rss<2.4*GIB and disk_need<6*GIB and
                            2*len(DRAWS)*storage<shutil.disk_usage(self.root).free-12*GIB and
                            all(self.family_wall[f]+v<FAMILY_CAP_S for f,v in by_family.items()))
                detail = {"width":width,"admitted":admitted,"measured_wall_s":wall,"measured_bytes":storage,
                          "worker_peak_rss_bytes":rss,"forecast_science_s":time_need,"forecast_project_bytes":disk_need,
                          "remaining_s":self.remaining(),"by_family_forecast_s":by_family}
                records.write_json(self.root/f"admission-{width}.json",detail)
                self.event("width_resource_gate",**detail)
                print(f"width {width} resource gate: {admitted}",flush=True)
                if not admitted:
                    break
                for draw in DRAWS:
                    for family,mode in MODES:
                        self.cell("science",draw,width,family,mode)
                data = read_results(self.root/"science")
                matched([r for r in data if r["identity"]["width"]==width],expected(width))
                judged = optional_checks(data,width,previous)
                records.write_json(self.root/f"exploratory-{width}.json",judged)
                self.event("complete_width",width=width,saturated=judged["saturated"],probability_floor=judged["both_signal_floor"])
                saturation = saturation+1 if judged["saturated"] else 0
                floors = floors+1 if judged["both_signal_floor"] else 0
                previous=width
            status = "complete"
        except BaseException as exc:
            reason = f"{type(exc).__name__}: {exc}"
        finally:
            if self.active and self.active.poll() is None:
                signal_group(self.active,signal.SIGKILL)
                self.event("emergency_kill",pid=self.active.pid,status=self.active.wait(timeout=1))
            end = self.event("allocation_end",status=status,reason=reason,time_left_s=self.remaining(),
                             phase_family_wall_s=dict(self.family_wall),**self.resources())
            elapsed = (end["continuous_ns"]-self.state["start"]["continuous_ns"])/1e9
            records.write_json(self.root/"closure.json",{"status":status,"reason":reason,"end":end,"elapsed_s":elapsed})
            print(f"{status}: {elapsed:.3f}s {reason or ''}",flush=True)
        if reason:
            raise RuntimeError(reason)

    @staticmethod
    def prior_width_cost(grid):
        return max(sum(x["timing"]["elapsed_s"] for (d,w,_,_), x in grid.items() if d==draw and w==128)
                   for draw in {key[0] for key in grid})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination",type=Path)
    p.add_argument("--closed-fixture-attempt",type=Path)
    a = p.parse_args()
    if subprocess.check_output(("git","rev-parse","HEAD"),text=True).strip()!=BASE:
        raise SystemExit("release source commit differs")
    for key in THREADS:
        os.environ[key]="1"
    destination = a.destination.resolve()
    destination.mkdir(parents=True,exist_ok=True)
    with (destination/".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        monitor = Supervisor(destination,a.closed_fixture_attempt.resolve() if a.closed_fixture_attempt else None)
        for s in (signal.SIGINT,signal.SIGTERM,signal.SIGHUP):
            signal.signal(s,lambda n,_:setattr(monitor,"stop_signal",n))
        monitor.run()


if __name__=="__main__":
    main()
