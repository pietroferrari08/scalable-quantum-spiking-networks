"""Render absolute-accuracy temporal profiles from the frozen Phase 04B statistics."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.phase03b_figures import Chart, COLORS, LABELS


LAGS = (1, 2, 4, 8)


def temporal_profiles(path, svg):
    stats = json.loads(path.read_text())["scaling"]
    chart = Chart(1120, 675, "Temporal decoding profiles at 16 and 128 modules",
                  "Independent means with pointwise 95% paired-draw intervals. Solid: 128 modules. Dashed: 16 modules.")
    for index, (design, comparison) in enumerate((
        ("fixed", "Fixed width-128 history"), ("natural_full", "Natural network width"),
    )):
        for column, family in enumerate(("C", "D")):
            series = []
            for size in (16, 128):
                levels = stats[design][family]["levels"][str(size)]
                for tier in ("p", "spike"):
                    by_lag = levels[tier]["by_task"]
                    points = [(lag, by_lag[f"lag{lag}"]["mean"], by_lag[f"lag{lag}"]["t95"]) for lag in LAGS]
                    series.append((COLORS[tier], size == 16, points))
            chart.panel(40 + column * 537, 122 + index * 249, 490, 227,
                        f"{comparison} · {LABELS[family]}", "Delay (bins)", "Accuracy (%)",
                        list(LAGS), list(range(40, 101, 10)), series)
    chart.legend([("Exact probability", COLORS["p"], False), ("Committed spikes", COLORS["spike"], False),
                  ("128 modules", "#49505c", False), ("16 modules", "#49505c", True)], 639)
    chart.write(svg)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    args = parser.parse_args()
    temporal_profiles(args.reports / "PHASE_04B_STATISTICS.json", args.reports / "figures/phase-04b-temporal.svg")


if __name__ == "__main__":
    main()
