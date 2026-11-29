"""Supplemental fixed-configuration Phase 01 checks on authorized data."""

import argparse
import json
from pathlib import Path
import time

import numpy as np

from . import diagnostics, pilot, readout, reservoir, shd, supervised, tasks


def run(archive, record):
    start = time.perf_counter()
    data = shd.TrainingSHD(archive)
    record("load", elapsed_s=time.perf_counter() - start, rss_bytes=pilot.rss())
    corpus = tasks.episodes("development", "fit", "numerical-P01", 32)
    for task, width, depth in (("xor", 16, 1), ("xor", 32, 1), ("xor", 64, 1),
                                ("xor", 16, 2), ("shd", 32, 1)):
        ids = corpus.ids if task == "xor" else data.partition["fit"][:32]
        sample = corpus.inputs if task == "xor" else data.frames[ids]
        network = reservoir.make_network(task, "numerical", "P01", width, sample.shape[-1], depth)
        for arm in ("C", "D"):
            args = (sample, network, arm, 787, ids)
            features, actual = reservoir.run(*args, trace=True)
            other_features, generic = reservoir.run(*args, trace=True, specialized=False)
            if not np.array_equal(features, other_features):
                raise ArithmeticError("reservoir implementations changed recorded features")
            residuals = [max(float(np.max(abs(a[index] - b[index]))) for a, b in zip(actual, generic))
                         for index in (0, 2, 3)]
            if max(residuals) > 1e-10 or any(not np.array_equal(a[1], b[1]) for a, b in zip(actual, generic)):
                raise ArithmeticError("reservoir implementations disagree on the realized trajectory")
            record("kernel_check", task=task, width=width, memories=depth, arm=arm,
                   drive_state_probability_abs_residual=residuals, identical_bits=True)

    torch = supervised.torch
    model = supervised.AdaptiveSNN("numerical-P01")
    ids = data.partition["fit"][:32]
    for dtype, tolerance in ((torch.float64, 1e-10), (torch.float32, 2e-6)):
        model.to(dtype=dtype)
        x = torch.tensor(data.frames[ids], dtype=dtype)
        y = torch.tensor(data.labels[ids])
        outputs, gradients = [], []
        for reference in (False, True):
            model.zero_grad(set_to_none=True)
            result = model(x, reference=reference)
            torch.nn.functional.cross_entropy(result, y).backward()
            outputs.append(result.detach())
            gradients.append([p.grad.clone() for p in model.parameters()])
        logit_residual = (outputs[0] - outputs[1]).abs().max().item()
        gradient_residual = max((a - b).abs().max().item() for a, b in zip(*gradients))
        if max(logit_residual, gradient_residual) > tolerance:
            raise ArithmeticError("optimized BPTT differs from the autograd oracle")
        record("bptt_check", dtype=str(dtype), logit_abs_residual=logit_residual,
               gradient_abs_residual=gradient_residual, tolerance=tolerance, rss_bytes=pilot.rss())
    diagnostic = diagnostics.development_diagnostics()
    record("synthetic_diagnostics", **diagnostic, rss_bytes=pilot.rss())
    # Retest the final QLIF threshold implementation at each core width.
    task = pilot.synthetic_batch()
    for width in (16, 32, 64):
        for index in range(5):
            record("corrected_reservoir", repeat=index+1,
                   **pilot.measure("xor", "qlif", width, 1, *task))
    # Timing control uses identical channel occupancy counts and moves silence with its frame.
    start = time.perf_counter()
    ids = np.arange(len(data.frames))
    original_counts = data.frames.sum(axis=1)
    data.frames = shd.shuffled_frames(data.frames, ids)
    if not np.array_equal(data.frames.sum(axis=1), original_counts):
        raise ArithmeticError("SHD timing control altered channel occupancy counts")
    record("shuffle", elapsed_s=time.perf_counter() - start, rss_bytes=pilot.rss())
    batch = pilot.shd_batch(data)
    for name in ("C", "D", "adaptive", "echo", "count"):
        record("timing_control_reservoir", **pilot.measure("shd", name, 32, 1, *batch))
    model = supervised.AdaptiveSNN(pilot.DRAW)
    optimizer = supervised.optimizer_for(model, 0.001, 0)
    fit, val = data.partition["fit"], data.partition["validation"]
    for index in range(1, 13):
        start = time.perf_counter()
        training = supervised.epoch(model, optimizer, data.frames, data.labels, fit, pilot.DRAW, index)
        record("timing_control_epoch", index=index, elapsed_s=time.perf_counter()-start,
               rss_bytes=pilot.rss(), **training)
        if index % 3 == 0:
            start = time.perf_counter()
            validation = supervised.validate(model, data.frames, data.labels, val)
            record("timing_control_validation", index=index, elapsed_s=time.perf_counter()-start,
                   rss_bytes=pilot.rss(), **validation)
    x, _, y, _, _, _ = batch
    features = x.sum(axis=1)
    head = readout.fit(features, y, 20, 0.001)
    record("static_invariance", max_count_difference=0,
           static_train_accuracy=float(np.mean(head.predict(features) == y)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shd-training", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    args = parser.parse_args()
    supervised.torch.set_num_threads(1)
    supervised.torch.set_num_interop_threads(1)
    with args.ledger.open("x") as handle:
        def record(kind, **row):
            handle.write(json.dumps({"kind": kind, **row}, allow_nan=False) + "\n")
            handle.flush()
        try:
            run(args.shd_training, record)
        except Exception as exc:
            record("failure", type=type(exc).__name__, error=str(exc))
            raise


if __name__ == "__main__":
    main()
