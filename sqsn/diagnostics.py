"""Predeclared development diagnostics at fixed pilot settings."""

from dataclasses import replace

import numpy as np

from . import readout, reservoir, tasks

PENALTY = 0.001


def score_head(x_fit, y_fit, x_val, y_val):
    fit = readout.fit(x_fit, y_fit, 2, PENALTY)
    return fit, float(np.mean(fit.predict(x_val) == y_val))


def accuracy_diagnostics(train, val, fit_features, val_features, swap_features, indices):
    fit_targets, val_targets = train.labels, val.labels
    y_fit, y_val = fit_targets[:, 0], val_targets[:, 0]
    locked, score = score_head(fit_features, y_fit, val_features, y_val)
    correctly_original = locked.predict(val_features[indices]) == y_val[indices]
    correctly_swapped = locked.predict(swap_features) == (1 - y_val[indices])
    values = {"xor_val_accuracy": score,
              "training": readout.adequacy(fit_features, y_fit, locked),
              "count_preserving": {"eligible_pairs": len(indices),
                                   "original_accuracy": float(correctly_original.mean()),
                                   "swapped_accuracy": float(correctly_swapped.mean()),
                                   "both_correct": float((correctly_original & correctly_swapped).mean())}}
    for index, label in ((1, "copy"), (2, "short_xor")):
        _, values[label + "_val_accuracy"] = score_head(
            fit_features, fit_targets[:, index], val_features, val_targets[:, index])
    _, values["rate_val_accuracy"] = score_head(fit_features.sum(1, keepdims=True), y_fit,
                                               val_features.sum(1, keepdims=True), y_val)
    _, values["first16_val_accuracy"] = score_head(fit_features[:, :16], y_fit,
                                                  val_features[:, :16], y_val)
    return values


def simulate(x, ids, network, family, partition, r, traced=False):
    key = reservoir.seed("xor", "diagnostic", "P01", network.width, partition, "uniforms")
    return reservoir.run(x, network, family, key, ids, r=r, trace=traced)


def trace_summary(trace, coherent):
    state = np.stack([entry[2] for entry in trace])
    if coherent:
        probabilities = abs(state)**2
        offdiag = np.mean(abs(state[..., 0] * state[..., 1].conj()), axis=(1, 2))
    else:
        probabilities = state
        offdiag = np.zeros(len(trace))
    spikes = np.stack([entry[1] for entry in trace])
    covariance = np.cov(spikes[-1], rowvar=False)
    off = covariance[~np.eye(covariance.shape[0], dtype=bool)]
    return {"mean_firing_by_bin": spikes.mean((1, 2)).tolist(),
            "population_by_bin": probabilities.mean((1, 2)).tolist(),
            "mean_offdiagonal_by_bin": offdiag.tolist(),
            "final_mean_abs_offdiag_spike_cov": float(abs(off).mean())}


def paired_trace(coherent, dephased, instrument):
    drive_delta, spike_delta, local_fork = [], [], []
    for bin_id, (c_bin, d_bin) in enumerate(zip(coherent, dephased, strict=True)):
        drive_delta.append(float(np.mean(abs(c_bin[0] - d_bin[0]))))
        spike_delta.append(float(np.mean(c_bin[1] != d_bin[1])))
        if bin_id == 0:
            continue
        ket = coherent[bin_id - 1][2]
        p_full = np.sum(abs(instrument.branches(c_bin[0], ket, True)[..., 1, :])**2, axis=-1)
        p_diag = instrument.branches(c_bin[0], abs(ket)**2, False)[..., 1, :].sum(-1)
        local_fork.append(float(np.mean(abs(p_full - p_diag))))
    return {"mean_abs_drive_difference_by_bin": drive_delta,
            "spike_disagreement_by_bin": spike_delta,
            "mean_abs_one_step_local_p_difference_bins_1_to_23": local_fork}


def development_diagnostics():
    train = tasks.episodes("development", "fit", "diagnostic-P01", 1024)
    val = tasks.episodes("development", "validation", "diagnostic-P01", 512)
    x_fit, x_val = train.inputs, val.inputs
    indices, swapped = tasks.count_preserving_swap(val.bits)
    x_swap = np.eye(2, dtype=np.uint8)[swapped]
    swap_ids = val.ids[indices]
    n_trace = 64
    result = {"fit_sha256": train.checksum, "validation_sha256": val.checksum,
              "config": {"draw": "P01", "g": 1.5, "r_closed": 0.75, "ridge": PENALTY},
              "trace_example_ids": val.ids[:n_trace].tolist(), "widths": {}}
    val_y = val.labels[:, 0]
    result["count_rule_val_accuracy"] = float(np.mean(tasks.count_rule(val.bits) == val_y))
    _, result["current_only_val_accuracy"] = score_head(x_fit[:, -1], train.labels[:, 0],
                                                        x_val[:, -1], val_y)
    actual_count = tasks.count_accuracy_exact()
    result["analytic_count_accuracy"] = {"numerator": actual_count.numerator,
                                         "denominator": actual_count.denominator}
    for width in (16, 32, 64):
        n = reservoir.make_network("xor", "diagnostic", "P01", width, 2)
        width_result = {"symbol_sensitive": int(np.count_nonzero(n.inputs[0] != n.inputs[1])),
                        "recurrent_density": float(np.count_nonzero(n.recurrent) / (width * (width - 1))),
                        "simulated_ancilla_measurements_per_arm_per_partition":
                            {"fit": len(train.ids) * 24 * width, "validation": len(val.ids) * 24 * width}}
        result["widths"][width] = width_result
        for feedback in (0.75, 0) if width != 32 else (0.75,):
            summaries, traces = {}, {}
            for arm in ("C", "D"):
                fit_features = simulate(x_fit, train.ids, n, arm, "fit", feedback)
                val_features = simulate(x_val, val.ids, n, arm, "validation", feedback)
                swap_features = simulate(x_swap, swap_ids, n, arm, "validation", feedback)
                _, traces[arm] = simulate(x_val[:n_trace], val.ids[:n_trace], n, arm, "validation",
                                          feedback, traced=True)
                summaries[arm] = accuracy_diagnostics(
                    train, val, fit_features, val_features, swap_features, indices)
                summaries[arm]["trace"] = trace_summary(traces[arm], arm == "C")
            summaries["paired"] = paired_trace(traces["C"], traces["D"],
                                              reservoir.Instrument(n.beta, n.gamma))
            width_result["closed" if feedback else "open"] = summaries
        if width == 16:
            for family in ("reset", "zero_coupling", "adaptive", "adaptive_threshold",
                           "adaptive_noaccum"):
                network = replace(n, gamma=np.zeros_like(n.gamma)) if family == "zero_coupling" else n
                implementation = "C" if family == "zero_coupling" else family
                y_fit, y_val = train.labels[:, 0], val.labels[:, 0]
                tr = simulate(x_fit, train.ids, network, implementation, "fit", 0.75)
                va = simulate(x_val, val.ids, network, implementation, "validation", 0.75)
                _, width_result[family + "_xor_val_accuracy"] = score_head(tr, y_fit, va, y_val)
    return result
