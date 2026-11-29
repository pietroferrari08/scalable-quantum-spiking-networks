"""Invoke the frozen Phase 04B exporter through its existing accuracy API.

The frozen exporter calls the readout selector argument ``kind``. The
existing ``population_stats.accuracy`` API names that same argument
``variant``. Forward the unchanged selector. The production source,
statistical estimands and archived evidence stay byte-identical.
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import phase04b_analysis as frozen
from sqsn.population_stats import accuracy


def select_accuracy(entry, m, tier, *, kind, prefix):
    return accuracy(entry, m, tier, variant=kind, prefix=prefix)


if __name__ == "__main__":
    frozen.accuracy = select_accuracy
    frozen.main()
