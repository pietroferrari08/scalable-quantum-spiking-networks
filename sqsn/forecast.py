"""Price the proposed matrix from the measured conservative CPU paths."""

from collections import defaultdict
import json
import math
from pathlib import Path
from statistics import median

from .pilot import CONFIGURATIONS

PHASE_HOURS = {"01": 6, "02": 18, "04": 30, "replay_audit": 10, "contingency": 8}
JOB_CAP_SECONDS = 90 * 60


def batches(count):
    return math.ceil(count / 32)


def forecast(measurements, phase01_active_s):
    rows = defaultdict(list)
    kinds = defaultdict(list)
    for row in measurements:
        kinds[row["kind"]].append(row)
        if row["kind"] in ("reservoir", "sustained_reservoir", "corrected_reservoir",
                           "timing_control_reservoir"):
            key = tuple(row[k] for k in ("task", "family", "width", "memories", "r"))
            rows[key].append(row)
    if "sustained_total" not in kinds or kinds["sustained_total"][0]["elapsed_s"] < 600:
        raise ValueError("a ten-minute sustained workload is required for admission forecasting")
    expected = set(CONFIGURATIONS)
    if rows.keys() != expected:
        raise ValueError(f"forecast matrix mismatch: missing {sorted(expected - rows.keys())}")
    rounds = kinds["sustained_total"][0]["rounds"]
    sustained = [row for row in measurements if row["kind"] == "sustained_reservoir"]
    expected_sustained = {key for key in expected if key[1] != "count"}
    for index in range(1, rounds + 1):
        cells = [tuple(row[k] for k in ("task", "family", "width", "memories", "r"))
                 for row in sustained if row["round"] == index]
        if len(cells) != len(expected_sustained) or set(cells) != expected_sustained:
            raise ValueError(f"incomplete sustained round {index}")
    if (rounds < 1 or sorted(row["index"] for row in kinds["epoch"]) != list(range(1, 13))
            or sorted(row["index"] for row in kinds["validation"]) != [3, 6, 9, 12]
            or len(kinds["sustained_epoch"]) != rounds or len(kinds["sustained_validation"]) != rounds):
        raise ValueError("the measured supervised workload is incomplete")
    forecasts = []

    def add(phase, task, family, name, draws, total):
        forecasts.append({"phase": phase, "task": task, "family": family, "condition": name,
                          "repetitions": draws, "seconds_before_margin": total,
                          "seconds_with_2x_margin": total * 2})

    conservative_rates = []
    for (task, family, width, memories, feedback), variants in sorted(rows.items()):
        # Include the slower of the pre-fix sustained and corrected QLIF timings.
        normal = variants
        ref_fit = max(v["fit_feature_s"] / batches(v["fit_examples"]) for v in normal)
        ref_val = max(v["val_feature_s"] / batches(v["validation_examples"]) for v in normal)
        heads = max(v["heads_s"] for v in normal)
        def one(fit, val):
            return ref_fit * batches(fit) + ref_val * batches(val) + heads
        grouping = "C" if family in ("reset", "zero_coupling") else family
        condition = f"N={width}, m={memories}, r={feedback:g}"
        if family != "count":
            conservative_rates.append({"task": task, "family": family, "width": width,
                                       "memories": memories, "feedback": feedback,
                                       "median_updates_s": median(v["updates_s"] for v in normal),
                                       "slowest_updates_s": min(v["updates_s"] for v in normal),
                                       "sample_count": len(normal)})
        if task == "xor":
            main = memories == 1 and feedback and family not in (
                "reset", "zero_coupling", "adaptive_threshold", "adaptive_noaccum")
            diagnostics = family in ("adaptive_threshold", "adaptive_noaccum")
            dev = 12 if main else 3
            fit_only = one(1024, 512)
            add("02", task, grouping, f"{family} grid or inherited diagnostic, {condition}",
                dev, dev * fit_only)
            if main:
                add("02", task, grouping, f"equal-time repeats, {condition}", 3, 3 * one(1024, 1024))
                if family in ("C", "D"):
                    add("02", task, grouping, f"same-count and trace, {condition}", 3,
                        3 * (ref_val * batches(512 + 64) + heads * 5))
            if feedback == 0:
                add("02", task, grouping, f"open-loop same-count and trace, {condition}", 3,
                    3 * (ref_val * batches(512 + 64) + heads * 5))
            if not diagnostics:
                add("04", task, grouping, f"{family} final locked pass, {condition}", 16,
                    16 * one(1024, 1024))
        else:
            dev = 1 if family == "count" else 12
            selected_time = 1 if family == "count" else 3
            add("02", task, family, "grid", dev, dev * one(6483, 1673))
            add("02", task, family, "timing permutation", selected_time,
                selected_time * one(6483, 1673))
            final = 1 if family == "count" else 8
            add("04", task, family, "final refit and score", final, final * one(8156, 2264))
    epoch = max(r["elapsed_s"] for kind in ("epoch", "sustained_epoch", "timing_control_epoch")
                for r in kinds[kind])
    validation = max(r["elapsed_s"] for kind in ("validation", "sustained_validation", "timing_control_validation")
                     for r in kinds[kind])
    read = max(r["elapsed_s"] for r in kinds["load"])
    shuffle = max((r["elapsed_s"] for r in kinds["shuffle"]), default=read)
    final_snn = 12*epoch*batches(8156)/batches(6483) + validation*batches(2264)/batches(1673)
    add("02", "shd", "SNN", "144 epochs and 48 checkpoint validations", 12, 144*epoch + 48*validation)
    add("02", "shd", "SNN", "timing permutation, 3 seeds at 12 epochs", 3, 36*epoch + 3*validation)
    add("04", "shd", "SNN", "up to 12 epochs and held-out score", 8, 8*final_snn)
    add("02", "shd", "I/O", "stage training load, shuffle and ledger allowance", 1, read + shuffle + 60)
    add("04", "shd", "I/O", "archive read/preprocess scaled to 10,420 and ledger allowance",
        1, read * 10420/8156 + 60)
    add("02", "xor", "I/O", "task controls and ledger allowance", 1, 60)
    add("04", "xor", "I/O", "task controls and ledger allowance", 1, 60)
    phase = defaultdict(float)
    dev_family, final_job = defaultdict(float), defaultdict(float)
    for row in forecasts:
        duration = row["seconds_with_2x_margin"]
        phase[row["phase"]] += duration
        key = f"{row['task']}/{row['family']}"
        if row["phase"] == "02" and row["family"] != "I/O":
            dev_family[key] += duration
        elif row["phase"] == "04" and row["family"] != "I/O":
            final_job[key] += duration / row["repetitions"]
    # Retain both audit and contingency allowances in the full envelope.
    phase.update({"01": phase01_active_s, "replay_audit": 36000.0, "contingency": 28800.0})
    peak = max(row.get("rss_bytes", 0) for row in measurements)
    time_pass = (all(phase[k] <= PHASE_HOURS[k] * 3600 for k in PHASE_HOURS)
                 and max(dev_family.values()) <= JOB_CAP_SECONDS
                 and max(final_job.values()) <= JOB_CAP_SECONDS)
    precision = {}
    from scipy.stats import t
    marginal = sum(r["seconds_with_2x_margin"] / r["repetitions"] for r in forecasts
                   if r["phase"] == "04" and r["task"] == "xor" and r["family"] != "I/O")
    for size in (16, 24, 32):
        multiplier = t.ppf(0.975, size - 1) / math.sqrt(size)
        precision[size] = {"halfwidth_per_sd": multiplier,
                           "halfwidth_at_sd_2_4_6_pp": [multiplier * s for s in (2, 4, 6)],
                           "incremental_compute_s_all_required_synthetic": marginal * (size - 16)}
    return {"rate_summary": conservative_rates, "ledger": forecasts, "phase_seconds": dict(phase),
            "development_family_seconds": dict(dev_family), "max_per_final_family_job_seconds": dict(final_job),
            "forecast_seconds_excluding_audit_and_contingency": sum(phase.values()) - 64800,
            "forecast_seconds_including_reserved_allowances": sum(phase.values()),
            "snn_max_fit_epoch_s": epoch, "snn_max_validation_s": validation,
            "observed_peak_rss_bytes": peak, "time_and_measured_rss_within_caps": time_pass and peak < 3*2**30,
            "precision_sensitivity_unapproved": precision}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--add", type=Path, action="append", default=[])
    parser.add_argument("--phase01-active-s", type=float, required=True)
    config = parser.parse_args()
    measurements = [json.loads(line) for path in [config.ledger, *config.add]
                    for line in path.read_text().splitlines()]
    print(json.dumps(forecast(measurements, config.phase01_active_s), indent=2))
