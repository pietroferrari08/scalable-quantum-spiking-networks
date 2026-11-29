"""Reconcile an ended extension and deterministically price the proposed roster."""

import argparse
from collections import Counter
from datetime import datetime
import gzip
from hashlib import sha256
import itertools
import json
import math
from pathlib import Path
import statistics
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.phase03a_watchdog import CAP, FAMILIES, GIB, JOBS, MIX, SUSTAIN, discontinuity
from sqsn import extension_records as records, scaling, scaling_extension as extension
from sqsn.scaling_pilot import FIT, PURPOSE, VALIDATION, rss

WIDTHS = (16, 32, 64, 128)
PAST_AND_RESERVES = 71321.763
PAST_DEVELOPMENT = 5470.763
PAST_STRATEGY_C = 2880
MIB = 2**20


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rate(row):
    return row["updates"] / row.get("worker_elapsed_s", row.get("elapsed_s"))


def stats(values):
    return {"min": min(values), "median": statistics.median(values), "max": max(values)}


def inspect_panel(row, attempt, old, family):
    chosen = scaling.nested_masks(128, PURPOSE)
    actual = row["panel_masks"]
    intended = [(m, mask) for m, masks in chosen.items() for mask in masks]
    require(len(actual) == len(intended), f"{family}: incomplete masks")
    for rec, (m, mask) in zip(actual, intended, strict=True):
        require(rec["m"] == m and rec["ids"] == mask.tolist() and
                rec["mask_sha256"] == extension.array_key(mask), f"{family}: incorrect nested mask")
        tiers = ("observed",) if family == "echo" else ("observed", "probability", "K4", "K16")
        fields = {f"{tier}/{prefix}" for tier in tiers for prefix in extension.PREFIXES}
        fields |= {"projected/observed"}
        if family != "echo":
            fields |= {"projected/probability"}
        require(set(rec["fits"]) == fields, f"{family}: incomplete fitted tiers")
    require(row["logical_replay_count"] == 10 and row["unique_replay_count"] == 6, "replay cardinality")
    swaps = row["logical_replay"]
    for a, b, reverse in (("lag4", "xor", False), ("lag1", "lag2", True)):
        require(swaps[a]["eligible_and_donor"] == swaps[b]["eligible_and_donor"], "donor alignment")
        require(all(swaps[a][x] == swaps[b][y] for x, y in (
            (("target", "placebo"), ("placebo", "target")) if reverse else (
                ("target", "target"), ("placebo", "placebo")))), "replay roles")
    required = ("observed", "p", "coin", "K")
    covariance = row["covariance"]
    if family != "echo":
        for mask in range(13):
            rec = covariance[str(mask)]
            require(all(k in rec for k in required) and set(rec["K"]) == {"1", "4", "16"}, "variance schema")
            require(max(rec["K"]["1"]["measured_fixed_first"]) <= 1e-24, "fixed first K=1 variance")
    if family == "lif":
        require(row["lif_prob_equals_spike_and_k"] and covariance["probability_pr"] == covariance["observed_pr"]
                and covariance["coin_pr"] is None, "LIF native gap")
    baseline = old[(128, family, "dense", "closed", False)]
    previous = Path(".phase03a") / baseline["witness"]["file"]
    residuals = {}
    with np.load(attempt / "witness.npz", allow_pickle=False) as now, np.load(previous, allow_pickle=False) as ref:
        np.testing.assert_array_equal(now["example_ids"], ref["example_ids"])
        for key in ref.files:
            if key not in ("example_ids", "bin_history_sample"):
                a, b = now["ordinary_"+key], ref[key]
                tolerance = (0 if key in ("observed", "rate") and family != "echo" else
                             1e-10 if key in ("XYZ", "Z", "axis", "state") else 1e-12)
                np.testing.assert_allclose(a, b, atol=tolerance, rtol=0)
                residuals[key] = float(np.max(abs(a-b)))

    # Independent dense/default multiplication for each logical target and placebo.
    # Verify a deliberately non-32-aligned subset against each full cached replay.
    from sqsn import mechanistic, reservoir, tasks
    score = tasks.episodes("mock", "score", PURPOSE, VALIDATION)
    network = reservoir.make_network("xor", PURPOSE, "P01", 128, 2)
    gain, recurrent, _ = extension.GAIN[family]
    address = reservoir.seed(PURPOSE, 128, "validation", "history")
    extra_address = reservoir.seed(PURPOSE, 128, "validation", "extra-terminal")
    for target, rec in swaps.items():
        ids, donor, av, pv = mechanistic.swaps(score.bits, target)
        roster = score.ids[ids]
        require(rec["eligible_and_donor"] == extension.array_key(roster, donor), "rebuilt donor roster")
        subset = np.r_[0:3, len(roster)//2, len(roster)-3:len(roster)][::-1]
        for role, frames in (("target", av), ("placebo", pv)):
            key = extension.array_key(roster, frames)
            require(rec[role] == key, "rebuilt replay key")
            path, = (attempt.parent / "checkpoints").glob(f"replay-*-{key[:16]}.npz")
            observed, (_, probability, _) = reservoir.run(
                mechanistic.inputs(frames[subset]), network, family, address, roster[subset], gain, recurrent, terminal=True)
            with np.load(path, allow_pickle=False) as cache:
                np.testing.assert_allclose(observed, cache["observed"][subset], rtol=0,
                                           atol=1e-12 if family == "echo" else 0)
                if probability is not None:
                    np.testing.assert_allclose(probability, cache["probability"][subset], rtol=0, atol=1e-12)
                    extra = scaling.terminal_means(probability, observed, extra_address, roster[subset])
                    for k in (4, 16):
                        np.testing.assert_array_equal(extra[k], cache[f"K{k}"][subset])
    return residuals


def workload(old, measured, sustained, row):
    """Stage projections at the two planned score sizes with explicit proxies."""
    def measured_multiplier(stage):
        return max(1., *(v[stage]["max"]/v["early_median_s"][stage] for v in sustained.values()))
    factors = {name: measured_multiplier(name) for name in ("dynamics", "decoder", "archive_and_other", "total")}
    fit_rows, eval_rows = FIT, row
    grid = []
    for width, family in itertools.product(WIDTHS, FAMILIES):
        for mode in ("closed", "open") if family in ("C", "D") else ("closed",):
            if mode == "closed" and width == 128:
                key = f"panel-{family}"
                observed = measured[key]
                stages = project_new(observed, eval_rows)
                basis = f"{key}; integrated natural plus panel"
            elif mode == "open" and width == 128:
                key = f"open-{family}"
                stages = project_new(measured[key], eval_rows)
                basis = key
            else:
                legacy = [old[(width, family, m, "closed", False)] for m in ("dense", "csr")]
                stages = project_old(legacy, eval_rows, width > 16)
                basis = "slower stage across archived layouts; single-mask archive plus allowance for three"
                if mode == "open":
                    open128 = project_new(measured[f"open-{family}"], eval_rows)
                    stages = {k: max(value, open128[k]) for k, value in stages.items()}
                    basis = "stage-wise max of width-128 open and same-width closed proxies"
            grid.append(make_cell(width, family, mode, stages, basis, factors))
    for mode in ("open", "closed"):
        stages = project_old([old[(16, "reset", "csr", mode, False)]], eval_rows, False)
        grid.append(make_cell(16, "reset", mode, stages, "direct reset timing; size projection", factors))
    by_family = {family: sum(cell["with_2x_s"] for cell in grid if cell["family"] == family)
                 for family in (*FAMILIES, "reset")}
    return {"fit_n": fit_rows, "score_n": eval_rows, "cells": grid, "slowdown_factors": factors,
            "uniform_stress_factor": max(factors.values()),
            "uniform_stress_s_per_draw": sum(2*max(factors.values())*sum(cell["stages_s"].values()) for cell in grid),
            "by_family_s": by_family, "sum_per_draw_s": sum(by_family.values()),
            "max_single_cell_s": max(cell["with_2x_s"] for cell in grid)}


def unseparated_time(row):
    """Bound covariance plus other work from whole-case wall and disjoint timers."""
    keys = ("simulate", "features", "sampling", "fit", "score",
            "archive", "checkpoint_write", "checkpoint_read")
    return max(0., row["worker_elapsed_s"]-sum(row[k] for k in keys))


def project_new(t, score_n):
    # 64×8 covariance and the full fit stay fixed. Budget every score set
    # at its full possible eligibility, even though observed eligibility was ~1/2.
    measured_episodes = sum(stage["count"] for stage in t["trajectory_sets"])
    maximum_episodes = FIT+512+(1+t["unique_replay_count"])*score_n
    sim_scale = max(1., maximum_episodes/measured_episodes)
    scoring_factor = max(1., math.ceil(score_n/VALIDATION)*2.)
    return {"dynamics": sim_scale*(t["simulate"]+t["features"]+t["sampling"]),
            "fit": t["fit"], "score": scoring_factor*t["score"],
            "archive": sim_scale*(t["archive"]+t["checkpoint_write"]),
            "covariance_and_other": sim_scale*max(.01, unseparated_time(t))}


def project_old(rows, score_n, extra_masks):
    # Retain the larger measured workload and bound eligibility without assuming
    # unseen seed distributions. Archived scores still include all ten logical sets.
    # One extra full decoder timing per added fixed mask prices the omitted heads.
    upper = FIT+512+11*score_n+32
    maxima = {}
    for row in rows:
        count = row["updates"]/(24*row["width"])
        multiplier = max(1., upper/count)
        overhead = max(.01, row["elapsed_s"]-sum(row[n] for n in (
            "simulation_s", "fixed_features_s", "fit_s", "score_s", "covariance_s", "archive_s")))
        stage = {"dynamics": multiplier*(row["simulation_s"]+row["fixed_features_s"]),
                 "fit": (4 if extra_masks else 1)*row["fit_s"],
                 "score": max(1., 2*score_n/VALIDATION)*(4 if extra_masks else 1)*row["score_s"],
                 "covariance_and_other": row["covariance_s"]+overhead,
                 "archive": multiplier*row["archive_s"]}
        maxima = {k: max(v, maxima.get(k, 0)) for k, v in stage.items()}
    return maxima


def make_cell(width, family, mode, stages, basis, factors):
    # Count argmax/tie packing, label-only controls, manifest joins and extra
    # status writes separately from the measured simulation and margin timings.
    stages.update({"process_and_manifest_allowance": .3, "controls_and_signed_records_allowance": .5})
    adjusted = {
        "dynamics": stages["dynamics"]*factors["dynamics"],
        "decoder": (stages["fit"]+stages["score"])*factors["decoder"],
        "archive_and_other": (stages["archive"]+stages["covariance_and_other"])*factors["archive_and_other"],
        "fixed_allowances": (stages["process_and_manifest_allowance"]+
                             stages["controls_and_signed_records_allowance"])*factors["total"],
    }
    return {"width": width, "family": family, "mode": mode, "basis": basis, "stages_s": stages,
            "slowdown_adjusted_s": adjusted, "with_2x_s": 2*sum(adjusted.values())}


def audit(root, report, raw):
    started = records.read_json(root / "allocation.json")
    closure = records.read_json(root / "closure.json")
    events = list(map(json.loads, (root / "events.jsonl").read_text().splitlines()))
    completed = {}
    actual = {}
    secondaries = []
    manifest = started["manifest"]
    inputs = started["inputs"]
    require(sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest() == manifest and
            all(records.digest(Path(name)) == checksum for name, checksum in inputs.items()),
            "source or input fingerprints differ from the release")
    old = extension.check_old()
    for match in sorted(root.glob("cases/*/attempt-*")):
        attempt = str(match.relative_to(root))
        entry = {"kind": "attempt_record", "attempt": attempt}
        for name in ("launch", "exit", "result"):
            path = match / f"{name}.json"
            if path.exists():
                entry[name] = records.read_json(path)
        if "result" in entry:
            result = entry["result"]
            key = result["key"]
            exit_info = entry.get("exit", {})
            recoverable = exit_info.get("reason") == "abrupt supervisor exit, OS status unavailable"
            if exit_info.get("exit_status") != 0 and not recoverable:
                secondaries.append(entry)
                continue
            require(key not in completed and result["manifest"] == manifest, "result provenance and uniqueness")
            require(all(records.digest(match / a) == checksum for a, checksum in result["artifacts"].items()),
                    "attempt witness digest")
            verifies = [e for e in events if e["kind"] == "verified_completion" and e["attempt"] == attempt]
            result_hash = records.digest(match / "result.json")
            require(verifies and all(e["result_sha256"] == result_hash for e in verifies),
                    "result and supervisor ledger digest mismatch")
            completed[key] = result["timing"]
            actual[key] = match
        secondaries.append(entry)
    stages = []
    stage_paths = sorted(root.glob("cases/*/checkpoints/*.npz.json"))
    require(len(stage_paths) == len(list(root.glob("cases/*/checkpoints/*.npz"))), "orphan stage payload")
    for sidecar in stage_paths:
        rec = records.read_json(sidecar)
        npz = sidecar.with_suffix("")
        require(records.digest(npz) == rec["sha256"] and npz.stat().st_size == rec["bytes"]
                and rec["identity"]["manifest"] == manifest, "stage integrity or manifest")
        stages.append({"kind": "stage_record", "file": str(npz.relative_to(root)), **rec})

    selftest = root / "selftest"
    proof = records.read_json(selftest / "verified.json") if (selftest / "verified.json").exists() else {}
    for path, checksum in proof.items():
        target = selftest / path
        require(records.digest(target) == checksum, "disposable watchdog artifact digest")
        value = records.read_json(target) if target.suffix == ".json" else None
        secondaries.append({"kind": "watchdog_test_artifact", "file": path, "sha256": checksum, "record": value})
    terminal, = [event for event in events if event["kind"] == "allocation_end"]
    require(all(terminal[key] == value for key, value in closure["end"].items()),
            "terminal event and durable closure carry different clocks")
    raw_records = ({"kind": "allocation", **started}, *events, *secondaries, *stages,
                   {"kind": "durable_closure", **closure})
    content = b"".join((json.dumps(item, sort_keys=True, allow_nan=False)+"\n").encode()
                       for item in raw_records)
    records.atomic(raw, lambda handle: handle.write(gzip.compress(content, mtime=0)))

    missing = [key for key in JOBS if key not in completed]
    report_data = {"durable_closure": closure, "terminal_event": terminal, "allocation_start": started["start"],
                   "cap_s": CAP, "completed_priority_cases": sorted(set(completed).intersection(JOBS)),
                   "missing_priority_cases": missing, "archived_previous_cases": len(old),
                   "verified_stages": len(stages), "evidence_sha256": records.digest(raw),
                   "watchdog_disposable_recovery": bool(proof), "events": dict(Counter(e["kind"] for e in events))}
    if missing or closure["status"] != "complete":
        records.write_json(report, report_data)
        return report_data
    require(closure["within_cap"] and proof, "external timing or recovery gate")
    panel_residuals = {f: inspect_panel(completed[f"panel-{f}"], actual[f"panel-{f}"], old, f) for f in FAMILIES}
    sustained_end, = [e for e in events if e["kind"] == "sustain_complete"]
    series = sustained_end["series"]
    sustained_start, = [e for e in events if e["kind"] == "sustain_start" and e["series"] == series]
    window = [e for e in events if sustained_start["continuous_ns"] <= e["continuous_ns"] <= sustained_end["continuous_ns"]]
    require(all(not discontinuity(a, b) for a, b in itertools.pairwise(window)), "sustained clock gap")
    require(sustained_end["elapsed_s"] >= SUSTAIN and sustained_end["worker_active_s"] >= SUSTAIN,
            "short sustained duration")
    cycle_keys = [f"{MIX[i % len(MIX)]}-s{series:02d}-{i+1:04d}"
                  for i in range(sustained_end["cases"])]
    observed_keys = {key for key in completed if key.startswith("cycle-") and key.split("-")[-2] == f"s{series:02d}"}
    require(observed_keys == set(cycle_keys), "cycle roster")
    cycle_rows = {key: completed[key] for key in cycle_keys}
    sustained = {}
    for tag in MIX:
        rows = [row for key, row in cycle_rows.items() if key.startswith(tag+"-")]
        spectra = {"total": [x["worker_elapsed_s"] for x in rows],
                   "dynamics": [x["simulate"]+x["features"]+x["sampling"] for x in rows],
                   "decoder": [x["fit"]+x["score"] for x in rows],
                   "archive_and_other": [x["archive"]+unseparated_time(x) for x in rows]}
        comparators = {k: statistics.median(v[:4]) for k, v in spectra.items()}
        slowdown = max(1., *(max(v)/comparators[k] for k, v in spectra.items() if comparators[k] >= .01))
        sustained[tag] = {**{k: stats(v) for k, v in spectra.items()},
                          "early_median_s": comparators, "cases": len(rows), "slowdown": slowdown,
                          "updates_per_worker_s": stats([rate(r) for r in rows])}

    active_sum = sum(r["worker_elapsed_s"] for r in cycle_rows.values())
    require(math.isclose(active_sum, sustained_end["worker_active_s"], rel_tol=1e-12), "active time mismatch")
    max_sample_gap = max((b["continuous_ns"]-a["continuous_ns"])/1e9 for a, b in itertools.pairwise(window))
    res = [e for e in events if "tree_rss_bytes" in e]
    series_resources = [e for e in window if "tree_rss_bytes" in e]
    resource_times = [sustained_start["continuous_ns"], *(e["continuous_ns"] for e in series_resources),
                      sustained_end["continuous_ns"]]
    max_resource_gap = max((b-a)/1e9 for a, b in itertools.pairwise(resource_times))
    require(max_resource_gap <= 8, "stale resource heartbeat in sustained series")
    worker_peak = max(r["peak_worker_rss_bytes"] for r in completed.values())
    supervisor_peak = max(e.get("supervisor_rss_bytes", 0) for e in res)
    upper_rss = worker_peak+supervisor_peak
    require(upper_rss < 3*GIB, "sum of recorded worker high water and sampled supervisor maximum exceeds cap")
    a, b = datetime.fromisoformat(started["start"]["utc"]), datetime.fromisoformat(closure["end"]["utc"])
    prior_s = closure["elapsed_s"]
    cpu_s = sum(r["worker_cpu_s"] for r in completed.values())
    development = workload(old, completed, sustained, VALIDATION)
    evaluation = workload(old, completed, sustained, FIT)
    phase_overhead = 120
    new_cells = [r for k, r in completed.items() if k.startswith(("open-", "panel-"))]
    # Five one-bit class decisions and five one-bit tie flags per scored row.
    # Remaining cells use an explicit upper bound of 300 score calls each.
    packed_bound = (sum(t["score_sets"] for t in new_cells)+26*300)*10*math.ceil(VALIDATION/8)
    require(packed_bound < 64*MIB, "compact per-draw audit storage bound")
    budget = {
        "charged_extension_s": prior_s, "previous_with_reserves_s": PAST_AND_RESERVES,
        "total_after_extension_s": PAST_AND_RESERVES+prior_s,
        "development_inherited_s": 18*3600-PAST_DEVELOPMENT-prior_s,
        "development_strategy_c_s": 4*3600-PAST_STRATEGY_C-prior_s,
        "at_cap_inherited_s": 18*3600-PAST_DEVELOPMENT-CAP,
        "at_cap_strategy_c_s": 4*3600-PAST_STRATEGY_C-CAP,
        "one_time_analysis_and_rehearsal_allowance_s_per_phase": phase_overhead,
        "development_proposed_s": 6*development["sum_per_draw_s"]+phase_overhead,
        "independent_proposed_s": 16*evaluation["sum_per_draw_s"]+phase_overhead,
        "uniform_stress_development_s": 6*development["uniform_stress_s_per_draw"]+phase_overhead,
        "uniform_stress_independent_s": 16*evaluation["uniform_stress_s_per_draw"]+phase_overhead,
        "theoretical_packed_decision_bytes_per_maximal_draw": packed_bound,
        "prior_project_storage_allowance_bytes": int(1.25*GIB),
        "sustainable_disk_bound_bytes": int(1.25*GIB)+(22*64+256)*MIB+2*max(
            t.get("uncompressed_checkpoint_bytes", 0) for t in completed.values())+terminal["max_sampled_disk_bytes"],
    }
    budget["global_with_proposed_s"] = sum(budget[k] for k in (
        "total_after_extension_s", "development_proposed_s", "independent_proposed_s"))
    budget_checks = {
        "development": budget["development_proposed_s"] <= budget["at_cap_strategy_c_s"],
        "independent": budget["independent_proposed_s"] <= 6*3600,
        "total": budget["global_with_proposed_s"] <= 72*3600,
        "disk": budget["sustainable_disk_bound_bytes"] <= 6*GIB,
        "development_family": all(6*v+phase_overhead <= 90*60 for v in development["by_family_s"].values()),
        "independent_seed_family": all(v+phase_overhead <= 90*60 for v in evaluation["by_family_s"].values()),
    }

    report_data.update(panel_ordinary_layout_residuals=panel_residuals, independent_replay_checks=6*10,
                       worker_cpu_s=cpu_s, utc_span_s=(b-a).total_seconds(), max_sustained_event_gap_s=max_sample_gap,
                       unseparated_covariance_s={k: unseparated_time(t) for k, t in completed.items()
                                                 if k.startswith(("panel-", "open-"))},
                       max_sustained_resource_sample_gap_s=max_resource_gap,
                       sustained_resource_samples=len(series_resources),
                       rss={"worker_peak_bytes": worker_peak, "supervisor_sampled_max_bytes": supervisor_peak,
                            "conservative_sum_bytes": upper_rss},
                       sustained={"wall_s": sustained_end["elapsed_s"], "worker_active_s": active_sum,
                                  "cycle_wall_rates": sustained, "cases": len(cycle_rows),
                                  "worker_cpu_s": sum(r["worker_cpu_s"] for r in cycle_rows.values()),
                                  "updates": sum(r["updates"] for r in cycle_rows.values())},
                       scenario={"development": development, "independent": evaluation}, budget=budget,
                       budget_checks=budget_checks,
                       audit_peak_rss_bytes=rss())
    records.write_json(report, report_data)
    return report_data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("summary", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    result = audit(args.root, args.summary, args.archive)
    print(json.dumps({"status": result["durable_closure"]["status"],
                      "incomplete": result["missing_priority_cases"],
                      "sustained_cases": result.get("sustained", {}).get("cases"),
                      "verified_stages": result["verified_stages"]}, sort_keys=True))


if __name__ == "__main__":
    main()
