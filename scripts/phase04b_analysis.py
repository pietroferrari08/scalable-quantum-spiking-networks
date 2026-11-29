"""Frozen post-completion audit, statistics, sensitivity export and figure renderer."""

import argparse
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from scipy.stats import t

from scripts import phase04b_run as run
from scripts.phase03b_figures import Chart, COLORS, LABELS
from scripts.phase04a_audit import archive_roundtrip, write_descriptive
from sqsn import confirmatory as con, extension_records as io, population as pop, reservoir
from sqsn.population_stats import accuracy, audit_evidence, interval, matched

OUT=Path("reports")
FIGURES=OUT/"figures"
DEVELOPMENT=OUT/"PHASE_03B_RESULTS.json"
LAGS=pop.TARGETS[:4]


def inference(series, bootstrap):
    return {"pooled":interval(series[:,:4].mean(1),bootstrap),
            "by_task":{name:interval(series[:,j],bootstrap) for j,name in enumerate(pop.TARGETS)}}


def curves_and_contrasts(grid,bootstrap):
    def data(n,m,f,tier,mode="closed",kind="native",prefix=1024):
        return np.array([accuracy(grid[d,n,f,mode],m,tier,kind=kind,prefix=prefix) for d in con.DRAWS])

    measures={}
    variants={}
    for family in pop.FAMILIES:
        tiers=("spike",) if family=="echo" else ("p","spike")
        choices={"fixed": [(128,m) for m in pop.WIDTHS],
                 "natural_full": [(n,n) for n in pop.WIDTHS],
                 "natural_fixed16": [(n,16) for n in pop.WIDTHS]}
        for design,keys in choices.items():
            results={}
            raw={}
            for width,m in keys:
                label=str(m if design=="fixed" else width)
                v={tier:data(width,m,family,tier) for tier in tiers}
                if len(tiers)==2:
                    v["gap"]=v["p"]-v["spike"]
                raw[label]=v
                results[label]={tier:inference(array,bootstrap) for tier,array in v.items()}
            end,start=raw["128"],raw["16"]
            change={tier:inference(end[tier]-start[tier],bootstrap) for tier in tiers}
            if len(tiers)==2:
                change["closure"]=inference(start["gap"]-end["gap"],bootstrap)
            measures.setdefault(design,{})[family]={"levels":results,"change":change}
        for m in pop.WIDTHS:
            r=grid[con.DRAWS[0],128,family,"closed"]
            levels=set((h["tier"],h["kind"],h["prefix"]) for h in r["results"] if h.get("m")==m)
            for tier,kind,prefix in sorted(levels):
                if kind!="native" or prefix!=1024 or tier not in tiers:
                    variants[f"{family}/{m}/{kind}/{tier}/{prefix}"]=inference(
                        data(128,m,family,tier,kind=kind,prefix=prefix),bootstrap)
    # Pair across families first, keeping the correlation structure of draw-level data.
    for design,d in measures.items():
        for contrast,weights in (("C_D_mean",(.5,.5)),("C_minus_D",(1,-1))):
            change={}
            for measure in ("p","spike","closure"):
                v=sum(weight*np.array(d[f]["change"][measure]["pooled"]["draws"])
                      for f,weight in zip(("C","D"),weights,strict=True))
                change[measure]=interval(v,bootstrap)
            d[contrast]={"change":change}
    return measures,variants


def population_rows(grid):
    def metric(d,f,width,mode,mask,tier,field):
        if f in ("echo","lif") and field!="effective_df":
            return None
        r=grid[d,width,f,mode]
        if field=="effective_df":
            fits=con.heads(r,width,tier)
            return fits[0]["head"]["effective_df"]
        return r["diagnostics"]["mask_scores"][mask].get(tier,{}).get(field)

    rows=[]
    for f in pop.FAMILIES:
        for mode in ("closed","open"):
            if mode=="open" and f not in ("C","D"):
                continue
            for width in pop.WIDTHS:
                for d in con.DRAWS:
                    mask=f"{width}-0"
                    fields={}
                    for tier in ("p","spike") if f!="echo" else ("spike",):
                        for field in ("pair_r","pair_abs_r","pr","effective_df"):
                            fields[f"{tier}_{field}"]=metric(d,f,width,mode,mask,tier,field)
                        fits=con.heads(grid[d,width,f,mode],width,tier)
                        fields[f"{tier}_rank"]=fits[0]["head"]["gram_rank_at_epsilon"]
                    rows.append({"draw":d,"family":f,"width":width,"mode":mode,**fields})
    return rows


def result_figure(stats,dev,scaling,population):
    FIGURES.mkdir(exist_ok=True)
    levels=stats["primary"]
    points=lambda names,key: [(n,levels[f"{key}{n}"]["pooled"]["mean"],levels[f"{key}{n}"]["pooled"]["t95"]) for n in names]
    chart=Chart(1120,430,"Independent observation scaling",
                "16 independent draws. Whiskers are paired 95% Student-t intervals. Development is displayed separately.")
    xs=[16,128]
    chart.panel(40,122,490,240,"Absolute decoding","Observed modules","Accuracy (%)",xs,list(range(40,91,10)),
                [(COLORS["p"],False,points(xs,"p")),(COLORS["spike"],False,points(xs,"s"))])
    tasks=[1,2,4,8]
    ind=levels["delta"]["by_task"]
    old=dev["delta"]["targets"]
    y=[-20,-15,-10,-5,0,5,10]
    chart.panel(578,122,495,240,"Signed closure by delay","Delay (bins)","Gap reduction (pp)",tasks,y,
                [("#173c73",False,[(n,ind[f"lag{n}"]["mean"],ind[f"lag{n}"]["t95"]) for n in tasks]),
                 ("#697785",True,[(n,old[f"lag{n}"]["mean"],old[f"lag{n}"]["t95"]) for n in tasks])])
    chart.legend([("Exact probability",COLORS["p"],False),("Committed spikes",COLORS["spike"],False),
                  ("Independent","#173c73",False),("Development","#697785",True)],399)
    chart.write(FIGURES/"phase04b_primary.svg")

    chart=Chart(1120,430,"Fixed histories and natural networks",
                "Each point weights the four delays equally. Open-loop and other controls remain in the archived tables.")
    for position,(design,title,xlabel) in enumerate((("fixed","Width-128 trajectories","Observed modules"),
                                                     ("natural_full","Full natural observations","Actual modules"))):
        series=[]
        for family in ("C","D","nonlinear","adaptive","lif"):
            points=[]
            for n in pop.WIDTHS:
                value=scaling[design][family]["levels"][str(n)]["gap"]["pooled"]
                points.append((n,value["mean"],value["t95"]))
            series.append((COLORS[family],False,points))
        chart.panel(40+position*537,122,490,238,title,xlabel,"p − spike accuracy (pp)",list(pop.WIDTHS),
                    [-5,0,5,10,15,20],series)
    chart.legend([(LABELS[f],COLORS[f],False) for f in ("C","D","nonlinear","adaptive","lif")],399)
    chart.write(FIGURES/"phase04b_scaling.svg")

    chart=Chart(1120,420,"Readout dimension and within-input variation",
                "Natural closed-loop networks. PR measures covariance dispersion across dimensions.")
    for position,(field,title,unit,ys) in enumerate((("spike_pr","Within-input spike covariance","Participation ratio",list(range(0,129,32))),
                                                    ("spike_effective_df","Spike decoder","Effective degrees of freedom",list(range(0,129,32))))):
        series=[]
        for f in ("C","D","nonlinear","adaptive","lif"):
            points=[]
            for width in pop.WIDTHS:
                values=[r[field] for r in population if r["family"]==f and r["width"]==width and
                        r["mode"]=="closed" and r[field] is not None]
                if values:
                    points.append((width,float(np.mean(values)),None))
            if points:
                series.append((COLORS[f],False,points))
        chart.panel(40+position*537,121,490,231,title,"Actual modules",unit,list(pop.WIDTHS),ys,series)
    chart.legend([(LABELS[f],COLORS[f],False) for f in ("C","D","nonlinear","adaptive","lif")],389)
    chart.write(FIGURES/"phase04b_population.svg")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approval")
    parser.add_argument("custody")
    args=parser.parse_args()
    start=time.perf_counter()
    for name in run.THREADS:
        run.os.environ[name]="1"
    frozen,register,handoff=run.protected_registration(args.approval,args.custody,audit=True)
    closure=io.read_json(run.RUN/"closure.json")
    con.require(closure["status"]=="complete","all cells must close before any analysis")
    allocation=io.read_json(run.RUN/"allocation.json")
    fingerprint=allocation["fingerprint"]
    con.require(fingerprint==con.canonical({"freeze":con.sha(run.RELEASE/"freeze.json"),"custody":args.custody}),
                "analysis freeze differs")
    paths=sorted((run.RUN/"cells").glob("*/*/result.json"))
    con.require(len(paths)==544,"scientific case count differs")
    rows=[]
    catalog=[]
    direct={}
    counts=0
    witness=0
    for path in paths:
        row=run.verify_one(path.parent,register,fingerprint)
        key=con.cell_key(row)
        blob=path.with_name("evidence.h5.gz")
        checks,values=archive_roundtrip(blob,row,key[0] in ("R01","R16"))
        if values:
            direct[key[0],key[2]]=values
        with tempfile.NamedTemporaryFile(dir=run.RUN,suffix=".h5") as raw:
            with gzip.open(blob,"rb") as src:
                shutil.copyfileobj(src,raw,1024*1024)
            raw.flush()
            verified=audit_evidence(Path(raw.name),row)
            con.require(verified==row["verified_decisions"],"independent packed counts differ")
            counts+=verified
        witness+=checks
        catalog.append({"key":list(key),"path":str(blob.relative_to(run.RUN)),"result_sha256":con.sha(path),
                        "packed_sha256":row["compressed_sha256"],"raw_hdf5_sha256":row["evidence"]["sha256"],
                        "compressed_bytes":row["compressed_bytes"],"raw_bytes":row["evidence"]["bytes"]})
        rows.append(row)
    grid=matched(rows,{(d,*cell) for d in con.DRAWS for cell in pop.ROSTER})
    stats=con.infer(rows,register,fingerprint,run.PURPOSE)
    v=np.array([np.mean([sum(sign*direct[d,f][k] for sign,k in [(1,"p16"),(-1,"s16"),(-1,"p128"),(1,"s128")])
                          for f in ("C","D")]) for d in con.DRAWS])
    np.testing.assert_allclose(v,stats["primary"]["delta"]["pooled"]["draws"],atol=1e-12,rtol=0)
    expected=v.mean()+np.array([-1,1])*t.ppf(.975,15)*v.std(ddof=1)/4
    np.testing.assert_allclose(expected,stats["primary"]["delta"]["pooled"]["t95"],atol=1e-12,rtol=0)
    bootstrap=reservoir.rng(con.BOOTSTRAP).integers(16,size=(20_000,16))
    scaling,variants=curves_and_contrasts(grid,bootstrap)
    population=population_rows(grid)
    development=io.read_json(DEVELOPMENT)["fixed"]["contrasts"]["validation"]["pooled_CD"]
    result_figure(stats,development,scaling,population)
    descriptive=write_descriptive(rows,run.RUN)
    events=[json.loads(line) for line in (run.RUN/"events.jsonl").read_text().splitlines()]
    def max_case_field(field):
        return max(row[field] for row in rows)
    resources={"elapsed_watchdog_s":closure["wall_s"],"actual_family_worker_wall_s":closure["family_worker_wall_s"],
               "max_sampled_project_bytes":max(e.get("project_disk_bytes",0) for e in events),
               "min_sampled_free_bytes":min(e["free_bytes"] for e in events if "free_bytes" in e),
               "conservative_peak_rss_bytes":max_case_field("peak_rss_bytes")+max(e.get("supervisor_rss",0) for e in events),
               "packed_archive_bytes":sum(f["compressed_bytes"] for f in catalog),
               "uncompressed_hdf5_bytes":sum(f["raw_bytes"] for f in catalog),
               "archive_inclusive_forecast_bytes":allocation["archive_inclusive_forecast_bytes"]}
    io.write_json(OUT/"PHASE_04B_ARCHIVES.json",catalog)
    io.write_json(OUT/"PHASE_04B_STATISTICS.json",{"primary_and_guards":stats,"development_context":development,
                  "scaling":scaling,"sensitivities":variants,"population":population})
    with (run.RUN/"events.jsonl").open("rb") as original,(OUT/"PHASE_04B_EVENTS.jsonl.gz").open("wb") as raw:
        with gzip.GzipFile(filename="",fileobj=raw,mode="wb",mtime=0) as packed:
            shutil.copyfileobj(original,packed)
    with (run.RUN/"descriptive-counts.csv.gz").open("rb") as source:
        io.atomic(OUT/"PHASE_04B_COUNTS.csv.gz",lambda f:shutil.copyfileobj(source,f))
    io.write_json(OUT/"PHASE_04B_PROVENANCE.json",{"allocation":allocation,"closure":closure,"custody":handoff,
                  "resources":resources,"completeness":{"draws":16,"cells":544,"heads":sum(len(r["results"]) for r in rows),
                     "archive_restorations":544,"packed_count_decisions":counts,
                     "recomputed_witness_decisions":witness,"reconstructed_primary_pairs":len(v)},
                  "descriptive_counts_sha256":descriptive,
                  "files":{f.name:con.sha(f) for f in (OUT/"PHASE_04B_ARCHIVES.json",OUT/"PHASE_04B_STATISTICS.json",
                        OUT/"PHASE_04B_EVENTS.jsonl.gz",*sorted(FIGURES.glob("phase04b_*.svg")))},
                  "audit_s":time.perf_counter()-start})
    print(json.dumps({"complete_draws":16,"verified_cases":544,"counted_predictions":counts,
                      "audit_s":time.perf_counter()-start},sort_keys=True))


if __name__=="__main__":
    main()
