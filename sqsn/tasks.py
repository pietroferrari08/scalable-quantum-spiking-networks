"""Synthetic development episodes and their temporal and count controls."""

from collections import deque
from dataclasses import dataclass
from hashlib import sha256
from math import comb
from fractions import Fraction

import numpy as np

from .reservoir import rng

BINS = 24
TARGETS = (19, 15)


def digest(*arrays):
    result = sha256()
    for value in arrays:
        value = np.ascontiguousarray(value)
        result.update(str((value.dtype.str, value.shape)).encode())
        result.update(value.tobytes())
    return result.hexdigest()


@dataclass(frozen=True)
class Episodes:
    ids: np.ndarray
    bits: np.ndarray

    @property
    def inputs(self):
        return np.eye(2, dtype=np.uint8)[self.bits]

    @property
    def labels(self):
        return labels(self.bits)

    @property
    def checksum(self):
        return digest(self.ids, self.bits)


def labels(bits):
    return np.column_stack((bits[:, 19] ^ bits[:, 15], bits[:, 19], bits[:, 22] ^ bits[:, 21]))


def episodes(cohort, partition, replicate, count):
    if cohort not in ("development", "mock"):
        raise ValueError("only development and disposable mock cohorts are authorized")
    if partition not in ("fit", "validation", "score") or count <= 0 or count % 4:
        raise ValueError("a partition must have complete target-pair blocks")
    random = rng("xor", cohort, partition, replicate, "episodes")
    bits = random.integers(0, 2, (count, BINS), dtype=np.uint8)
    balanced = random.permutation(np.repeat(np.arange(4), count // 4))
    bits[:, 19] = balanced // 2
    bits[:, 15] = balanced % 2
    return Episodes(np.arange(count, dtype=np.uint32), bits)


def count_preserving_swap(bits, target=19):
    if target not in TARGETS:
        raise ValueError("the swapped queried bit must be one XOR operand")
    other = np.array([t for t in range(BINS) if t not in TARGETS])
    eligible = bits[:, other] != bits[:, [target]]
    keep = np.flatnonzero(eligible.any(axis=1))
    index = other[eligible[keep].argmax(axis=1)]
    swapped = bits[keep].copy()
    rows = np.arange(len(keep))
    swapped[rows, index], swapped[:, target] = swapped[:, target].copy(), swapped[rows, index].copy()
    return keep, swapped


def count_rule(bits):
    count = bits.sum(axis=1).astype(int)
    return (4 * count * (BINS - count) > BINS * (BINS - 1)).astype(int)


def count_accuracy_exact():
    """Independent combinatorial tally of each class within each count."""
    free_assignments = [0, 0] + [comb(BINS - 2, k) for k in range(BINS - 1)] + [0, 0]
    scores = []
    for total in range(BINS + 1):
        zero = free_assignments[total + 2] + free_assignments[total]
        one = 2 * free_assignments[total + 1]
        scores.append(max(zero, one))
    return Fraction(sum(scores), 2**BINS)


def delay_features(bits):
    """Privileged oracle implementation using an explicit nine-bin delay line."""
    delay = deque(maxlen=9)
    for frame in (bits.astype(int) * 2 - 1).T:
        delay.appendleft(frame)
    return np.column_stack((delay[4], delay[8], delay[4] * delay[8]))


def majority_prediction(training_labels, count):
    """Use lower label ID at equal training frequency."""
    return np.full(count, np.bincount(training_labels).argmax())
