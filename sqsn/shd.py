"""Official SHD training-only reader. Provenance checked before HDF5 access."""

from hashlib import file_digest, sha256
from pathlib import Path

import h5py
import numpy as np

from .reservoir import rng
from .tasks import digest

SOURCE = "https://zenkelab.org/datasets/shd/shd_train.h5.gz"
TRAIN_MD5 = "d47c9825dee33347913e8ce0f2be08b0"
TRAIN_GZIP_SHA256 = "e95bdc00c03c36537ff587d85d14efeee14a01b3846e14a70defc7e8a14e387c"
TRAIN_H5_SHA256 = "2bddb4bd46732f09982b7d1631b7c29c19853c73d3d240e3eb32bba909bdd6c1"
EDGES = np.arange(1, 101) / 100


def bin_events(times, units, bins=100, occupancy=True):
    if bins not in (50, 100, 200):
        raise ValueError("unsupported SHD grid")
    times, units = np.asarray(times), np.asarray(units)
    if (times.ndim != 1 or units.shape != times.shape or units.dtype.kind not in "iu"
            or times.dtype.kind not in "fiu"
            or not np.all(np.isfinite(times)) or np.any(times < 0) or np.any(np.diff(times) < 0)
            or np.any(units >= 700) or np.any(units < 0)):
        raise ValueError("invalid SHD event times or channel IDs")
    if times.dtype.kind != "f":
        times = times.astype(float)
    keep = times < 1
    edges = EDGES if bins == 100 else np.arange(1, bins + 1) / bins
    indices = np.searchsorted(edges.astype(times.dtype), times[keep], side="right")
    frames = np.zeros((bins, 70), dtype=np.uint8 if occupancy else np.int32)
    channels = units[keep] // 10
    if occupancy:
        frames[indices, channels] = 1
    else:
        np.add.at(frames, (indices, channels), 1)
    retained = np.count_nonzero(keep)
    occupied = int(np.count_nonzero(frames))
    return frames, (len(times), len(times) - retained, retained - occupied, occupied,
                    float(times[-1]) if len(times) else 0.0)


def shuffled_frames(frames, ids):
    if len(frames) != len(ids):
        raise ValueError("frame permutation needs one original ID per example")
    return np.array([frame[rng("shd", "frame-permutation-v1", i).permutation(len(frame))]
                     for frame, i in zip(frames, ids, strict=True)])


class TrainingSHD:
    def __init__(self, path, alternate=False):
        path = Path(path)
        if path.name != "shd_train.h5":
            raise ValueError("SHD feasibility accepts only the official training file")
        with path.open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != TRAIN_H5_SHA256:
                raise ValueError("official SHD training SHA-256 mismatch")
        self.path = path
        self.audit = []
        with h5py.File(self.path, "r") as h5:
            self.labels = h5["labels"][:].astype(np.int64)
            self.speakers = h5["extra/speaker"][:].astype(np.int64)
            self.class_keys = tuple(key.decode("ascii") for key in h5["extra/keys"][:])
            times, units = h5["spikes/times"], h5["spikes/units"]
            if (len(self.labels) != 8156 or times.shape != units.shape
                    or times.shape != self.labels.shape or self.speakers.shape != self.labels.shape):
                raise ValueError("invalid training archive schema")
            if (len(self.class_keys) != 20 or np.unique(self.speakers).size != 10
                    or np.any((self.speakers < 0) | (self.speakers >= 12))):
                raise ValueError("invalid speaker or class metadata")
            self.frames = np.empty((len(self.labels), 100, 70), dtype=np.uint8)
            self.alternate_frames = {
                "fine": np.empty((len(self.labels), 200, 70), dtype=np.uint8),
                "time_alternative": np.empty((len(self.labels), 50, 70), dtype=np.uint8),
                "encoding": np.empty((len(self.labels), 100, 70), dtype=np.float32),
            } if alternate else {}
            raw_ids = set()
            min_unit, max_unit, min_time, max_time = 700, -1, float("inf"), 0
            for i in range(len(self.labels)):
                t, u = times[i], units[i]
                raw_id = digest(t, u)
                if raw_id in raw_ids:
                    raise ValueError(f"duplicate raw event record at {i}")
                raw_ids.add(raw_id)
                if len(t):
                    min_unit, max_unit = min(min_unit, int(u.min())), max(max_unit, int(u.max()))
                    min_time, max_time = min(min_time, float(t[0])), max(max_time, float(t[-1]))
                self.frames[i], stats = bin_events(t, u)
                self.audit.append(stats)
                if alternate:
                    for mode, frames in self.alternate_frames.items():
                        values, _ = bin_events(t, u, frames.shape[1], occupancy=mode != "encoding")
                        frames[i] = np.sqrt(np.minimum(values, 10) / 10) if mode == "encoding" else values
        if (min_unit, max_unit, min_time) != (0, 699, 0):
            raise ValueError("SHD index base or time origin requires review")
        self.observed_ranges = (min_unit, max_unit, min_time, max_time)
        ordered = sorted(set(self.speakers),
                         key=lambda value: sha256(f"shd-val-v1/{value}".encode()).digest())
        self.held_speakers = [int(i) for i in ordered[:2]]
        held = np.isin(self.speakers, self.held_speakers)
        self.partition = {"fit": np.flatnonzero(~held), "validation": np.flatnonzero(held)}
        for ids in self.partition.values():
            if not np.array_equal(np.unique(self.labels[ids]), np.arange(20)):
                raise ValueError("SHD partition absent classes")
        self.audit = np.asarray(self.audit)
        fit_ids = self.partition["fit"]
        if max(np.mean(self.audit[:, 1] > 0), np.mean(self.audit[fit_ids, 1] > 0)) > 0.05:
            raise ValueError("SHD requires review because >5% of training utterances lose events")

    def manifest(self):
        """Keep IDs, metadata and audit sums. Exclude raw events and features."""
        manifest = {"source": SOURCE, "license": "CC BY 4.0",
                    "attribution": "Benjamin Cramer and Friedemann Zenke",
                    "gzip_md5": TRAIN_MD5, "gzip_sha256": TRAIN_GZIP_SHA256,
                    "h5_sha256": TRAIN_H5_SHA256, "classes": self.class_keys,
                    "held_speakers": self.held_speakers, "observed_ranges": self.observed_ranges}
        for name, ids in self.partition.items():
            groups = {}
            for speaker in sorted(set(self.speakers[ids])):
                for label in sorted(set(self.labels[ids])):
                    group_ids = ids[(self.speakers[ids] == speaker) & (self.labels[ids] == label)]
                    groups[f"{speaker}/{label}"] = self.audit_summary(group_ids)
            manifest[name] = {"ids": ids.tolist(),
                              "sha256": digest(ids, self.labels[ids], self.speakers[ids]),
                              "binned_sha256": digest(self.frames[ids]),
                              "summary": self.audit_summary(ids), "by_speaker_class": groups}
        return manifest

    def audit_summary(self, ids):
        stats = self.audit[ids]
        if not len(stats):
            return {"count": 0}
        events, late, collisions, active = (int(v) for v in stats[:, :4].sum(axis=0))
        return {"count": len(ids), "events": events, "late": late,
                "utterances_truncated": int(np.count_nonzero(stats[:, 1])),
                "collisions": collisions, "occupied": active, "silent_utterances": int(np.sum(stats[:, 0] == 0)),
                "duration_seconds_min_mean_max": [float(stats[:, 4].min()), float(stats[:, 4].mean()),
                                                  float(stats[:, 4].max())]}
