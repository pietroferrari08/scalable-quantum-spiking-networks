"""Independently check the Phase 04B evidence package after the frozen audit.

Use the compact count export for a separate primary and guard calculation. This
reader invokes neither the simulator nor the frozen analysis implementation.
"""

import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import gzip
from hashlib import file_digest
import json
from math import comb, isclose, sqrt
from pathlib import Path
from statistics import mean, stdev


DRAWS = tuple(f"R{i:02}" for i in range(1, 17))
LAGS = ("lag1", "lag2", "lag4", "lag8")
T15 = 2.131449545559323


def digest(path, opener=open):
    with opener(path, "rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def load(reports, name):
    return json.loads((reports / f"PHASE_04B_{name}.json").read_text())


def check_archives(reports, run, proof):
    expected = {
        (draw, width, family, mode)
        for draw in DRAWS
        for width in (16, 32, 64, 128)
        for family, mode in (
            ("C", "closed"), ("C", "open"), ("D", "closed"), ("D", "open"),
            ("nonlinear", "closed"), ("adaptive", "closed"), ("lif", "closed"), ("echo", "closed"),
        ) + ((("reset", "closed"), ("reset", "open")) if width == 16 else ())
    }
    inventory = load(reports, "ARCHIVES")
    require(Counter(tuple(row["key"]) for row in inventory) == Counter({key: 1 for key in expected}),
            "inventory must uniquely cover the explicit 544-cell roster")
    records = set(run.glob("cells/*/*/result.json"))
    require(len(records) == len(expected), "number of checkpoint files differs from registered roster")
    for row in inventory:
        draw, width, family, mode = row["key"]
        blob = run / "cells" / draw / f"{width}-{family}-{mode}" / "evidence.h5.gz"
        require(blob == run / row["path"], f"archive path differs for {row['key']}")
        marker = blob.with_name("result.json")
        require(marker in records and digest(marker) == row["result_sha256"], f"bad checkpoint for {row['key']}")
        require(blob.stat().st_size == row["compressed_bytes"] and digest(blob) == row["packed_sha256"],
                f"bad compressed archive for {row['key']}")
        require(digest(blob, gzip.open) == row["raw_hdf5_sha256"], f"bad restored archive for {row['key']}")
    require(sum(row["compressed_bytes"] for row in inventory) == proof["resources"]["packed_archive_bytes"],
            "observed archive bytes differ from provenance")
    return expected


def counts(reports, expected):
    cells, ordinary, swaps = Counter(), {}, {}
    with gzip.open(reports / "PHASE_04B_COUNTS.csv.gz", "rt", newline="") as stream:
        for row in csv.DictReader(stream):
            draw, width, family, mode = row["draw"], int(row["width"]), row["family"], row["mode"]
            cell = (draw, width, family, mode)
            cells[cell] += 1
            if width != 128 or mode != "closed" or family not in ("C", "D") or row["fit_n"] != "1024":
                continue
            tier, size, mask, lag = row["tier"], row["m"], row["mask"], row["target"]
            primary = (row["head_kind"] == "native" and tier in ("p", "spike") and size in ("16", "128"))
            count = row["head_kind"] == "baseline" and tier == "count"
            total = int(row["total"])
            if row["sample"] == "validation" and lag in LAGS and (primary or count):
                key = (draw, family, tier, size, mask, lag)
                require(key not in ordinary and total == 1024, f"wrong held-score key or denominator {key}")
                ordinary[key] = Fraction(100 * int(row["correct"]), total)
            if row["sample"] == "paired swaps" and (tier, size, mask, lag) == ("p", "128", "0", "lag1") and primary:
                key = (draw, family)
                require(key not in swaps and total > 0, f"wrong replay key or denominator {key}")
                both = int(row["both_correct"])
                flips = int(row["target_flips"]) - int(row["placebo_flips"])
                swaps[key] = (total, Fraction(100 * both, total), Fraction(100 * flips, total))
    require(set(cells) == expected, "count export does not cover the required scientific roster")
    require(len(ordinary) == 16 * 2 * len(LAGS) * (2 * (4 + 1) + 1), "missing or additional primary counts")
    require(len(swaps) == 32, "lag-1 replay counts incomplete")
    return ordinary, swaps, sum(cells.values())


def compare(values, target, label):
    center = mean(values)
    half = T15 * stdev(values) / sqrt(len(values))
    for label, value, recorded in (
        (f"{label} draws", values, target["draws"]),
        (f"{label} mean", [center], [target["mean"]]),
        (f"{label} interval", [center - half, center + half], target["t95"]),
    ):
        require(all(isclose(float(a), b, abs_tol=1e-11, rel_tol=0)
                    for a, b in zip(value, recorded, strict=True)), f"independent calculation differs for {label}")


def check_inference(reports, ordinary, swaps, *, include_reconstruction=False):
    stat = load(reports, "STATISTICS")["primary_and_guards"]
    series = defaultdict(list)
    for lag in LAGS:
        for draw in DRAWS:
            for family in ("C", "D"):
                def score(tier, size):
                    return mean(ordinary[draw, family, tier, str(size), str(mask), lag]
                                for mask in range(4 if size == 16 else 1))
                s16, s128 = score("spike", 16), score("spike", 128)
                p16, p128 = score("p", 16), score("p", 128)
                for field, value in {"s16": s16, "s128": s128, "p16": p16, "p128": p128,
                                     "spike_gain": s128 - s16, "probability_gain": p128 - p16,
                                     "gap_small": p16 - s16, "gap_large": p128 - s128,
                                     "delta": (s128 - s16) - (p128 - p16)}.items():
                    series[family, lag, field].append(value)
    reconstruction = {}
    for field, target in stat["primary"].items():
        by_lag = []
        for lag in LAGS:
            coherent = series["C", lag, field]
            dephased = series["D", lag, field]
            values = [mean(pair) for pair in zip(coherent, dephased, strict=True)]
            compare(values, target["by_task"][lag], (field, lag))
            by_lag.append(values)
        pooled = [mean(row) for row in zip(*by_lag, strict=True)]
        compare(pooled, target["pooled"], field)
        center = float(mean(pooled))
        half = T15 * stdev(pooled) / sqrt(len(pooled))
        reconstruction[field] = {"draws": list(map(float, pooled)), "mean": center, "t95": [center-half, center+half]}
    confirmations = {}
    analytic_count = Fraction(100 * sum(comb(24, k) * max(k, 24-k) for k in range(25)), 24 * 2**24)
    for family in ("C", "D"):
        prob = [ordinary[d, family, "p", "128", "0", "lag1"] for d in DRAWS]
        empirical = [ordinary[d, family, "count", "", "", "lag1"] for d in DRAWS]
        denominators, both, flip = zip(*(swaps[d, family] for d in DRAWS), strict=True)
        wins = sum(a > b for a, b in zip(prob, empirical, strict=True))
        registered = stat["lag1"][family]
        independent = {"above_analytic_count": mean(prob) >= analytic_count + 2,
                       "above_empirical_count": mean(prob) >= mean(empirical) + 2,
                       "not_ceiling": mean(prob) < 95, "both_correct": mean(both) >= 30,
                       "flip_excess": mean(flip) >= 5, "empirical_wins": wins >= 14}
        require(isclose(float(analytic_count), registered["analytic_count_accuracy"], abs_tol=1e-13, rel_tol=0)
                and independent == registered["guards"] and list(denominators) == registered["denominators"]
                and wins == registered["wins"] and all(independent.values()) == registered["passed"],
                f"lag-1 guard audit disagrees for {family}")
        confirmations[family] = {"strict_wins": wins, "guard": registered["passed"]}
    primary = stat["primary"]
    guards = {key: primary[field]["pooled"]["t95"][0] > threshold for key, field, threshold in (
        ("closure", "delta", 2), ("spike_gain", "spike_gain", 2), ("probability_retention", "probability_gain", -2))}
    guards["lag1_p"] = all(row["guard"] for row in confirmations.values())
    require(guards == stat["guards"] and all(guards.values()) == stat["useful_compensation"],
            "complete compensation guard calculation disagrees")
    checked = {"lag1": confirmations, "primary_pair_count": 16, "primary_component_vectors": len(primary) * 5}
    if include_reconstruction:
        checked.update(pooled=reconstruction, guards=guards, useful_compensation=all(guards.values()))
    return checked


def check_ledger(reports, run, expected, proof):
    path = reports / "PHASE_04B_EVENTS.jsonl.gz"
    require(digest(path, gzip.open) == digest(run / "events.jsonl"), "watchdog transcript differs from the retained ledger")
    with gzip.open(path, "rt") as stream:
        events = [json.loads(line) for line in stream]
    end = events[-1]
    require(end == proof["closure"]["end"] and end["status"] == "complete", "closure and watchdog disagree")
    registered = {tuple(row["key"]): row["result_sha256"] for row in load(reports, "ARCHIVES")}
    completed = set()
    recoveries = []
    for event in events:
        if event["kind"] == "case_verified":
            key = tuple(event[k] for k in ("draw", "width", "family", "mode"))
            require(event["record_sha256"] == registered[key], f"watchdog checkpoint hash differs for {key}")
            completed.add(key)
        elif event["kind"] == "heartbeat_recovery_review":
            terminal = run / event["preserved_closure"]
            require(digest(terminal) == event["closure_sha256"], "pre-recovery closure hash differs")
            old = json.loads(terminal.read_text())
            require(old["end"] in events and old["status"] == "failed" and
                    event["original_deadline_ns"] == proof["allocation"]["execution_deadline_ns"],
                    "recovery altered the original disposition or deadline")
            recoveries.append({"reason": old["reason"], "closure_sha256": event["closure_sha256"],
                               "reused_checkpoints": event["checkpoints_verified"],
                               "prior_elapsed_s": old["wall_s"], "interrupted_attempt": event["interrupted_attempt"]})
    require(completed == expected, "watchdog case ledger differs from the full roster")
    return {"verified_watchdog_cases": len(completed), "interruption_recovery": recoveries,
            "worker_exit_statuses": dict(Counter(e["status"] for e in events if e["kind"] == "worker_end"))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    parser.add_argument("--archive-root", type=Path, default=Path(".phase04b/run-01"))
    args = parser.parse_args()
    reports = args.reports
    proof = load(reports, "PROVENANCE")
    freeze, approval, custody = (load(reports, name) for name in ("FREEZE", "AUTHORIZATION", "CUSTODY"))
    for file, sha in freeze["source_files"].items():
        require(digest(Path(file)) == sha, f"frozen source changed: {file}")
    for file, sha in proof["files"].items():
        path = (reports / "figures" / file) if file.endswith(".svg") else (reports / file)
        require(digest(path) == sha, f"artifact hash differs: {file}")
    for name, expected in (("FREEZE", approval["freeze_sha256"]), ("REGISTRY", custody["registry_sha256"]),
                           ("AUTHORIZATION", proof["allocation"]["authorization_sha256"]),
                           ("CUSTODY", proof["allocation"]["custody_sha256"])):
        require(digest(reports / f"PHASE_04B_{name}.json") == expected, f"custody binding differs for {name}")
    require(digest(reports / "PHASE_04B_COUNTS.csv.gz") == proof["descriptive_counts_sha256"], "count digest differs")
    expected = check_archives(reports, args.archive_root, proof)
    ordinary, swaps, rows = counts(reports, expected)
    checks = check_inference(reports, ordinary, swaps)
    ledger = check_ledger(reports, args.archive_root, expected, proof)
    print(json.dumps({"archive_roundtrips": len(expected), "count_rows": rows, **checks, **ledger}, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
