"""Phase 03B matched development worker. Its only input source is synthetic."""

import argparse
from collections import defaultdict
from itertools import product
import json
from pathlib import Path
import shutil
import time

import h5py
import numpy as np

from . import extension_records as records
from . import mechanistic, readout, reservoir, scaling, tasks
from .scaling_extension import assert_margins, covariance
from .scaling_pilot import GAIN, rss

PHASE = "phase03b-development-v1"
DRAWS = tuple(f"M{i:02}" for i in range(1, 7))
WIDTHS = (16, 32, 64, 128)
LADDER = (256, 512, 1024)
FAMILIES = ("C", "D", "nonlinear", "adaptive", "lif", "echo")
TARGETS = tuple(mechanistic.TARGETS)
MODES = tuple((family, mode) for family in FAMILIES
              for mode in (("closed", "open") if family in ("C", "D") else ("closed",)))
ROSTER = tuple((width, family, mode) for width, (family, mode) in product(WIDTHS, MODES)) + (
    (16, "reset", "closed"), (16, "reset", "open"))
FIT, VAL, BATCH = 1024, 2048, 32
TIE = 1e-10
GIB = 2**30


def require(ok, message):
    if not ok:
        raise ValueError(message)


def make_split(draw, purpose, fit_n=FIT, val_n=VAL):
    address = (PHASE, draw) if purpose == "science" else (PHASE, purpose, draw)
    cohort = "development" if purpose == "science" else "mock"
    train = tasks.episodes(cohort, "fit", "/".join(address), fit_n)
    validation = tasks.episodes(cohort, "validation", "/".join(address), val_n)
    nested = mechanistic.nested_indices(validation.bits) if val_n == VAL else np.arange(val_n)
    return address, train, validation, nested


def outcomes(bits):
    return np.stack([mechanistic.outcome(bits, task) for task in TARGETS], axis=1)


def predict(margin):
    return (margin > TIE).astype(np.uint8), abs(margin) <= TIE


def score(head, features):
    two = head.decision(features)
    margin = two[:, 1::2] - two[:, ::2]
    require(np.isfinite(margin).all(), "non-finite margin")
    return margin


def confusion(pred, truth, rows=None):
    p, y = (pred, truth) if rows is None else (pred[rows], truth[rows])
    return [len(p), *((p==y).sum(axis=0).tolist())]


def pair_counts(ordinary, target, placebo, labels, target_label, placebo_label, rows=None):
    if rows is not None:
        ordinary, target, placebo, labels, target_label, placebo_label = (
            value[rows] for value in (ordinary, target, placebo, labels, target_label, placebo_label))
    return [len(ordinary), int(np.sum((ordinary == labels) & (target == target_label))),
            int(np.sum(target != ordinary)), int(np.sum(placebo != ordinary)),
            int(np.sum(target == target_label)), int(np.sum(placebo == placebo_label))]


def add(h5, key, array):
    array = np.asarray(array)
    h5.create_dataset(key, data=array, compression="lzf" if array.ndim and array.size > 32 else None)


def pack(pred):
    return np.packbits(np.asarray(pred, dtype=np.uint8), axis=0, bitorder="little")


def unpack(h5, name, n):
    return np.unpackbits(h5[name][...], count=n, axis=0, bitorder="little")


def covariance_metrics(cov):
    d = np.diag(cov)
    nf = float(np.square(cov).sum())
    tr = float(d.sum())
    denom = np.sqrt(np.maximum(d[:, None]*d, 0.))
    corr = np.divide(cov, denom, where=denom>0, out=np.zeros_like(cov))
    off = np.triu((denom > 0), k=1)
    return {"pr": tr*tr/nf if nf > 0 else None, "trace": tr,
            "pair_r": float(corr[off].mean()) if off.any() else None,
            "pair_abs_r": float(abs(corr[off]).mean()) if off.any() else None,
            "pair_count": int(off.sum())}


def raw_weights(head):
    w = np.zeros((len(head.active), len(TARGETS)))
    w[head.active] = (head.weights[:, 1::2]-head.weights[:, ::2])/head.scale[:, None]
    return w


def signal_statistics(margin, labels, expected=None, coin=None):
    out = []
    for j, y in enumerate(labels.T):
        rows = [y==label for label in (0, 1)]
        if min(mask.sum() for mask in rows) < 2:
            out.append(None)
            continue
        groups = [margin[mask, j] for mask in rows]
        difference = float(groups[1].mean()-groups[0].mean())
        var = float(sum(np.square(g-g.mean()).sum() for g in groups)/(len(y)-2))
        rec = {"signed_separation": difference, "pooled_variance": var,
               "snr": difference*difference/var if var > 0 else None}
        if expected is not None:
            qs = [expected[mask, j] for mask in rows]
            rec["probability_score_variance"] = float(sum(
                np.square(q-q.mean()).sum() for q in qs)/(len(y)-2))
            rec["coin_score_variance"] = float(coin[:, j].mean())
        out.append(rec)
    return out


def resample_diagnostic(p, actual, address, units, head):
    # K=1 in the fixed-first experiment is a deterministic array.
    all_coins = reservoir.uniforms(reservoir.seed(*address, "complete"), np.arange(512),
                                  16, len(units)).reshape(64, 8, 16, -1)
    extra = reservoir.uniforms(reservoir.seed(*address, "first-fixed"), np.arange(512),
                               15, len(units)).reshape(64, 8, 15, -1)
    chance, first = p[:, 0, units], actual[:, 0, units]
    all_bits = all_coins < chance[:, None, None, :]
    extra_bits = extra < chance[:, None, None, :]
    base_v = (chance*(1-chance))@(raw_weights(head)**2)
    output = {}
    for k in (1, 4, 16):
        draws = (all_bits[:, :, :k].sum(axis=2)/k,
                 (first[:, None, :]+extra_bits[:, :, :k-1].sum(axis=2))/k)
        estimates = [score(head, data.reshape(512, -1)).reshape(64, 8, -1).var(axis=1, ddof=1)
                     for data in draws]
        output[str(k)] = {"complete_expected": (base_v/k).mean(0).tolist(),
                          "fixed_first_expected": (base_v*(k-1)/k**2).mean(0).tolist(),
                          "complete_observed": estimates[0].mean(0).tolist(),
                          "fixed_first_observed": estimates[1].mean(0).tolist()}
    return output


def lookup(x, y, z, classes):
    counts = np.stack([np.bincount(x, weights=label, minlength=classes) for label in y.T], axis=1)
    totals = np.bincount(x, minlength=classes)
    pred = 2*counts > totals[:, None]
    pred[totals==0] = 2*y.sum(0)>len(y)
    return pred[z].astype(np.uint8)


def swap_sets(val, y):
    logical, unique = {}, {}
    for i, task in enumerate(TARGETS):
        row, donors, target, placebo = mechanistic.swaps(val.bits, task)
        distinct = []
        for role, bits in (("target", target), ("placebo", placebo)):
            key = tasks.digest(val.ids[row], bits)
            alt = outcomes(bits)[:, i]
            want = y[row, i] if role == "placebo" else 1-y[row, i]
            require(np.array_equal(alt, want) and
                    np.array_equal(bits.sum(1), val.bits[row].sum(1)) and
                    np.array_equal(bits[:, -1], val.bits[row, -1]), "swap changes an unintended key or label")
            unique.setdefault(key, (bits, val.ids[row]))
            distinct.append((key, alt))
        logical[task] = (row, donors, *distinct)
    return logical, unique


class Cell:
    def __init__(self, root, draw, width, family, mode, purpose, identity, fit_n=FIT, val_n=VAL, *, split=None):
        self.root, self.draw, self.width = root, draw, width
        self.family, self.mode, self.purpose, self.identity = family, mode, purpose, identity
        self.address, self.train, self.val, self.nested = (
            make_split(draw, purpose, fit_n, val_n) if split is None else split)
        require(len(self.train.ids) == fit_n and len(self.val.ids) == val_n, "split size mismatch")
        self.fit_y, self.val_y = outcomes(self.train.bits), outcomes(self.val.bits)
        if purpose == "bench":
            self.fit_y = reservoir.rng(*self.address, "dummy-fit-labels").integers(
                2, size=self.fit_y.shape, dtype=np.uint8)
        self.logical, self.unique = swap_sets(self.val, self.val_y)
        self.net = reservoir.make_network("xor", "/".join(self.address[:-1]), draw, width, 2)
        self.gain, self.feedback, self.penalty = GAIN[family]
        self.feedback = self.feedback if mode == "closed" else 0.
        self.quantum = family in ("C", "D", "reset")
        self.coherent = family in ("C", "reset")
        self.bernoulli = family in ("C", "D", "reset", "nonlinear", "adaptive")
        self.has_p = family != "echo"
        self.panel = width == 128 and mode == "closed" and family in FAMILIES
        self.layout = "csr" if width > 128 else "dense"
        self.multiply = ((lambda a: 0.) if not self.feedback else
                         scaling.sparse_product(self.net) if self.layout == "csr" else None)
        self.instrument = reservoir.Instrument(self.net.beta, self.net.gamma) if self.quantum else None
        self.axis = reservoir.rng(*self.address, width, "axis").normal(size=(width, 3))
        self.axis /= np.linalg.norm(self.axis, axis=-1, keepdims=True)
        self.times = defaultdict(float)
        self.updates = 0
        self.results = []
        self.heads = {}
        self.peak_features = 0
        self.prob_residual = 0.
        self.graph_hash = mechanistic.network_digest(self.net)
        self.status_count = 0

    def progress(self, stage):
        self.status_count += 1
        if rss() >= 3*GIB or shutil.disk_usage(self.root).free < 12*GIB:
            raise MemoryError("worker resource boundary")
        records.write_json(self.root / "progress.json", {"stage": stage, "counter": self.status_count,
                                                          "worker_rss": rss(), "utc": records.utc()})

    def key(self, partition, tag):
        return reservoir.seed(*self.address, self.width, partition, tag)

    def collect(self, bits, ids, part, extended=True):
        arrays = defaultdict(list)
        rng = self.key(part, "history")
        for start in range(0, len(ids), BATCH):
            if start%(BATCH*32)==0:
                self.progress(f"simulation/{part}/{start}")
            block = slice(start, start+BATCH)
            x = mechanistic.inputs(bits[block])
            tick = time.perf_counter()
            observed, (prior, p, drive) = reservoir.run(x, self.net, self.family, rng, ids[block],
                self.gain, self.feedback, terminal=True, instrument=self.instrument, recurrent_product=self.multiply)
            self.times["simulation"] += time.perf_counter()-tick
            self.updates += len(observed)*tasks.BINS*self.width
            tick = time.perf_counter()
            values = {"spike": observed}
            if p is not None:
                require(np.isfinite(p).all() and np.all((p>=-1e-12)&(p<=1+1e-12)), "invalid probability")
                values["p"] = p
                coin_u = reservoir.uniforms(rng, ids[block], tasks.BINS, self.width)[:, -1] if self.bernoulli else None
                if coin_u is not None:
                    np.testing.assert_array_equal(observed, coin_u < p)
                if self.family == "lif":
                    np.testing.assert_array_equal(observed, p)
                if self.panel:
                    if self.family == "lif":
                        values.update(K4=observed, K16=observed)
                    else:
                        sampled = scaling.terminal_means(p, observed, self.key(part, "extra"), ids[block])
                        values.update(K4=sampled[4], K16=sampled[16])
            if extended:
                external = self.gain*(x[:, -1] @ self.net.inputs)+self.net.bias
                values["feedback_drive"] = drive-external
                if self.quantum:
                    bloch = mechanistic.bloch(prior, self.coherent)
                    require(np.max(np.linalg.norm(bloch,axis=-1)) <= 1+1e-10, "state norm")
                    values.update(Z=bloch[..., 2], axis=(bloch*self.axis).sum(-1),
                                  XYZ=bloch.reshape(len(x), -1))
                    branch = self.instrument.branches(external, prior, self.coherent)
                    mass = (abs(branch)**2 if self.coherent else branch).sum(-1)
                    values["external_p"] = mass[..., 1]/mass.sum(-1)
                else:
                    values["state"] = prior.reshape(len(x), -1)
                    if p is not None:
                        old = prior[..., 0] if self.family == "adaptive" else prior
                        ad = prior[..., 1] if self.family == "adaptive" else np.zeros_like(observed)
                        _, _, _, ext = reservoir.classical_step(self.family, external, old, ad, coin_u, emission=True)
                        values["external_p"] = ext
                if self.mode == "open" and p is not None:
                    self.prob_residual = max(self.prob_residual, float(np.max(abs(p-values["external_p"]))))
                    require(self.prob_residual <= 1e-12, "open terminal drive mismatch")
            for name, value in values.items():
                arrays[name].append(value)
            self.times["features"] += time.perf_counter()-tick
        return {name: np.concatenate(blocks) for name, blocks in arrays.items()}

    def audit_trace(self, h5):
        groups = defaultdict(list)
        count = min(64, len(self.val.ids))
        for start in range(0, count, BATCH):
            rows = slice(start, min(start+BATCH, count))
            _, trace = reservoir.run(self.val.inputs[rows], self.net, self.family,
                self.key("validation", "history"), self.val.ids[rows], self.gain, self.feedback,
                trace=True, instrument=self.instrument, recurrent_product=self.multiply)
            for name, i in (("native", 1), ("p", 3)):
                if trace[0][i] is not None:
                    groups[name].append(np.stack([r[i] for r in trace], axis=1))
            self.updates += len(self.val.ids[rows])*tasks.BINS*self.width
        info = {}
        for name, values in groups.items():
            array = np.concatenate(values)
            add(h5, f"trace/{name}", array if name=="p" or self.family=="echo" else pack(array))
            info[name+"_bin_mean"] = array.mean(axis=(0, 2)).tolist()
            info[name+"_bin_unit_mean"] = array.mean(axis=0).mean(axis=0).tolist()
            if name == "p":
                info["p_extreme_fraction"] = ((array < .01) | (array > .99)).mean(axis=(0, 2)).tolist()
        return info

    def design(self, features, tier, units, projected=False):
        if tier == "rate":
            return features["spike"][:, units].sum(1, keepdims=True)
        values = features[tier]
        if values.shape[1] != self.width:
            inner = values.shape[1]//self.width
            columns = (units[:, None]*inner+np.arange(inner)).ravel()
        else:
            columns = units
        x = values[:, columns]
        if projected:
            x = x @ (self.projection[units]/np.sqrt(len(units)))
        return x

    def outcomes_for(self, h5, group, pred_fit, pred_val, alternative, ties, prefix):
        add(h5, group+"/fit", pack(pred_fit))
        add(h5, group+"/validation", pack(pred_val))
        if ties is not None:
            add(h5, group+"/fit_ties", pack(ties[0]))
            add(h5, group+"/validation_ties", pack(ties[1]))
        kept = np.zeros(len(self.val.ids), dtype=bool)
        kept[self.nested] = True
        record = dict(fit=confusion(pred_fit, self.fit_y[:prefix]), validation=confusion(pred_val, self.val_y),
                      nested=confusion(pred_val, self.val_y, self.nested), swaps={})
        for j, task in enumerate(TARGETS):
            if task not in alternative:
                continue
            row, _, (_, y_target), (_, y_placebo) = self.logical[task]
            t, p, tt, pt = alternative[task]
            for name, value in (("target", t), ("placebo", p), ("target_ties", tt), ("placebo_ties", pt)):
                if value is not None:
                    add(h5, f"{group}/swaps/{task}/{name}", pack(value))
            args = (pred_val[row, j], t, p, self.val_y[row, j], y_target, y_placebo)
            record["swaps"][task] = {"full": pair_counts(*args), "nested": pair_counts(*args, kept[row])}
        return record

    def ridge(self, h5, tag, x, v, score_variants, prefix=None, penalty=None, use_head=None):
        prefix = len(self.fit_y) if prefix is None else prefix
        penalty = self.penalty if penalty is None else penalty
        group = f"heads/{len(self.results):04d}"
        start = time.perf_counter()
        if use_head is None:
            head, info = scaling.fit_heads(x[:prefix], self.fit_y[:prefix], penalty, rank=True)
            for name in ("active", "mean", "scale", "weights", "intercept"):
                add(h5, f"{group}/model/{name}", getattr(head, name))
            info.setdefault("effective_df", 0.)
            info.setdefault("gram_rank_at_epsilon", 0)
        else:
            head, info = use_head, {"shared_with": tag["reference_group"]}
        self.times["fit"] += time.perf_counter()-start
        start = time.perf_counter()
        f, ft = predict(score(head, x[:prefix]))
        margin = score(head, v)
        q, qt = predict(margin)
        alternative = {}
        if score_variants is not None:
            for j, task in enumerate(TARGETS):
                _, _, (t, _), (p, _) = self.logical[task]
                ta, tt = predict(score(head, score_variants(t))[:, j])
                pa, pt = predict(score(head, score_variants(p))[:, j])
                alternative[task] = (ta, pa, tt, pt)
        self.times["score"] += time.perf_counter()-start
        if self.purpose != "bench" and tag["tier"] in ("p", "spike") and tag["m"] == self.width and (
                tag["kind"] == "native" and prefix==len(self.fit_y) and self.width <= 128):
            tick = time.perf_counter()
            other = [readout.fit(x, y, 2, penalty) for y in self.fit_y.T]
            compare = lambda a: np.column_stack([o.decision(a) for o in other])
            residual, ties = assert_margins(head.decision(v), compare(v))
            check, _ = predict(compare(v)[:, 1::2]-compare(v)[:, ::2])
            np.testing.assert_array_equal(q, check)
            if score_variants is not None:
                for j, task in enumerate(TARGETS):
                    row, _, (t, ty), (p, py) = self.logical[task]
                    signed = []
                    for key in (t, p):
                        data = score_variants(key)
                        expected = compare(data)
                        assert_margins(head.decision(data), expected)
                        signs, _ = predict((expected[:, 1::2]-expected[:, ::2])[:, j])
                        signed.append(signs)
                    args = (q[row, j], *signed, self.val_y[row,j], ty, py)
                    np.testing.assert_array_equal(pair_counts(*args), pair_counts(
                        q[row,j], *alternative[task][:2], self.val_y[row,j], ty, py))
            info.update(reference_margin=residual, reference_ties=ties)
            self.times["solver_audit"] += time.perf_counter()-tick
        tick = time.perf_counter()
        result = {**tag, "group": group, "prefix": prefix, "penalty": penalty, "head": info,
                  **self.outcomes_for(h5, group, f, q, alternative, (ft, qt), prefix),
                  "ties": [int(ft.sum()), int(qt.sum())]}
        self.times["archive_inner"] += time.perf_counter()-tick
        self.results.append(result)
        return head, group

    def baselines(self, h5):
        for tier in ("count", "current", "oracle"):
            base = lambda x: (x.sum(1).astype(int) if tier == "count" else x[:, -1].astype(int))
            classes = 25 if tier == "count" else 2
            def control(bits):
                if tier == "oracle":
                    return np.stack([mechanistic.oracle(bits, task) for task in TARGETS], axis=1)
                return lookup(base(self.train.bits), self.fit_y, base(bits), classes)
            alt = {}
            for j, (task, (_, _, (t, _), (p, _))) in enumerate(self.logical.items()):
                alt[task] = (control(self.unique[t][0])[:, j], control(self.unique[p][0])[:, j], None, None)
            group = f"baselines/{tier}"
            info = self.outcomes_for(h5, group, control(self.train.bits), control(self.val.bits),
                                      alt, None, len(self.fit_y))
            self.results.append({"kind": "baseline", "tier": tier, "group": group, **info})

    def diagnostics(self, h5, train, ordinary, repeat):
        tick = time.perf_counter()
        n, width = len(self.val_y), self.width
        outputs = repeat["spike"].reshape(64, 8, width)
        chance = repeat["p"].reshape(64, 8, width) if self.has_p else None
        rng = reservoir.rng(*self.address, self.width, "within-input-shuffle")
        idx = rng.random(outputs.shape).argsort(axis=1)
        shuffled = np.take_along_axis(outputs, idx, axis=1)
        sco = {}
        for name, matrix in (("spike", outputs), ("p", chance), ("shuffled_spike", shuffled)):
            if matrix is None:
                continue
            cov, _ = covariance(matrix)
            add(h5, f"covariance/within_{name}", cov)
            stats = covariance_metrics(cov)
            blocks = [covariance_metrics(covariance(b)[0]) for b in np.array_split(matrix, 8)]
            stats["background_block_pr"] = [b["pr"] for b in blocks]
            stats["background_block_pair_r"] = [b["pair_r"] for b in blocks]
            sco[name] = stats
        for name in ("spike", "p") if self.has_p else ("spike",):
            x = train[name]
            active = x.std(0)>1e-12
            z = x[:, active]
            if active.any():
                standardized = (z-z.mean(0))/z.std(0)
                gram = standardized @ standardized.T if z.shape[1]>len(z) else standardized.T@standardized
                add(h5, f"covariance/fit_standardized_eigenvalues_{name}", np.linalg.eigvalsh(gram)/len(z))
            val = ordinary[name]
            cov = np.cov(val, rowvar=False, ddof=1)
            add(h5, f"covariance/marginal_{name}", cov)
            sco[name]["marginal"] = covariance_metrics(cov)
            # Full within-class matrices use each task's true held-back labels.
            for j, task in enumerate(TARGETS):
                y = self.val_y[:, j]
                within = sum((part-part.mean(0)).T@(part-part.mean(0)) for part in (val[y==0], val[y==1]))/(n-2)
                add(h5, f"covariance/within_class/{task}/{name}", within)
        diag = {"population": sco, "fit_silent_fraction": float(np.mean(np.all(train["spike"]==0, axis=0))),
                "fit_always_on_fraction": float(np.mean(np.all(train["spike"]==1, axis=0))),
                "terminal_per_unit_mean": ordinary["spike"].mean(0).tolist(),
                "mask_scores": {}, "within_rank_bound": min(width,448)}
        if chance is not None:
            diag["terminal_p_extreme"] = float(np.mean((ordinary["p"]<.01)|(ordinary["p"]>.99)))
            coin = (chance*(1-chance)).mean(axis=(0,1))
            add(h5, "covariance/conditional_coin", coin)
            diag["coin_pr"] = float(coin.sum()**2/(coin@coin)) if coin.any() else None
        for mask_tag, (units, model) in self.heads.items():
            x = ordinary["spike"][:, units]
            w = raw_weights(model)
            if self.has_p:
                p = ordinary["p"][:, units]
                snr = signal_statistics(score(model, x), self.val_y, score(model, p),
                                        (p*(1-p))@(w*w))
            else:
                snr = signal_statistics(score(model, x), self.val_y)
            report = {"class_discrimination": snr}
            for name, cov in sco.items():
                full = h5[f"covariance/within_{name}"][...]
                sub = full[np.ix_(units, units)]
                report[name] = {**covariance_metrics(sub), "aligned_variance":
                                np.einsum("ij,ij->j", w, sub@w).tolist()}
            if chance is not None:
                report["aligned_coin"] = (coin[units]@(w*w)).tolist()
                if self.panel:
                    report["sampling_variance"] = resample_diagnostic(chance, outputs,
                        (*self.address, self.width, mask_tag), units, model)
            diag["mask_scores"][mask_tag] = report
        self.times["covariance"] += time.perf_counter()-tick
        return diag

    def run(self, file):
        start, cpu = time.perf_counter(), time.process_time()
        self.progress("start")
        with h5py.File(file, "w") as h5:
            add(h5, "fit/bits", self.train.bits)
            add(h5, "validation/bits", self.val.bits)
            add(h5, "validation/nested", self.nested)
            add(h5, "fit/ids", self.train.ids)
            add(h5, "validation/ids", self.val.ids)
            add(h5, "fit/labels", self.fit_y)
            add(h5, "validation/labels", self.val_y)
            for task, (rows, donors, (t, _), (p, _)) in self.logical.items():
                add(h5, f"pairs/{task}/rows", rows)
                add(h5, f"pairs/{task}/donors", donors)
                h5[f"pairs/{task}"].attrs["target_sha"] = t
                h5[f"pairs/{task}"].attrs["placebo_sha"] = p
            train = self.collect(self.train.bits, self.train.ids, "fit")
            ordinary = self.collect(self.val.bits, self.val.ids, "validation")
            variants = {key:self.collect(bits, ids, "validation") for key, (bits,ids) in self.unique.items()}
            self.peak_features = sum(v.nbytes for data in (train,ordinary,*variants.values()) for v in data.values())
            for prefix, features in (("fit",train), ("validation",ordinary)):
                for label, values in features.items():
                    add(h5, f"{prefix}/witness/{label}", values[:64])
            self.baselines(h5)
            panel = scaling.nested_masks(self.width, (*self.address, self.width))
            masks = panel if self.panel else {m: panel[m] for m in sorted({16, self.width})}
            self.projection = reservoir.rng(*self.address, self.width, "rademacher").choice(
                [-1.,1.],size=(self.width,16))
            add(h5, "projection", self.projection)
            mask_ids = {}
            for m, sets in masks.items():
                for idx, units in enumerate(sets):
                    self.progress(f"readout/{m}/{idx}")
                    tag = f"{m}-{idx}"
                    add(h5, f"masks/{tag}", units)
                    mask_ids[tag] = tasks.digest(units)
                    tiers = ("spike","p","external_p") if self.has_p else ("spike",)
                    tiers += ("Z","axis","XYZ") if self.quantum else ("state",)
                    tiers += ("rate",)
                    tiers += ("K4","K16") if self.panel and self.has_p else ()
                    for tier in tiers:
                        define = lambda data: self.design(data, tier, units)
                        x, val = define(train), define(ordinary)
                        replay = lambda key: define(variants[key])
                        native = {"kind":"native","tier":tier,"m":m,"mask":idx}
                        head, group = self.ridge(h5, native, x, val, replay)
                        if self.panel and tier in ("spike","p","K4","K16"):
                            for prefix in (256,512):
                                if prefix < len(x):
                                    self.ridge(h5, native, x, val, None, prefix=prefix)
                        if self.panel and tier in ("spike","p","Z","state") and (
                                tier != "state" or train["state"].shape[1] == self.width):
                            f = lambda data: self.design(data, tier, units, projected=True)
                            self.ridge(h5, {**native,"kind":"projected"}, f(train), f(ordinary),
                                       lambda key: f(variants[key]))
                        if self.panel and m==self.width and tier in ("spike","p"):
                            self.ridge(h5, {**native, "kind":"common"}, x, val, replay, penalty=.01)
                        if tier=="spike":
                            self.heads[tag] = (units, head)
                            if self.panel and self.has_p:
                                for other in ("p","K4","K16"):
                                    f = lambda data: self.design(data, other, units)
                                    self.ridge(h5, {**native,"kind":"shared", "tier":other,"reference_group":group},
                                               f(train), f(ordinary), lambda key: f(variants[key]), use_head=head)
            del variants
            self.progress("repeat-diagnostics")
            ids = np.arange(512)
            repeated = self.collect(np.repeat(self.val.bits[:64],8,axis=0), ids, "repetitions", extended=False)
            for name, array in repeated.items():
                if name in ("spike","p"):
                    add(h5, f"repetitions/{name}", array)
            trace = self.audit_trace(h5)
            diagnostics = self.diagnostics(h5, train, ordinary, repeated)
            h5.attrs["identity"] = json.dumps(self.identity,sort_keys=True)
            h5.attrs["graph_hash"] = self.graph_hash
        return {"identity": self.identity, "graph": self.graph_hash,
                "fit_split": self.train.checksum, "validation_split": self.val.checksum,
                "nested_sha": tasks.digest(self.nested), "masks": mask_ids,
                "rng": {part:{tag:self.key(part,tag) for tag in ("history","extra")}
                        for part in ("fit","validation","repetitions")},
                "replay": {task:{ "n":len(rows), "roster_hash":tasks.digest(self.val.ids[rows],donor),
                                  "target": t, "placebo":p}
                           for task,(rows,donor,(t,_),(p,_)) in self.logical.items()},
                "trace": trace, "diagnostics": diagnostics, "layout":self.layout,
                "terminal_feedback_rms": float(np.sqrt(np.square(ordinary["feedback_drive"]).mean())),
                "residual_open": self.prob_residual,
                "timing":{"elapsed_s":time.perf_counter()-start, "cpu_s":time.process_time()-cpu,
                          "peak_rss_bytes":rss(), "terminal_working_bytes":self.peak_features,
                          "updates":self.updates,"stages":dict(self.times)},
                "results":self.results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("attempt", type=Path)
    p.add_argument("purpose", choices=("science","bench","rehearsal"))
    p.add_argument("draw")
    p.add_argument("width", type=int, choices=(*WIDTHS,*LADDER))
    p.add_argument("family", choices=(*FAMILIES,"reset"))
    p.add_argument("mode", choices=("open","closed"))
    p.add_argument("manifest")
    a = p.parse_args()
    require((a.family,a.mode) in MODES or (a.family=="reset" and a.width==16), "invalid case roster")
    require(a.purpose != "science" or a.draw in DRAWS, "unregistered development address")
    sizes = (64,64) if a.purpose=="rehearsal" else (FIT,VAL)
    identity = {"draw":a.draw,"width":a.width,"family":a.family,"mode":a.mode,
                "purpose":a.purpose,"manifest":a.manifest,"size":list(sizes)}
    cell = Cell(a.attempt,a.draw,a.width,a.family,a.mode,a.purpose,identity,*sizes)
    result = {}
    artifact = a.attempt / "evidence.h5"
    checksum = records.checkpoint(artifact,identity,lambda stream: result.update(cell.run(stream)))
    require(bool(result), "an existing attempt cannot overwrite its terminal metadata")
    result["evidence"] = checksum
    records.write_json(a.attempt / "result.json",result)
    cell.progress("verified-worker-complete")


if __name__ == "__main__":
    main()
