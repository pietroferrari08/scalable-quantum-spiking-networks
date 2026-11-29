"""Validate the complete disposable rehearsal and produce the gate package."""

import argparse
from collections import defaultdict
from copy import deepcopy
import csv
from hashlib import sha256
import gzip
import io
import json
from pathlib import Path
import shutil
import sys
import time

import h5py
import numpy as np
from scipy.stats import t

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.phase03b_figures import Chart
from sqsn import confirmatory as con, extension_records as records, population as pop

GIB=2**30


def read(path):
    return records.read_json(path)


def verify_source(source, root):
    for name,digest in source.items():
        path=Path(name)
        con.require(not path.is_absolute() and ".." not in path.parts and con.sha(root/path)==digest,
                    f"source manifest check failed for {name}")


def archive_roundtrip(path, row, check_fits=False):
    con.require(path.stat().st_size==row["compressed_bytes"] and con.sha(path)==row["compressed_sha256"],
                f"compressed archive mismatch for {path.name}")
    # Decompress at most one cell for custody checks and sample-based fitted predictions.
    with gzip.open(path,"rb") as package:
        payload=package.read()
    con.require(len(payload)==row["evidence"]["bytes"] and sha256(payload).hexdigest()==row["evidence"]["sha256"],
                "restore did not reproduce complete HDF5 bytes")
    fitted=0
    components={}
    with h5py.File(io.BytesIO(payload),"r") as h5:
        con.require(json.loads(h5.attrs["identity"])==row["identity"] and h5.attrs["graph_hash"]==row["graph"],
                    "archive identity mismatch")
        bits, labels = h5["fit/bits"][...], h5["fit/labels"][...]
        priors=(labels.sum(0)*2>len(labels)).astype(np.uint8)
        for tier,address,levels in (("count",bits.sum(1),25),("current",bits[:,-1],2)):
            table=np.array([((subset:=labels[address==k]).sum(0)*2>len(subset)).astype(np.uint8)
                            if np.any(address==k) else priors for k in range(levels)])
            np.testing.assert_array_equal(h5[f"baselines/{tier}/table"],table)
        if con.cell_key(row)[1] == 128 and con.cell_key(row)[2] in ("C","D") and con.cell_key(row)[3] == "closed":
            target=h5["validation/bits"][...][:,[22,21,19,15]]
            for m in (16,128):
                for tier,label in (("p","p"),("spike","s")):
                    matches=con.heads(row,m,tier)
                    values=[np.mean(pop.unpack(h5,h["group"]+"/validation",con.N)[:,:4]==target)
                            for h in matches]
                    components[f"{label}{m}"]=100*float(np.mean(values))
        if check_fits:
            for item in row["results"]:
                if item["kind"]=="baseline":
                    continue
                m,tier=item["m"],item["tier"]
                width=row["identity"]["width"]
                mask=h5[f'masks/{m}-{item["mask"]}'][...]
                x=h5["validation/witness/"+("spike" if tier=="rate" else tier)][...]
                channels=x.shape[1]//width
                x=x[:,(mask[:,None]*channels+np.arange(channels)).ravel()]
                if tier=="rate":
                    x=x.sum(1,keepdims=True)
                if item["kind"]=="projected":
                    x=x@(h5["projection"][...][mask]/np.sqrt(m))
                g=h5[item["head"].get("shared_with",item["group"])+"/model"]
                active,mean,scale,weights,intercept=(g[k][...] for k in ("active","mean","scale","weights","intercept"))
                raw=((x[:,active]-mean)/scale)@weights+intercept
                margin=raw[:,1::2]-raw[:,::2]
                truth=pop.unpack(h5,item["group"]+"/validation",con.N)[:len(margin)]
                ties=pop.unpack(h5,item["group"]+"/validation_ties",con.N)[:len(margin)]
                np.testing.assert_array_equal(truth,margin>pop.TIE)
                np.testing.assert_array_equal(ties,np.abs(margin)<=pop.TIE)
                fitted+=truth.size
    return fitted,components


def failure_checks(rows, registry, fingerprint, scratch):
    checks={}
    def expect_failure(name, callback):
        try:
            callback()
        except (ValueError,OSError) as exc:
            checks[name]=str(exc)
        else:
            raise ValueError(f"fault escaped the gate: {name}")
    expect_failure("missing cell",lambda:con.infer(rows[:-1],registry,fingerprint))
    expect_failure("duplicate cell",lambda:con.infer([*rows,rows[-1]],registry,fingerprint))
    row=next(x for x in rows if con.cell_key(x)==("R01",128,"C","closed"))
    def mutation(name, mutate):
        bad=deepcopy(row)
        mutate(bad)
        expect_failure(name,lambda:con.validate_cell(bad,registry,fingerprint))
    mutation("missing head",lambda r:r["results"].pop())
    mutation("duplicate head",lambda r:r["results"].append(r["results"][0]))
    mutation("missing mask",lambda r:r["masks"].pop("16-0"))
    mutation("reordered mask",lambda r:r["masks"].__setitem__("16-0","wrong-order-sha"))
    mutation("wrong split hash",lambda r:r.__setitem__("validation_split",r["fit_split"]))
    mutation("wrong coin address",lambda r:r["rng"]["validation"].__setitem__("history",0))
    mutation("wrong graph",lambda r:r.__setitem__("graph","mismatched-graph"))
    mutation("wrong swap roster",lambda r:r["replay"]["lag1"].__setitem__("n",0))
    mutation("invalid ordinary denominator",lambda r:r["results"][0]["validation"].__setitem__(0,0))
    def invalid_swap(row):
        for counts in row["results"][0]["swaps"]["lag1"].values():
            counts[0]=0
    mutation("invalid swap denominator",invalid_swap)
    mutation("invalid signed counts",lambda r:r["results"][0]["fit"].__setitem__(1,-1))
    points=np.array([-np.nextafter(pop.TIE,np.inf),-pop.TIE,0,pop.TIE,np.nextafter(pop.TIE,np.inf)])
    decision,tie=pop.predict(points)
    np.testing.assert_array_equal(decision,[0,0,0,0,1])
    np.testing.assert_array_equal(tie,[0,1,1,1,0])
    checks["class-zero tie"]=list(map(int,decision))
    # A partial archive has no commit marker. The worker preserves it as failed evidence
    # and resumes the same registered cell, then confirms the fully committed result is reused.
    target=scratch/"recovery-cell"
    target.mkdir(parents=True,exist_ok=True)
    blob=target/"evidence.h5.gz"
    if not (target/"result.json").exists():
        blob.write_bytes(b"intentionally incomplete disposable archive")
    case=con.archive_case(target,"R01",16,"lif","closed",fingerprint,registry,scratch)
    con.require(len(list(target.glob("interrupted-*.gz")))==1,"partial artifact was not preserved")
    prior=blob.stat().st_mtime_ns
    second=con.archive_case(target,"R01",16,"lif","closed",fingerprint,registry,scratch)
    con.require(prior==blob.stat().st_mtime_ns and case==second,"completed same-key archive was rewritten")
    checks["interrupted cell"]={"partial_payload_preserved":True,"same_key_completed":True,"completed_reused":True}
    return checks


def write_descriptive(rows, scratch):
    """Export each registered head and every paired swap without aggregating away its key."""
    path=scratch/"descriptive-counts.csv.gz"
    with path.open("wb") as raw, gzip.GzipFile(filename="",fileobj=raw,mode="wb",mtime=0) as packed, \
            io.TextIOWrapper(packed,encoding="utf-8",newline="") as out:
        writer=csv.writer(out,lineterminator="\n")
        writer.writerow(["draw","width","family","mode","head_kind","tier","m","mask","fit_n",
                         "sample","target","correct","total","both_correct","target_flips",
                         "placebo_flips","target_correct","placebo_correct"])
        for row in rows:
            key=con.cell_key(row)
            for h in row["results"]:
                ident=(*key,h["kind"],h["tier"],h.get("m"),h.get("mask"),h.get("prefix",con.N))
                for sample in ("fit","validation"):
                    total,*counts=h[sample]
                    writer.writerows((*ident,sample,task,n,total,"","","","","")
                                     for task,n in zip(pop.TARGETS,counts,strict=True))
                for task,tallies in h["swaps"].items():
                    total,both,target,placebo,right,left=tallies["full"]
                    writer.writerow([*ident,"paired swaps",task,"",total,both,target,placebo,right,left])
    return con.sha(path)


def matched_head_figure(analysis, path):
    sizes=[16,128]
    names={"p":"Exact p","s":"Committed spikes"}
    fields=analysis["primary"]
    fig=Chart(710,360,"Phase 04A disposable report rehearsal","Equal-weight four-delay averages across 16 disposable paired draws.")
    series=[]
    for prefix,color in (("p","#294d7b"),("s","#9e4829")):
        points=[(m,fields[f"{prefix}{m}"]["pooled"]["mean"],fields[f"{prefix}{m}"]["pooled"]["t95"]) for m in sizes]
        series.append((color,False,points))
    fig.panel(38,112,620,199,"Registered primary components","Observed modules","Accuracy (%)",sizes,
              list(range(40,101,10)),series)
    fig.legend([(names[p],c,False) for p,c in (("p","#294d7b"),("s","#9e4829"))],324)
    fig.write(path)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("summary",type=Path)
    args=parser.parse_args()
    started=time.perf_counter()
    root=args.root.resolve()
    con.require(root.parent==Path(".phase04a").resolve() and root.name.startswith("rehearsal"),
                "audit accepts only a disposable rehearsal")
    allocation=read(root/"allocation.json")
    closure=read(root/"closure.json")
    con.require(closure["status"]=="complete","rehearsal must close before verification")
    verify_source(allocation["inputs"],Path("."))
    registry=read(root/"registry.json")
    con.require(con.canonical(registry)==con.canonical(con.make_registry()),"disposable registration changed")
    fingerprint=allocation["fingerprint"]
    rows,inventory=[],[]
    byte_counts=defaultdict(int)
    duration=defaultdict(float)
    family_wall=defaultdict(float)
    fitted_checks=0
    primary_witnesses={}
    scratch_max=0
    peak_worker_rss=0
    packed_decisions=0
    for path in sorted((root/"cells").glob("*/*/result.json")):
        row=read(path)
        draw,width,family,mode=con.cell_key(row)
        con.validate_cell(row,registry,fingerprint)
        packed=path.with_name("evidence.h5.gz")
        fitted, scores=archive_roundtrip(packed,row,draw in ("R01","R16"))
        fitted_checks+=fitted
        if scores:
            primary_witnesses[draw,family]=scores
        packed_decisions+=row["verified_decisions"]
        byte_counts[draw]+=packed.stat().st_size+path.stat().st_size
        duration[draw]+=row["stage_wall_s"]
        family_wall[family]+=row["stage_wall_s"]
        scratch_max=max(scratch_max,row["evidence"]["bytes"]+row["compressed_bytes"])
        peak_worker_rss=max(peak_worker_rss,row["peak_rss_bytes"])
        rows.append(row)
        inventory.append({"key":[draw,width,family,mode],"result_sha256":con.sha(path),
                          "relative_archive":str(packed.relative_to(root)),"raw_sha256":row["evidence"]["sha256"],
                          "packed_sha256":row["compressed_sha256"],"packed_bytes":row["compressed_bytes"]})
    stats=con.infer(rows,registry,fingerprint)
    con.require(stats==read(root/"analysis.json"),"archive inference differs from supervisor inference")
    delta=stats["primary"]["delta"]["pooled"]
    v=np.asarray(delta["draws"])
    independently_paired=[]
    for draw in con.DRAWS:
        scores=np.array([[primary_witnesses[draw,arm][name] for name in ("p16","s16","p128","s128")]
                         for arm in ("C","D")])
        independently_paired.append(float((scores@np.array([1,-1,-1,1])).mean()))
    np.testing.assert_allclose(v,independently_paired,atol=1e-12,rtol=0)
    expected=np.mean(v)+np.array([-1,1])*t.ppf(.975,15)*np.std(v,ddof=1)/4
    np.testing.assert_allclose(delta["t95"],expected,atol=1e-12)
    scratch=root/"postflight"
    scratch.mkdir(exist_ok=True)
    faults=failure_checks(rows,registry,fingerprint,scratch)
    mirror=scratch/"portable-source-check"
    for name in allocation["inputs"]:
        target=mirror/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(name,target)
    verify_source(allocation["inputs"],mirror)
    matched_head_figure(stats,scratch/"primary-rehearsal.svg")
    descriptive_hash=write_descriptive(rows,scratch)
    # Back an eventual second full set of archives with measured worst-draw bytes.
    # Include the still-retained rehearsal, both-format scratch, FS rounding and admin margin.
    rehearsal_disk=allocation["baseline_disk_bytes"]+sum(
        p.stat().st_blocks*512 for p in root.rglob("*") if p.is_file())
    peak_forecast=rehearsal_disk+int(1.10*16*max(byte_counts.values()))+2*scratch_max+64*2**20
    duration_forecast=2*16*max(duration.values())
    event_path=root/"events.jsonl"
    events=[json.loads(line) for line in event_path.read_text().splitlines()]
    peak_observed=max(e.get("project_disk_bytes",0) for e in events)
    free_min=min(e.get("free_bytes",1<<60) for e in events)
    supervisor_rss=max(e.get("supervisor_rss",0) for e in events)
    peak_tree=max(e.get("tree_rss",0) for e in events)
    summary={
        "scope":"disposable repertoire, no independent access","status":"complete",
        "cells":len(rows),"draws":len(byte_counts),"heads":sum(len(r["results"]) for r in rows),
        "verified_packed_decisions":packed_decisions,"stored_model_decisions_checked":fitted_checks,
        "paired_vectors_rederived_from_hdf5":len(independently_paired),
        "fault_checks":faults,"registry_sha256":con.sha(root/"registry.json"),
        "source_fingerprint":fingerprint,"source_files":allocation["inputs"],"environment":allocation["environment"],
        "resource":{"watchdog_elapsed_s":closure["wall_s"],"prior_project_bound_bytes":allocation["baseline_disk_bytes"],
                    "rehearsal_actual_disk_bound_bytes":rehearsal_disk,"sampled_rehearsal_peak_bytes":peak_observed,
                    "retained_mock_archives_bytes":sum(x["packed_bytes"] for x in inventory),
                    "draw_archive_bytes":dict(byte_counts),"worst_cell_dual_format_bytes":scratch_max,
                    "project_peak_with_independent_forecast_bytes":peak_forecast,
                    "project_disk_cap_bytes":6*GIB,"minimum_sampled_free_bytes":free_min,
                    "peak_sampled_tree_rss_bytes":peak_tree,"conservative_tree_rss_bytes":peak_worker_rss+supervisor_rss,
                    "doubled_independent_worker_forecast_s":duration_forecast,
                    "retained_independent_planning_guard_s":2.159*3600,
                    "independent_ceiling_s":6*3600,"worker_seconds_by_family":dict(family_wall),
                    "worker_seconds_by_draw":dict(duration),
                    "passes_disk":peak_forecast<6*GIB and free_min-(peak_forecast-rehearsal_disk)>=12*GIB,
                    "passes_time":duration_forecast<2.159*3600,
                    "passes_ram":peak_worker_rss+supervisor_rss<3*GIB},
        "evidence":{"events_sha256":con.sha(event_path),"analysis_sha256":con.sha(root/"analysis.json"),
                    "mock_report_figure_sha256":con.sha(scratch/"primary-rehearsal.svg"),
                    "descriptive_counts_sha256":descriptive_hash,
                    "inventory_sha256":con.canonical(inventory)},
        "audit_wall_s":time.perf_counter()-started}
    records.write_json(root/"inventory.json",inventory)
    records.write_json(args.summary,summary)
    print(json.dumps({"cells":len(rows),"fault_checks":len(faults),"decisions":packed_decisions,
                      "peak_forecast_bytes":peak_forecast,"elapsed_s":summary["audit_wall_s"]}))


if __name__=="__main__":
    main()
