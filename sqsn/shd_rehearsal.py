"""Exercise SHD's shared-utterance pairing with generated mock records only."""

from dataclasses import asdict

import numpy as np

from . import pairing, readout, reservoir, tasks
from .rehearsal import GAINS, PENALTIES, write_json


def cohort(checkpoint, count):
    random = reservoir.rng("shd", "mock", checkpoint, "features")
    labels = random.permutation(np.tile(np.arange(20), count // 20))
    inputs = random.binomial(1, 0.1, (count, 100, 70)).astype(np.uint8)
    inputs[np.arange(count), :, labels] = 1
    return np.arange(count, dtype=np.uint32), inputs, labels


def simulate(draw, arm, network, records, partition, g, r):
    ids, inputs, _ = records
    noise = reservoir.seed("shd", "mock", draw, 32, partition, "uniforms")
    return reservoir.run(inputs, network, arm, noise, ids, g, r, pool="mean")


def rehearse(directory):
    directory.mkdir()
    fit = cohort("fit", 40)
    validation = cohort("validation", 20)
    roster = [f"MA{i:02}" for i in range(1, 9)]
    candidates = [(g, r, penalty) for g, r in GAINS for penalty in PENALTIES]
    scores = dict.fromkeys(candidates, 0)
    for draw in ("MD01", "MD02", "MD03"):
        net = reservoir.make_network("shd", "mock", draw, 32, 70)
        for arm in ("C", "D"):
            for g, r in GAINS:
                train = simulate(draw, arm, net, fit, "fit", g, r)
                valid = simulate(draw, arm, net, validation, "validation", g, r)
                for penalty in PENALTIES:
                    predictor = readout.fit(train, fit[2], 20, penalty)
                    scores[g, r, penalty] += int(np.sum(predictor.predict(valid) == validation[2]))
    g, r, penalty = max(scores, key=scores.__getitem__)
    write_json(directory / "freeze.json", {"cohort": "mock", "roster": roster,
                                           "selected": [g, r, penalty],
                                           "selection_totals": [[*key, value] for key, value in scores.items()]})
    training = tuple(np.concatenate((a, b)) for a, b in zip(fit, validation))
    # Mock partitions have independent RNG streams and disjoint original IDs.
    training = (np.arange(len(training[0]), dtype=np.uint32), *training[1:])
    score = cohort("mock-score", 20)
    score = (score[0] + 60, *score[1:])
    manifest = {"cohort": "mock", "roster": roster, "denominator": len(score[0]),
                "fit": tasks.digest(*training[:2]), "score": tasks.digest(*score[:2]), "draws": {}}
    predictions = []
    for draw in roster:
        net = reservoir.make_network("shd", "mock", draw, 32, 70)
        graph_hash = tasks.digest(net.inputs, net.recurrent, net.bias, net.beta, net.gamma)
        noise = reservoir.seed("shd", "mock", draw, 32, "score", "uniforms")
        uniform_hash = tasks.digest(reservoir.uniforms(noise, score[0], 100, 32))
        manifest["draws"][draw] = {"graph": graph_hash, "uniforms": uniform_hash}
        for arm in ("C", "D"):
            tr = simulate(draw, arm, net, training, "refit", g, r)
            va = simulate(draw, arm, net, score, "score", g, r)
            head = readout.fit(tr, training[2], 20, penalty)
            predictions.append({"replicate": draw, "arm": arm, "ids": score[0].tolist(),
                                "predicted": head.predict(va).tolist(),
                                "fit_hash": tasks.digest(*training[:2]),
                                "score_hash": tasks.digest(*score[:2]),
                                "graph_hash": graph_hash, "uniform_hash": uniform_hash})
    write_json(directory / "manifest.json", manifest)
    write_json(directory / "predictions.json", predictions)
    return manifest, rows_from_predictions(predictions, manifest, score)


def rows_from_predictions(predictions, manifest, score):
    if tasks.digest(*score[:2]) != manifest["score"] or len(score[0]) != manifest["denominator"]:
        raise ValueError("unexpected mock SHD score partition")
    rows = []
    for row in predictions:
        prediction = np.array(row["predicted"])
        if (not np.array_equal(row["ids"], score[0]) or prediction.shape != score[2].shape
                or prediction.dtype.kind not in "iu" or np.any((prediction < 0) | (prediction >= 20))):
            raise ValueError("invalid SHD mock prediction")
        rows.append(pairing.Cell(row["replicate"], 32, row["arm"],
                                 int(np.sum(prediction == score[2])), len(prediction),
                                 row["score_hash"], row["fit_hash"], row["graph_hash"], row["uniform_hash"]))
    return rows


def run_and_write(directory):
    manifest, rows = rehearse(directory)
    result = pairing.paired_shd_mock(rows, manifest)
    write_json(directory / "all_cells.json", [asdict(cell) for cell in rows])
    write_json(directory / "summary.json", {"mock_only": True, "paired_cells": len(rows), "result": result})
