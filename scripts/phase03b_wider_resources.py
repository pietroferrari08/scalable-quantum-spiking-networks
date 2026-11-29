"""Continue the registered, dummy-label resource ladder after the science gate closes."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.phase03a_watchdog import THREADS, signal_group
from scripts.phase03b_watchdog import FAMILY_CAP_S, GIB, WIDER, Supervisor, read_results
from sqsn import extension_records as records
from sqsn.population import DRAWS, MODES
from sqsn.population_stats import expected, matched


def continue_resources(root):
    supervisor = Supervisor(root,None)
    supervisor.state = records.read_json(root/"allocation.json")
    core = records.read_json(root/"closure.json")
    gate = records.read_json(root/"core_decision.json")
    if core["status"]!="complete" or any(x["pass"] for x in gate["lag1_p"].values()):
        raise ValueError("this continuation requires a completed core and a stopped wider science gate")
    if (root/"resource_closure.json").exists():
        raise ValueError("resource continuation already closed")
    if (supervisor.clock.boot!=supervisor.state["boot"] or socket.gethostname()!=supervisor.state["host"]
            or any(records.digest(Path(k))!=v for k,v in supervisor.state["inputs"].items())):
        raise ValueError("registered source, host or boot changed")
    for name in (signal.SIGINT,signal.SIGTERM,signal.SIGHUP):
        signal.signal(name,lambda n,_:setattr(supervisor,"stop_signal",n))
    events=[json.loads(s) for s in supervisor.ledger.read_text().splitlines()]
    for event in events:
        if event["kind"]=="worker_end" and event["family"]:
            supervisor.family_wall[event["family"]]+=event["elapsed_s"]
    rows=read_results(root/"science")
    grid=matched(rows,expected(None))
    previous=128
    previous_wall=Supervisor.prior_width_cost(grid)
    started=supervisor.event("resource_continuation_start",scope="dummy-fit resource evidence",gate="science remains closed",
            source_sha256=records.digest(Path(__file__)),remaining_s=supervisor.remaining(),**supervisor.guard())
    reason=None
    status="complete"
    try:
        for width in WIDER:
            screen=2*previous_wall*max(2.,(width/previous)**2)
            if supervisor.remaining()<screen:
                supervisor.event("resource_ladder_stop",width=width,reason="representative rehearsal exceeds remaining allowance",
                                 forecast_s=screen,remaining_s=supervisor.remaining())
                break
            supervisor.call(f"normal-{width}","import json; from sqsn.scaling_pilot import path_check; "
                            f"print(json.dumps(path_check({width})))")
            cases=[supervisor.cell("bench","W01",width,f,m) for f,m in MODES]
            wall=sum(x["timing"]["elapsed_s"] for x in cases)
            storage=sum(x["evidence"]["bytes"] for x in cases)
            peak=max(x["timing"]["peak_rss_bytes"] for x in cases)
            projected_wall=2*len(DRAWS)*(wall+.5*len(cases))
            projected_storage=supervisor.disk()+2*len(DRAWS)*storage
            by_family={f:2*len(DRAWS)*sum(x["timing"]["elapsed_s"]+.5 for x in cases
                       if x["identity"]["family"]==f) for f,_ in MODES}
            checks={"time":projected_wall<supervisor.remaining(),"rss":peak<2.4*GIB,
                    "allocated_disk":projected_storage<6*GIB,
                    "free_disk":2*len(DRAWS)*storage<shutil.disk_usage(root).free-12*GIB,
                    "family":all(supervisor.family_wall[f]+v<FAMILY_CAP_S for f,v in by_family.items())}
            detail={"width":width,"admitted":all(checks.values()),"measured_wall_s":wall,"measured_bytes":storage,
                    "worker_peak_rss_bytes":peak,"forecast_science_s":projected_wall,
                    "forecast_project_bytes":projected_storage,"remaining_s":supervisor.remaining(),
                    "by_family_forecast_s":by_family,"resource_checks":checks,"science_authorized_by_gate":False}
            records.write_json(root/f"admission-{width}.json",detail)
            supervisor.event("width_resource_gate",**detail)
            print(f"width {width} resource screen {detail['admitted']}, scientific gate remains closed",flush=True)
            if not detail["admitted"]:
                supervisor.event("resource_ladder_stop",width=width,
                                 reason="complete matched six-draw resource forecast exceeds a registered limit")
                break
            previous,previous_wall=width,wall
    except BaseException as err:
        status,reason="incomplete",f"{type(err).__name__}: {err}"
    finally:
        if supervisor.active and supervisor.active.poll() is None:
            signal_group(supervisor.active,signal.SIGKILL)
            supervisor.event("emergency_kill",pid=supervisor.active.pid,status=supervisor.active.wait(timeout=1))
        end=supervisor.event("resource_continuation_end",status=status,reason=reason,
                             phase_family_wall_s=dict(supervisor.family_wall),
                             remaining_s=supervisor.remaining(),**supervisor.resources())
        total=(end["continuous_ns"]-supervisor.state["start"]["continuous_ns"])/1e9
        records.write_json(root/"resource_closure.json",{"status":status,"reason":reason,"end":end,
                        "elapsed_s":total,"continuation_execution_s":(end["continuous_ns"]-started["continuous_ns"])/1e9,
                        "core_closure":core,"source_sha256":records.digest(Path(__file__))})
        print(f"{status} resources at {total:.3f}s cumulative: {reason or ''}",flush=True)
    if reason:
        raise RuntimeError(reason)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    args=parser.parse_args()
    for key in THREADS:
        os.environ[key]="1"
    root=args.root.resolve()
    with (root/".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        continue_resources(root)


if __name__=="__main__":
    main()
