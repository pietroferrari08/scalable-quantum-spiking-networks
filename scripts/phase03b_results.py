"""Verify Phase 03B archives and export registered statistics and figure inputs."""

import argparse
from collections import defaultdict
import csv
import gzip
import json
from itertools import pairwise
from pathlib import Path
import resource
import time
import sys

import h5py
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqsn import extension_records as records, scaling, tasks
from sqsn.population import DRAWS, TARGETS, FAMILIES, WIDTHS, LADDER, predict, score, unpack
from sqsn.population_stats import (accuracy, audit_evidence, bootstrap_index, cell_key, expected, fixed_contrasts, interval,
                                   matched, natural_delta, signal)

NAMES = {"C":"Coherent","D":"Dephased","nonlinear":"Nonlinear Bernoulli",
         "adaptive":"Adaptive logistic","lif":"LIF","echo":"Echo","reset":"Coherent reset"}


def ratios(vector):
    return 100*np.asarray(vector[1:],dtype=float)/vector[0]


def curve_rows(grid):
    db = defaultdict(dict)
    for (draw,n,f,mode), row in grid.items():
        for result in row["results"]:
            kind = result["kind"]
            tier = result["tier"]
            if kind=="baseline":
                key = ("task-control",n,0,f,mode,kind,tier,1024)
            else:
                m, prefix = result["m"], result["prefix"]
                keys = [("fixed",n,m,f,mode,kind,tier,prefix)] if n==128 and mode=="closed" and f in FAMILIES else []
                if m in (16,n):
                    keys.append(("natural",n,m,f,mode,kind,tier,prefix))
                for key in keys:
                    db[key].setdefault(draw,[]).append(result)
                continue
            db[key].setdefault(draw,[]).append(result)
    bootstrap = bootstrap_index(len(DRAWS))
    for key, replicates in sorted(db.items()):
        if set(replicates)!=set(DRAWS):
            raise ValueError(f"incomplete decoding curve at {key}")
        for cohort in ("fit","validation","nested"):
            v = np.stack([np.mean([ratios(row[cohort]) for row in replicates[d]],axis=0) for d in DRAWS])
            for i,label in enumerate(TARGETS):
                s = interval(v[:,i],bootstrap)
                yield [*key,cohort,label,s["mean"],*s["t95"],*s["bootstrap95"],s["sd"],*s["draws"]]
            s = interval(v[:,:4].mean(1),bootstrap)
            yield [*key,cohort,"copy_mean",s["mean"],*s["t95"],*s["bootstrap95"],s["sd"],*s["draws"]]


def archive_parameters(path, row):
    """Verify fitted weights and masks on saved raw terminal witnesses."""
    total=0
    with h5py.File(path,"r") as h5:
        val_n = row["identity"]["size"][1]
        width = row["identity"]["width"]
        for item in row["results"]:
            if item["kind"]=="baseline":
                continue
            m, tier = item["m"],item["tier"]
            units = h5[f'masks/{m}-{item["mask"]}'][...]
            name = "spike" if tier=="rate" else tier
            witness = h5[f"validation/witness/{name}"][...]
            channels = witness.shape[1]//width
            features = witness[:,(units[:,None]*channels+np.arange(channels)).ravel()]
            if tier=="rate":
                features=features.sum(1,keepdims=True)
            if item["kind"]=="projected":
                features = features @ (h5["projection"][...][units]/np.sqrt(m))
            group = h5[item["head"].get("shared_with",item["group"])+"/model"]
            active, mean, scale, weights, intercept = (
                group[k][...] for k in ("active","mean","scale","weights","intercept"))
            head = scaling.Heads(mean,scale,active,weights,intercept,not active.any())
            prediction, ties = predict(score(head,features))
            expected = unpack(h5,item["group"]+"/validation",val_n)[:len(features)]
            np.testing.assert_array_equal(prediction,expected)
            np.testing.assert_array_equal(ties,unpack(
                h5,item["group"]+"/validation_ties",val_n)[:len(features)])
            total+=prediction.size
    return total


def verify_sampling_archive(path, row):
    """Check repeated histories independently of the driver's covariance helper."""
    with h5py.File(path,"r") as h5:
        names = ("spike",) if row["identity"]["family"]=="echo" else ("spike","p")
        for name in names:
            units = row["identity"]["width"]
            array = h5[f"repetitions/{name}"][...].reshape(64,8,units)
            if row["identity"]["family"] in ("lif","echo"):
                if not np.array_equal(array,np.broadcast_to(array[:,:1],array.shape)):
                    raise ValueError("deterministic repetitions must agree exactly within each input")
            residuals = np.concatenate([group-group.mean(axis=0,keepdims=True) for group in array])
            calculated = residuals.T@residuals/(64*7)
            saved = h5[f"covariance/within_{name}"][...]
            np.testing.assert_allclose(calculated,saved,atol=1e-12,rtol=0)
            if name == "p":
                expected_coin = np.mean(array*(1-array),axis=(0,1))
                np.testing.assert_allclose(expected_coin,h5["covariance/conditional_coin"][...],atol=1e-12,rtol=0)
    for item in row["diagnostics"]["mask_scores"].values():
        if "sampling_variance" in item:
            k1=item["sampling_variance"]["1"]
            if any(v!=0 for v in k1["fixed_first_expected"]) or max(k1["fixed_first_observed"])>1e-24:
                raise ValueError("fixed-first K=1 conditional variance fixture mismatch")


def collected(root, purpose):
    directory = root/purpose
    rows, locations = [], {}
    for state in sorted(directory.glob("*/completed.json")):
        row=records.read_json(state)
        key=cell_key(row)
        if key in locations:
            raise ValueError(f"duplicate archive pointer {key}")
        row["checkpoint_path"] = str((state.parent/row["attempt"]/"evidence.h5").relative_to(root))
        locations[key] = root/row["checkpoint_path"]
        rows.append(row)
    return rows, locations


def uncertainty(grid, widths):
    rows = {}
    for n in widths:
        for f in FAMILIES:
            cell = [grid[d,n,f,"closed"] for d in DRAWS]
            for m in sorted({16,n}|({32,64} if n==128 else set())):
                for tier in ("p","spike") if f!="echo" else ("spike",):
                    senses = {task:signal(cell,m,tier,j) for j,task in enumerate(TARGETS)}
                    for rec in senses.values():
                        rec["basic_signal"] = all(v for k,v in rec["criteria"].items()
                                                  if k!="strict_empirical_wins")
                        rec["floor"] = rec["accuracy"]<=max(rec["analytic"],rec["empirical_count"])
                        rec["ceiling"] = rec["accuracy"]>=95
                    rows[f"{n}/{m}/{f}/{tier}"] = senses
    return rows


def get_population(grid):
    for (d,w,f,mode), row in sorted(grid.items()):
        diag=row["diagnostics"]
        native=row["trace"]["native_bin_mean"]
        populations = diag["population"]
        deterministic = f in ("lif","echo")
        def block_summary(key):
            if deterministic:
                return [None,None,None]
            values = [v for v in populations["spike"][key] if v is not None]
            if len(values)<2:
                return [None,None,None]
            return [min(values),max(values),float(np.std(values,ddof=1)/np.sqrt(len(values)))]
        for tag, observed in diag["mask_scores"].items():
            m, idx = map(int,tag.split("-"))
            spike=observed["spike"]
            prob=observed.get("p",{})
            shuf=observed["shuffled_spike"]
            repeat_fields = [spike["pr"],prob.get("pr"),shuf["pr"],spike["pair_r"],
                             prob.get("pair_r"),shuf["pair_r"]]
            # An exactly identical repeated output has zero within-input SD. Centering
            # with a computed mean can leave roundoff in the legacy worker's covariance.
            if deterministic:
                repeat_fields = [None]*len(repeat_fields)
            vals = [d,w,m,idx,f,mode,*repeat_fields,diag["population"]["spike"]["marginal"]["pr"],
                    diag["population"].get("p",{}).get("marginal",{}).get("pr"),
                    diag["coin_pr"] if "coin_pr" in diag else None, diag["within_rank_bound"],
                    diag["fit_silent_fraction"],diag["fit_always_on_fraction"],diag.get("terminal_p_extreme"),
                    native[-1], float(np.mean(native)),row["terminal_feedback_rms"]]
            yield vals+[r.get("snr") if r else None for r in observed["class_discrimination"]]+(
                block_summary("background_block_pr")+block_summary("background_block_pair_r"))


def write_csv(file, header, rows):
    def writer(handle):
        import io
        stream = io.TextIOWrapper(handle,encoding="utf-8",newline="")
        output = csv.writer(stream,lineterminator="\n")
        output.writerow(header)
        output.writerows(rows)
        stream.flush()
        stream.detach()
    records.atomic(file,writer)


def ledger(root):
    return [json.loads(line) for line in (root/"events.jsonl").read_text().splitlines()]


def validate_event_archive(root, rows):
    events=ledger(root)
    done = {r["case"]:r for r in events if r["kind"]=="verified_completion"}
    for row in rows:
        p = Path(row["checkpoint_path"]).parent.parent
        result = root/p/"completed.json"
        event=done[str(p)]
        if records.digest(result)!=event["result_sha"] or row["evidence"]["sha256"]!=event["evidence_sha"]:
            raise ValueError(f"supervisor integrity mismatch {p}")
    return events


def export(root, out, previous=None):
    started = time.perf_counter()
    main, paths=collected(root,"science")
    benchmarks, bench_paths=collected(root,"bench")
    if not (root/"closure.json").exists():
        raise ValueError("scientific supervisor still active")
    science_terminal=records.read_json(root/"closure.json")
    resource_terminal=(records.read_json(root/"resource_closure.json")
                       if (root/"resource_closure.json").exists() else None)
    terminal=resource_terminal or science_terminal
    events = validate_event_archive(root, [*main,*benchmarks])
    allocation=records.read_json(root/"allocation.json")
    if any(records.digest(Path(name))!=fingerprint for name,fingerprint in allocation["inputs"].items()):
        raise ValueError("registered scientific source no longer matches the executed manifest")
    if resource_terminal and records.digest(Path("scripts/phase03b_wider_resources.py"))!=resource_terminal["source_sha256"]:
        raise ValueError("resource continuation source no longer matches its recorded fingerprint")
    for row in benchmarks:
        path=bench_paths[cell_key(row)]
        if records.digest(path)!=row["evidence"]["sha256"] or path.stat().st_size!=row["evidence"]["bytes"]:
            raise ValueError("dummy-label resource archive checksum failure")
    grid = matched([r for r in main if cell_key(r)[1]<=128],expected(None))
    width_checkpoints, partial = [], []
    for width in LADDER:
        cells = [r for r in main if cell_key(r)[1]==width]
        if len(cells)==len(expected(width)):
            grid.update(matched(cells,expected(width)))
            width_checkpoints.append(width)
        elif cells:
            partial.append({"width":width,"found":len(cells),"expected":len(expected(width))})
    sampled_readouts, packed_decisions = 0, 0
    for row in main:
        key = cell_key(row)
        packed_decisions += audit_evidence(paths[key],row)
        if key[0]=="M01" and key[2] in ("C","D","lif","echo") and key[3]=="closed":
            sampled_readouts+=archive_parameters(paths[key],row)
            verify_sampling_archive(paths[key],row)
        elif key[2] in ("lif","echo"):
            verify_sampling_archive(paths[key],row)
    widths = (*WIDTHS,*width_checkpoints)
    core = fixed_contrasts(grid)
    natural = {f"{a}-{b}":natural_delta(grid,a,b) for a,b in {(16,128),*pairwise(widths)}}
    evidence_keys = ("draw","network","observed","mask","family","feedback","spike_within_pr","p_within_pr",
                     "shuffled_spike_pr","spike_within_pair_r","p_within_pair_r","shuffled_spike_pair_r",
                     "spike_marginal_pr","p_marginal_pr","conditional_coin_pr","rank_bound","silent_units",
                     "always_on_units","extreme_probabilities","native_last_bin","native_mean_over_bins",
                     "terminal_feedback_rms",*(f"snr_{task}" for task in TARGETS),
                     "full_width_pr_block_min","full_width_pr_block_max","full_width_pr_block_se",
                     "full_width_pair_r_block_min","full_width_pair_r_block_max","full_width_pair_r_block_se")
    write_csv(out/"PHASE_03B_POPULATION.csv",evidence_keys,get_population(grid))
    curve_keys=("design","network","observed","family","feedback","kind","tier","fit_n",
                "partition","target","mean","t95_lo","t95_hi","bootstrap95_lo","bootstrap95_hi","sd",*DRAWS)
    write_csv(out/"PHASE_03B_CURVES.csv",curve_keys,curve_rows(grid))
    evidence_summary = [{"identity":r["identity"],"sha256":r["evidence"]["sha256"],"bytes":r["evidence"]["bytes"],
                         "local_path":r["checkpoint_path"],"graph":r["graph"],"masks":r["masks"],
                         "fit_hash":r["fit_split"],"validation_hash":r["validation_split"],"nested_hash":r["nested_sha"],
                         "rng":r["rng"],"replay":r["replay"]} for r in (*main,*benchmarks)]
    stage_rows = []
    for row in (*main,*benchmarks):
        time_data = row["timing"]
        stages = time_data["stages"]
        stage_rows.append([*cell_key(row),row["identity"]["purpose"],row["layout"],time_data["elapsed_s"],
                           time_data["cpu_s"],time_data["updates"],time_data["updates"]/time_data["elapsed_s"],
                           time_data["peak_rss_bytes"],time_data["terminal_working_bytes"],row["evidence"]["bytes"],
                           *(stages.get(k,0) for k in ("simulation","features","fit","score","covariance",
                                                       "archive_inner","solver_audit"))])
    staged = ("simulation","features","fit_and_parameter_io","score","covariance","decision_io","solver_audit")
    write_csv(out/"PHASE_03B_RESOURCES.csv",("draw","width","family","feedback","purpose","layout","wall_s","cpu_s",
              "updates","updates_per_wall_s","rss_bytes","terminal_working_bytes","archive_bytes",
              *(s+"_s" for s in staged)),stage_rows)

    def archive_line(items,file):
        data = b"".join((json.dumps(x,sort_keys=True,allow_nan=False,separators=(",",":"))+"\n").encode() for x in items)
        records.atomic(file,lambda handle:handle.write(gzip.compress(data,mtime=0)))

    archive_line(main,out/"PHASE_03B_DEVELOPMENT.jsonl.gz")
    trace_path=out/"PHASE_03B_EXECUTION.jsonl.gz"
    prior_events = ledger(previous) if previous else []
    archive_line([*({"allocation":"initial",**x} for x in prior_events),
                  *({"allocation":"production",**x} for x in events)],trace_path)
    evidence = {"allocation":allocation,
                "initial_allocation":records.read_json(previous/"allocation.json") if previous else None,
                "initial_closure":records.read_json(previous/"closure.json") if previous else None,
                "closure":terminal,"science_closure":science_terminal,"resource_closure":resource_terminal,
                "registered_splits":records.read_json(root/"registered_splits.json"),
                "fixtures":{p.parent.name:records.read_json(p) for p in root.glob("fixtures/*/verified.json")},
                "inventory":evidence_summary,"execution_records_sha256":records.digest(trace_path),
                "scientific_records_sha256":records.digest(out/"PHASE_03B_DEVELOPMENT.jsonl.gz")}
    evidence_path=out/"PHASE_03B_PROVENANCE.json"
    records.write_json(evidence_path,evidence)
    planned=core["contrasts"]["validation"]["pooled_CD"]
    thresholds={"delta":2,"spike_gain":2,"probability_gain":-2}
    discordance={k:(planned[k]["pooled"]["t95"][0]>cut)!=(planned[k]["pooled"]["bootstrap95"][0]>cut)
                 for k,cut in thresholds.items()}
    by_family = {}
    for f in FAMILIES:
        rows = [r for r in main if r["identity"]["family"]==f]
        by_family[f]={"cases":len(rows),"science_wall_s":sum(r["timing"]["elapsed_s"] for r in rows),
                      "science_cpu_s":sum(r["timing"]["cpu_s"] for r in rows),
                      "archive_bytes":sum(r["evidence"]["bytes"] for r in rows)}
    summary = {"closure":terminal,"science_closure":science_terminal,"resource_closure":resource_terminal,
               "completed_main_cases":len(expected(None)),
               "complete_optional_widths":width_checkpoints,"partial_optional_widths":partial,"widths":widths,
               "controls":by_family,"t_bootstrap_threshold_disagreement":discordance,"fixed":core,
               "natural":natural,"signal_flags":uncertainty(grid,widths),
               "wider_feasibility":{p.stem:records.read_json(p) for p in root.glob("admission-*.json")},
               "wider_science_gates":{p.stem:records.read_json(p) for p in root.glob("exploratory-*.json")},
               "width_stops":[e for e in events if e["kind"] in ("ladder_stop","resource_ladder_stop")],
               "verified_packed_decisions":packed_decisions,"verified_witness_readout_decisions":sampled_readouts,
               "audit_elapsed_s":time.perf_counter()-started,
               "audit_cpu_s":resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime,
               "audit_peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    records.write_json(out/"PHASE_03B_RESULTS.json",summary)
    print(json.dumps({k:summary[k] for k in ("completed_main_cases","complete_optional_widths",
                                            "verified_packed_decisions","audit_elapsed_s")},sort_keys=True))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--previous",type=Path)
    args=parser.parse_args()
    export(args.run,args.out,args.previous)


if __name__=="__main__":
    main()
