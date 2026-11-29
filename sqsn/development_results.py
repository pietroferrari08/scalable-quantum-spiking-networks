"""Fail-closed summary of Phase 02 development data and measured resource use."""

from collections import defaultdict
from itertools import product
import math
from statistics import mean, stdev

import numpy as np
from scipy.stats import t, chi2

from . import development as dev, development_audit as audit, tasks


def index_rows(rows, fields):
    index = {}
    for row in rows:
        key = tuple(row[field] for field in fields)
        if key in index:
            raise ValueError(f"duplicate development observation {key}")
        index[key] = row
    return index


def ratio(row, correct="val_correct"):
    return row[correct] / row["n_val"]


def average(rows, correct="val_correct"):
    return mean(ratio(row, correct) for row in rows)


def conditional_t(values):
    if len(values) < 2:
        raise ValueError("at least two complete independent draws are needed")
    avg, sd, n = mean(values), stdev(values), len(values)
    half = t.ppf(.975, n-1)*sd/math.sqrt(n)
    return {"raw_pp": values, "mean_pp": avg, "sd_pp": sd, "t95_pp": [avg-half, avg+half]}


def interaction(table, draws, offset=()):
    gaps, contrasts = [], []
    for draw in draws:
        cells = [table[(*offset, draw, width, arm)] for width, arm in product((16, 64), ("C", "D"))]
        if len({(r["validation_hash"], r["n_val"]) for r in cells}) != 1:
            raise ValueError("unpaired width interaction: development sample provenance differs")
        if "graph_hash" in cells[0] and (cells[0]["graph_hash"] != cells[1]["graph_hash"] or
                                        cells[2]["graph_hash"] != cells[3]["graph_hash"]):
            raise ValueError("unpaired width interaction: graph provenance differs")
        if "network_hash" in cells[0] and (cells[0]["network_hash"] != cells[1]["network_hash"] or
                                          cells[2]["network_hash"] != cells[3]["network_hash"]):
            raise ValueError("unpaired width interaction: network provenance differs")
        c16, d16, c64, d64 = [100 * ratio(row) for row in cells]
        g16, g64 = c16-d16, c64-d64
        contrasts.append(g64-g16)
        gaps.append({"draw": draw, "accuracies_pp": [c16, d16, c64, d64], "gaps_pp": [g16, g64],
                     "interaction_pp": g64-g16})
    return {"draws": gaps, **conditional_t(contrasts)}


def synthetic_summary(records):
    results = {}
    main = index_rows([r for r in records if r["kind"] == "xor_audit"],
                      ("block", "draw", "width", "family"))
    probes = index_rows([r for r in records if r["kind"] == "xor_probe"],
                        ("block", "draw", "width", "family"))
    longer = index_rows([r for r in records if r["kind"] == "long_fit"],
                        ("block", "draw", "width", "family"))
    configurations = list(product(("core", "screen"), (16, 32, 64, 128), dev.reservoir.FAMILIES))
    configurations += sorted({(b, w, f) for b, _, w, f in main if w == 256})
    for block, width, family in configurations:
        keys = [(block, draw, width, family) for draw in audit.SYNTHETIC_DRAWS]
        rows, diagnostic = [main[k] for k in keys], [probes[k] for k in keys]
        original, empirical = average(rows), average(diagnostic, "count_correct")
        lags = {str(lag): mean(p["lags_correct"][str(lag)] / p["n_val"] for p in diagnostic)
                for lag in range(1, 13)}
        swaps = {}
        predicates = {}
        for lag in map(str, tasks.TARGETS):
            actual = [row["swaps"][lag] for row in diagnostic]
            placebo = [row["swaps"]["placebo_"+lag] for row in diagnostic]
            swaps[lag] = {"both": mean(p["both_correct"]/p["n"] for p in actual),
                          "flip": mean(p["flips"]/p["n"] for p in actual),
                          "placebo_flip": mean(p["flips"]/p["n"] for p in placebo),
                          "score_direction": mean(p["score_direction"]/p["n"] for p in actual)}
            predicates["swap_"+lag] = (swaps[lag]["both"] >= .30 and
                                       swaps[lag]["flip"]-swaps[lag]["placebo_flip"] >= .05)
        predicates.update(accuracy_over_counts=original >= max(empirical, float(tasks.count_accuracy_exact())) + .02,
                          replicate_signs=sum(ratio(r) > ratio(p, "count_correct")
                                              for r,p in zip(rows, diagnostic)) >= 4,
                          both_lags=min(lags["4"], lags["8"]) >= .55)
        results[f"{block}/{width}/{family}"] = {
            "accuracy": original, "count": empirical, "fit_accuracy": mean(r["fit_correct"]/r["n_fit"] for r in rows),
            "alternative_head": average(rows, "head_other_correct"),
            "restricted": average(rows, "restricted_correct"), "restricted_units": rows[0]["restricted_units"],
            "long_fit": average([longer[k] for k in keys]) if width in dev.WIDTHS else None,
            "shuffled": average(diagnostic, "shuffled_correct"), "short_xor": average(diagnostic, "short_correct"),
            "rate_only": average(diagnostic, "rate_correct"),
            "privileged_parity": average(diagnostic, "privileged_parity_correct"), "lags": lags, "swaps": swaps,
            "mean_observation": mean(r["quality"]["mean_observation"] for r in rows),
            "silent_mean": mean(r["quality"]["silent"] for r in rows),
            "rank_mean": mean(r["quality"]["rank"] for r in rows),
            "sensitive_mean": mean(r["sensitive"] for r in rows),
            "criteria": predicates, "competent": all(predicates.values())}
    precision_rows = index_rows([r for r in records if r["kind"] == "precision"],
                                ("block", "draw", "width", "family"))
    contrasts = {f"{block}_512": interaction(main, audit.SYNTHETIC_DRAWS, (block,))
                 for block in ("core", "screen")}
    contrasts["core_2048"] = interaction(precision_rows, audit.SYNTHETIC_DRAWS, ("core",))
    for summary in contrasts.values():
        sd = summary["sd_pp"]
        df = len(audit.SYNTHETIC_DRAWS)-1
        final_factor = t.ppf(.975, 15)/4
        summary["forecast_halfwidth_pp"] = float(final_factor*sd)
        summary["optimistic_normal_assumption_upper_sd_pp"] = float(sd*math.sqrt(df/chi2.ppf(.05, df)))
        summary["at_16_halfwidth_for_upper_sd_pp"] = float(
            final_factor*summary["optimistic_normal_assumption_upper_sd_pp"])
    return results, contrasts


def speech_summary(records):
    main = index_rows([r for r in records if r["kind"] == "shd_audit"], ("block", "draw", "width", "family", "order"))
    result = {}
    configurations = list(product(("core", "screen"), (32, 64, 128), (*dev.SPEECH, "SNN")))
    configurations += sorted({(b, w, f) for b, _, w, f, _ in main if w == 256})
    for block, width, family in configurations:
        ordered = [main[block, draw, width, family, "ordered"] for draw in audit.SPEECH_DRAWS]
        shuffled = [main[block, draw, width, family, "shuffled"] for draw in audit.SPEECH_DRAWS]
        speaker = {}
        for ident in ordered[0]["speaker"]:
            def per(entries, field):
                return mean(row[field][ident]["correct"]/row[field][ident]["n"] for row in entries)
            speaker[ident] = {"ordered": per(ordered,"speaker"), "shuffled": per(shuffled,"speaker"),
                              "static": per(ordered,"static_speaker")}
        static = mean(sum(c["correct"] for c in r["static_speaker"].values())/r["n_val"] for r in ordered)
        orig, permuted = average(ordered), average(shuffled)
        predicates = {"order_gain": orig-permuted >= .02, "count_gain": orig-static >= .02,
                      "speaker_directions": all(s["ordered"] > max(s["shuffled"],s["static"])
                                                for s in speaker.values())}
        result[f"{block}/{width}/{family}"] = {
            "ordered": orig, "shuffled": permuted, "static": static, "speakers": speaker,
            "fixed_decoder_shuffled": average(ordered, "fixed_correct") if family == "SNN"
                                       else average(shuffled, "fixed_correct"),
            "restricted": average(ordered, "restricted_correct") if family != "SNN" else None,
            "mean_observation": mean(r["quality"]["mean_observation"] for r in ordered),
            "rank_mean": mean(r["quality"]["rank"] for r in ordered),
            "criteria": predicates, "temporal": all(predicates.values()),
            "config": ordered[0]["config"]}
    return result


def extension_candidates(xor, shd):
    rows = []
    for task, data, accuracy, criterion, families in (
        ("xor", xor, "accuracy", "competent", dev.reservoir.FAMILIES),
        ("shd", shd, "ordered", "temporal", dev.SPEECH),
    ):
        for block, family in product(("core","screen"), families):
            baseline = data[f"{block}/64/{family}"][accuracy]
            wider = data[f"{block}/128/{family}"]
            full = wider[accuracy]-baseline
            restricted = wider["restricted"]-baseline
            rows.append({"task": task, "block": block, "family": family,
                         "full_gain_pp": 100*full, "restricted_gain_pp": 100*restricted,
                         "temporal_criterion": wider[criterion],
                         "eligible": full >= .02 and restricted >= .02 and wider[criterion]})
    return rows


def equal_time_widths(search, audit_rows, selected):
    output = {}
    for family in dev.reservoir.FAMILIES:
        candidates = []
        index = selected["xor"]["core"]["matched"][family]["index"]
        for width in dev.WIDTHS:
            timed = [r for r in audit_rows if r["kind"] == "equal_time" and r["width"] == width
                     and r["family"] == family]
            if {r["draw"] for r in timed} != set(audit.SYNTHETIC_DRAWS) or len(timed) != len(audit.SYNTHETIC_DRAWS):
                raise ValueError("equal-time audit lacks matched traces")
            scores = [r for r in search if r["kind"] == "candidate" and r["task"] == "xor" and r["block"] == "core"
                      and r["family"] == family and r["width"] == width and r["index"] == index]
            fit, infer = max(r["fit_s"] for r in timed), max(r["inference_s"] for r in timed)
            candidates.append({"width": width, "fit_s": fit, "inference_s": infer, "score": average(scores),
                               "eligible": fit < 60 and infer < 30})
        best = max((row for row in candidates if row["eligible"]),
                   key=lambda row: (row["score"], -row["width"], -row["inference_s"]), default=None)
        output[family] = {"candidates": candidates, "proposed_width": best["width"] if best else None}
    return output


def forecast(search, records, snn_epochs, disk_bytes, free_bytes, phase01, qa_s=60):
    hourly_timing = defaultdict(float)
    for row in search + records:
        if row["kind"] == "timing":
            hourly_timing[row["task"], row["family"]] += row["elapsed_s"]
    complete = [r for r in search+records if r["kind"] == "complete"]
    phase02_s = sum(r["elapsed_s"] for r in complete) + qa_s
    rows = []
    def add(task, family, condition, repeats, single):
        rows.append({"task":task,"family":family,"condition":condition,"repeats":repeats,
                     "single_seconds_with_margin":2*single,"total_seconds_with_margin":2*single*repeats})
    for family, width in product(dev.reservoir.FAMILIES, dev.WIDTHS):
        candidates = [r for r in records if r["kind"] == "equal_time" and r["width"] == width
                      and r["family"] == family]
        add("xor",family,f"main N={width}",16,max(r["fit_s"] for r in candidates)
            + max(r["inference_s"] for r in candidates))
    for family, width, condition in sorted({(r["family"],r["width"],r.get("condition","")) for r in records
                                             if r["kind"] == "timing" and r.get("block") == "inherited"}):
        if condition.startswith("adaptive_"):
            continue
        cases = [r for r in records if r["kind"] == "timing" and r.get("condition") == condition
                 and r["family"] == family and r["width"] == width]
        add("xor",family,f"{condition} N={width}",16,max(r["elapsed_s"] for r in cases)*4/3)
    for family in dev.SPEECH:
        candidate = [r for r in records if r["kind"] == "shd_audit" and r["width"] == 32 and r["family"] == family]
        add("shd", family, "SHD N=32", 8, max(r["fit_feature_s"] for r in candidate) * 255/203 +
            max(r["val_feature_s"] for r in candidate) * 71/53 + 2)
    epochs = [r for r in records if r["kind"] == "audit_epoch" and r["width"] == 32]
    vals = [r for r in records if r["kind"] == "shd_audit" and r["width"] == 32 and r["family"] == "SNN"]
    add("shd", "SNN", f"fit {snn_epochs} epochs", 8, max(r["elapsed_s"] for r in epochs)*255/203*snn_epochs
        + max(r["validation_s"] for r in vals)*71/53)
    add("shd", "count", "count and final ledger allowance", 1, 60)
    add("xor", "I/O", "synthetic generation, scores and ledger", 1, 60)
    add("shd", "I/O", "resource acquisition, validation and materialization", 1, 120)
    final_s = sum(r["total_seconds_with_margin"] for r in rows)
    reserve = {"replay_audit": 36000, "contingency": 28800}
    total = phase01 + phase02_s + final_s + sum(reserve.values())
    rss = max((r.get("rss_bytes", 0) for r in search + records))
    final_family = defaultdict(float)
    for row in rows:
        final_family[row["task"],row["family"]] += row["single_seconds_with_margin"]
    return {"phase01_s": phase01,"phase02_elapsed_s":phase02_s,"phase02_qa_allowance_s":qa_s,
            "phase04_2x_s":final_s,
            "reserve_s":reserve,"total_s":total,"peak_rss_bytes":rss,"disk_bytes":disk_bytes,"free_bytes":free_bytes,
            "development_family_elapsed_s":{"/".join(k):v for k,v in hourly_timing.items()},
            "final_family_job_2x_s":{"/".join(k):v for k,v in final_family.items()},
            "fits_caps":(total <= 72*3600 and phase02_s <= 18*3600 and final_s <= 30*3600 and
                         max(hourly_timing.values()) <= dev.FAMILY_CAP and max(final_family.values()) <= 5400 and
                         rss < 3*2**30 and disk_bytes <= 6*2**30 and free_bytes >= 12*2**30),
            "rows": rows}


def search_interactions(search):
    results = {}
    table = index_rows([r for r in search if r["kind"]=="candidate" and r["task"]=="xor"
                        and r["family"] in ("C","D")], ("block","index","draw","width","family"))
    for block in ("core", "screen"):
        for index, cfg in enumerate(dev.grid(block)):
            results[f"{block}/{index}"] = {"config": dev.asdict(cfg),
                                           **interaction(table, dev.DRAWS, (block, index))}
    return results


def mode_summary(search):
    output = {}
    for task in ("xor", "shd"):
        families, widths = dev.architecture(task)
        filtered = [r for r in search if r["kind"]=="candidate" and r["task"]==task and r["block"]=="screen"]
        for family, mode in product(families, dev.SCREEN):
            family_rows = [r for r in filtered if r["family"]==family and r["mode"]==mode]
            scores = {}
            for products in (False, True):
                for penalty in (.001,.1):
                    rows = [r for r in family_rows if r["config"]["products"] == products
                            and r["config"]["penalty"] == penalty]
                    if len(rows) != len(dev.DRAWS)*len(widths):
                        raise ValueError("incomplete mode record")
                    scores[f"{products}/{penalty}"] = average(rows)
            output[f"{task}/{family}/{mode}"] = {
                "peak": max(scores.values()), "profiles": scores,
                "mean_observation": mean(r["quality"]["mean_observation"] for r in family_rows),
                "silent_mean": mean(r["quality"]["silent"] for r in family_rows),
                "rank_mean": mean(r["quality"]["rank"] for r in family_rows)}
    return output


def affine_screen_selection(search, task):
    families, widths = dev.architecture(task)
    groups = [("C","D"), *((family,) for family in families[2:])]
    choices = [i for i,cfg in enumerate(dev.SCREEN_SETTINGS) if not cfg.products]
    scores = {}
    for group in groups:
        metrics = []
        for index in choices:
            chosen = [r for r in search if r["kind"] == "candidate" and r["task"] == task
                      and r["block"] == "screen" and r["index"] == index and r["family"] in group]
            if len(chosen) != len(widths)*len(group)*len(dev.DRAWS):
                raise ValueError("incomplete affine-only comparison")
            metrics.append((index, average(chosen)))
        index, value = max(metrics, key=lambda item:item[1])
        scores["/".join(group)] = {"config":dev.asdict(dev.SCREEN_SETTINGS[index]),
                                     "selection_accuracy":value}
    return {"choices_per_family":len(choices),"settings":scores}


def proposal(xor, shd, selected):
    xor_pass = {block: all(xor[f"{block}/{w}/{arm}"]["competent"]
                           for w, arm in product((16,64),("C","D")))
                for block in ("core","screen")}
    shd_pass = {block: all(shd[f"{block}/32/{arm}"]["temporal"] for arm in ("C","D"))
                for block in ("core","screen")}
    base_snn, screened_snn = (shd[f"{b}/32/SNN"] for b in ("core", "screen"))
    snn_block = "screen" if (screened_snn["ordered"] >= base_snn["ordered"] + .02
                             and all(s["ordered"] >= base_snn["speakers"][k]["ordered"]
                                     for k, s in screened_snn["speakers"].items())) else "core"
    chosen = {"xor": "screen" if xor_pass["screen"] and not xor_pass["core"] else "core",
              "shd": "screen" if shd_pass["screen"] and not shd_pass["core"] else "core"}
    return {
        "status": "proposal at Phase 02 review; freeze and held-out access require subsequent releases",
        "primary_widths": list(dev.WIDTHS), "primary_replicates": 16, "shd_replicates": 8,
        "provisional_margin_pp": 2,
        "primary_interpretation_gate_passed": xor_pass[chosen["xor"]],
        "shd_reservoir_timing_gate_passed": shd_pass[chosen["shd"]],
        "shd_supervised_timing_gate_passed": shd[f"{snn_block}/32/SNN"]["temporal"],
        "selected_blocks": {**chosen, "SNN": snn_block},
        "reservoirs": {k: selected[k][block]["matched"] for k,block in chosen.items()},
        "supervised": selected["snn"][snn_block],
        "speech_width": 32,
        "held_out_data_accesses": 0,
    }


def summarize(search, rows, selected, disk_bytes, free_bytes, phase01):
    if any(r["kind"] == "failure" for r in search+rows):
        raise ValueError("inspect and account for recorded failures before publishing a complete summary")
    for task, block in product(("xor","shd"),("core","screen")):
        if dev.selections(search, task, block) != selected[task][block]["matched"]:
            raise ValueError("recorded settings disagree with rebuilt selection")
    for block in ("core", "screen"):
        if dev.snn_selection(search, block) != selected["snn"][block]:
            raise ValueError("supervised settings disagree with rebuilt selection")
    xor, interactions = synthetic_summary(rows)
    shd = speech_summary(rows)
    proposed = proposal(xor, shd, selected)
    return {"synthetic":xor, "shd":shd, "audit_interactions":interactions,
            "search_interactions":search_interactions(search),
            "screen_modes":mode_summary(search),
            "affine_screen_only":{task:affine_screen_selection(search, task) for task in ("xor","shd")},
            "proposed":proposed,
            "width256_candidates":extension_candidates(xor, shd),
            "equal_time":equal_time_widths(search,rows,selected),
            "forecast":forecast(search, rows, proposed["supervised"]["epochs"],
                                disk_bytes, free_bytes, phase01)}


def main():
    import argparse
    import json
    from pathlib import Path
    import shutil
    import subprocess

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("search", type=Path)
    parser.add_argument("audit", type=Path)
    parser.add_argument("--extra", type=Path, action="append", default=[])
    parser.add_argument("--phase01-seconds", type=float, default=1050)
    args = parser.parse_args()
    search = dev.read_records(args.search)
    rows = [r for file in (args.audit, *args.extra) for r in dev.read_records(file)]
    selection = json.loads(args.search.with_suffix(".selected.json").read_text())
    sizes = subprocess.check_output(["du","-sk",".phase01",".phase02"]).splitlines()
    usage = sum(int(line.split()[0]) for line in sizes)
    results = summarize(search, rows, selection, usage*1024, shutil.disk_usage(".").free, args.phase01_seconds)
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
