"""Measure integrated Phase 01 CPU paths with training or disposable fixtures."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
import resource
import time

import numpy as np

from . import reservoir, readout, shd, supervised, tasks

PENALTIES = (0.0001, 0.001, 0.01, 0.1)
BATCH = 32
DRAW = "P01"
CONFIGURATIONS = [
    ("xor", family, width, 1, 0.75)
    for family in reservoir.FAMILIES for width in (16, 32, 64)
] + [("xor", family, 16, 1, 0.75) for family in (
    "reset", "zero_coupling", "adaptive_threshold", "adaptive_noaccum"
)] + [("xor", arm, width, 1, 0) for arm in ("C", "D") for width in (16, 64)
] + [("xor", arm, 16, 2, 0.75) for arm in ("C", "D")
] + [("shd", family, 32, 1, 0.75) for family in ("C", "D", "adaptive", "echo", "count")]


def rss():
    """This driver has one process and no data workers. Darwin reports bytes."""
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def features(x, ids, task, cohort, replicate, network, family, g, r,
             batch_size=BATCH, partition="shared"):
    noise = reservoir.seed(task, cohort, replicate, network.width, partition, "uniforms")
    pool = "last" if task == "xor" else "mean"
    instrument = (reservoir.Instrument(network.beta, network.gamma)
                  if family in ("C", "D", "reset") else None)
    return np.concatenate([
        reservoir.run(x[i:i+batch_size], network, family, noise, ids[i:i+batch_size], g, r,
                      pool=pool, instrument=instrument)
        for i in range(0, len(ids), batch_size)
    ])


def measure(task, family, width, memories, x_fit, x_val, y_fit, y_val, ids_fit, ids_val,
            g=1.5, r=0.75, draws=DRAW, quality=True):
    start_cpu = time.process_time()
    network = reservoir.make_network(task, "pilot", draws, width, x_fit.shape[-1], memories)
    start = time.perf_counter()
    if family == "zero_coupling":
        network = replace(network, gamma=np.zeros_like(network.gamma))
    implementation = "C" if family == "zero_coupling" else family
    if family == "count":
        train = x_fit.sum(axis=1)
    else:
        train = features(x_fit, ids_fit, task, "pilot", draws, network, implementation, g, r,
                         partition="fit")
    generated = time.perf_counter()
    if family == "count":
        val = x_val.sum(axis=1)
    else:
        val = features(x_val, ids_val, task, "pilot", draws, network, implementation, g, r,
                       partition="validation")
    inferred = time.perf_counter()
    classes = 2 if task == "xor" else 20
    heads = [readout.fit(train, y_fit, classes, penalty) for penalty in PENALTIES]
    validation = [float(np.mean(head.predict(val) == y_val)) for head in heads]
    fit_time = time.perf_counter() - inferred
    batches = (len(x_fit) + BATCH - 1) // BATCH + (len(x_val) + BATCH - 1) // BATCH
    item = {"task": task, "family": family, "width": width, "memories": memories,
            "g": g, "r": r, "draw": draws, "batch_size": BATCH, "batches": batches,
            "status": "ok", "fit_examples": len(x_fit), "validation_examples": len(x_val),
            "fit_feature_s": generated - start, "val_feature_s": inferred - generated,
            "heads_s": fit_time, "elapsed_s": time.perf_counter() - start,
            "cpu_s": time.process_time() - start_cpu, "rss_bytes": rss()}
    if quality:
        item.update(validation_accuracies=validation,
                    adequacy=readout.adequacy(train, y_fit, heads[1], family != "echo"))
    if family != "count":
        updates = (len(x_fit) + len(x_val)) * x_fit.shape[1] * width
        item.update(updates=updates, updates_s=updates / item["elapsed_s"])
    return item


def shd_batch(data, limit=None):
    fit, val = (data.partition[name][:limit] for name in ("fit", "validation"))
    return data.frames[fit], data.frames[val], data.labels[fit], data.labels[val], fit, val


def synthetic_batch(n_fit=1024, n_val=512):
    fit = tasks.episodes("development", "fit", DRAW, n_fit)
    val = tasks.episodes("development", "validation", DRAW, n_val)
    return fit.inputs, val.inputs, fit.labels[:, 0], val.labels[:, 0], fit.ids, val.ids


def run_pilot(path, output, sustain):
    supervised.torch.set_num_threads(1)
    supervised.torch.set_num_interop_threads(1)
    def record(kind, **row):
        output.write(json.dumps({"kind": kind, **row}, allow_nan=False) + "\n")
        output.flush()

    start = time.perf_counter()
    cpu = time.process_time()
    data = shd.TrainingSHD(path)
    record("load", elapsed_s=time.perf_counter() - start, cpu_s=time.process_time() - cpu, rss_bytes=rss())
    real, synthetic = shd_batch(data), synthetic_batch()
    for task, family, width, memories, feedback in CONFIGURATIONS:
        batch = synthetic if task == "xor" else real
        # One warm-up followed by a complete path with ≥5 batches.
        small = tuple(x[:BATCH] for x in batch)
        measure(task, family, width, memories, *small, r=feedback)
        record("reservoir", **measure(task, family, width, memories, *batch, r=feedback))
    model = supervised.AdaptiveSNN(DRAW)
    fit, val = (data.partition[key] for key in ("fit", "validation"))
    record("snn_config", draw=DRAW, lr=0.001, weight_decay=0.0, batch_size=BATCH,
           trained_scalars=sum(p.numel() for p in model.parameters()), threads=1)
    warm = supervised.AdaptiveSNN("warm")
    supervised.epoch(warm, supervised.optimizer_for(warm, 0.001, 0), data.frames,
                     data.labels, fit[:BATCH], "warm", 0)
    initial = supervised.validate(model, data.frames, data.labels, val)
    record("snn_initial", **initial)
    optimizer = supervised.optimizer_for(model, 0.001, 0)
    for index in range(1, 13):
        start = time.perf_counter()
        cpu = time.process_time()
        fit_metrics = supervised.epoch(model, optimizer, data.frames, data.labels, fit, DRAW, index)
        record("epoch", index=index, elapsed_s=time.perf_counter()-start, cpu_s=time.process_time()-cpu,
               rss_bytes=rss(), **fit_metrics)
        if index % 3 == 0:
            start = time.perf_counter()
            cpu = time.process_time()
            val_metrics = supervised.validate(model, data.frames, data.labels, val)
            record("validation", index=index, elapsed_s=time.perf_counter()-start,
                   cpu_s=time.process_time()-cpu, rss_bytes=rss(), **val_metrics)
    if not sustain:
        return
    start = time.perf_counter()
    round_id = 0
    # Alternate fixed and supervised work on the same single-process CPU path.
    while time.perf_counter() - start < sustain:
        round_id += 1
        for task, family, width, memories, feedback in CONFIGURATIONS:
            if family == "count":
                continue
            batch = synthetic if task == "xor" else real
            record("sustained_reservoir", round=round_id, **measure(
                task, family, width, memories, *batch, r=feedback, quality=False))
        start_epoch = time.perf_counter()
        cpu = time.process_time()
        fit_metrics = supervised.epoch(model, optimizer, data.frames, data.labels, fit, DRAW, 12 + round_id)
        record("sustained_epoch", round=round_id, elapsed_s=time.perf_counter()-start_epoch,
               cpu_s=time.process_time()-cpu, rss_bytes=rss(), **fit_metrics)
        start_val = time.perf_counter()
        cpu = time.process_time()
        val_metrics = supervised.validate(model, data.frames, data.labels, val)
        record("sustained_validation", round=round_id, elapsed_s=time.perf_counter()-start_val,
               cpu_s=time.process_time()-cpu, rss_bytes=rss(), **val_metrics)
    record("sustained_total", elapsed_s=time.perf_counter()-start, rounds=round_id, rss_bytes=rss())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shd-training", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--sustain", type=float, default=600)
    args = parser.parse_args()
    with args.ledger.open("x") as output:
        try:
            run_pilot(args.shd_training, output, args.sustain)
        except Exception as exc:
            output.write(json.dumps({"kind": "failure", "type": type(exc).__name__, "error": str(exc)}) + "\n")
            raise


if __name__ == "__main__":
    main()
