"""Streaming, development-only terminal observation and lag-1 diagnostics."""

import argparse
from fractions import Fraction
from hashlib import file_digest
from itertools import product
import json
from math import comb
from pathlib import Path
import platform
import resource
import shutil
import signal
import sys
import time
from importlib.metadata import distributions

import numpy as np

from . import readout, reservoir, tasks

COHORT = "phase02b-v1"
DRAWS = tuple(f"B{i:02}" for i in range(1, 7))
WIDTHS = (16, 32, 64)
TARGETS = {"lag1": (22, 21), "lag2": (21, 22), "lag4": (19, 20),
           "lag8": (15, 16), "xor": (19, 20)}
MATRIX = (*product(WIDTHS, ("C", "D"), ("closed", "open")),
          (16, "reset", "closed"), (16, "reset", "open"), (64, "echo", "closed"))
G, R, PENALTY = .5, .75, .01
CAP_SECONDS = 7200
BATCH = 32
CEILING = Fraction(95, 100)
STEP = Fraction(2, 100)
FLIP_STEP = Fraction(5, 100)
BOTH = Fraction(30, 100)
COVERAGE = 5
QUANTUM_TIERS = ("population", "axis", "bloch", "probability", "fixed_probability")
ACTUAL_TIERS = ("observed", "products", "rate")
SOURCE = Path("reports/PHASE_02_PROPOSED_SETTINGS.json")


def expected_tiers(family):
    return (*QUANTUM_TIERS, *ACTUAL_TIERS) if family != "echo" else ACTUAL_TIERS


def copy_count(bits):
    return (bits.sum(axis=1) > tasks.BINS // 2).astype(np.uint8)


def copy_count_accuracy():
    return Fraction(sum(comb(tasks.BINS, k) * max(k, tasks.BINS-k)
                        for k in range(tasks.BINS+1)), tasks.BINS * 2**tasks.BINS)


def outcome(bits, task):
    target, _ = TARGETS[task]
    return bits[:, target] ^ bits[:, 15] if task == "xor" else bits[:, target]


def oracle(bits, task):
    """Independent temporal buffer with explicit positions relative to the last sample."""
    from collections import deque
    history = deque(maxlen=9)
    for frame in bits.T:
        history.appendleft(frame)
    if task == "xor":
        return history[4] ^ history[8]
    return history[int(task[3:])]


def nested_indices(bits):
    strata = 2*bits[:, 19]+bits[:, 15]
    choices = [np.flatnonzero(strata == value)[:256] for value in range(4)]
    if any(len(index) != 256 for index in choices):
        raise ValueError("nested subset needs at least 256 examples per stratum")
    return np.sort(np.concatenate(choices))


def swaps(bits, task):
    """Choose the identical donor and eligibility set for target and placebo."""
    target, placebo = TARGETS[task]
    opposite = bits[:, :8] != bits[:, [target]]
    take = np.flatnonzero((bits[:, target] == bits[:, placebo]) & opposite.any(axis=1))
    donor = opposite[take].argmax(axis=1)
    cases = []
    for index in (target, placebo):
        altered = bits[take].copy()
        arange = np.arange(len(take))
        altered[:, index], altered[arange, donor] = altered[arange, donor].copy(), altered[:, index].copy()
        cases.append(altered)
    return take, donor, *cases


def bloch(state, coherent):
    populations = abs(state)**2 if coherent else state
    z = populations[..., 0] - populations[..., 1]
    transverse = 2 * state[..., 0].conj() * state[..., 1] if coherent else np.zeros_like(z)
    return np.stack((transverse.real, transverse.imag, z), axis=-1)


def files_digest(paths):
    results = {}
    for path in paths:
        with path.open("rb") as handle:
            results[str(path)] = file_digest(handle, "sha256").hexdigest()
    return results


def manifest():
    dependencies = {d.metadata["Name"]: d.version for d in distributions()}
    leaves = sorted([*Path("sqsn").glob("*.py"), *Path("tests").glob("*.py"),
                     Path("requirements.txt"), Path("reports/PHASE_02B_DESIGN.md"), SOURCE])
    return {"base": "b843c82", "cohort": COHORT, "draws": DRAWS, "matrix": MATRIX,
            "fit_n": 1024, "validation_n": 2048, "nested_n": 1024, "targets": TARGETS,
            "quantum_core": {"g":G, "feedback":R, "penalty":PENALTY, "persistent_qubits":1},
            "competence": {"increment_pp":2, "draws_over_empirical":COVERAGE,
                           "both_correct_min":str(BOTH), "flip_excess_pp":5,
                           "blocks_at_mean_accuracy":str(CEILING)},
            "batch": BATCH, "cap_seconds": CAP_SECONDS, "python": sys.version,
            "platform": platform.platform(), "execution": "Apple M2 CPU, one process",
            "threads_requested": 1, "dependencies": dependencies, "sha256": files_digest(leaves)}


def pack(array):
    return np.packbits(np.asarray(array).ravel(), bitorder="little").tobytes().hex()


def unpack(data, size):
    if len(data) != 2*((size+7)//8):
        raise ValueError("packed record length does not match declared size")
    raw = np.unpackbits(np.frombuffer(bytes.fromhex(data), dtype=np.uint8), bitorder="little")
    if np.any(raw[size:]):
        raise ValueError("nonzero packed padding")
    return raw[:size]


def seed_for(draw, width, partition):
    return reservoir.seed("xor", COHORT, draw, width, partition, "uniforms")


def make_network(draw, width):
    return reservoir.make_network("xor", COHORT, draw, width, 2)


def network_digest(net):
    return tasks.digest(net.inputs, net.recurrent, net.bias, net.beta, net.gamma)


def snapshot_features(frames, ids, net, family, key, g, feedback, axis):
    """Read terminal snapshots without modifying any histories."""
    result = {tier: [] for tier in expected_tiers(family)}
    quantum, coherent = family != "echo", family in ("C", "reset")
    instrument = reservoir.Instrument(net.beta, net.gamma) if quantum else None
    drive_delta = []
    for offset in range(0, len(ids), BATCH):
        end = offset+BATCH
        x, examples = frames[offset:end], ids[offset:end]
        run = reservoir.run(x, net, family, key, examples, g, feedback,
                            instrument=instrument, terminal=quantum)
        if quantum:
            sp, (state, p, h) = run
            vec = bloch(state, coherent)
            h_fixed = g*(x[:, -1] @ net.inputs) + net.bias
            branches = instrument.branches(h_fixed, state, coherent)
            mass = (abs(branches)**2 if coherent else branches).sum(axis=-1)
            p_fixed = mass[..., 1]/mass.sum(axis=-1)
            last_u = reservoir.uniforms(key, examples, tasks.BINS, net.width)[:, -1]
            if (not np.all(np.isfinite(vec)) or np.max(np.linalg.norm(vec, axis=-1)) > 1+1e-10
                    or not np.all(np.isfinite(p)) or not np.all(np.isfinite(p_fixed))
                    or np.any((p < -1e-12) | (p > 1+1e-12) | (p_fixed < -1e-12) | (p_fixed > 1+1e-12))
                    or not np.array_equal(sp, last_u < p)):
                raise ArithmeticError("terminal quantum snapshot violated its instrument invariants")
            if feedback == 0 and (not np.allclose(h, h_fixed, rtol=0, atol=1e-12)
                                  or not np.allclose(p, p_fixed, rtol=0, atol=1e-12)):
                raise ArithmeticError("fixed and actual open-loop terminal observations disagree")
            values = {"population":vec[..., 2], "axis":(vec*axis).sum(-1),
                      "bloch":vec.reshape(len(x), -1), "probability":p, "fixed_probability":p_fixed}
            for tier, value in values.items():
                result[tier].append(value)
            drive_delta.append(float(np.abs(h-h_fixed).sum()))
        else:
            sp = run
        result["observed"].append(sp)
        result["products"].append(np.column_stack((sp,sp*np.roll(sp,-1,axis=1))))
        result["rate"].append(sp.sum(axis=1, keepdims=True))
    return {tier:np.concatenate(values) for tier,values in result.items()}, (
        sum(drive_delta)/(len(ids)*net.width) if quantum else None)


def inputs(bits):
    return np.eye(2,dtype=np.uint8)[bits]


def split(draw, partition, count):
    return tasks.episodes("development", partition, f"{COHORT}-{draw}", count)


def configuration(family, mode):
    if family == "echo":
        return 1.5, .75, .0001
    return G, R if mode == "closed" else 0., PENALTY


def check_cap(out):
    info = shutil.disk_usage(out.parent)
    allocated = sum(p.stat().st_size for p in out.parent.iterdir() if p.is_file())
    if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >= 3*2**30 or info.free < 12*2**30:
        raise RuntimeError("Phase 02B memory or free disk cap")
    if allocated >= 4*2**30:
        raise RuntimeError("Phase 02B incremental output cap")


def case(draw, width, family, mode, fit, validate, contrasts):
    start = time.perf_counter()
    net = make_network(draw,width)
    axis = reservoir.rng(COHORT,draw,width,"bloch-axis").normal(size=(width,3))
    axis /= np.linalg.norm(axis, axis=-1, keepdims=True)
    g,r,penalty = configuration(family,mode)
    keys = {part: seed_for(draw, width, part) for part in ("fit","validation")}
    train, _ = snapshot_features(fit.inputs,fit.ids,net,family,keys["fit"],g,r,axis)
    val, drive = snapshot_features(validate.inputs,validate.ids,net,family,keys["validation"],g,r,axis)
    features_elapsed = time.perf_counter()-start
    info = {"kind":"cell", "draw":draw, "width":width, "family":family, "mode":mode,
            "g":g, "feedback":r, "penalty":penalty, "graph_hash":network_digest(net),
            "fit_hash":fit.checksum, "validation_hash":validate.checksum,
            "uniform_keys":keys if family != "echo" else None, "axis_hash":tasks.digest(axis),
            "terminal_drive_difference":drive, "features_elapsed_s":features_elapsed,
            "feature_dimensions":{tier:{"nominal":x.shape[1],
                "active":int((x.std(0)>1e-12).sum()),"rank":int(np.linalg.matrix_rank(x-x.mean(0)))}
                for tier,x in train.items()},
            "observed":{"kind":"continuous" if family=="echo" else "one-shot",
                "fit_mean":float(train["observed"].mean()),"validation_mean":float(val["observed"].mean()),
                "silent_fit":int(np.sum(np.all(train["observed"]==0,axis=0)))},
            "scores":{}}
    for target in TARGETS:
        take, _, change, placebo = contrasts[target]
        alt, ctr = [snapshot_features(inputs(bits),validate.ids[take],net,family,keys["validation"],
                                      g,r,axis)[0] for bits in (change,placebo)]
        fit_y = outcome(fit.bits,target)
        scores = info["scores"][target] = {}
        for tier,x in train.items():
            tick = time.perf_counter()
            head = readout.fit(x,fit_y,2,penalty)
            features = (x, val[tier], alt[tier], ctr[tier])
            decisions = [head.decision(f) for f in features]
            if not all(np.all(np.isfinite(item)) for item in decisions):
                raise ArithmeticError("nonfinite terminal decoder scores")
            a,b,c,d = (item.argmax(1).astype(np.uint8) for item in decisions)
            validation_margin = decisions[1][:,1]-decisions[1][:,0]
            target_margin = decisions[2][:,1]-decisions[2][:,0]
            placebo_margin = decisions[3][:,1]-decisions[3][:,0]
            sign = 2*outcome(validate.bits,target)[take].astype(int)-1
            scores[tier] = {"fit_correct":int(np.sum(a==fit_y)), "fit":pack(a),"original":pack(b),
                            "target":pack(c),"placebo":pack(d),
                            "target_score_direction":int(np.sum(sign*(validation_margin[take]-target_margin)>0)),
                            "placebo_score_direction":int(np.sum(sign*(validation_margin[take]-placebo_margin)>0)),
                            "head_s":time.perf_counter()-tick}
    info["elapsed_s"] = time.perf_counter()-start
    return info


def run(out, prelaunch):
    with prelaunch.open() as handle:
        expected = json.load(handle)
    if json.dumps(manifest(),sort_keys=True) != json.dumps(expected,sort_keys=True):
        raise ValueError("prelaunch code, environment or protocol manifest changed")
    start = time.perf_counter()
    cpu = time.process_time()
    with out.open("x") as handle:
        def record(kind, **data):
            handle.write(json.dumps({"kind":kind,**data},allow_nan=False)+"\n")
            handle.flush()

        def deadline(signum, frame):
            raise TimeoutError("Phase 02B 2 h diagnostic cap")

        signal.signal(signal.SIGALRM, deadline)
        signal.setitimer(signal.ITIMER_REAL,CAP_SECONDS)
        active = {}
        try:
            for draw in DRAWS:
                fit, val = split(draw,"fit",1024),split(draw,"validation",2048)
                contrasts = {task:swaps(val.bits,task) for task in TARGETS}
                record("split",draw=draw,fit_bits=pack(fit.bits),val_bits=pack(val.bits),
                       fit_hash=fit.checksum,validation_hash=val.checksum,
                       nested_ids=nested_indices(val.bits).tolist(),
                       swap_hashes={t:tasks.digest(*c) for t,c in contrasts.items()})
                for width,family,mode in MATRIX:
                    active = {"draw":draw,"width":width,"family":family,"mode":mode}
                    check_cap(out)
                    record("attempt",**active)
                    row = case(draw,width,family,mode,fit,val,contrasts)
                    check_cap(out)
                    record(**row)
            record("complete",elapsed_s=time.perf_counter()-start,cpu_s=time.process_time()-cpu,
                   peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        except Exception as error:
            record("failure",**active,error=f"{type(error).__name__}: {error}")
            raise
        finally:
            signal.setitimer(signal.ITIMER_REAL,0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--ledger",type=Path)
    args=parser.parse_args()
    if args.ledger:
        run(args.ledger,args.manifest)
    else:
        with args.manifest.open("x") as output:
            json.dump(manifest(),output,indent=2)
            output.write("\n")


if __name__ == "__main__":
    main()
