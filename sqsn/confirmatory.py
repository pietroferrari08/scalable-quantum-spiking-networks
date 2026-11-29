"""Phase 04A confirmatory replication contract and disposable worker."""

import argparse
from collections import Counter
from hashlib import file_digest, sha256
import gzip
import json
from pathlib import Path
import shutil
import tempfile
import time

import h5py
import numpy as np

from . import extension_records as io, mechanistic, population as pop, reservoir, scaling, tasks
from .population_stats import audit_evidence, cell_key, components, contrast_summary, heads, interval, matched

MOCK = "confirmatory-readiness-v1"
DRAWS = tuple(f"R{i:02}" for i in range(1, 17))
N = 1024
WINS = 14
BOOTSTRAP = "phase04-confirmatory-bootstrap-v1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def canonical(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def identity(draw, width, family, mode, fingerprint, purpose=MOCK):
    return {"draw": draw, "width": width, "family": family, "mode": mode,
            "purpose": purpose, "manifest": fingerprint, "size": [N, N]}


def head_roster(width, family, mode):
    panel = width == 128 and mode == "closed" and family in pop.FAMILIES
    classical = family not in ("C","D","reset")
    tiers = (["spike","p","external_p"] if family!="echo" else ["spike"])
    tiers += ["state"] if classical else ["Z","axis","XYZ"]
    tiers += ["rate"]
    if panel and family!="echo":
        tiers += ["K4","K16"]
    sizes = (16,32,64,128) if panel else sorted({16,width})
    result = {("baseline", label, None, None, None) for label in ("count","current","oracle")}
    for size in sizes:
        for mask in range(1 if size==width else 4):
            for tier in tiers:
                result.add(("native",tier,size,mask,N))
                if panel and tier in ("spike","p","K4","K16"):
                    result.update(("native",tier,size,mask,prefix) for prefix in (256,512))
                if panel and tier in ("spike","p","Z","state") and (tier!="state" or family!="adaptive"):
                    result.add(("projected",tier,size,mask,N))
                if panel and size==width and tier in ("spike","p"):
                    result.add(("common",tier,size,mask,N))
            if panel and family!="echo":
                result.update(("shared",tier,size,mask,N) for tier in ("p","K4","K16"))
    return result


def make_registry():
    registry = {}
    for draw in DRAWS:
        address, train, score, _ = pop.make_split(draw, MOCK, N, N)
        logical, _ = pop.swap_sets(score, pop.outcomes(score.bits))
        replay = {task:{"n":len(rows),"roster_hash":tasks.digest(score.ids[rows],donors),
                        "target":target,"placebo":placebo}
                  for task,(rows,donors,(target,_),(placebo,_)) in logical.items()}
        require(train.checksum != score.checksum and np.all(
            np.bincount(2*score.bits[:,19]+score.bits[:,15],minlength=4)==N//4), "split or task law")
        widths = {}
        for width in pop.WIDTHS:
            masks = scaling.nested_masks(width, (*address, width))
            widths[str(width)] = {
                "graph":mechanistic.network_digest(reservoir.make_network("xor","/".join(address[:-1]),draw,width,2)),
                "masks":{f"{m}-{i}":tasks.digest(u) for m, subs in masks.items() for i,u in enumerate(subs)},
                "rng":{part:{tag:reservoir.seed(*address,width,part,tag) for tag in ("history","extra")}
                       for part in ("fit","validation","repetitions")},
                "axis":reservoir.seed(*address,width,"axis"),
                "projection":reservoir.seed(*address,width,"rademacher"),
            }
        registry[draw] = {"fit":train.checksum,"score":score.checksum,"nested":tasks.digest(np.arange(N)),
                          "replay":replay,"address":address,"widths":widths}
    require(len({d[k] for d in registry.values() for k in ("fit","score")})==32,"colliding splits")
    return registry


def validate_cell(row, register, fingerprint, purpose=MOCK):
    draw,width,family,mode = cell_key(row)
    require(draw in DRAWS and (width,family,mode) in pop.ROSTER,"unregistered cell")
    require(row["identity"]==identity(draw,width,family,mode,fingerprint,purpose),"identity or split size mismatch")
    key = register[draw]
    w = key["widths"][str(width)]
    actual = {name:row[field] for name,field in (("fit","fit_split"),("score","validation_split"),("nested","nested_sha"),("replay","replay"))}
    require(actual=={name:key[name] for name in actual},"split or eligible-replay provenance mismatch")
    require(row["graph"]==w["graph"] and row["rng"]==w["rng"],"graph or coin provenance mismatch")
    expected = head_roster(width,family,mode)
    got = [(h["kind"],h["tier"],h.get("m"),h.get("mask"),h.get("prefix")) for h in row["results"]]
    require(len(set(got))==len(got) and set(got)==expected,"missing, extra or duplicate head")
    tags = {f"{m}-{mask}" for _,_,m,mask,_ in expected if m}
    require(row["masks"]=={tag:w["masks"][tag] for tag in tags},"ordered mask mismatch")
    require(set(row["replay"])==set(pop.TARGETS),"missing swap labels")
    for h in row["results"]:
        prefix=h.get("prefix",N)
        for phase,total in (("fit",prefix),("validation",N),("nested",N)):
            q=h[phase]
            require(len(q)==6 and q[0]==total and all(type(x) is int and 0<=x<=total for x in q),
                    "invalid ordinary denominator or numerator")
        require(set(h["swaps"])==(set(pop.TARGETS) if prefix==N else set()),"incomplete paired controls")
        for task,variants in h["swaps"].items():
            n=row["replay"][task]["n"]
            require(set(variants)=={"full","nested"} and variants["full"]==variants["nested"],
                    "misaligned replay denominators")
            q=variants["full"]
            require(0<n<=N and len(q)==6 and q[0]==n and all(type(x) is int and 0<=x<=n for x in q),
                    "invalid swap denominator or numerator")


def score_signal(rows):
    accuracy, count, both, flips, denominators = [], [], [], [], []
    for row in rows:
        primary, = heads(row,128,"p")
        control, = [h for h in row["results"] if h["kind"]=="baseline" and h["tier"]=="count"]
        accuracy.append(100*primary["validation"][1]/N)
        count.append(100*control["validation"][1]/N)
        n, good, target, placebo, *_ = primary["swaps"]["lag1"]["full"]
        denominators.append(n)
        both.append(100*good/n)
        flips.append(100*(target-placebo)/n)
    a,c,b,f = map(lambda x:float(np.mean(x)),(accuracy,count,both,flips))
    analytic=100*float(mechanistic.copy_count_accuracy())
    wins=sum(p>q for p,q in zip(accuracy,count,strict=True))
    tests={"above_analytic_count":a>=analytic+2,"above_empirical_count":a>=c+2,"not_ceiling":a<95,
           "both_correct":b>=30,"flip_excess":f>=5,"empirical_wins":wins>=WINS}
    return {"guards":tests,"passed":all(tests.values()),"ceiling":a>=95,"count_floor":a<=max(analytic,c),
            "accuracy":a,"count_accuracy":c,"analytic_count_accuracy":analytic,"both_correct":b,
            "flip_excess":f,"wins":wins,"denominators":denominators,
            "per_draw":{"accuracy":accuracy,"count":count,"both_correct":both,"flip_excess":flips}}


def infer(rows, registry, fingerprint, purpose=MOCK):
    keys = {(d,*configuration) for d in DRAWS for configuration in pop.ROSTER}
    for row in rows:
        validate_cell(row,registry,fingerprint,purpose)
    grid = matched(rows,keys)
    parent = {f:[grid[d,128,f,"closed"] for d in DRAWS] for f in pop.FAMILIES}
    arrays = {arm:components(parent[arm],16,128) for arm in pop.FAMILIES if arm!="echo"}
    pooled = {name:(arrays["C"][name]+arrays["D"][name])/2 for name in arrays["C"]}
    arm_diff = {name:arrays["C"][name]-arrays["D"][name] for name in pooled}
    boot=reservoir.rng(BOOTSTRAP).integers(len(DRAWS),size=(20000,len(DRAWS)))
    def analyze(table):
        return {key:{"pooled":interval(v[:,:4].mean(1),boot),
                     "by_task":{t:interval(v[:,i],boot) for i,t in enumerate(pop.TARGETS)}} for key,v in table.items()}
    report=analyze(pooled)
    lag1={arm:score_signal(parent[arm]) for arm in ("C","D")}
    t_result={name:item["pooled"]["t95"] for name,item in report.items()}
    b_result={name:item["pooled"]["bootstrap95"] for name,item in report.items()}
    guards={"closure":t_result["delta"][0]>2,"spike_gain":t_result["spike_gain"][0]>2,
            "probability_retention":t_result["probability_gain"][0]>-2,
            "lag1_p":all(v["passed"] for v in lag1.values())}
    def region(bounds):
        lo,hi=bounds
        return "practical widening" if hi < -2 else "positive narrowing" if lo > 2 else (
            "practically small" if -2<lo<=hi<2 else "inconclusive")
    return {"scope":"disposable rehearsal only" if purpose==MOCK else purpose,"draws":list(DRAWS),"n":len(DRAWS),"t_df":len(DRAWS)-1,
            "draw_unit":"graph, episodes and addressed coins","primary":report,"guards":guards,
            "useful_compensation":all(guards.values()),"established_deficit_recovered":(
                all(guards.values()) and t_result["gap_small"][0]>0),
            "region":region(t_result["delta"]),"bootstrap_region":region(b_result["delta"]),
            "interval_region_disagreement":region(t_result["delta"])!=region(b_result["delta"]),
            "lag1":lag1,"secondary":{"C_minus_D":analyze(arm_diff),
                  "arms":{f:analyze(v) for f,v in arrays.items()}}}


class ConfirmatoryCell(pop.Cell):
    def progress(self, stage):
        super().progress(f"{self.draw}/{self.width}/{self.family}/{self.mode}/{stage}")

    def baselines(self, h5):
        super().baselines(h5)
        for tier, levels, x in (("count",25,self.train.bits.sum(1).astype(int)),
                                ("current",2,self.train.bits[:,-1].astype(int))):
            tab=pop.lookup(x,self.fit_y,np.arange(levels),levels)
            pop.add(h5,f"baselines/{tier}/table",tab)


def archive_case(destination, draw, width, family, mode, fingerprint, register, progress, *,
                 purpose=MOCK, split=None, progress_offset=0):
    destination.mkdir(parents=True,exist_ok=True)
    result_path=destination/"result.json"
    idn=identity(draw,width,family,mode,fingerprint,purpose)
    zipped=destination/"evidence.h5.gz"
    if result_path.is_file():
        saved=io.read_json(result_path)
        validate_cell(saved,register,fingerprint,purpose)
        require(zipped.is_file() and sha(zipped)==saved["compressed_sha256"],"archive checkpoint digest changed")
        return saved
    if zipped.exists():
        zipped.rename(destination/f"interrupted-{time.monotonic_ns()}.gz")
    prep=time.perf_counter()
    with tempfile.NamedTemporaryFile(dir=destination,prefix="scratch-",suffix=".h5") as raw:
        require((purpose==MOCK) == (split is None), "independent execution requires an admitted bound split")
        cell=ConfirmatoryCell(progress,draw,width,family,mode,purpose,idn,N,N,split=split)
        cell.status_count=progress_offset
        result=cell.run(raw.name)
        with open(raw.name,"rb") as src:
            raw_size=Path(raw.name).stat().st_size
            raw_hash=file_digest(src,"sha256").hexdigest()
        result["evidence"]={"sha256":raw_hash,"bytes":raw_size}
        validate_cell(result,register,fingerprint,purpose)
        result["verified_decisions"]=audit_evidence(Path(raw.name),result)
        def compress(out):
            with open(raw.name,"rb") as source, gzip.GzipFile(filename="",fileobj=out,mode="wb",
                                                              compresslevel=1,mtime=0) as packed:
                shutil.copyfileobj(source,packed,1024*1024)
        io.atomic(zipped,compress)
        with gzip.open(zipped,"rb") as unpacked:
            require(file_digest(unpacked,"sha256").hexdigest()==raw_hash,"archive round-trip changed bytes")
        result["compressed_bytes"]=zipped.stat().st_size
        result["compressed_sha256"]=sha(zipped)
        result["stage_wall_s"]=time.perf_counter()-prep
        result["peak_rss_bytes"]=pop.rss()
        io.write_json(result_path,result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("draw",choices=DRAWS)
    parser.add_argument("fingerprint")
    opts=parser.parse_args()
    run=opts.root.parent.parent
    require(run.parent==Path(".phase04a").resolve() and run.name.startswith("rehearsal")
            and opts.root.parent.name=="worker-"+opts.draw and opts.root.name.startswith("attempt-"),
            "disposable driver output must be under its designated namespace")
    registry=io.read_json(run/"registry.json")
    for width,family,mode in pop.ROSTER:
        path=run/"cells"/opts.draw/f"{width}-{family}-{mode}"
        archive_case(path,opts.draw,width,family,mode,opts.fingerprint,registry,opts.root)


if __name__=="__main__":
    main()
