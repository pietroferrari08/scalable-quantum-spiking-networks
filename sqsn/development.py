"""Matched fit/validation grids in the Phase 02 development namespaces."""

import argparse
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from itertools import product
import json
from pathlib import Path
import shutil
import signal
import time

import numpy as np

from . import readout, reservoir, shd, supervised, tasks
from .pilot import BATCH, rss
from .rehearsal import GAINS, PENALTIES

ROOT = "phase02"
DRAWS = ("D01", "D02", "D03")
WIDTHS = (16, 32, 64)
SPEECH = ("C", "D", "adaptive", "echo")
FAMILY_CAP = 5400
DEVELOPMENT_CAP = 18 * 3600


@dataclass(frozen=True)
class Setting:
    label: str
    g: float
    r: float
    penalty: float
    products: bool = False


SCREEN = ("anchor", "encoding", "fine", "time_alternative", "feedback", "ring", "local", "tonic")
CORE_SETTINGS = tuple(Setting("core", g, r, p) for (g, r), p in product(GAINS, PENALTIES))
SCREEN_SETTINGS = tuple(Setting(mode, 1, 1.25 if mode == "feedback" else 0.5, penalty, augment)
                        for mode, augment, penalty in product(SCREEN, (False, True), (.001, .1)))


def grid(block):
    if block == "core":
        return CORE_SETTINGS
    if block == "screen":
        return SCREEN_SETTINGS
    raise ValueError("unknown development block")


def architecture(task):
    return (reservoir.FAMILIES, WIDTHS) if task == "xor" else (SPEECH, (32,))


def snn_grid(block):
    if block == "core":
        return list(product((.0003, .001), (0., .0001), (1.,), (3, 6, 9, 12)))
    return list(product((.001, .003), (0.,), (.5, 1.), (12, 20, 28, 36)))


def xor_data(draw, samples=1024, validation=512):
    fit = tasks.episodes("development", "fit", f"{ROOT}-{draw}", samples)
    val = tasks.episodes("development", "validation", f"{ROOT}-{draw}", validation)
    return fit, val


def split_shd(data, identity):
    fit, val = (data.partition[name] for name in ("fit", "validation"))
    frames = data.alternate_frames.get(identity, data.frames)
    return frames[fit], frames[val], data.labels[fit], data.labels[val], fit, val


def prepare_xor(bits, mode):
    frames = np.eye(2, dtype=np.uint8)[bits]
    if mode in ("fine", "time_alternative"):
        frames = np.repeat(frames, 2, axis=1)
        if mode == "time_alternative":
            frames[:, 1::2] = 0
    return frames


def prepare_network(task, draw, width, channels, mode, memories=1):
    net = reservoir.make_network(task, ROOT, draw, width, channels, memories)
    if mode == "encoding" and task == "xor":
        return replace(net, inputs=np.stack((net.inputs[0], -net.inputs[0])))
    if mode == "tonic":
        return replace(net, bias=net.bias + .35)
    if mode == "local":
        return replace(net, beta=net.beta * .5, gamma=net.gamma * 1.25)
    if mode == "ring":
        weights = np.zeros_like(net.recurrent)
        for unit in range(width):
            original = net.recurrent[:, unit][net.recurrent[:, unit] != 0]
            offsets = [-4, -3, -2, -1, 1, 2, 3, 4]
            sources = list(dict.fromkeys((unit + offset) % width for offset in offsets))
            sources = [src for src in sources if src != unit]
            weights[sources[:len(original)], unit] = original
        return replace(net, recurrent=weights)
    return net


def feature_run(task, draw, family, net, frames, ids, partition, setting, trace_count=0):
    key = reservoir.seed(task, ROOT, draw, net.width, partition, "uniforms")
    pool = "last" if task == "xor" else "mean"
    instrument = reservoir.Instrument(net.beta, net.gamma) if family in ("C", "D", "reset") else None
    out, traces = [], []
    for start in range(0, len(ids), BATCH):
        sl = slice(start, start + BATCH)
        traced = start < trace_count
        value = reservoir.run(frames[sl], net, family, key, ids[sl], setting.g, setting.r,
                              pool=pool, instrument=instrument, trace=traced,
                              retention=setting.label == "local")
        if traced:
            features, trace = value
            traces.append(trace)
        else:
            features = value
        out.append(features)
    trace = [tuple(np.concatenate([batch[t][i] for batch in traces], axis=0)
                   if traces[0][t][i] is not None else None for i in range(4))
             for t in range(len(traces[0]))] if traces else []
    return np.concatenate(out), trace


def transform(features, products):
    if products:
        return np.column_stack((features, features * np.roll(features, -1, axis=1)))
    return features


def score(train, val, y_train, y_val, classes, setting):
    x_train, x_val = (transform(x, setting.products) for x in (train, val))
    head = readout.fit(x_train, y_train, classes, setting.penalty)
    fit = head.predict(x_train)
    pred = head.predict(x_val)
    return head, int(np.sum(fit == y_train)), int(np.sum(pred == y_val)), pred


def qualities(train, family):
    return {"active": int((train.std(0) > 1e-12).sum()), "rank": int(np.linalg.matrix_rank(
                train - train.mean(0))), "dispersion": float(train.std(0).mean()),
            "silent": int(np.all(train == 0, axis=0).sum()),
            "saturated": int(np.all(train == 1, axis=0).sum()) if family != "echo" else None,
            "mean_observation": float(train.mean())}


def speaker_scores(pred, labels, speakers):
    return {str(s): {"correct": int(np.sum(pred[speakers == s] == labels[speakers == s])),
                    "n": int(np.sum(speakers == s))} for s in np.unique(speakers)}


class Ledger:
    def __init__(self, handle, prior=()):
        self.handle = handle
        self.elapsed = {}
        self.total = 0.
        for row in prior:
            if row["kind"] == "timing":
                self.charge(row["task"], row["family"], row["elapsed_s"])

    def charge(self, task, family, duration):
        key = (task, family)
        self.elapsed[key] = self.elapsed.get(key, 0) + duration
        self.total += duration

    def log(self, kind, **record):
        self.handle.write(json.dumps({"kind": kind, **record}, allow_nan=False) + "\n")
        self.handle.flush()

    @contextmanager
    def attempt(self, task, family, **info):
        start, cpu = time.perf_counter(), time.process_time()
        remaining = min(FAMILY_CAP - self.elapsed.get((task, family), 0), DEVELOPMENT_CAP - self.total)
        self.log("attempt", task=task, family=family, **info)
        status = "ok"
        try:
            if remaining <= 0 or rss() >= 3 * 2**30 or shutil.disk_usage(".").free < 12 * 2**30:
                raise RuntimeError("development resource limit")
            signal.setitimer(signal.ITIMER_REAL, remaining)
            yield
        except Exception as error:
            status = "failed"
            self.log("failure", task=task, family=family, error=str(error), type=type(error).__name__, **info)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            observation = time.perf_counter() - start
            self.charge(task, family, observation)
            self.log("timing", task=task, family=family, status=status, elapsed_s=observation,
                     cpu_s=time.process_time()-cpu, rss_bytes=rss(), **info)


def run_grid(task, data, block, ledger):
    families, widths = architecture(task)
    configs = grid(block)
    for draw in DRAWS:
        for width in widths:
            for keys in dict.fromkeys((cfg.label, cfg.g, cfg.r) for cfg in configs):
                mode, g, r = keys
                subset = [(i, cfg) for i, cfg in enumerate(configs) if (cfg.label, cfg.g, cfg.r) == keys]
                if task == "xor":
                    fit, val = xor_data(draw)
                    x_fit, x_val = (prepare_xor(rows.bits, mode) for rows in (fit, val))
                    y_fit, y_val = fit.labels[:, 0], val.labels[:, 0]
                    fit_ids, val_ids = fit.ids, val.ids
                else:
                    x_fit, x_val, y_fit, y_val, fit_ids, val_ids = split_shd(data, mode)
                net = prepare_network(task, draw, width, x_fit.shape[-1], mode)
                hashes = {"fit_hash": tasks.digest(fit_ids, x_fit, y_fit),
                          "validation_hash": tasks.digest(val_ids, x_val, y_val),
                          "network_hash": tasks.digest(net.inputs, net.recurrent, net.bias, net.beta, net.gamma)}
                for family in families:
                    info = dict(block=block, draw=draw, width=width, mode=mode, g=g, r=r)
                    with ledger.attempt(task, family, **info):
                        start = time.perf_counter()
                        train, _ = feature_run(task, draw, family, net, x_fit, fit_ids, "fit", subset[0][1])
                        fit_s = time.perf_counter() - start
                        start = time.perf_counter()
                        val, _ = feature_run(task, draw, family, net, x_val, val_ids, "validation", subset[0][1])
                        val_s = time.perf_counter() - start
                        quality = qualities(train, family)
                        for index, setting in subset:
                            _, fc, vc, pred = score(train, val, y_fit, y_val, 2 if task == "xor" else 20, setting)
                            ledger.log("candidate", task=task, family=family, **info, index=index,
                                       config=asdict(setting), fit_correct=fc, val_correct=vc,
                                       n_fit=len(y_fit), n_val=len(y_val), quality=quality,
                                       fit_feature_s=fit_s, val_feature_s=val_s, **hashes,
                                       speaker=speaker_scores(pred, y_val, data.speakers[val_ids])
                                       if task == "shd" else {})


def static_shd(data, ledger):
    for mode in ("anchor", "encoding", "fine", "time_alternative"):
        with ledger.attempt("shd", "count", block="static", mode=mode):
            xf, xv, yf, yv, _, val_ids = split_shd(data, mode)
            for augment, penalty in product((False, True), PENALTIES):
                cfg = Setting(mode, 0, 0, penalty, augment)
                _, fc, vc, pred = score(xf.sum(1), xv.sum(1), yf, yv, 20, cfg)
                ledger.log("static", task="shd", family="count", config=asdict(cfg),
                           fit_correct=fc, val_correct=vc, n_fit=len(yf), n_val=len(yv),
                           speaker=speaker_scores(pred, yv, data.speakers[val_ids]))


def trained_predictions(model, frames, ids):
    torch = supervised.torch
    with torch.no_grad():
        return np.concatenate([model(torch.tensor(frames[ids[i:i+BATCH]], dtype=torch.float32))
                               .argmax(1).numpy() for i in range(0, len(ids), BATCH)])


def run_snn(data, block, ledger):
    configurations = snn_grid(block)
    fit_ids, val_ids = (data.partition[k] for k in ("fit", "validation"))
    for draw in DRAWS:
        for lr, decay, scale in dict.fromkeys(cfg[:3] for cfg in configurations):
            info = {"block": block, "draw": draw, "width": 32, "lr": lr, "decay": decay,
                    "rec_scale": scale}
            indices = {cfg[3]: index for index, cfg in enumerate(configurations) if cfg[:3] == (lr, decay, scale)}
            with ledger.attempt("shd", "SNN", **info):
                model = supervised.AdaptiveSNN(draw, recurrent_scale=scale, cohort=ROOT)
                optimizer = supervised.optimizer_for(model, lr, decay)
                for epoch in range(1, max(indices)+1):
                    start = time.perf_counter()
                    fit = supervised.epoch(model, optimizer, data.frames, data.labels, fit_ids, draw,
                                           epoch, cohort=ROOT)
                    ledger.log("epoch", **info, epoch=epoch, elapsed_s=time.perf_counter()-start, **fit)
                    if epoch in indices:
                        start = time.perf_counter()
                        val = supervised.validate(model, data.frames, data.labels, val_ids)
                        prediction = trained_predictions(model, data.frames, val_ids)
                        ledger.log("snn_candidate", task="shd", family="SNN", **info, epoch=epoch,
                                   index=indices[epoch], val_correct=int(np.sum(
                                       prediction == data.labels[val_ids])), n_val=len(val_ids),
                                   val=val, speaker=speaker_scores(prediction, data.labels[val_ids],
                                                                     data.speakers[val_ids]),
                                   elapsed_s=time.perf_counter()-start)


def selections(records, task, block, single_arm=False):
    cfgs = grid(block)
    families, widths = architecture(task)
    groups = [(family,) for family in families] if single_arm else [("C", "D"), *[(f,) for f in families[2:]]]
    result = {}
    for group in groups:
        winners = []
        for index, cfg in enumerate(cfgs):
            rows = [row for row in records if row["kind"] == "candidate" and row["task"] == task
                    and row["block"] == block and row["family"] in group and row["index"] == index]
            actual = {(row["draw"], row["width"], row["family"]) for row in rows}
            expected = set(product(DRAWS, widths, group))
            if actual != expected or len(rows) != len(expected):
                raise ValueError(f"incomplete grid {task}/{block}/{group}/{index}")
            for draw in DRAWS:
                matched = [row for row in rows if row["draw"] == draw]
                if (len({(row["fit_hash"], row["validation_hash"], row["n_val"]) for row in matched}) != 1
                        or any(len({row["network_hash"] for row in matched if row["width"] == w}) != 1
                               for w in widths)):
                    raise ValueError(f"mismatched development provenance {task}/{block}/{group}/{index}/{draw}")
            if any(row["config"] != asdict(cfg) or not 0 <= row["val_correct"] <= row["n_val"]
                   or row["n_val"] <= 0 for row in rows):
                raise ValueError(f"invalid score or setting {task}/{block}/{group}/{index}")
            winners.append((np.mean([row["val_correct"]/row["n_val"] for row in rows]), cfg, index))
        acc, cfg, index = max(winners, key=lambda item: item[0])
        for family in group:
            result[family] = {"config": asdict(cfg), "selection_accuracy": float(acc), "index": index}
    return result


def snn_selection(records, block):
    scores = []
    for index, cfg in enumerate(snn_grid(block)):
        rows = [r for r in records if r["kind"] == "snn_candidate" and r["block"] == block and r["index"] == index]
        if len(rows) != len(DRAWS) or {row["draw"] for row in rows} != set(DRAWS):
            raise ValueError(f"incomplete SNN grid {block}/{index}")
        scores.append((float(np.mean([row["val_correct"]/row["n_val"] for row in rows])), cfg, index))
    acc, cfg, index = max(scores, key=lambda v: v[0])
    return {"lr": cfg[0], "decay": cfg[1], "rec_scale": cfg[2], "epochs": cfg[3],
            "selection_accuracy": acc, "index": index}


def read_records(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def run_all(data, ledger):
    for block in ("core", "screen"):
        for task in ("xor", "shd"):
            run_grid(task, data, block, ledger)
        run_snn(data, block, ledger)
    static_shd(data, ledger)


def configure_threads():
    supervised.torch.set_num_threads(1)
    supervised.torch.set_num_interop_threads(1)
    def cap(signum, frame):
        raise TimeoutError("development attempt exceeded its family or phase ceiling")
    signal.signal(signal.SIGALRM, cap)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("training", type=Path)
    parser.add_argument("ledger", type=Path)
    args = parser.parse_args()
    configure_threads()
    with args.ledger.open("x") as output:
        ledger = Ledger(output)
        start = time.perf_counter()
        data = shd.TrainingSHD(args.training, alternate=True)
        ledger.log("data", seconds=time.perf_counter()-start, frames_binned_hash=tasks.digest(data.frames),
                   alternates={k: tasks.digest(v) for k, v in data.alternate_frames.items()}, rss_bytes=rss())
        run_all(data, ledger)
        ledger.log("complete", elapsed_s=time.perf_counter()-start, rss_bytes=rss())
    rows = read_records(args.ledger)
    result = {task: {block: {"matched": selections(rows, task, block),
                              "separate_arm": selections(rows, task, block, single_arm=True)}
                     for block in ("core", "screen")} for task in ("xor", "shd")}
    result["snn"] = {block: snn_selection(rows, block) for block in ("core", "screen")}
    with args.ledger.with_suffix(".selected.json").open("x") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
