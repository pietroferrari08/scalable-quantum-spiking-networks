"""Fresh development draws, temporal controls and descriptive width extension."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
import time

import numpy as np

from . import development as dev, diagnostics, readout, reservoir, shd, supervised, tasks
from .pilot import rss

SYNTHETIC_DRAWS = tuple(f"D{i:02}" for i in range(4, 10))
SPEECH_DRAWS = SYNTHETIC_DRAWS[:3]


def accuracy(y, pred):
    return int(np.sum(y == pred))


def extend(split, draw, partition, extra):
    new = tasks.episodes("development", partition, f"phase02-{draw}-extra", extra)
    return tasks.Episodes(np.concatenate((split.ids, new.ids + len(split.ids))),
                          np.concatenate((split.bits, new.bits)))


def shuffled(frames, ids):
    output = shd.shuffled_frames(frames, ids)
    if not np.array_equal(output.sum(axis=1, dtype=float), frames.sum(axis=1, dtype=float)):
        raise ArithmeticError("time permutation changed channel totals")
    return output


def compare(y, orig, swapped, first_scores, second_scores):
    return dict(n=len(y), orig_correct=accuracy(y, orig), swapped_correct=accuracy(1-y, swapped),
                both_correct=int(np.sum((orig == y) & (swapped != y))),
                flips=int(np.sum(orig != swapped)),
                score_direction=int(np.sum((2*y.astype(int)-1) *
                                           (first_scores - second_scores) > 0)))


def placebo_swap(bits, nearby):
    columns = np.array([i for i in range(bits.shape[1]) if i not in (*tasks.TARGETS, nearby)])
    first = nearby
    possible = bits[:, columns] != bits[:, [first]]
    keep = np.flatnonzero(possible.any(axis=1))
    other = columns[possible[keep].argmax(axis=1)]
    swapped = bits[keep].copy()
    rows = np.arange(len(keep))
    swapped[rows, other], swapped[:, first] = swapped[:, first].copy(), swapped[rows, other].copy()
    return keep, swapped


def synthetic_probes(ledger, info, net, family, setting, head, fit, val, train, valid, primary):
    y_val = val.labels[:, 0]
    fit_rep = dev.transform(train, setting.products)
    val_rep = dev.transform(valid, setting.products)
    lag_scores, lag_predictions = {}, {}
    for lag in range(1, 13):
        lag_head = readout.fit(fit_rep, fit.bits[:, -1-lag], 2, setting.penalty)
        prediction = lag_head.predict(val_rep)
        lag_scores[str(lag)] = accuracy(val.bits[:, -1-lag], prediction)
        if lag in (4, 8):
            lag_predictions[lag] = prediction
    short_head = readout.fit(fit_rep, fit.labels[:, 2], 2, setting.penalty)
    rate = readout.fit(train.sum(1, keepdims=True), fit.labels[:, 0], 2, setting.penalty)
    original_score = np.diff(head.decision(val_rep), axis=1).ravel()
    swaps = {}
    for tag, (chosen, alternate) in ([
            (str(lag), tasks.count_preserving_swap(val.bits, lag)) for lag in tasks.TARGETS
    ] + [(f"placebo_{lag}", placebo_swap(val.bits, lag + 1)) for lag in tasks.TARGETS]):
        if not np.array_equal(val.bits[chosen].sum(1), alternate.sum(1)):
            raise ArithmeticError("swap modified sequence counts")
        different = tasks.labels(alternate)[:, 0] != y_val[chosen]
        if not np.all(different == (not tag.startswith("placebo"))):
            raise ArithmeticError("incorrect swap labels")
        frames = dev.prepare_xor(alternate, setting.label)
        other, _ = dev.feature_run("xor", info["draw"], family, net, frames, val.ids[chosen],
                                   "validation", setting)
        other_rep = dev.transform(other, setting.products)
        other_pred = head.predict(other_rep)
        decision = np.diff(head.decision(other_rep), axis=1).ravel()
        swaps[tag] = compare(y_val[chosen], primary[chosen], other_pred,
                             original_score[chosen], decision)
        if tag.startswith("placebo"):
            swaps[tag]["swapped_correct"] = accuracy(y_val[chosen], other_pred)
            swaps[tag]["both_correct"] = int(np.sum((primary[chosen] == y_val[chosen]) &
                                                    (other_pred == y_val[chosen])))
    shuffled_train, shuffled_val = (
        dev.feature_run("xor", info["draw"], family, net,
                        dev.prepare_xor(shuffled(rows.bits, rows.ids), setting.label),
                        rows.ids, partition, setting)[0]
        for rows, partition in ((fit, "fit"), (val, "validation")))
    _, _, shuffled_correct, _ = dev.score(shuffled_train, shuffled_val, fit.labels[:, 0], y_val, 2, setting)
    ledger.log("xor_probe", **info, lags_correct=lag_scores, swaps=swaps,
               short_correct=accuracy(val.labels[:, 2], short_head.predict(val_rep)),
               privileged_parity_correct=accuracy(y_val, lag_predictions[4] ^ lag_predictions[8]),
               rate_correct=accuracy(y_val, rate.predict(valid.sum(1, keepdims=True))),
               count_correct=accuracy(y_val, tasks.count_rule(val.bits)), shuffled_correct=shuffled_correct,
               n_val=len(val.ids))


def synthetic_audit(selected, ledger, widths=(*dev.WIDTHS, 128), blocks=("core", "screen")):
    for draw in SYNTHETIC_DRAWS:
        fit, val = dev.xor_data(draw)
        large_fit = extend(fit, draw, "fit", 3072)
        large_val = extend(val, draw, "validation", 1536)
        count_correct = accuracy(val.labels[:, 0], tasks.count_rule(val.bits))
        oracle_correct = accuracy(val.labels[:, 0], (1-tasks.delay_features(val.bits)[:, 2])//2)
        ledger.log("oracle", task="xor", draw=draw, n_val=len(val.ids), count_correct=count_correct,
                   oracle_correct=oracle_correct, majority_correct=accuracy(val.labels[:, 0],
                       tasks.majority_prediction(fit.labels[:, 0], len(val.ids))))
        for block in blocks:
            for width in widths:
                for family in reservoir.FAMILIES:
                    cfg = dev.Setting(**selected["xor"][block]["matched"][family]["config"])
                    with ledger.attempt("xor", family, block=block+"-audit", draw=draw, width=width):
                        fit_start = time.perf_counter()
                        x_train, x_val = (dev.prepare_xor(rows.bits, cfg.label) for rows in (fit, val))
                        net = dev.prepare_network("xor", draw, width, 2, cfg.label)
                        info = dict(task="xor", family=family, block=block, draw=draw, width=width)
                        start = time.perf_counter()
                        train, _ = dev.feature_run("xor", draw, family, net, x_train, fit.ids, "fit", cfg)
                        fit_s = time.perf_counter()-start
                        until_fit = time.perf_counter()-fit_start
                        start = time.perf_counter()
                        valid, trace = dev.feature_run("xor", draw, family, net, x_val, val.ids,
                                                       "validation", cfg, trace_count=32)
                        val_s = time.perf_counter()-start
                        head, fc, vc, pred = dev.score(train, valid, fit.labels[:, 0], val.labels[:, 0], 2, cfg)
                        restricted = min(width, 64) if width >= 128 else 16 if width == 64 else width
                        _, _, rc, _ = dev.score(train[:, :restricted], valid[:, :restricted],
                                                 fit.labels[:, 0], val.labels[:, 0], 2, cfg)
                        _, _, alternate, _ = dev.score(train, valid, fit.labels[:, 0], val.labels[:, 0], 2,
                                                        replace(cfg, products=not cfg.products))
                        task_stats = {"fit_s": fit_s, "val_s": val_s, "fit_correct": fc, "val_correct": vc,
                                      "restricted_correct": rc, "restricted_units": restricted,
                                      "head_other_correct": alternate, "n_fit": len(fit.ids),
                                      "n_val": len(val.ids), "config": dev.asdict(cfg),
                                      "quality": dev.qualities(train, family),
                                      "fit_hash": fit.checksum, "validation_hash": val.checksum,
                                      "graph_hash": tasks.digest(net.inputs, net.recurrent, net.bias, net.beta, net.gamma),
                                      "sensitive": int(np.sum(net.inputs[0] != net.inputs[1])),
                                      "mean_by_bin": [float(t[1].mean()) for t in trace]}
                        if family in ("C", "D"):
                            task_stats["quantum_trace"] = diagnostics.trace_summary(trace, family == "C")
                        ledger.log("xor_audit", **info, **task_stats)
                        synthetic_probes(ledger, info, net, family, cfg, head, fit, val, train, valid, pred)
                        if width in dev.WIDTHS:
                            extra = tasks.Episodes(large_fit.ids[len(fit.ids):], large_fit.bits[len(fit.ids):])
                            extra_features, _ = dev.feature_run("xor", draw, family, net,
                                dev.prepare_xor(extra.bits, cfg.label), extra.ids, "fit", cfg)
                            _, lc, lvc, _ = dev.score(np.concatenate((train, extra_features)), valid,
                                                       large_fit.labels[:, 0], val.labels[:, 0], 2, cfg)
                            ledger.log("long_fit", **info, fit_correct=lc, val_correct=lvc, n_fit=len(large_fit.ids),
                                       n_val=len(val.ids), fit_hash=large_fit.checksum)
                        if block == "core":
                            if width in dev.WIDTHS:
                                # Distinct larger inference diagnostic with measured path, including decode.
                                head_start = time.perf_counter()
                                _ = readout.fit(dev.transform(train, cfg.products), fit.labels[:, 0], 2, cfg.penalty)
                                fit_total = until_fit + time.perf_counter() - head_start
                                start = time.perf_counter()
                                rnew = extend(val, draw, "validation", 512)
                                feat, _ = dev.feature_run("xor", draw, family, net,
                                    dev.prepare_xor(rnew.bits, cfg.label), rnew.ids, "time-validation", cfg)
                                _ = head.predict(dev.transform(feat, cfg.products))
                                infer = time.perf_counter()-start
                                ledger.log("equal_time", **info, inference_s=infer, fit_s=fit_total)
                            if family in ("C", "D") and width in (16, 64):
                                extra_val = tasks.Episodes(large_val.ids[len(val.ids):],
                                                          large_val.bits[len(val.ids):])
                                extra_fe, _ = dev.feature_run("xor", draw, family, net,
                                    dev.prepare_xor(extra_val.bits, cfg.label), extra_val.ids, "validation", cfg)
                                val_more = int(np.sum(head.predict(dev.transform(extra_fe, cfg.products))
                                                     == extra_val.labels[:, 0])) + vc
                                ledger.log("precision", **info, n_val=len(large_val.ids), val_correct=val_more,
                                           validation_hash=large_val.checksum, fit_hash=fit.checksum,
                                           graph_hash=task_stats["graph_hash"])
        if 16 in widths:
            inherited_controls(selected, ledger, draw, fit, val)


def inherited_controls(selected, ledger, draw, fit, val):
    configs = [("open", arm, width, 1) for arm in ("C", "D") for width in (16, 64)]
    configs += [("two_memory", arm, 16, 2) for arm in ("C", "D")]
    configs += [("reset", "C", 16, 1), ("zero_coupling", "C", 16, 1),
                ("adaptive_threshold", "adaptive", 16, 1), ("adaptive_noaccum", "adaptive", 16, 1)]
    traces = {}
    for condition, arm, width, memories in configs:
        cfg = dev.Setting(**selected["xor"]["core"]["matched"][arm]["config"])
        info = dict(block="inherited", draw=draw, width=width, condition=condition)
        with ledger.attempt("xor", arm, **info):
            net = dev.prepare_network("xor", draw, width, 2, cfg.label, memories)
            if condition == "zero_coupling":
                net = replace(net, gamma=np.zeros_like(net.gamma))
            implementation = condition if condition in (
                "reset", "adaptive_threshold", "adaptive_noaccum") else arm
            cfg = replace(cfg, r=0) if condition == "open" else cfg
            train, _ = dev.feature_run("xor", draw, implementation, net, fit.inputs, fit.ids, "fit", cfg)
            valid, trace = dev.feature_run("xor", draw, implementation, net, val.inputs, val.ids,
                                           "validation", cfg, trace_count=32)
            _, fc, vc, _ = dev.score(train, valid, fit.labels[:, 0], val.labels[:, 0], 2, cfg)
            ledger.log("inherited", task="xor", family=arm, **info, memories=memories,
                       fit_correct=fc, val_correct=vc, n_fit=len(fit.ids), n_val=len(val.ids))
            if condition == "open":
                traces[arm, width] = trace
                if arm == "D" and ("C", width) in traces:
                    ledger.log("paired_trace", task="xor", draw=draw, width=width, condition="open",
                               **diagnostics.paired_trace(traces["C", width], trace,
                                                         reservoir.Instrument(net.beta, net.gamma)))
    for width in (16, 64):
        cfg = dev.Setting(**selected["xor"]["core"]["matched"]["C"]["config"])
        net = dev.prepare_network("xor", draw, width, 2, cfg.label)
        traces = []
        for arm in ("C", "D"):
            with ledger.attempt("xor", arm, block="closed-trace", draw=draw, width=width):
                _, trace = dev.feature_run("xor", draw, arm, net, val.inputs[:32], val.ids[:32],
                                           "validation", cfg, trace_count=32)
                traces.append(trace)
        if len(traces) == 2:
            ledger.log("paired_trace", task="xor", draw=draw, width=width, condition="closed",
                       **diagnostics.paired_trace(*traces, reservoir.Instrument(net.beta, net.gamma)))


def shd_counts(data, records, ledger):
    result = {}
    for identity in ("anchor", "encoding", "fine", "time_alternative"):
        best = max((r for r in records if r["kind"] == "static" and r["config"]["label"] == identity),
                   key=lambda r: r["val_correct"])
        xf, xv, yf, yv, fi, vi = dev.split_shd(data, identity)
        cfg = dev.Setting(**best["config"])
        _, _, correct, p = dev.score(xf.sum(1), xv.sum(1), yf, yv, 20, cfg)
        if correct != best["val_correct"]:
            raise ArithmeticError("static baseline could not be reproduced")
        result[identity] = dev.speaker_scores(p, yv, data.speakers[vi])
        def window(x):
            return np.concatenate([part.sum(axis=1, dtype=float) for part in np.array_split(x, 4, axis=1)], axis=1)
        tf, tv = shuffled(xf, fi), shuffled(xv, vi)
        if not (np.array_equal(tf.sum(1, dtype=float), xf.sum(1, dtype=float))
                and np.array_equal(tv.sum(1, dtype=float), xv.sum(1, dtype=float))):
            raise ArithmeticError("static input counts changed")
        window_cfg = replace(cfg, products=False)
        for kind, a, b in (("ordered", xf, xv), ("shuffled", tf, tv)):
            _, _, vc, pred = dev.score(window(a), window(b), yf, yv, 20, window_cfg)
            ledger.log("shd_window", task="shd", family="window", mode=identity, order=kind,
                       val_correct=vc, n_val=len(yv), speaker=dev.speaker_scores(
                           pred, yv, data.speakers[vi]), config=dev.asdict(window_cfg))
    return result


def shd_audit(data, selected, records, ledger, widths=(32, 64, 128), blocks=("core", "screen")):
    with ledger.attempt("shd", "count", block="static-audit"):
        static = shd_counts(data, records, ledger)
    for block in blocks:
        for draw in SPEECH_DRAWS:
            for width in widths:
                for family in dev.SPEECH:
                    cfg = dev.Setting(**selected["shd"][block]["matched"][family]["config"])
                    info = dict(block=block, draw=draw, width=width)
                    with ledger.attempt("shd", family, stage="audit", **info):
                        xf, xv, yf, yv, fi, vi = dev.split_shd(data, cfg.label)
                        identity = cfg.label if cfg.label in static else "anchor"
                        speakers = data.speakers[vi]
                        net = dev.prepare_network("shd", draw, width, xf.shape[-1], cfg.label)
                        ordered = None
                        for time_order, x, z in (("ordered", xf, xv),
                                                 ("shuffled", shuffled(xf, fi), shuffled(xv, vi))):
                            start = time.perf_counter()
                            tf, _ = dev.feature_run("shd", draw, family, net, x, fi, "fit", cfg)
                            fit_s = time.perf_counter()-start
                            start = time.perf_counter()
                            vf, _ = dev.feature_run("shd", draw, family, net, z, vi, "validation", cfg)
                            val_s = time.perf_counter()-start
                            head, fc, vc, pred = dev.score(tf, vf, yf, yv, 20, cfg)
                            restricted = min(width, 64) if width >= 128 else width
                            _, _, rc, _ = dev.score(tf[:, :restricted], vf[:, :restricted], yf, yv, 20, cfg)
                            if time_order == "ordered":
                                ordered = head
                            fixed_pred = ordered.predict(dev.transform(vf, cfg.products))
                            ledger.log("shd_audit", task="shd", family=family, **info, order=time_order,
                                       config=dev.asdict(cfg), fit_correct=fc, val_correct=vc, n_fit=len(yf),
                                       n_val=len(yv), restricted_correct=rc, fixed_correct=accuracy(yv, fixed_pred),
                                       speaker=dev.speaker_scores(pred, yv, speakers),
                                       static_speaker=static[identity], quality=dev.qualities(tf, family),
                                       fit_feature_s=fit_s, val_feature_s=val_s,
                                       fit_hash=tasks.digest(fi, x, yf), validation_hash=tasks.digest(vi, z, yv),
                                       graph_hash=tasks.digest(net.inputs, net.recurrent, net.bias, net.beta, net.gamma))
            if 32 in widths:
                audit_snn(data, selected["snn"][block], block, draw, ledger, static["anchor"])


def audit_snn(data, cfg, block, draw, ledger, static):
    fi, vi = (data.partition[k] for k in ("fit", "validation"))
    permuted = shuffled(data.frames, np.arange(len(data.frames)))
    for width in (32, 64, 128):
        info = dict(block=block, draw=draw, width=width)
        for name, frames in (("ordered", data.frames), ("shuffled", permuted)):
            with ledger.attempt("shd", "SNN", stage="audit", order=name, **info):
                model = supervised.AdaptiveSNN(draw, width=width, recurrent_scale=cfg["rec_scale"], cohort=dev.ROOT)
                optimizer = supervised.optimizer_for(model, cfg["lr"], cfg["decay"])
                start = time.perf_counter()
                for epoch in range(1, cfg["epochs"]+1):
                    epoch_start = time.perf_counter()
                    fit = supervised.epoch(model, optimizer, frames, data.labels, fi, draw, epoch,
                                           cohort=dev.ROOT)
                    ledger.log("audit_epoch", **info, order=name, epoch=epoch,
                               elapsed_s=time.perf_counter()-epoch_start, **fit)
                train_s = time.perf_counter()-start
                start = time.perf_counter()
                metrics = supervised.validate(model, frames, data.labels, vi)
                torch = supervised.torch
                with torch.no_grad():
                    parts = [model(torch.tensor(frames[vi[i:i+dev.BATCH]], dtype=torch.float32),
                                   return_features=True) for i in range(0, len(vi), dev.BATCH)]
                predicted = np.concatenate([scores.argmax(1).numpy() for scores, _ in parts])
                features = np.concatenate([state.numpy() for _, state in parts])
                fixed = dev.trained_predictions(model, permuted, vi) if name == "ordered" else predicted
                ledger.log("shd_audit", task="shd", family="SNN", **info, config=cfg, order=name,
                           fit=train_s, validation_s=time.perf_counter()-start, metrics=metrics,
                           quality=dev.qualities(features, "SNN"),
                           val_correct=accuracy(data.labels[vi], predicted), n_val=len(vi),
                           fixed_correct=accuracy(data.labels[vi], fixed), restricted_correct=None,
                           static_speaker=static, speaker=dev.speaker_scores(predicted, data.labels[vi],
                                                                           data.speakers[vi]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("training", type=Path)
    parser.add_argument("search", type=Path)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--extend", choices=("xor", "shd"))
    parser.add_argument("--block", choices=("core", "screen"))
    parser.add_argument("--prior-audit", type=Path)
    args = parser.parse_args()
    if args.extend and not (args.block and args.prior_audit):
        parser.error("--extend requires --block and --prior-audit")
    dev.configure_threads()
    records = dev.read_records(args.search)
    selected = json.loads(args.search.with_suffix(".selected.json").read_text())
    with args.ledger.open("x") as handle:
        prior = dev.read_records(args.prior_audit) if args.prior_audit else []
        ledger = dev.Ledger(handle, records + prior)
        if args.extend:
            from .development_results import extension_candidates, speech_summary, synthetic_summary

            gate = [row for row in extension_candidates(synthetic_summary(prior)[0], speech_summary(prior))
                    if row["task"] == args.extend and row["block"] == args.block and row["eligible"]]
            if not gate:
                raise ValueError("width 256 failed the prespecified temporal and restricted-readout gate")
            costs = {}
            for row in prior:
                if (row["kind"] == "timing" and row.get("width") == 128 and row["task"] == args.extend
                        and row["family"] != "SNN" and row.get("block") in (args.block, args.block+"-audit")):
                    costs[row["family"]] = costs.get(row["family"], 0) + 8 * row["elapsed_s"]
            peak = max(r.get("rss_bytes", 0) for r in prior)
            if (not costs or peak + 256*2**20 >= 3*2**30 or sum(costs.values())+ledger.total > dev.DEVELOPMENT_CAP
                    or any(cost+ledger.elapsed[args.extend,f] > dev.FAMILY_CAP for f,cost in costs.items())):
                raise ValueError("width 256 exceeds the measured resource envelope")
            ledger.log("width256_admission", task=args.extend, block=args.block, gates=gate,
                       upper_seconds_by_family=costs, width128_peak_bytes=peak)
        start = time.perf_counter()
        if not args.extend:
            synthetic_audit(selected, ledger)
            data = shd.TrainingSHD(args.training, alternate=True)
            shd_audit(data, selected, records, ledger)
        elif args.extend == "xor":
            synthetic_audit(selected, ledger, widths=(256,), blocks=(args.block,))
        else:
            data = shd.TrainingSHD(args.training, alternate=True)
            shd_audit(data, selected, records, ledger, widths=(256,), blocks=(args.block,))
        ledger.log("complete", elapsed_s=time.perf_counter()-start, rss_bytes=rss())


if __name__ == "__main__":
    main()
