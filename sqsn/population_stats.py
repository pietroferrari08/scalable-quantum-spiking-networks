"""Registered paired estimands and independent verification of packed evidence."""

import argparse
from collections import defaultdict
import csv
import gzip
from itertools import product
import json
from pathlib import Path

import h5py
import numpy as np
from scipy import stats

from . import extension_records as records
from . import mechanistic, reservoir, tasks
from .population import DRAWS, FAMILIES, MODES, ROSTER, TARGETS, VAL, unpack


def reject(condition, message):
    if condition:
        raise ValueError(message)


def cell_key(record):
    i = record["identity"]
    return i["draw"], i["width"], i["family"], i["mode"]


def expected(width):
    return {(draw, *case) for draw in DRAWS
            for case in (ROSTER if width is None else [(width, f, mode) for f, mode in MODES])}


def matched(entries, keys):
    grid = {}
    for entry in entries:
        key = cell_key(entry)
        reject(key in grid or key not in keys, f"unexpected or duplicate {key}")
        grid[key] = entry
    reject(set(grid) != keys, f"incomplete roster ({len(keys-grid.keys())} missing)")
    by_draw = defaultdict(list)
    for (draw, _, _, _), entry in grid.items():
        by_draw[draw].append(entry)
    for draw, rows in by_draw.items():
        sample = rows[0]
        for entry in rows:
            reject(any(entry[k] != sample[k] for k in ("fit_split","validation_split","nested_sha","replay")),
                   f"split, cohort or replay mismatch in {draw}")
            _, width, _, _ = cell_key(entry)
            paired = [r for r in rows if cell_key(r)[1]==width]
            reject(any(r["graph"]!=entry["graph"] or r["rng"]!=entry["rng"] for r in paired),
                   f"graph or coin mismatch in {draw}, width {width}")
            for r in paired:
                shared = r["masks"].keys() & entry["masks"].keys()
                reject(any(r["masks"][k]!=entry["masks"][k] for k in shared),
                       f"mask mismatch in {draw}, width {width}")
    return grid


def heads(entry, m, tier, variant="native", prefix=1024):
    selected = [r for r in entry["results"] if r["kind"]==variant and r["m"]==m and
                r["tier"]==tier and r.get("prefix")==prefix]
    total = 1 if m==entry["identity"]["width"] else 4
    reject(len(selected)!=total or {h["mask"] for h in selected}!=set(range(total)),
           f"missing or duplicate heads for {cell_key(entry)}, {m}/{tier}/{variant}/{prefix}")
    return selected


def accuracy(entry, m, tier, partition="validation", variant="native", prefix=1024):
    rows = np.array([r[partition] for r in heads(entry,m,tier,variant,prefix)])
    return (100*rows[:,1:]/rows[:,:1]).mean(axis=0)


def bootstrap_index(n):
    return reservoir.rng("phase03b-bootstrap-v1", n).integers(n, size=(20000,n))


def interval(vector, boot=None):
    v = np.asarray(vector,dtype=float)
    n = len(v)
    reject(v.ndim!=1 or n<2 or not np.isfinite(v).all(), "invalid paired vector")
    mean, sd = float(v.mean()), float(v.std(ddof=1))
    half = float(stats.t.ppf(.975,n-1)*sd/np.sqrt(n))
    boot = bootstrap_index(n) if boot is None else boot
    lo, hi = np.percentile(v[boot].mean(axis=1), [2.5,97.5])
    return {"mean":mean,"sd":sd,"t95":[mean-half,mean+half],"bootstrap95":[float(lo),float(hi)],
            "draws":v.tolist(),"leave_one_out":((v.sum()-v)/(n-1)).tolist(),
            "signs":{"positive":int(sum(v>0)), "zero":int(sum(v==0)), "negative":int(sum(v<0))},
            "t_bootstrap_sign_agrees":bool((mean-half>0)==(lo>0) and (mean+half<0)==(hi<0))}


def signal(entries, m, tier, j=0, part="validation", kind="native"):
    acc, empirical, both, diff, n = [], [], [], [], []
    count_analytic = float(mechanistic.copy_count_accuracy() if j<4 else tasks.count_accuracy_exact())*100
    task = TARGETS[j]
    for entry in entries:
        acc.append(float(accuracy(entry,m,tier,part,kind)[j]))
        count, = [h for h in entry["results"] if h["kind"]=="baseline" and h["tier"]=="count"]
        counts = count[part]
        empirical.append(100*counts[1+j]/counts[0])
        swaps = np.array([r["swaps"][task]["nested" if part=="nested" else "full"]
                          for r in heads(entry,m,tier,kind)])
        both.append(float((100*swaps[:,1]/swaps[:,0]).mean()))
        diff.append(float((100*(swaps[:,2]-swaps[:,3])/swaps[:,0]).mean()))
        n.append(int(swaps[0,0]))
    means = tuple(float(np.mean(v)) for v in (acc,empirical,both,diff))
    wins = int(sum(a>c for a,c in zip(acc,empirical,strict=True)))
    flags = {"retained_count_excess":means[0]>=count_analytic+2 and means[0]>=means[1]+2,
             "both_correct":means[2]>=30,"flip_excess":means[3]>=5,
             "not_ceiling":means[0]<95,"strict_empirical_wins":wins>=5}
    return {"pass":all(flags.values()),"criteria":flags,"analytic":count_analytic,
            "accuracy": means[0],"empirical_count":means[1],"both_correct":means[2],"flip_excess":means[3],
            "wins":wins,"eligible":n,"per_draw":{"accuracy":acc,"empirical":empirical,"both":both,"flip_excess":diff}}


def components(rows, small, large, part="validation", kind="native"):
    a = {f"{name}{m}":np.array([accuracy(row,m,tier,part,kind) for row in rows])
         for name,tier in (("p","p"),("s","spike")) for m in (small,large)}
    small_gap = a[f"p{small}"]-a[f"s{small}"]
    large_gap = a[f"p{large}"]-a[f"s{large}"]
    gains = {"delta":small_gap-large_gap,"spike_gain":a[f"s{large}"]-a[f"s{small}"],
             "probability_gain":a[f"p{large}"]-a[f"p{small}"],"gap_small":small_gap,"gap_large":large_gap}
    return {**a, **gains}


def contrast_summary(c, include_lags=True):
    return {k:{"pooled":interval(a[:,:4].mean(axis=1)),
               **({"targets":{task:interval(a[:,j]) for j,task in enumerate(TARGETS)}} if include_lags else {})}
            for k, a in c.items()}


def fixed_contrasts(grid):
    rows = {f:[grid[draw,128,f,"closed"] for draw in DRAWS] for f in FAMILIES}
    summary = {}
    for part in ("validation","nested"):
        by_arm = {f:components(rows[f],16,128,part) for f in FAMILIES if f!="echo"}
        mean = {metric:(by_arm["C"][metric]+by_arm["D"][metric])/2 for metric in by_arm["C"]}
        diff = {metric:by_arm["C"][metric]-by_arm["D"][metric] for metric in by_arm["C"]}
        summary[part] = {"pooled_CD":contrast_summary(mean), "C_minus_D":contrast_summary(diff),
                         **{f:contrast_summary(values) for f,values in by_arm.items()}}
    out = summary["validation"]["pooled_CD"]
    temporal = {f:signal(rows[f],128,"p") for f in ("C","D")}
    decision = {"positive_starting_gap":out["gap_small"]["pooled"]["t95"][0]>0,
                "closure_gt_2":out["delta"]["pooled"]["t95"][0]>2,
                "spike_gain_gt_2":out["spike_gain"]["pooled"]["t95"][0]>2,
                "probability_retained":out["probability_gain"]["pooled"]["t95"][0]>-2,
                "lag1_p_both_arms_informative":all(x["pass"] for x in temporal.values()),
                "practical_widening":out["delta"]["pooled"]["t95"][1]<-2,
                "small_gap_change":out["delta"]["pooled"]["t95"][0]>-2 and out["delta"]["pooled"]["t95"][1]<2}
    decision["useful_compensation"] = all(decision[k] for k in (
        "closure_gt_2","spike_gain_gt_2","probability_retained","lag1_p_both_arms_informative"))
    precision = {}
    for name in ("delta","spike_gain","probability_gain"):
        row = summary["nested"]["pooled_CD"][name]["pooled"]
        multiplier = np.sqrt(5/stats.chi2.ppf(.05,5))
        precision[name] = {"sd":row["sd"],"sd_upper_95":row["sd"]*multiplier,
                           "implied_16_halfwidth":row["sd"]*stats.t.ppf(.975,15)/4,
                           "upper_implied_16_halfwidth":row["sd"]*multiplier*stats.t.ppf(.975,15)/4}
    return {"contrasts":summary,"decision":decision,"lag1_p":temporal,"independent_precision":precision}


def natural_delta(grid, a, b):
    both = {}
    for mask_convention in ("full", "fixed16"):
        masks = (a,b) if mask_convention=="full" else (16,16)
        by_arm = {}
        for f in FAMILIES:
            left = [grid[draw,a,f,"closed"] for draw in DRAWS]
            right = [grid[draw,b,f,"closed"] for draw in DRAWS]
            ml, mr = masks
            diffs = {t:np.array([accuracy(y,mr,t)-accuracy(x,ml,t) for x,y in zip(left,right,strict=True)])
                     for t in (("spike","p") if f!="echo" else ("spike",))}
            if f!="echo":
                diffs["closure"] = diffs["spike"]-diffs["p"]
            by_arm[f] = diffs
        s = {f:contrast_summary(v) for f,v in by_arm.items()}
        s["C_minus_D"] = contrast_summary({k:by_arm["C"][k]-by_arm["D"][k] for k in by_arm["C"]})
        if a==16 and b==128 and mask_convention=="full":
            s["natural_minus_fixed_CD"] = contrast_summary({"closure":(
                by_arm["C"]["closure"]+by_arm["D"]["closure"])/2 -
                sum(components([grid[d,128,f,"closed"] for d in DRAWS],16,128)["delta"]
                    for f in ("C","D"))/2})
        both[mask_convention] = s
    return both


def optional_checks(all_rows,width,prior):
    grid = {cell_key(row):row for row in all_rows}
    adjacent = natural_delta(grid, prior,width)["full"]
    saturated = all(adjacent[f][k]["pooled"]["t95"][0]>-2 and adjacent[f][k]["pooled"]["t95"][1]<2
                    for f in ("C","D") for k in ("spike","closure"))
    rates = {f:signal([grid[d,width,f,"closed"] for d in DRAWS],width,"p") for f in ("C","D")}
    return {"width":width,"previous":prior,"saturated":saturated,"both_signal_floor":not any(
        rates[f]["pass"] for f in ("C","D")),"lag1_probability":rates}


def audit_evidence(path, record, extensive=True):
    """Independently recompute archived integer counts from packed decisions."""
    reject(records.digest(path)!=record["evidence"]["sha256"], f"archive integrity failure in {path}")
    nfit, nval = record["identity"]["size"]
    checked = 0
    with h5py.File(path,"r") as h5:
        reject(json.loads(h5.attrs["identity"])!=record["identity"] or h5.attrs["graph_hash"]!=record["graph"],
               "archive execution identity")
        fy, vy = h5["fit/labels"][...], h5["validation/labels"][...]
        fit = tasks.Episodes(h5["fit/ids"][...],h5["fit/bits"][...])
        val = tasks.Episodes(h5["validation/ids"][...],h5["validation/bits"][...])
        subset = h5["validation/nested"][...]
        keep = np.zeros(nval,dtype=bool)
        keep[subset] = True
        reject(fit.checksum!=record["fit_split"] or val.checksum!=record["validation_split"] or
               tasks.digest(subset)!=record["nested_sha"], "hashed episode roster")
        restore_labels = lambda bits:np.column_stack([mechanistic.oracle(bits,t) for t in TARGETS])
        reject(not np.array_equal(restore_labels(val.bits),vy)
               or (record["identity"]["purpose"]!="bench" and not np.array_equal(restore_labels(fit.bits),fy)),
               "independent label disagreement")
        pairs = {}
        for j, task in enumerate(TARGETS):
            idx, donor, ab, pb = mechanistic.swaps(val.bits,task)
            group = h5[f"pairs/{task}"]
            expected = record["replay"][task]
            reject(not np.array_equal(idx,group["rows"][...]) or not np.array_equal(donor,group["donors"][...])
                   or expected["roster_hash"]!=tasks.digest(val.ids[idx],donor), "paired roster mismatch")
            for role, frames in (("target",ab),("placebo",pb)):
                reject(tasks.digest(val.ids[idx],frames)!=expected[role] or expected[role]!=group.attrs[role+"_sha"],
                       "alternate replay fingerprint")
            pairs[task] = (idx,mechanistic.oracle(ab,task),mechanistic.oracle(pb,task))
        for name,digest in record["masks"].items():
            reject(tasks.digest(h5[f"masks/{name}"][...])!=digest,"ordered mask digest")
        identifiers = [(row.get("kind"),row["tier"],row.get("m"),row.get("mask"),row.get("prefix"))
                       for row in record["results"]]
        reject(len(set(identifiers))!=len(identifiers),"duplicate head")
        for row in record["results"]:
            base = row["group"]
            fit_n = row.get("prefix",nfit)
            f = unpack(h5,base+"/fit",fit_n)
            v = unpack(h5,base+"/validation",nval)
            for key,p,y in (("fit",f,fy[:fit_n]),("validation",v,vy),("nested",v[subset],vy[subset])):
                tally = [len(y), *list(np.count_nonzero(p==y,axis=0))]
                reject(tally!=row[key],f"integer {key} mismatch")
            if row["kind"]!="baseline":
                reject(np.any(v[unpack(h5,base+"/validation_ties",nval).astype(bool)]),
                       "validation ties must choose class zero")
                model_group = row["head"].get("shared_with",base)+"/model"
                reject(not all(k in h5[model_group] for k in ("active","mean","scale","weights","intercept")),
                       "fitted parameters are incomplete")
            checked += (f.size+v.size)
            for task, measures in row["swaps"].items():
                j = TARGETS.index(task)
                idx, yt, yp = pairs[task]
                t, p = (unpack(h5,f"{base}/swaps/{task}/{role}",len(idx)) for role in ("target","placebo"))
                native = v[idx,j]
                vectors = np.stack(((native==vy[idx,j])&(t==yt),t!=native,p!=native,t==yt,p==yp),axis=1)
                for part, test in (("full",vectors),("nested",vectors[keep[idx]])):
                    reject([len(test), *list(test.sum(0))]!=measures[part],"signed pair mismatch")
                checked+=len(t)+len(p)
        if extensive and record["identity"]["family"]=="lif":
            groups = {(r.get("kind"),r["tier"],r.get("m"),r.get("mask"),r.get("prefix")):r
                      for r in record["results"]}
            for key, row in groups.items():
                if key[1] not in ("p","K4","K16") or key[0] not in ("native","projected"):
                    continue
                spike = groups[key[0],"spike",*key[2:]]
                reject(any(row[k]!=spike[k] for k in ("fit","validation","nested","swaps")),
                       "LIF spike and p outcomes differ")
    return checked


def rehearsal(root):
    destination=root/"rehearsal"
    rows = [records.read_json(p) for p in sorted(destination.glob("*/completed.json"))]
    keys = {cell_key(x) for x in rows}
    reject(len(keys)!=2, "disposable C/D rehearsal roster")
    grid=matched(rows,keys)
    import copy
    altered = copy.deepcopy(rows)
    altered[0]["graph"]="invalid-rehearsal-value"
    invalid = (rows[:1], [rows[0],*rows], altered)
    rejected=0
    for candidate in invalid:
        try:
            matched(candidate,keys)
        except ValueError:
            rejected+=1
    reject(rejected!=3,"gate failed to reject altered disposable roster")
    verified = 0
    for (d,w,f,m), row in grid.items():
        verified+=audit_evidence(destination/f"{d}-{w}-{f}-{m}"/row["attempt"]/"evidence.h5",row)
    return {"cases":len(grid),"packed_decisions_verified":verified,"invalid_rosters_rejected":rejected}
