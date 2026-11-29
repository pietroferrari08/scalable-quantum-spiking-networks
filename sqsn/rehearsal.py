"""Disposable train, validate, freeze, refit, predict and paired-analysis rehearsal."""

from dataclasses import asdict
import json
from pathlib import Path

import numpy as np

from . import pairing, readout, reservoir, tasks

GAINS = ((0.5, 0.25), (0.5, 0.75), (1.5, 0.25), (1.5, 0.75))
PENALTIES = (0.0001, 0.001, 0.01, 0.1)
WIDTHS = (16, 32, 64)
DEV = ("D01", "D02", "D03")
MOCK = tuple(f"M{i:02}" for i in range(1, 17))


def generate(count, replicate, partition):
    return tasks.episodes("mock", partition, replicate, count)


def run_cell(dataset, network, replicate, partition, arm, g, r):
    key = reservoir.seed("xor", "mock", replicate, network.width, partition, "uniforms")
    x = reservoir.run(dataset.inputs, network, arm, key, dataset.ids, g, r)
    return x, key


def select(counts=(32, 16)):
    ledger = []
    fit_count, val_count = counts
    for draw in DEV:
        fit_examples = generate(fit_count, draw, "fit")
        val_examples = generate(val_count, draw, "validation")
        for width in WIDTHS:
            network = reservoir.make_network("xor", "mock", draw, width, 2)
            for arm in ("C", "D"):
                for g, r in GAINS:
                    train, _ = run_cell(fit_examples, network, draw, "fit", arm, g, r)
                    val, _ = run_cell(val_examples, network, draw, "validation", arm, g, r)
                    for penalty in PENALTIES:
                        head = readout.fit(train, fit_examples.labels[:, 0], 2, penalty)
                        correct = int(np.sum(head.predict(val) == val_examples.labels[:, 0]))
                        ledger.append((draw, width, arm, g, r, penalty, correct))
    complete = [(g, r, p) for g, r in GAINS for p in PENALTIES]
    scores = {key: sum(row[-1] for row in ledger if tuple(row[3:6]) == key) for key in complete}
    selected = max(complete, key=scores.__getitem__)
    return {"cohort": "mock", "selected": selected, "selection_ledger": ledger,
            "select_fit_count": fit_count, "select_validation_count": val_count}


def independent_scores(x_train, y_train, x_score, penalty):
    """Least-squares through an augmented design, with a free intercept."""
    good = x_train.std(axis=0) > 1e-12
    average, scale = x_train[:, good].mean(axis=0), x_train[:, good].std(axis=0)
    train = (x_train[:, good] - average) / scale
    design = np.column_stack((np.ones(len(train)), train))
    regularizer = np.sqrt(len(train) * penalty) * np.eye(design.shape[1])
    regularizer[0, 0] = 0
    targets = np.vstack((np.eye(2)[y_train], np.zeros((len(regularizer), 2))))
    coefficients = np.linalg.lstsq(np.vstack((design, regularizer)), targets, rcond=None)[0]
    test = np.column_stack((np.ones(len(x_score)), (x_score[:, good] - average) / scale))
    return test @ coefficients


def predict_frozen(frozen, fit_count=32, score_count=24):
    if frozen.get("cohort") != "mock":
        raise ValueError("rehearsal only accepts mock data")
    g, r, penalty = frozen["selected"]
    predictions = []
    manifest = {"cohort": "mock", "roster": list(MOCK), "denominator": score_count, "data": {}}
    residual = 0.0
    for draw in MOCK:
        fit_examples = generate(fit_count, draw, "fit")
        score_examples = generate(score_count, draw, "score")
        data = {"fit": fit_examples.checksum, "score": score_examples.checksum, "widths": {}}
        manifest["data"][draw] = data
        for width in WIDTHS:
            network = reservoir.make_network("xor", "mock", draw, width, 2)
            graph = tasks.digest(network.inputs, network.recurrent, network.bias, network.beta, network.gamma)
            noise = reservoir.seed("xor", "mock", draw, width, "score", "uniforms")
            uniform_hash = tasks.digest(reservoir.uniforms(noise, score_examples.ids, 24, width))
            data["widths"][str(width)] = {"graph": graph, "uniforms": uniform_hash}
            for arm in ("C", "D"):
                train, _ = run_cell(fit_examples, network, draw, "fit", arm, g, r)
                score, observed_noise = run_cell(score_examples, network, draw, "score", arm, g, r)
                if noise != observed_noise:
                    raise ValueError("score RNG address disagrees with manifest")
                head = readout.fit(train, fit_examples.labels[:, 0], 2, penalty)
                actual = head.decision(score)
                independent = independent_scores(train, fit_examples.labels[:, 0], score, penalty)
                diff = float(np.max(abs(independent - actual)))
                if diff > 1e-10:
                    raise ArithmeticError("mock ridge scores disagree with independent fit")
                residual = max(residual, diff)
                predictions.append({"replicate": draw, "width": width, "arm": arm,
                                    "fit_hash": fit_examples.checksum, "example_hash": score_examples.checksum,
                                    "graph_hash": graph, "uniform_hash": uniform_hash,
                                    "ids": score_examples.ids.tolist(), "scores": actual.tolist()})
    return manifest, predictions, residual


def score_predictions(manifest, predictions, label_transform=None):
    if manifest.get("cohort") != "mock":
        raise ValueError("rehearsal only accepts mock data")
    rows = []
    for entry in predictions:
        draw = entry["replicate"]
        examples = generate(manifest["denominator"], draw, "score")
        if not np.array_equal(entry["ids"], examples.ids):
            raise ValueError("prediction example IDs disagree with score partition")
        scores = np.asarray(entry["scores"], dtype=float)
        if scores.shape != (len(examples.ids), 2) or not np.isfinite(scores).all():
            raise ValueError("invalid mock score array")
        labels = examples.labels[:, 0]
        if label_transform is not None:
            labels = label_transform(labels)
        rows.append(pairing.Cell(draw, entry["width"], entry["arm"],
                                 int(np.sum(scores.argmax(axis=1) == labels)), len(labels),
                                 entry["example_hash"], entry["fit_hash"], entry["graph_hash"],
                                 entry["uniform_hash"]))
    return rows


def write_json(path, data):
    with path.open("x") as output:
        json.dump(data, output, indent=2, allow_nan=False)
        output.write("\n")


def rehearse(directory):
    directory.mkdir(parents=True, exist_ok=False)
    write_json(directory / "freeze.json", select())
    frozen = json.loads((directory / "freeze.json").read_text())
    manifest, predictions, residual = predict_frozen(frozen)
    write_json(directory / "manifest.json", manifest)
    write_json(directory / "predictions.json", predictions)
    cells = score_predictions(manifest, json.loads((directory / "predictions.json").read_text()))
    write_json(directory / "all_cells.json", [asdict(cell) for cell in cells])
    primary = [cell for cell in cells if cell.width != 32]
    result = pairing.paired(primary, manifest)
    return {"mock_only": True, "primary_cells": len(primary), "all_cells": len(cells),
            "selection_rows": len(frozen["selection_ledger"]),
            "max_independent_readout_abs_residual": residual, "result": result}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    config = parser.parse_args()
    write_json(config.directory / "summary.json", rehearse(config.directory))
    from .shd_rehearsal import run_and_write
    run_and_write(config.directory / "shd")
