"""Tabulate prespecified secondary contrasts and archived population diagnostics."""

from collections import defaultdict
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np

from scripts.phase04b_analysis import inference
from sqsn import confirmatory as con, population as pop, reservoir
from sqsn.population_stats import accuracy, cell_key, interval, matched, signal


def summaries(grid, bootstrap):
    def scores(family, mode, width, size, tier, variant="native"):
        return np.array([accuracy(grid[draw, width, family, mode], size, tier, variant=variant)
                         for draw in con.DRAWS])

    out, contrasts, competence = {}, {}, {}
    for arm in ("C", "D"):
        variants = {}
        for w in pop.WIDTHS:
            for tier in ("p", "spike", "external_p", "Z", "axis", "XYZ"):
                a = scores(arm, "closed", w, w, tier)
                b = scores(arm, "open", w, w, tier)
                variants[f"{w}/{tier}/closed_minus_open"] = inference(a - b, bootstrap)
                if w == 16 and arm == "C":
                    for mode, regular in (("closed", a), ("open", b)):
                        reset = scores("reset", mode, w, w, tier)
                        variants[f"{w}/{tier}/{mode}_minus_reset"] = inference(regular - reset, bootstrap)
            for mode in ("open", "closed"):
                drive = scores(arm, mode, w, w, "p") - scores(arm, mode, w, w, "external_p")
                variants[f"{w}/p/{mode}_minus_external_drive"] = inference(drive, bootstrap)
        out[arm] = variants
        def gap(network, size):
            return scores(arm, "closed", network, size, "p") - scores(arm, "closed", network, size, "spike")
        # The common full parent cancels, pairing the two M=16 comparator views.
        contrasts[arm] = gap(16, 16) - gap(128, 16)
        arms = {}
        for layout in ("fixed", "natural_full"):
            guards = {}
            for size in pop.WIDTHS:
                width = 128 if layout == "fixed" else size
                cells = [grid[draw, width, arm, "closed"] for draw in con.DRAWS]
                metrics = signal(cells, size, "p")
                metrics["criteria"]["strict_empirical_wins"] = metrics["wins"] >= con.WINS
                metrics["pass"] = all(metrics["criteria"].values())
                guards[size] = metrics
            arms[layout] = {"levels": guards, "first_crossing": next((n for n, row in guards.items() if row["pass"]), None)}
        competence[arm] = arms
    projected = {}
    for family in pop.FAMILIES:
        tiers = ("spike",) if family == "echo" else ("spike", "p")
        gains = {tier: scores(family, "closed", 128, 128, tier, "projected") -
                       scores(family, "closed", 128, 16, tier, "projected") for tier in tiers}
        if "p" in gains:
            gains["closure"] = gains["spike"] - gains["p"]
        projected[family] = {key: inference(v, bootstrap) for key, v in gains.items()}
    return {"closed_open_reset_and_external_drive": out, "lag1_exact_p_ordinary_crossings": competence,
            "fixed_16_coordinate_projected_scaling": projected,
            "natural_full_minus_fixed_closure": {key: inference(v, bootstrap) for key, v in
                  {**contrasts, "pooled_C_D": (contrasts["C"] + contrasts["D"]) / 2}.items()}}


def population(grid, bootstrap):
    curves = defaultdict(lambda: defaultdict(list))
    block_uncertainty = []
    for (draw, width, family, mode), row in sorted(grid.items()):
        prefix = f"{family}/{mode}/{width}"
        diagnostics = row["diagnostics"]
        simple = {key: diagnostics.get(key) for key in ("fit_silent_fraction", "fit_always_on_fraction", "terminal_p_extreme")}
        simple.update(terminal_rate=float(np.mean(diagnostics["terminal_per_unit_mean"])),
                      terminal_feedback_rms=row["terminal_feedback_rms"])
        for key, value in simple.items():
            if value is not None:
                curves[prefix][key].append(value)
        for j, value in enumerate(row["trace"]["native_bin_mean"]):
            curves[prefix][f"native_bin_{j}"].append(value)
        if family not in ("lif", "echo"):
            blocks = {f"{tier}/{field}": [v for v in repeats[field] if v is not None]
                      for tier, repeats in diagnostics["population"].items()
                      for field in ("background_block_pr", "background_block_pair_r")}
            block_uncertainty.append({"draw": draw, "width": width, "family": family, "mode": mode,
                **{k: {"min": min(v), "max": max(v), "se": float(np.std(v, ddof=1) / np.sqrt(len(v)))}
                   for k, v in blocks.items() if len(v) > 1}})
        if family not in ("C", "D", "nonlinear", "adaptive") or (width, mode) != (128, "closed"):
            continue
        for size in pop.WIDTHS:
            panel = [v for tag, v in diagnostics["mask_scores"].items() if tag.startswith(f"{size}-")]
            fields = curves[f"{prefix}/{size}-observed"]
            for tier in ("spike", "p", "shuffled_spike"):
                for metric in ("pr", "pair_r", "pair_abs_r"):
                    values = [r[tier][metric] for r in panel]
                    if all(v is not None for v in values):
                        fields[f"{tier}_{metric}"].append(float(np.mean(values)))
            for k in ("1", "4", "16"):
                for field in panel[0]["sampling_variance"][k]:
                    values = [r["sampling_variance"][k][field][:4] for r in panel]
                    fields[f"K{k}_{field}"].append(float(np.mean(values)))
    joined = {key: {field: interval(v, bootstrap) for field, v in series.items() if len(v) == len(con.DRAWS)}
              for key, series in curves.items()}
    return {"paired_draw_summaries": joined, "within_draw_background_blocks": block_uncertainty}


def main():
    run = Path(".phase04b/run-01")
    if json.loads((run / "closure.json").read_text())["status"] != "complete":
        raise SystemExit("diagnostics require closed confirmatory evidence")
    rows = [json.loads(p.read_text()) for p in sorted(run.glob("cells/*/*/result.json"))]
    grid = matched(rows, {(d, *cell) for d in con.DRAWS for cell in pop.ROSTER})
    boot = reservoir.rng(con.BOOTSTRAP).integers(16, size=(20_000, 16))
    summary = {**summaries(grid, boot), "population": population(grid, boot)}
    Path("reports/PHASE_04B_DIAGNOSTICS.json").write_text(json.dumps(summary, separators=(",", ":"), sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
