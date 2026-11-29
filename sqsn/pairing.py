"""Keyed accuracy contrasts, executable only with a disposable mock manifest in Phase 01."""

from dataclasses import dataclass
import re

import numpy as np
from scipy.stats import t

from .reservoir import rng

ENDPOINTS = ((16, "C"), (16, "D"), (64, "C"), (64, "D"))
SHA256 = re.compile("[a-f0-9]{64}")


@dataclass(frozen=True)
class Cell:
    replicate: str
    width: int
    arm: str
    correct: int
    total: int
    example_hash: str
    fit_hash: str
    graph_hash: str
    uniform_hash: str


def interpretation(low, high):
    direction = "positive" if low > 0 else "negative" if high < 0 else "unresolved"
    if -2 < low <= high < 2:
        practical = "bounded"
    elif low > 2:
        practical = "beyond +2"
    elif high < -2:
        practical = "beyond -2"
    else:
        practical = "unresolved"
    return direction, practical


def paired(rows, manifest, bootstrap_seed="whole-vector-v1"):
    """Reject the entire analysis if any expected primary record is invalid."""
    if manifest["cohort"] != "mock":
        raise ValueError("Phase 01 pairing requires the disposable mock cohort")
    roster = manifest["roster"]
    if len(roster) != 16 or len(set(roster)) != 16:
        raise ValueError("expected 16 distinct synthetic replicate IDs")
    expected = {(rep, width, arm) for rep in roster for width, arm in ENDPOINTS}
    ledger = {}
    for row in rows:
        key = (row.replicate, row.width, row.arm)
        if key not in expected or key in ledger:
            raise ValueError(f"unexpected or duplicate cell {key}")
        if (type(row.correct) is not int or type(row.total) is not int
                or not 0 <= row.correct <= row.total or row.total != manifest["denominator"]
                or row.total <= 0):
            raise ValueError(f"invalid accuracy counts {key}")
        data = manifest["data"][row.replicate]
        width = data["widths"][str(row.width)]
        observed = (row.example_hash, row.fit_hash, row.graph_hash, row.uniform_hash)
        required = (data["score"], data["fit"], width["graph"], width["uniforms"])
        if observed != required or any(not SHA256.fullmatch(value) for value in observed):
            raise ValueError(f"mismatched provenance {key}")
        ledger[key] = row
    if expected != ledger.keys():
        raise ValueError("incomplete paired roster")
    vectors = np.array([[100 * ledger[rep, w, a].correct / ledger[rep, w, a].total
                         for w, a in ENDPOINTS] for rep in roster])
    gaps = vectors[:, ::2] - vectors[:, 1::2]
    interaction = gaps[:, 1] - gaps[:, 0]
    mean, sd = float(interaction.mean()), float(interaction.std(ddof=1))
    half = t.ppf(0.975, 15) * sd / np.sqrt(16)
    low, high = float(mean - half), float(mean + half)
    choice = rng("xor", "mock", bootstrap_seed).integers(16, size=(20_000, 16))
    boot = np.quantile(interaction[choice].mean(axis=1), (0.025, 0.975))
    direction, practical = interpretation(low, high)
    boot_direction, boot_practical = interpretation(*boot)
    return {"replicate_ids": roster, "accuracies_pp": vectors.tolist(), "gaps_pp": gaps.tolist(),
            "mean_accuracies_pp": vectors.mean(axis=0).tolist(), "mean_gaps_pp": gaps.mean(axis=0).tolist(),
            "interactions_pp": interaction.tolist(), "mean_pp": mean, "sd_pp": sd, "t95_pp": [low, high],
            "bootstrap95_pp": boot.tolist(), "degenerate": sd == 0,
            "direction": direction, "practical": practical,
            "bootstrap_direction": boot_direction, "bootstrap_practical": boot_practical,
            "interval_interpretations_disagree": (direction, practical) != (boot_direction, boot_practical)}


def paired_shd_mock(rows, manifest):
    """Validate a shared-utterance, eight-seed application contrast on mock data."""
    roster = manifest["roster"]
    if manifest["cohort"] != "mock" or len(roster) != 8 or len(set(roster)) != 8:
        raise ValueError("expected eight mock SHD paired model draws")
    expected = {(rep, arm) for rep in roster for arm in ("C", "D")}
    ledger = {}
    for row in rows:
        key = (row.replicate, row.arm)
        if key not in expected or key in ledger or row.width != 32:
            raise ValueError(f"unexpected or duplicate SHD cell {key}")
        if (type(row.correct) is not int or type(row.total) is not int
                or not 0 <= row.correct <= row.total or row.total != manifest["denominator"]
                or row.total <= 0):
            raise ValueError(f"invalid SHD accuracy counts {key}")
        expected_draw = manifest["draws"][row.replicate]
        observed = (row.example_hash, row.fit_hash, row.graph_hash, row.uniform_hash)
        required = (manifest["score"], manifest["fit"], expected_draw["graph"], expected_draw["uniforms"])
        if observed != required or any(not SHA256.fullmatch(value) for value in observed):
            raise ValueError(f"mismatched SHD provenance {key}")
        ledger[key] = row
    if expected != ledger.keys():
        raise ValueError("incomplete paired SHD roster")
    vectors = [[100 * ledger[rep, arm].correct / manifest["denominator"] for arm in ("C", "D")]
               for rep in roster]
    c, d = np.array(vectors).T
    gaps = c - d
    mean, sd = float(gaps.mean()), float(gaps.std(ddof=1))
    half = t.ppf(0.975, 7) * sd / np.sqrt(8)
    return {"replicate_ids": roster, "accuracies_pp": vectors, "gaps_pp": gaps.tolist(),
            "mean_accuracies_pp": np.mean(vectors, axis=0).tolist(),
            "mean_pp": mean, "sd_pp": sd, "t95_pp": [float(mean - half), float(mean + half)]}
