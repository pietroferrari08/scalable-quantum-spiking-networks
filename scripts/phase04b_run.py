"""Freeze, custodian handoff and guarded execution for Phase 04B."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import h5py
import numpy as np
import scipy

from scripts.phase03a_watchdog import THREADS, signal_group
from scripts.phase03b_watchdog import GIB, Supervisor
from scripts.phase04a_audit import verify_source
from scripts.phase04a_gate import release_admission
from sqsn import confirmatory as con, extension_records as io, mechanistic, population as pop, reservoir, scaling, tasks

BASE = "5a66c5e8d1b6f9363d24de241d08221cc172579b"
PURPOSE = "phase04b-independent-v1"
ROOT = Path(".phase04b")
RELEASE = ROOT / "release"
PROTECTED = ROOT / "protected"
RUN = ROOT / "run-01"
CANDIDATE = Path("reports/PHASE_04A_CANDIDATE.json")
FROZEN_PROTOCOL = Path("reports/PHASE_04B_FROZEN_PROTOCOL.md")
FAMILY_CAP = 5400
PHASE_CAP = 6*3600
DISK_MARGIN = 64*2**20


def head():
    return subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()


def environment():
    return {"os":platform.platform(),"processor":platform.machine(),"python":platform.python_version(),
            "python_binary_sha256":con.sha(Path(sys.executable).resolve()),
            "numpy":np.__version__,"scipy":scipy.__version__,"h5py":h5py.__version__,
            "hdf5":h5py.version.hdf5_version,
            "numeric_runtime":{"numpy_build":np.show_config(mode="dicts"),"scipy_build":scipy.show_config(mode="dicts")},
            "thread_requests":{k:os.environ[k] for k in THREADS}}


def frozen_write(path, payload):
    con.require(not path.exists(),f"refusing to replace immutable record {path}")
    io.write_json(path,payload)
    path.chmod(0o400)


def width_registration(address,draw,width):
    masks=scaling.nested_masks(width,(*address,width))
    return {"graph":mechanistic.network_digest(reservoir.make_network("xor","/".join(address[:-1]),draw,width,2)),
            "masks":{f"{m}-{i}":tasks.digest(unit) for m,items in masks.items() for i,unit in enumerate(items)},
            "rng":{p:{tag:reservoir.seed(*address,width,p,tag) for tag in ("history","extra")}
                   for p in ("fit","validation","repetitions")},
            "axis":reservoir.seed(*address,width,"axis"),"projection":reservoir.seed(*address,width,"rademacher")}


def make_plan(nonce):
    con.require(re.fullmatch("[0-9a-f]{32}",nonce) is not None,"invalid namespace nonce")
    result={}
    for draw in con.DRAWS:
        address=(PURPOSE,nonce,draw)
        result[draw]={"address":list(address),"episode_seeds":{
            p:reservoir.seed("xor","independent",p,"/".join(address),"episodes") for p in ("fit","validation")},
            "widths":{str(w):width_registration(address,draw,w) for w in pop.WIDTHS}}
    return result


def verify_separation(plan):
    con.require(tuple(sorted(plan))==con.DRAWS,"independent draw roster changed")
    mocked=con.make_registry()
    dev=io.read_json("reports/PHASE_03B_PROVENANCE.json")["registered_splits"]
    old_graphs={unit["graph"] for m in mocked.values() for unit in m["widths"].values()}
    old_graphs.update(graph for m in dev.values() for graph in m["graphs"].values())
    old_coins={seed for m in mocked.values() for w in m["widths"].values()
               for tags in w["rng"].values() for seed in tags.values()}
    for draw in dev:
        for w in pop.WIDTHS:
            old_coins.update(reservoir.seed(pop.PHASE,draw,w,p,tag) for p in ("fit","validation","repetitions")
                             for tag in ("history","extra"))
    graphs=[w["graph"] for r in plan.values() for w in r["widths"].values()]
    all_seeds=[seed for r in plan.values() for seed in r["episode_seeds"].values()]
    all_seeds.extend(seed for r in plan.values() for w in r["widths"].values()
                     for tags in w["rng"].values() for seed in tags.values())
    con.require(len(set(graphs))==64 and not set(graphs)&old_graphs,"graph overlap with prior cohorts")
    con.require(len(set(all_seeds))==len(all_seeds) and not set(all_seeds)&old_coins,"seed overlap with prior cohorts")


def freeze():
    ready=io.read_json(ROOT/"readiness-verified.json")
    candidate=io.read_json(CANDIDATE)
    con.require(ready["candidate_sha256"]==con.sha(CANDIDATE)
                and ready["raw_and_packed_archive_digests_verified"]==544
                and ready["phase03b_findings_closed_for_readiness"]==3,"readiness no longer verified")
    con.require(subprocess.run(["git","merge-base","--is-ancestor",BASE,head()]).returncode==0,
                "freeze must descend from authorized readiness revision")
    con.require(not subprocess.check_output(["git","status","--porcelain"],text=True).strip(),"freeze requires the committed production source")
    RELEASE.mkdir(mode=0o700,parents=True,exist_ok=True)
    con.require(not (RELEASE/"freeze.json").exists(),"production freeze is already immutable")
    plan=make_plan(secrets.token_hex(16))
    verify_separation(plan)
    paths=set(candidate["source_files"])|{str(FROZEN_PROTOCOL),"scripts/phase04b_run.py","scripts/phase04b_analysis.py",
                                         "tests/test_phase04b.py"}
    record={"kind":"Phase 04B immutable production freeze","issued_utc":io.utc(),"source_revision":head(),
            "readiness":ready,"protocol_sha256":con.sha(FROZEN_PROTOCOL),"design":candidate["design"],
            "resource":candidate["resource"],"configuration":{f:list(params) for f,params in pop.GAIN.items()
                             if f in (*pop.FAMILIES,"reset")},
            "source_files":{p:con.sha(p) for p in sorted(paths)},"environment":environment(),
            "seed_policy":{"cohort":"independent","nonce_policy":"one OS entropy 128-bit namespace before custody",
                           "fit_score_streams":"distinct partition and draw coordinates",
                           "graph_pairing":"distinct draw and width, shared across arms",
                           "coins":"distinct for fit, validation and repeats, shared within matched case",
                           "bootstrap":con.BOOTSTRAP},
            "prospective_registration":plan}
    con.require(con.canonical(record["environment"])==con.canonical(candidate["environment"]),"runtime differs from readiness")
    frozen_write(RELEASE/"freeze.json",record)
    approval={"decision":"authorize independent evaluation","authority":"human supervisor",
              "recorded_by":"Codex from the explicit 28 November 2026 Phase 04B user release",
              "scope":"unchanged 16-draw, 544-cell independent synthetic confirmation only",
              "issued_utc":io.utc(),"candidate_sha256":con.sha(CANDIDATE),"frozen_source_revision":head(),
              "freeze_sha256":con.sha(RELEASE/"freeze.json"),"independent_registration_sha256":con.canonical(plan),
              "independent_custodian":"Phase 04B synthetic input custodian",
              "controlled_access_root":str(PROTECTED)}
    frozen_write(RELEASE/"authorization.json",approval)
    print(con.sha(RELEASE/"authorization.json"))


def admitted(approval_sha, *, audit=False):
    release=release_admission(CANDIDATE,approval_sha,RELEASE/"authorization.json")
    frozen=io.read_json(RELEASE/"freeze.json")
    revision=frozen["source_revision"]
    committed=(head()==revision or (audit and subprocess.run(
        ["git","merge-base","--is-ancestor",revision,head()]).returncode==0))
    con.require(release["freeze_sha256"]==con.sha(RELEASE/"freeze.json") and
                release["frozen_source_revision"]==revision and committed and
                release["independent_registration_sha256"]==con.canonical(frozen["prospective_registration"]) and
                release["controlled_access_root"]==str(PROTECTED),"freeze, roster or release binding changed")
    verify_source(frozen["source_files"],Path("."))
    require_environment(frozen)
    return frozen


def require_environment(frozen):
    con.require(con.canonical(environment())==con.canonical(frozen["environment"]),"runtime differs from freeze")


def bound_split(r):
    """Materialize only a registered independent split after its release is admitted."""
    address=tuple(r["address"])
    con.require(address[0]==PURPOSE and len(address)==3,"non-independent address")
    def episodes(partition):
        key=reservoir.seed("xor","independent",partition,"/".join(address),"episodes")
        con.require(key==r["episode_seeds"][partition],"episode seed differs from freeze")
        rng=reservoir.rng("xor","independent",partition,"/".join(address),"episodes")
        bits=rng.integers(0,2,(con.N,tasks.BINS),dtype=np.uint8)
        balanced=rng.permutation(np.repeat(np.arange(4),con.N//4))
        bits[:,19],bits[:,15]=balanced//2,balanced%2
        con.require(np.array_equal(np.bincount(2*bits[:,19]+bits[:,15],minlength=4),
                                  np.full(4,con.N//4)),"incorrect XOR operand strata")
        return tasks.Episodes(np.arange(con.N,dtype=np.uint32),bits)
    return address,episodes("fit"),episodes("validation"),np.arange(con.N)


def registered_case(r):
    address,fit,score,nested=bound_split(r)
    replay={}
    for target in pop.TARGETS:
        rows,donors,alt,placebo=mechanistic.swaps(score.bits,target)
        replay[target]={"n":len(rows),"roster_hash":tasks.digest(score.ids[rows],donors),
                        "target":tasks.digest(score.ids[rows],alt),"placebo":tasks.digest(score.ids[rows],placebo)}
    return {"fit":fit.checksum,"score":score.checksum,"nested":tasks.digest(nested),
            "replay":replay,"address":list(address),"widths":r["widths"]}


def custody(approval_sha):
    frozen=admitted(approval_sha)
    con.require(not PROTECTED.exists(),"custody has already been activated")
    PROTECTED.mkdir(mode=0o700)
    plan=frozen["prospective_registration"]
    verify_separation(plan)
    registered={draw:registered_case(r) for draw,r in plan.items()}
    splits={r[name] for r in registered.values() for name in ("fit","score")}
    earlier=list(con.make_registry().values())
    development=io.read_json("reports/PHASE_03B_PROVENANCE.json")["registered_splits"]
    known={m[k] for m in earlier for k in ("fit","score")}
    known.update(m[k] for m in development.values() for k in ("fit","validation"))
    con.require(len(splits)==32 and not splits.intersection(known),
                "independent split overlap")
    frozen_write(PROTECTED/"registry.json",registered)
    record={"state":"registered before execution","issued_utc":io.utc(),"draws":16,"cells":544,
            "freeze_sha256":con.sha(RELEASE/"freeze.json"),"authorization_sha256":approval_sha,
            "registry_sha256":con.sha(PROTECTED/"registry.json"),"unique_split_hashes":len(splits),
            "no_development_or_rehearsal_overlap":True,"score_data_exported":False}
    frozen_write(PROTECTED/"custody.json",record)
    print(con.sha(PROTECTED/"custody.json"))


def protected_registration(approval_sha,custody_sha,check_environment=True, *, audit=False):
    if check_environment:
        frozen=admitted(approval_sha,audit=audit)
    else:
        # The single supervisor verified all source and runtime hashes before spawning workers.
        frozen=io.read_json(RELEASE/"freeze.json")
        release=release_admission(CANDIDATE,approval_sha,RELEASE/"authorization.json")
        con.require(release["freeze_sha256"]==con.sha(RELEASE/"freeze.json"),"worker freeze differs")
    con.require(con.sha(PROTECTED/"custody.json")==custody_sha,"custody fingerprint differs")
    handoff=io.read_json(PROTECTED/"custody.json")
    registry=PROTECTED/"registry.json"
    con.require(handoff["registry_sha256"]==con.sha(registry) and handoff["authorization_sha256"]==approval_sha
                and handoff["freeze_sha256"]==con.sha(RELEASE/"freeze.json"),"custody registration differs")
    records=io.read_json(registry)
    con.require(set(records)==set(con.DRAWS) and all(r["address"]==frozen["prospective_registration"][d]["address"]
                for d,r in records.items()),"protected draw roster differs")
    return frozen,records,handoff


def worker(args):
    draw,w,f,m=args.draw,args.width,args.family,args.mode
    attempt=args.attempt.resolve()
    directory=RUN.resolve()/"cells"/draw/f"{w}-{f}-{m}"
    con.require(draw in con.DRAWS and (w,f,m) in pop.ROSTER and attempt.parent==directory
                and re.fullmatch(r"attempt-[0-9]+",attempt.name),"unregistered worker path")
    stage=attempt/"worker.json"
    start=time.monotonic()
    while not stage.is_file() and time.monotonic()-start<2:
        time.sleep(.01)
    con.require(stage.is_file() and io.read_json(stage)["pid"]==os.getpid(),"worker has no supervisor dispatch record")
    with (RUN/".lock").open("rb") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            raise ValueError("worker requires an active locked supervisor")
    frozen,register,_=protected_registration(args.approval,args.custody,check_environment=False)
    fingerprint=con.canonical({"freeze":con.sha(RELEASE/"freeze.json"),"custody":args.custody})
    split=bound_split(frozen["prospective_registration"][draw])
    con.require((split[1].checksum,split[2].checksum)==(register[draw]["fit"],register[draw]["score"]),
                "worker split checksum differs")
    con.archive_case(directory,draw,w,f,m,fingerprint,register,attempt,purpose=PURPOSE,split=split)


class Production(Supervisor):
    def disk(self):
        return self.baseline+sum(p.stat().st_blocks*512 for p in ROOT.rglob("*") if p.is_file())

    def run(self,approval_sha,custody_sha):
        frozen,register,handoff=protected_registration(approval_sha,custody_sha)
        fingerprint=con.canonical({"freeze":con.sha(RELEASE/"freeze.json"),"custody":custody_sha})
        ready=io.read_json("reports/PHASE_04A_REHEARSAL.json")["resource"]
        self.baseline=ready["rehearsal_actual_disk_bound_bytes"]+DISK_MARGIN
        forecast=ready["project_peak_with_independent_forecast_bytes"]+DISK_MARGIN
        con.require(forecast<6*GIB and shutil.disk_usage(".").free-(forecast-self.baseline)>=12*GIB,
                    "archive-inclusive forecasts exceed existing disk guards")
        allocation=self.root/"allocation.json"
        closure=self.root/"closure.json"
        con.require(not closure.exists() or io.read_json(closure)["status"]=="interrupted","run already closed")
        if allocation.exists():
            self.state=io.read_json(allocation)
            con.require(self.state["fingerprint"]==fingerprint and self.state["boot"]==self.clock.boot
                        and self.state["host"]==socket.gethostname(),"recovery must match the authorized boot and freeze")
            self.event("supervisor_resume",**self.guard())
            for line in self.ledger.read_text().splitlines():
                event=json.loads(line)
                if event["kind"]=="worker_end" and event["family"]:
                    self.family_wall[event["family"]]+=event["elapsed_s"]
        else:
            start=self.clock.sample()
            self.state={"start":start,"fingerprint":fingerprint,"source_revision":frozen["source_revision"],
                        "custody_sha256":custody_sha,"authorization_sha256":approval_sha,
                        "registry_sha256":handoff["registry_sha256"],"boot":self.clock.boot,"host":socket.gethostname(),
                        "phase_actual_ceiling_s":PHASE_CAP,"archive_inclusive_forecast_bytes":forecast,
                        "execution_deadline_ns":start["continuous_ns"]+PHASE_CAP*10**9}
            frozen_write(allocation,self.state)
            self.event("allocation_start",**self.guard())
        status,reason="interrupted",None
        try:
            for draw in con.DRAWS:
                for width,family,mode in pop.ROSTER:
                    path=self.root/"cells"/draw/f"{width}-{family}-{mode}"
                    path.mkdir(parents=True,exist_ok=True)
                    old=sorted(path.glob("attempt-*"))
                    for attempt in old:
                        if not (attempt/"exit.json").exists():
                            self.existing_attempt(attempt)
                            launched=io.read_json(attempt/"launch.json")
                            # Conservative charge for an attempt whose terminal OS status is unknown.
                            self.family_wall[family]+=(self.clock.continuous()-launched["continuous_ns"])/1e9
                    marker=path/"result.json"
                    if marker.exists():
                        verify_one(path,register,fingerprint)
                        continue
                    con.require(self.family_wall[family]<FAMILY_CAP,f"family allowance exceeded for {family}")
                    attempt=path/f"attempt-{len(old)+1:03d}"
                    argv=(sys.executable,"scripts/phase04b_run.py","worker",approval_sha,custody_sha,draw,
                          str(width),family,mode,attempt)
                    self.work(attempt,argv,family=family,progress=True)
                    con.require(self.family_wall[family]<FAMILY_CAP,f"family allowance exceeded for {family}")
                    verify_one(path,register,fingerprint)
                    self.event("case_verified",draw=draw,width=width,family=family,mode=mode,
                               record_sha256=con.sha(marker))
                self.event("draw_verified",draw=draw,**self.guard())
                print(f"Verified independent draw {draw} with all 34 cells",flush=True)
            status="complete"
        except (InterruptedError,KeyboardInterrupt,subprocess.TimeoutExpired) as error:
            reason=f"{type(error).__name__}: {error}"
            raise
        except BaseException as error:
            reason=f"{type(error).__name__}: {error}"
            if not self.stop_signal:
                status="failed"
            raise
        finally:
            if self.active and self.active.poll() is None:
                signal_group(self.active,signal.SIGKILL)
                self.event("emergency_kill",pid=self.active.pid,status=self.active.wait(timeout=1))
            end=self.event("allocation_end",status=status,reason=reason,**self.resources())
            io.write_json(closure,{"status":status,"reason":reason,"end":end,
                                  "wall_s":(end["continuous_ns"]-self.state["start"]["continuous_ns"])/1e9,
                                  "family_worker_wall_s":dict(self.family_wall)})


def verify_one(path,register,fingerprint):
    record=io.read_json(path/"result.json")
    con.validate_cell(record,register,fingerprint,PURPOSE)
    draw,width,family,mode=con.cell_key(record)
    con.require(path.parent.name==draw and path.name==f"{width}-{family}-{mode}","case path differs from key")
    blob=path/"evidence.h5.gz"
    con.require(blob.stat().st_size==record["compressed_bytes"] and con.sha(blob)==record["compressed_sha256"],
                "completed case archive differs")
    return record


def main():
    for name in THREADS:
        os.environ[name]="1"
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("freeze")
    for name in ("custody","run","worker"):
        cmd=sub.add_parser(name)
        cmd.add_argument("approval")
        if name in ("run","worker"):
            cmd.add_argument("custody")
        if name=="worker":
            cmd.add_argument("draw")
            cmd.add_argument("width",type=int)
            cmd.add_argument("family")
            cmd.add_argument("mode")
            cmd.add_argument("attempt",type=Path)
    args=parser.parse_args()
    if args.action=="freeze":
        freeze()
    elif args.action=="custody":
        custody(args.approval)
    elif args.action=="worker":
        worker(args)
    else:
        RUN.mkdir(mode=0o700,exist_ok=True)
        with (RUN/".lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            monitor=Production(RUN.resolve(),None)
            for name in (signal.SIGINT,signal.SIGTERM,signal.SIGHUP):
                signal.signal(name,lambda n,_:setattr(monitor,"stop_signal",n))
            monitor.run(args.approval,args.custody)


if __name__=="__main__":
    main()
