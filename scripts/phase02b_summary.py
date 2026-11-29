"""Recompute Phase 02B results from immutable development records."""

import argparse
from dataclasses import replace
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import shutil
import subprocess
from statistics import mean, stdev

import numpy as np
from scipy.stats import chi2, t

from sqsn import mechanistic as m, pairing, readout, reservoir, tasks


def exact_records(rows, kind, fields, expected):
    result = {}
    for record in (r for r in rows if r["kind"] == kind):
        address = tuple(record[field] for field in fields)
        if address in result:
            raise ValueError(f"duplicate {kind} address {address}")
        result[address] = record
    if result.keys() != set(expected):
        raise ValueError(f"incomplete or unexpected {kind} roster")
    return result


def score(raw, y, fit_y, subset, take, y_target, y_placebo):
    fit = m.unpack(raw["fit"],len(fit_y))
    original = m.unpack(raw["original"],len(y))
    changed = m.unpack(raw["target"],len(take))
    placebo = m.unpack(raw["placebo"],len(take))
    if np.sum(fit==fit_y) != raw["fit_correct"]:
        raise ValueError("stored fit count disagrees with keyed labels")
    if not np.array_equal(y[take],y_placebo) or not np.array_equal(1-y[take],y_target):
        raise ValueError("invalid target or placebo label association")
    return {"correct":int(np.sum(original==y)), "subset_correct":int(np.sum(original[subset]==y[subset])),
            "n":len(y), "subset_n":len(subset), "fit_correct":int(np.sum(fit==fit_y)),
            "fit_n":len(fit_y), "eligible":len(take), "both_correct":int(np.sum(
                (original[take]==y[take]) & (changed==y_target))),
            "target_flips":int(np.sum(original[take]!=changed)),
            "placebo_flips":int(np.sum(original[take]!=placebo)),
            "target_score_direction":raw["target_score_direction"],
            "placebo_score_direction":raw["placebo_score_direction"]}


def fraction(row, numerator, denominator):
    return Fraction(row[numerator],row[denominator])


def baseline(fit, val, task):
    truth = m.outcome(val,task)
    fit_y = m.outcome(fit,task)
    count_rule = tasks.count_rule if task=="xor" else m.copy_count
    count = count_rule(val)
    cur = readout.fit(m.inputs(fit)[:,-1],fit_y,2,m.PENALTY)
    prediction = cur.predict(m.inputs(val)[:,-1])
    if not np.array_equal(m.oracle(val, task),truth) or not np.array_equal(m.oracle(fit,task),fit_y):
        raise ValueError("explicit delay buffer disagrees with direct copy/parity labels")
    take,_,target,placebo=m.swaps(val,task)
    if not (np.array_equal(count_rule(target),count[take])
            and np.array_equal(count_rule(placebo),count[take])
            and np.array_equal(cur.predict(m.inputs(target)[:,-1]),prediction[take])
            and np.array_equal(cur.predict(m.inputs(placebo)[:,-1]),prediction[take])
            and np.array_equal(m.oracle(target,task),1-truth[take])
            and np.array_equal(m.oracle(placebo,task),truth[take])):
        raise ValueError("shortcut or oracle behavior violates the matched swap fixture")
    return {"n":len(truth), "count_correct":int(np.sum(count==truth)),
            "current_correct":int(np.sum(prediction==truth)), "oracle_correct":len(truth),
            "eligible":len(take), "count_both_correct":0, "current_both_correct":0,
            "oracle_both_correct":len(take), "oracle_target_flips":len(take), "oracle_placebo_flips":0}


def audit(rows):
    if (not rows or rows[-1]["kind"]!="complete"
            or sum(r["kind"]=="complete" for r in rows)!=1
            or any(r["kind"]=="failure" for r in rows)):
        raise ValueError("diagnostic run did not close successfully")
    roster = [(draw,*cell) for draw,cell in product(m.DRAWS,m.MATRIX)]
    fields = ("draw","width","family","mode")
    _ = exact_records(rows,"attempt",fields,roster)
    cells = exact_records(rows,"cell",fields,roster)
    splits = exact_records(rows,"split",("draw",),((d,) for d in m.DRAWS))
    outputs, controls = {}, {}
    addresses = set()
    for draw in m.DRAWS:
        row = splits[(draw,)]
        fit = m.split(draw,"fit",1024)
        val = m.split(draw,"validation",2048)
        for raw, reference, key in (("fit_bits",fit,"fit_hash"),("val_bits",val,"validation_hash")):
            if m.pack(reference.bits)!=row[raw] or reference.checksum!=row[key]:
                raise ValueError("split bits or hashes disagree with addressed examples")
        subset = m.nested_indices(val.bits)
        if subset.tolist()!=row["nested_ids"]:
            raise ValueError("invalid nested development roster")
        cases = {task:m.swaps(val.bits,task) for task in m.TARGETS}
        if {task:tasks.digest(*c) for task,c in cases.items()}!=row["swap_hashes"]:
            raise ValueError("swap hashes do not match addressed backgrounds")
        controls[draw] = {task:baseline(fit.bits,val.bits,task) for task in m.TARGETS}
        for width in m.WIDTHS:
            for part in ("fit","validation"):
                address=m.seed_for(draw,width,part)
                if address in addresses:
                    raise ValueError("independent intended noise addresses collide")
                addresses.add(address)
        for width,family,mode in m.MATRIX:
            cell = cells[draw,width,family,mode]
            ids = (draw,width,family,mode)
            graph = m.network_digest(m.make_network(draw,width))
            noise = {p:m.seed_for(draw,width,p)for p in ("fit","validation")} if family!="echo" else None
            axis = reservoir.rng(m.COHORT,draw,width,"bloch-axis").normal(size=(width,3))
            axis /= np.linalg.norm(axis, axis=-1, keepdims=True)
            if ((cell["fit_hash"],cell["validation_hash"],cell["graph_hash"],cell["uniform_keys"],cell["axis_hash"])
                    !=(fit.checksum,val.checksum,graph,noise,tasks.digest(axis))
                    or tuple(cell[k] for k in ("g","feedback","penalty")) != m.configuration(family,mode)):
                raise ValueError(f"cell provenance or configuration disagrees {ids}")
            if set(cell["scores"])!=m.TARGETS.keys():
                raise ValueError(f"invalid endpoint roster {ids}")
            for task,by_tier in cell["scores"].items():
                if by_tier.keys()!=set(m.expected_tiers(family)):
                    raise ValueError(f"incomplete representations {ids}/{task}")
                take,_,changed,placebo = cases[task]
                for tier,raw in by_tier.items():
                    outputs[*ids,task,tier] = score(raw,m.outcome(val.bits,task),m.outcome(fit.bits,task),
                        subset,take,m.outcome(changed,task),m.outcome(placebo,task))
    return cells, outputs, controls


def aggregate(out):
    results = {}
    for width,family,mode in m.MATRIX:
        for task,tier in product(m.TARGETS,m.expected_tiers(family)):
            points = [out[d,width,family,mode,task,tier] for d in m.DRAWS]
            results[f"{width}/{family}/{mode}/{task}/{tier}"] = {
                "accuracy":float(mean(fraction(p,"correct","n") for p in points)),
                "subset_accuracy":float(mean(fraction(p,"subset_correct","subset_n") for p in points)),
                "fit_accuracy":float(mean(fraction(p,"fit_correct","fit_n") for p in points)),
                **{field:float(mean(fraction(p,field,"eligible") for p in points))
                   for field in ("both_correct","target_flips","placebo_flips",
                                 "target_score_direction","placebo_score_direction")},
                "draws":dict(zip(m.DRAWS,points,strict=True))}
    return results


def competence(points, controls):
    accuracy = [fraction(p,"correct","n") for p in points]
    empirical = [fraction(c,"count_correct","n") for c in controls]
    threshold = max(m.copy_count_accuracy(), mean(empirical))+m.STEP
    both = mean(fraction(p,"both_correct","eligible") for p in points)
    flip = mean(Fraction(p["target_flips"]-p["placebo_flips"],p["eligible"]) for p in points)
    wins = sum(a>b for a,b in zip(accuracy,empirical,strict=True))
    predicates = {"mean_over_both_shortcuts":mean(accuracy)>=threshold,
                  "positive_draws":wins>=m.COVERAGE,"both_correct":both>=m.BOTH,
                  "flip_excess":flip>=m.FLIP_STEP}
    return {"passes":all(predicates.values()), "criteria":predicates, "mean":float(mean(accuracy)),
            "empirical_count":float(mean(empirical)), "analytical_count":float(m.copy_count_accuracy()),
            "threshold":float(threshold), "positive_draws":wins, "both_correct":float(both),
            "flip_excess":float(flip), "floor_flag":mean(accuracy)<=threshold,
            "ceiling_flag":mean(accuracy)>=m.CEILING,"remaining_positive_pp":float(100*(1-mean(accuracy))),
            "draws_at_ceiling":[d for d,a in zip(m.DRAWS,accuracy,strict=True) if a>=m.CEILING],
            "draw_accuracies":dict(zip(m.DRAWS,map(float,accuracy),strict=True))}


def assess_gain(out, better, worse):
    matched=[(out[d,*better],out[d,*worse]) for d in m.DRAWS]
    gaps=[fraction(a,"correct","n")-fraction(b,"correct","n") for a,b in matched]
    first=[a for a,b in matched]
    both=mean(fraction(a,"both_correct","eligible") for a in first)
    excess=mean(Fraction(a["target_flips"]-a["placebo_flips"],a["eligible"]) for a in first)
    return {"gain_pp":float(100*mean(gaps)), "draw_values_pp":[float(100*x) for x in gaps],
            "positive_draws":sum(g>0 for g in gaps), "control_both_correct":float(both),
            "control_flip_excess":float(excess),
            "supported":mean(gaps)>=m.STEP and sum(g>0 for g in gaps)>=m.COVERAGE
                        and both>=m.BOTH and excess>=m.FLIP_STEP}


def diagnostic_contrasts(out):
    result={}
    for width,family,mode in m.MATRIX:
        pairs=[("products","observed")]
        if family!="echo":
            pairs+=[("probability","observed"),("fixed_probability","observed"),
                    *((a,b) for a,b in product(("population","axis","bloch"),("probability","fixed_probability")))]
        for task,(a,b) in product(m.TARGETS,pairs):
            result[f"{width}/{family}/{mode}/{task}/{a}-{b}"] = assess_gain(
                out,(width,family,mode,task,a),(width,family,mode,task,b))
        if family!="echo" and mode=="closed":
            for task,tier in product(m.TARGETS,m.expected_tiers(family)):
                for a,b in (("closed","open"),("open","closed")):
                    result[f"{width}/{family}/{task}/{tier}/{a}-{b}"] = assess_gain(
                        out,(width,family,a,task,tier),(width,family,b,task,tier))
    return result


def precision(out,size):
    draws=[]
    metric="correct" if size==2048 else "subset_correct"
    for draw in m.DRAWS:
        a,b,c,d = [100*out[draw,w,f,"closed","lag1","observed"][metric]/size
                     for w,f in pairing.ENDPOINTS]
        draws.append({"draw":draw,"accuracies_pp":[a,b,c,d],"gaps_pp":[a-b,c-d],"interaction_pp":c-d-(a-b)})
    values=[x["interaction_pp"] for x in draws]
    sd=stdev(values)
    upper=sd*np.sqrt(5/chi2.ppf(.05,5))
    return {"draws":draws,"mean_interaction_pp":mean(values),"sd_pp":sd,
            "development_t95_halfwidth_pp":float(t.ppf(.975,5)*sd/np.sqrt(6)),
            "nominal_16_halfwidth_pp":float(t.ppf(.975,15)*sd/4),
            "upper_sd_16_halfwidth_pp":float(t.ppf(.975,15)*upper/4)}


def forecast(cells, terminal):
    previous=json.loads(Path("reports/PHASE_02_RESULTS.json").read_text())["forecast"]
    head = sum(max(row["scores"]["lag1"]["observed"]["head_s"] for row in cells.values()
                   if row["width"]==width) for width in m.WIDTHS)*16*7*2
    disk_kib=sum(int(row.split()[0]) for row in subprocess.check_output(
        ["du","-sk",".phase01",".phase02",".phase02b"]).splitlines())
    free=shutil.disk_usage(".").free
    cap_charge=terminal["elapsed_s"]+60
    full=previous["total_s"]+1+cap_charge+head
    baselines={"previous_envelope_s":previous["total_s"],"phase00_probe_allowance_s":1,
               "diagnostics_measured_s":terminal["elapsed_s"],"diagnostics_cpu_s":terminal["cpu_s"],
               "diagnostic_qa_allowance_s":60, "prior_2x_evaluation_s":previous["phase04_2x_s"],
               "additional_candidate_heads_2x_s":head,"full_envelope_s":full,"reserves_s":previous["reserve_s"],
               "prior_phase02_elapsed_s":previous["phase02_elapsed_s"],
               "peak_single_process_rss_bytes":terminal["peak_rss_bytes"],"new_disk_bytes":disk_kib*1024,
               "free_disk_bytes":free}
    baselines["fits_caps"]=bool(full<72*3600 and cap_charge<=m.CAP_SECONDS
                and terminal["peak_rss_bytes"]<3*2**30 and disk_kib*1024<=6*2**30 and free>=12*2**30
                and previous["phase02_elapsed_s"]+cap_charge<18*3600
                and max(previous["final_family_job_2x_s"].values())+head<5400
                and max(previous["development_family_elapsed_s"].values())+cap_charge<5400)
    return baselines


def disposable_rehearsal():
    """Exercise actual lag-1 fit/predict and keyed pair rejection on disposable records."""
    roster=[f"T{i:02}" for i in range(1,17)]
    specification={"cohort":"mock","roster":roster,"denominator":16,"data":{}}
    cells=[]
    for draw in roster:
        fit=tasks.episodes("mock","fit",f"02B-disposable-{draw}",32)
        validation=tasks.episodes("mock","score",f"02B-disposable-{draw}",16)
        record={"fit":fit.checksum,"score":validation.checksum,"widths":{}}
        specification["data"][draw]=record
        for width in (16,64):
            net=reservoir.make_network("xor","mock",f"02B-disposable-{draw}",width,2)
            graph=m.network_digest(net)
            fit_key=reservoir.seed("mock","02B-disposable",draw,width,"fit")
            score_key=reservoir.seed("mock","02B-disposable",draw,width,"score")
            coins=tasks.digest(reservoir.uniforms(score_key,validation.ids,tasks.BINS,width))
            record["widths"][str(width)]={"graph":graph,"uniforms":coins}
            for arm in ("C","D"):
                train=reservoir.run(fit.inputs,net,arm,fit_key,fit.ids,m.G,m.R)
                val=reservoir.run(validation.inputs,net,arm,score_key,validation.ids,m.G,m.R)
                pred=readout.fit(train,m.outcome(fit.bits,"lag1"),2,m.PENALTY).predict(val)
                correct=int(np.sum(pred==m.oracle(validation.bits,"lag1")))
                cells.append(pairing.Cell(draw,width,arm,correct,len(pred),validation.checksum,
                                          fit.checksum,graph,coins))
    analysis=pairing.paired(cells[::-1],specification,"02B-disposable")
    invalid=[cells[1:],cells+[cells[0]],
             [replace(cells[0],uniform_hash="0"*64),*cells[1:]],
             [replace(cells[0],example_hash="0"*64),*cells[1:]],
             [replace(cells[0],correct=-1),*cells[1:]]]
    for bad in invalid:
        try:
            pairing.paired(bad,specification)
        except ValueError:
            continue
        raise AssertionError("invalid mock candidate roster accepted")
    return {"scope":"disposable lag-1 rehearsal; no held-out files or final seeds",
            "cells":len(cells),"mutations_rejected":len(invalid),"analysis":analysis}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger",type=Path)
    args=parser.parse_args()
    with args.ledger.open() as handle:
        rows=[json.loads(line) for line in handle]
    cells,points,controls=audit(rows)
    gates={}
    for width,family,mode in m.MATRIX:
        if mode=="closed":
            gates[f"{width}/{family}"]=competence(
                [points[d,width,family,mode,"lag1","observed"] for d in m.DRAWS],
                [controls[d]["lag1"] for d in m.DRAWS])
    mandatory=[gates[f"{w}/{f}"] for w,f in pairing.ENDPOINTS]
    passed=all(c["passes"] for c in mandatory)
    ceiling=any(c["ceiling_flag"] for c in mandatory)
    forecast_result=forecast(cells,rows[-1])
    print(json.dumps({"gate":gates,"mandatory_pass":passed,"ceiling_blocks":ceiling,
        "recommend_candidate":passed and not ceiling and forecast_result["fits_caps"],
        "controls":controls,"profiles":aggregate(points),"contrasts":diagnostic_contrasts(points),
        "precision":{n:precision(points,n) for n in (1024,2048)},"forecast":forecast_result,
        "mock":disposable_rehearsal()},indent=2,allow_nan=False))


if __name__=="__main__":
    main()
