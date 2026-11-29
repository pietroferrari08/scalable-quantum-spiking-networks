"""Training-only standardized affine ridge and feature adequacy summaries."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Ridge:
    mean: np.ndarray
    scale: np.ndarray
    active: np.ndarray
    coefficients: np.ndarray
    intercept: np.ndarray

    def decision(self, inputs):
        return self.intercept + ((inputs[:, self.active] - self.mean) / self.scale) @ self.coefficients

    def predict(self, inputs):
        return self.decision(inputs).argmax(axis=1)


def fit(inputs, labels, classes, penalty):
    inputs, labels = np.asarray(inputs, dtype=float), np.asarray(labels)
    if (inputs.ndim != 2 or labels.shape != (len(inputs),) or not len(inputs)
            or labels.dtype.kind not in "iu" or np.any((labels < 0) | (labels >= classes))
            or not np.isfinite(inputs).all() or not np.isfinite(penalty) or penalty <= 0):
        raise ValueError("invalid ridge training records")
    scale = inputs.std(axis=0)
    active = scale > 1e-12
    mean, scale = inputs[:, active].mean(axis=0), scale[active]
    x = (inputs[:, active] - mean) / scale
    y = np.eye(classes)[labels]
    intercept = y.mean(axis=0)
    gram = x.T @ x + (len(x) * penalty) * np.eye(x.shape[1])
    return Ridge(mean, scale, active, np.linalg.solve(gram, x.T @ (y - intercept)), intercept)


def adequacy(inputs, labels, head, spikes=True):
    centered = inputs - inputs.mean(axis=0)
    features = {"active": int(head.active.sum()), "width": inputs.shape[1],
                "rank": int(np.linalg.matrix_rank(centered)),
                "sd_mean": float(inputs.std(axis=0).mean()),
                "train_accuracy": float(np.mean(head.predict(inputs) == labels)),
                "majority_accuracy": float(np.bincount(labels).max() / len(labels))}
    if spikes:
        features.update(silent=int(np.all(inputs == 0, axis=0).sum()),
                        saturated=int(np.all(inputs == 1, axis=0).sum()))
    return features
