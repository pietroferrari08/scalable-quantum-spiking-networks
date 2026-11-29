"""Synthetic timing only. Dummy outcomes label decoder work without task scores."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import time

import numpy as np
import scipy

from . import extension_records as records
from . import mechanistic, readout, reservoir, scaling, tasks
from .scaling_pilot import BATCH, FAMILIES, FIT, GAIN, PURPOSE, VALIDATION, benchmark, path_check, rss

OLD = Path("reports/PHASE_03A_TIMINGS.jsonl")
OLD_SHA = "8e4432b33c30514b5a795de71dc3bd90418c80df3232e253a758ba258993d8ef"
COMMON_LAMBDA = .01
ALL_TARGETS = tuple(mechanistic.TARGETS)
PREFIXES = (256, 512, FIT)


def array_key(*arrays):
    result = sha256()
    for array in arrays:
        result.update(repr((array.shape, array.dtype.str)).encode())
        result.update(np.ascontiguousarray(array).tobytes())
    return result.hexdigest()


def archived():
    if records.digest(OLD) != OLD_SHA:
        raise ValueError("previous ledger digest differs")
    return [json.loads(line) for line in OLD.read_text().splitlines()]


def check_old():
    old = archived()
    completed = {}
    for row in (row for row in old if row["kind"] == "timing"):
        key = tuple(row[name] for name in ("width", "family", "method", "mode", "panel"))
        witness = row["witness"]
        path = Path(".phase03a") / witness["file"]
        if key in completed or records.digest(path) != witness["sha256"] or path.stat().st_size != witness["bytes"]:
            raise ValueError(f"previous evidence differs: {key}")
        completed[key] = row
    expected = {(w, f, m, "closed", False) for w in (16, 32, 64) for f in FAMILIES for m in ("dense", "csr")}
    expected |= {(128, f, "dense", "closed", False) for f in FAMILIES}
    expected |= {(128, "C", "csr", "closed", False), (16, "reset", "csr", "closed", False),
                 (16, "reset", "csr", "open", False)}
    if completed.keys() != expected:
        raise ValueError("previous completed roster differs")
    return completed


def assert_margins(actual, separate):
    residual = float(np.max(abs(actual-separate)))
    a, b = (data.reshape(len(data), -1, 2) for data in (actual, separate))
    ties = np.abs(a[..., 1]-a[..., 0]) <= 1e-10
    np.testing.assert_array_equal(ties, np.abs(b[..., 1]-b[..., 0]) <= 1e-10)
    np.testing.assert_array_equal(a.argmax(-1)[~ties], b.argmax(-1)[~ties])
    # Canonical tie decisions choose class zero in both paths.
    np.testing.assert_array_equal(np.where(ties, 0, a.argmax(-1)), np.where(ties, 0, b.argmax(-1)))
    if residual > 1e-10:
        raise ArithmeticError("shared/separate ridge margin mismatch")
    return residual, int(ties.sum())


def preflight():
    old = check_old()
    trial = tasks.episodes("mock", "score", PURPOSE, 68)
    net = reservoir.make_network("xor", PURPOSE, "P01", 128, 2)
    checks = path_check(128)
    open_checks = {}
    for family in ("C", "D"):
        g, _, _ = GAIN[family]
        args = (trial.inputs, net, family, reservoir.seed(PURPOSE, 128, "open-check"), trial.ids, g, 0.)
        actual, trace = reservoir.run(*args, trace=True, recurrent_product=lambda previous: 0.)
        expected, reference = reservoir.run(*args, trace=True)
        np.testing.assert_array_equal(actual, expected)
        differences = [max(float(np.max(abs(a[i]-b[i]))) for a, b in zip(trace, reference))
                       for i in range(4)]
        np.testing.assert_array_equal(differences, 0)
        open_checks[family] = differences
    inputs = np.column_stack((np.arange(8), np.ones(8), np.arange(8)**2))
    labels = np.column_stack((np.arange(8) % 2, np.arange(8) % 3 > 0))
    head, _ = scaling.fit_heads(inputs, labels, COMMON_LAMBDA, rank=True)
    separate = np.column_stack([readout.fit(inputs, y, 2, COMMON_LAMBDA).decision(inputs) for y in labels.T])
    solver = assert_margins(head.decision(inputs), separate)
    assert_margins(np.full((2, 2), .5), np.full((2, 2), .5))
    model = subprocess.check_output(("sysctl", "-n", "hw.model"), text=True).strip()
    return {"archived_rows_verified": len(old), "archived_sha256": OLD_SHA, "trace_residuals": checks,
            "open_zero_feedback_residuals": open_checks, "solver_fixture": solver, "model": model,
            "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
            "blas": np.show_config(mode="dicts")["Build Dependencies"],
            "thread_env": {k: v for k, v in os.environ.items() if k.endswith("NUM_THREADS") or k == "VECLIB_MAXIMUM_THREADS"},
            "loaded_numeric_threads": numeric_threads(),
            "numerical_thread_qualification": "one requested per linked runtime; effective BLAS query where exposed"}


def numeric_threads():
    import ctypes
    counts = {}
    system = ctypes.CDLL(None)
    system._dyld_get_image_name.restype = ctypes.c_char_p
    for i in range(system._dyld_image_count()):
        path = os.fsdecode(system._dyld_get_image_name(i))
        if "openblas" not in path.lower():
            continue
        lib = ctypes.CDLL(path)
        for name in ("openblas_get_num_threads", "openblas_get_num_threads64_",
                     "scipy_openblas_get_num_threads", "scipy_openblas_get_num_threads64_"):
            method = getattr(lib, name, None)
            if method is not None:
                threads = method()
                if threads != 1:
                    raise ValueError(f"{Path(path).name} uses {threads} numerical threads")
                counts[Path(path).name] = threads
                break
    return counts


def old_csr(directory, family):
    result = benchmark(directory, 128, family, "csr")
    dense = next(row for row in archived() if row["kind"] == "timing" and
                 row["width"] == 128 and row["family"] == family and row["method"] == "dense")
    new = directory / result["witness"]["file"]
    previous = Path(".phase03a") / dense["witness"]["file"]
    if result["ordering_hash"] != dense["ordering_hash"] or result["bulk_bit_hash"] != dense["bulk_bit_hash"]:
        raise ArithmeticError(f"archived graph or full spike digest differs for {family}")
    differences = {}
    with np.load(new, allow_pickle=False) as current, np.load(previous, allow_pickle=False) as expected:
        if set(current.files) != set(expected.files):
            raise ValueError("witness tiers differ")
        for tier in current.files:
            a, b = current[tier], expected[tier]
            tolerance = 0 if tier == "example_ids" or (
                family != "echo" and tier in ("observed", "rate", "bin_history_sample")) else (
                1e-10 if tier in ("XYZ", "Z", "axis", "state") else 1e-12)
            np.testing.assert_allclose(a, b, atol=tolerance, rtol=0)
            differences[tier] = float(np.max(abs(a-b)))
    result["witness_layout_abs_residuals"] = differences
    result["archive_layout_match"] = True
    return result


def stage_file(path, identity, calculate, times, name):
    if path is None:
        return calculate()
    t = time.perf_counter()
    if path.with_suffix(".npz.json").exists():
        records.checkpoint(path, identity, None)
        with np.load(path, allow_pickle=False) as arrays:
            output = {k: arrays[k] for k in arrays.files}
        times["checkpoint_read"] += time.perf_counter()-t
        times["resumed_stages"].append(name)
        return output
    output = calculate()
    t = time.perf_counter()
    records.checkpoint(path, identity, lambda stream: np.savez(stream, **output))
    times["checkpoint_write"] += time.perf_counter()-t
    return output


def covariance(cube):
    residual = (cube-cube.mean(axis=1, keepdims=True)).reshape(-1, cube.shape[-1])
    matrix = residual.T @ residual / (cube.shape[0]*(cube.shape[1]-1))
    trace = float(np.trace(matrix))
    return matrix, trace**2/float(np.square(matrix).sum()) if trace > 0 else None


def parent(directory, manifest, width, family, layout, opened, panel, staged):
    net = reservoir.make_network("xor", PURPOSE, "P01", width, 2)
    graph = tasks.digest(net.recurrent)
    g, r, penalty = GAIN[family]
    if opened:
        r = 0.
    quantum = family in ("C", "D")
    coherent = family == "C"
    bernoulli = family in ("C", "D", "nonlinear", "adaptive")
    has_probability = family != "echo"
    instrument = reservoir.Instrument(net.beta, net.gamma) if quantum else None
    sparse = scaling.sparse_product(net) if layout == "csr" else None
    times = {key: 0. for key in ("simulate", "recurrence", "features", "fit", "score", "covariance",
                                 "checkpoint_read", "checkpoint_write", "archive", "sampling")}
    times.update(updates=0, score_sets=0, fits=0, resumed_stages=[], trajectory_sets=[])
    stages = directory.parent / "checkpoints"

    def multiply(values):
        t = time.perf_counter()
        product = 0. if opened else (sparse(values) if sparse else values @ net.recurrent)
        times["recurrence"] += time.perf_counter()-t
        return product

    def collect(bits, ids, partition, name, extended=True):
        history_key = reservoir.seed(PURPOSE, width, partition, "history")
        extra_key = reservoir.seed(PURPOSE, width, partition, "extra-terminal")
        features_key = array_key(ids, bits)
        ident = {"manifest": manifest, "graph": graph, "family": family, "layout": layout,
                 "mode": "open" if opened else "closed", "width": width,
                 "history_key": history_key, "extra_key": extra_key, "partition": partition,
                 "count": len(ids), "first_id": int(ids[0]), "last_id": int(ids[-1]),
                 "episode_and_bits_sha256": features_key, "panel": panel, "extended": extended,
                 "transform": "terminal-v1/shape-and-dtype-keyed",
                 "environment": [np.__version__, scipy.__version__, platform.python_version()]}
        times["trajectory_sets"].append({"stage": name, **ident})

        def assemble():
            chunks = {}
            axis = reservoir.rng(PURPOSE, width, "state-axis").normal(size=(width, 3))
            axis /= np.linalg.norm(axis, axis=-1, keepdims=True)
            for first in range(0, len(bits), BATCH):
                batch = slice(first, first+BATCH)
                external = mechanistic.inputs(bits[batch])
                tick = time.perf_counter()
                obs, (prior, p, _) = reservoir.run(external, net, family, history_key, ids[batch],
                    g, r, terminal=True, instrument=instrument, recurrent_product=multiply)
                times["simulate"] += time.perf_counter()-tick
                times["updates"] += len(obs)*tasks.BINS*width
                tick = time.perf_counter()
                block = {"observed": obs}
                if p is not None:
                    block["probability"] = p
                if extended:
                    block["rate"] = obs.sum(axis=1, keepdims=True)
                    if quantum:
                        state = mechanistic.bloch(prior, coherent)
                        block.update(Z=state[..., 2], axis=(state*axis).sum(-1),
                                     XYZ=state.reshape(len(obs), -1))
                    else:
                        block["state"] = prior.reshape(len(obs), -1)
                if extended and p is not None:
                    h = g*(external[:, -1] @ net.inputs)+net.bias
                    if quantum:
                        branches = instrument.branches(h, prior, coherent)
                        mass = (abs(branches)**2 if coherent else branches).sum(-1)
                        block["fixed_p"] = mass[..., 1]/mass.sum(-1)
                    else:
                        old = prior[..., 0] if family == "adaptive" else prior
                        a = prior[..., 1] if family == "adaptive" else np.zeros_like(obs)
                        noise = reservoir.uniforms(history_key, ids[batch], tasks.BINS, width)[:, -1]
                        _, _, _, block["fixed_p"] = reservoir.classical_step(family, h, old, a, noise, emission=True)
                times["features"] += time.perf_counter()-tick
                if panel and p is not None:
                    tick = time.perf_counter()
                    extra = scaling.terminal_means(p, obs, extra_key, ids[batch])
                    if not bernoulli:
                        for value in (p, extra[4], extra[16]):
                            np.testing.assert_array_equal(obs, value)
                    block.update(K4=extra[4], K16=extra[16])
                    times["sampling"] += time.perf_counter()-tick
                for name, array in block.items():
                    chunks.setdefault(name, []).append(array)
            return {tier: np.concatenate(values) for tier, values in chunks.items()}

        return stage_file(stages / f"{name}-{features_key[:16]}.npz" if staged else None,
                          ident, assemble, times, name)

    fitset = tasks.episodes("mock", "fit", PURPOSE, FIT)
    valset = tasks.episodes("mock", "score", PURPOSE, VALIDATION)
    source_labels = reservoir.rng(PURPOSE, "independent-dummy-labels").integers(2, size=(FIT, 5), dtype=np.uint8)
    sets = {"ordinary": collect(valset.bits, valset.ids, "validation", "ordinary")}
    train = collect(fitset.bits, fitset.ids, "fit", "fit")
    pair_schema = {}
    for target in ALL_TARGETS:
        index, donor, alt, placebo = mechanistic.swaps(valset.bits, target)
        identities = []
        for frames in (alt, placebo):
            key = array_key(valset.ids[index], frames)
            if key not in sets:
                sets[key] = collect(frames, valset.ids[index], "validation", f"replay-{len(sets):02d}")
            identities.append(key)
        pair_schema[target] = {"n": len(index), "eligible_and_donor": array_key(valset.ids[index], donor),
                               "target": identities[0], "placebo": identities[1]}

    def fit(x, prefix=FIT, lam=penalty):
        tick = time.perf_counter()
        head, info = scaling.fit_heads(x[:prefix], source_labels[:prefix], lam, rank=True)
        times["fit"] += time.perf_counter()-tick
        times["fits"] += 1
        return head, {"rank": info.get("gram_rank_at_epsilon", 0),
                      "effective_df": info.get("effective_df", 0.), **info}

    def score(head, x):
        tick = time.perf_counter()
        margin = head.decision(x)
        if not np.isfinite(margin).all():
            raise ArithmeticError("non-finite decoder margin")
        times["score"] += time.perf_counter()-tick
        times["score_sets"] += 1
        return margin

    logical_keys = ["ordinary", *(row[variant] for row in pair_schema.values() for variant in ("target", "placebo"))]
    feature_bytes = sum(a.nbytes for features in (train, *sets.values()) for a in features.values())
    natural_heads = {}
    natural_shapes = {}
    max_margin = 0.
    ties = 0
    comparisons = 0
    solver_tiers = {"observed", "probability", "XYZ" if quantum else "state"}
    for tier in (key for key in train if key not in ("K4", "K16")):
        head, natural_shapes[tier] = fit(train[tier])
        natural_heads[tier] = head
        compare = tier in solver_tiers if staged else tier == "observed"
        if compare:
            t = time.perf_counter()
            separate = [readout.fit(train[tier], y, 2, penalty) for y in source_labels.T]
            times.setdefault("solver_validation", 0.)
            times["solver_validation"] += time.perf_counter()-t
        for key in logical_keys:
            inputs = sets[key][tier]
            output = score(head, inputs)
            if compare:
                t = time.perf_counter()
                reference = np.column_stack([other.decision(inputs) for other in separate])
                difference, count = assert_margins(output, reference)
                max_margin, ties = max(max_margin, difference), ties+count
                comparisons += 1
                times["solver_validation"] += time.perf_counter()-t

    if width > 16:
        masks = scaling.nested_masks(width, PURPOSE)[16] if panel else [
            reservoir.rng(PURPOSE, width, "natural-fixed-dimension").permutation(width)[:16]]
        for tier in (("Z", "axis") if quantum else ("state",))+("observed",)+(
                ("probability",) if has_probability else ()):
            for mask in masks:
                columns = np.column_stack((2*mask, 2*mask+1)).ravel() if train[tier].shape[1] == 2*width else mask
                head, _ = fit(train[tier][:, columns])
                for key in logical_keys:
                    score(head, sets[key][tier][:, columns])

    natural_snapshot = {key: times[key] for key in ("fit", "score", "fits", "score_sets")}
    masks_schema = []
    observed_heads = []
    projections = reservoir.rng(PURPOSE, width, "projection").choice([-1., 1.], size=(width, 16))
    panel_start = time.perf_counter()
    if panel:
        fit_tiers = ("probability", "observed", "K4", "K16") if has_probability else ("observed",)
        for m, masks in scaling.nested_masks(width, PURPOSE).items():
            for mask in masks:
                row = {"m": m, "ids": mask.tolist(), "mask_sha256": array_key(mask), "fits": {}}
                q = projections[mask]/np.sqrt(m)
                for tier in fit_tiers:
                    x = train[tier][:, mask]
                    for prefix in PREFIXES:
                        head, summary = fit(x, prefix)
                        row["fits"][f"{tier}/{prefix}"] = summary
                        for key in logical_keys if prefix == FIT else ("ordinary",):
                            score(head, sets[key][tier][:, mask])
                        score(head, x[:prefix])
                        if tier == "observed" and prefix == FIT:
                            observed_heads.append((mask, head))
                            if has_probability:
                                for key in logical_keys:
                                    for representation in ("probability", "K4", "K16"):
                                        value = score(head, sets[key][representation][:, mask])
                                        if family == "lif":
                                            np.testing.assert_array_equal(value, head.decision(sets[key]["observed"][:, mask]))
                for tier in ("observed", "probability") if has_probability else ("observed",):
                    head, row["fits"][f"projected/{tier}"] = fit(train[tier][:, mask] @ q)
                    for key in logical_keys:
                        score(head, sets[key][tier][:, mask] @ q)
                masks_schema.append(row)
        for tier in ("observed", "probability") if has_probability else ("observed",):
            head, _ = fit(train[tier], lam=COMMON_LAMBDA)
            for key in logical_keys:
                score(head, sets[key][tier])
    panel_seconds = time.perf_counter()-panel_start
    repeated_ids = np.arange(512)
    repeats = collect(np.repeat(valset.bits[:64], 8, axis=0), repeated_ids, "repeated", "repeated", extended=False)
    tick = time.perf_counter()
    cov_arrays = {}
    cov_report = {}
    mtx, pr = covariance(repeats["observed"].reshape(64, 8, width))
    cov_arrays["observed_covariance"] = mtx
    cov_report.update(observed_pr=pr, sample_rank_bound=min(width, 448), within_denominator=448)
    if has_probability:
        p = repeats["probability"].reshape(64, 8, width)
        bit = repeats["observed"].reshape(64, 8, width)
        prob_cov, prob_pr = covariance(p)
        coin = (p*(1-p)).mean(axis=(0, 1))
        cov_arrays.update(probability_covariance=prob_cov, conditional_coin_diagonal=coin)
        cov_report["probability_pr"] = prob_pr
        cov_report["coin_pr"] = float(coin.sum()**2 / np.square(coin).sum()) if coin.any() else None
        # Independent complete K-tuples and fixed first bit use the same p, with disjoint new addresses.
        frozen_p, actual = p[:, 0], bit[:, 0]
        fresh_ids = np.arange(64*8)
        complete = reservoir.uniforms(reservoir.seed(PURPOSE, width, "complete-K-tuples"),
                   fresh_ids, 16, width).reshape(64, 8, 16, width) < frozen_p[:, None, None, :]
        extra = reservoir.uniforms(reservoir.seed(PURPOSE, width, "fixed-first-tuples"),
                   fresh_ids, 15, width).reshape(64, 8, 15, width) < frozen_p[:, None, None, :]
        for i, (mask, head) in enumerate(observed_heads):
            w = np.zeros((len(mask), len(ALL_TARGETS)))
            w[head.active] = (head.weights[:, 1::2]-head.weights[:, ::2])/head.scale[:, None]
            values = {"observed": np.einsum("nt,nt->t", w, mtx[np.ix_(mask, mask)]@w).tolist(),
                      "p": np.einsum("nt,nt->t", w, prob_cov[np.ix_(mask, mask)]@w).tolist(),
                      "coin": (coin[mask] @ (w*w)).tolist(), "K": {}}
            theoretical = (frozen_p[:, mask]*(1-frozen_p[:, mask])).mean(0) @ (w*w)
            for k in (1, 4, 16):
                all_k = complete[:, :, :k, :].sum(axis=2)[:, :, mask]/k
                fixed = (actual[:, None, mask]+extra[:, :, :k-1, :].sum(axis=2)[:, :, mask])/k
                margins = [head.decision(a.reshape(512, len(mask))).reshape(64, 8, -1) for a in (all_k, fixed)]
                measured = [(a[..., 1::2]-a[..., ::2]).var(axis=1, ddof=1).mean(axis=0).tolist() for a in margins]
                values["K"][str(k)] = {"complete_expected": (theoretical/k).tolist(),
                                       "fixed_first_expected": (theoretical*(k-1)/k**2).tolist(),
                                       "measured_complete": measured[0], "measured_fixed_first": measured[1]}
            cov_report[str(i)] = values
    times["covariance"] = time.perf_counter()-tick
    witness = directory / "witness.npz"
    tick = time.perf_counter()
    payload = {f"ordinary_{k}": a[:64] for k, a in sets["ordinary"].items()}
    payload.update(cov_arrays, example_ids=valset.ids[:64])
    records.atomic(witness, lambda stream: np.savez_compressed(stream, **payload))
    times["archive"] = time.perf_counter()-tick
    witness_bytes = sum(a.nbytes for a in payload.values())
    stage_storage = sum(p.stat().st_size for p in stages.glob("*.npz")) if staged else 0
    return {**times, "natural_decoder_work": natural_snapshot, "natural_trajectory_graph_sha256": graph,
            "natural_fit_shapes": natural_shapes, "panel_masks": masks_schema, "panel_decoder_s": panel_seconds,
            "fit_and_replay_feature_bytes": feature_bytes, "uncompressed_checkpoint_bytes": stage_storage,
            "witness_bytes": witness.stat().st_size, "witness_raw_bytes": witness_bytes,
            "fit_n": FIT, "validation_n": VALIDATION, "width": width, "family": family, "layout": layout,
            "mode": "open" if opened else "closed", "solver_check": {"residual": max_margin,
            "prediction_sets": comparisons, "ties": ties}, "logical_replay": pair_schema,
            "unique_replay_count": len(sets)-1, "logical_replay_count": len(logical_keys)-1,
            "covariance": cov_report, "lif_prob_equals_spike_and_k": panel and family == "lif",
            "open_feedback_multiply_bypassed": opened}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key")
    parser.add_argument("directory", type=Path)
    parser.add_argument("manifest")
    args = parser.parse_args()
    start, cpu = time.perf_counter(), time.process_time()
    key, directory = args.key, args.directory
    if key == "preflight":
        output = preflight()
    elif key.startswith("csr-") and key[4:] in FAMILIES[1:]:
        output = old_csr(directory, key[4:])
    elif key.startswith(("panel-", "open-", "cycle-")):
        parts = key.split("-")
        mode = parts[0]
        width, family, layout = (int(parts[1]), parts[2], parts[3]) if mode == "cycle" else (128, parts[1], "csr")
        if width not in (64, 128) or family not in FAMILIES or layout not in ("csr", "dense"):
            raise ValueError("outside the released case roster")
        output = parent(directory, args.manifest, width, family, layout, mode == "open",
                        mode == "panel" or (mode == "cycle" and family == "C"), staged=mode != "cycle")
    else:
        raise ValueError("unknown or unauthorized case")
    output.update(worker_elapsed_s=time.perf_counter()-start, worker_cpu_s=time.process_time()-cpu,
                  peak_worker_rss_bytes=rss(), free_bytes=shutil.disk_usage(directory).free)
    if output["peak_worker_rss_bytes"] >= 3*2**30:
        raise MemoryError("worker peak exceeded RSS budget")
    artifacts = {p.name: records.digest(p) for p in directory.glob("witness*.npz")}
    records.write_json(directory / "result.json", {"key": key, "manifest": args.manifest,
                                                  "artifacts": artifacts, "timing": output})


if __name__ == "__main__":
    main()
