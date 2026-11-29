from dataclasses import asdict
from itertools import product
import unittest

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal

from sqsn import development as dev, development_audit as audit, shd, supervised, tasks


class DevelopmentTests(unittest.TestCase):
    def test_equal_blocks_and_paired_selection_completeness(self):
        self.assertEqual(len(dev.grid("core")), 16)
        self.assertEqual(len(dev.grid("screen")), 32)
        self.assertEqual(len(dev.snn_grid("core")), len(dev.snn_grid("screen")))
        rows = []
        for ix, cfg in enumerate(dev.grid("core")):
            for draw, width, arm in product(dev.DRAWS, (32,), dev.SPEECH):
                scores = ([9, 2], [7, 7])[ix != 0] if arm in ("C", "D") else [4, 4]
                rows.append({"index": ix, "draw": draw, "width": width, "family": arm,
                             "val_correct": scores[arm == "D"], "n_val": 10, "kind": "candidate",
                             "task": "shd", "block": "core", "config": asdict(cfg),
                             "fit_hash": "f", "validation_hash": "v", "network_hash": "n"})
        chosen = dev.selections(rows, "shd", "core")
        self.assertEqual(chosen["C"]["index"], 1)
        self.assertEqual(chosen["D"]["index"], 1)
        self.assertEqual(dev.selections(rows, "shd", "core", single_arm=True)["C"]["index"], 0)
        with self.assertRaises(ValueError):
            dev.selections(rows[1:], "shd", "core")
        with self.assertRaises(ValueError):
            dev.selections(rows + rows[:1], "shd", "core")
        altered = [{**rows[0], "fit_hash": "other"}, *rows[1:]]
        with self.assertRaises(ValueError):
            dev.selections(altered, "shd", "core")

    def test_synthetic_alternates_preserve_declared_timing_and_control_labels(self):
        _, trial = dev.xor_data("fixture", validation=32)
        pulse = dev.prepare_xor(trial.bits, "time_alternative")
        hold = dev.prepare_xor(trial.bits, "fine")
        assert_array_equal(pulse[:, ::2], trial.inputs)
        assert_array_equal(pulse[:, 1::2], 0)
        assert_array_equal(hold[:, ::2], hold[:, 1::2])
        network = dev.prepare_network("xor", "fixture", 16, 2, "encoding")
        assert_array_equal(network.inputs[0], -network.inputs[1])
        for operand in tasks.TARGETS:
            keep, swapped = audit.placebo_swap(trial.bits, operand + 1)
            assert_array_equal(swapped.sum(1), trial.bits[keep].sum(1))
            assert_array_equal(tasks.labels(swapped)[:, 0], trial.labels[keep, 0])
            assert_array_equal(swapped[:, operand+1], 1 - trial.bits[keep, operand+1])
        original = dev.prepare_network("xor", "fixture", 16, 2, "anchor")
        ring = dev.prepare_network("xor", "fixture", 16, 2, "ring")
        assert_array_equal(ring.recurrent.diagonal(), 0)
        assert_allclose(np.linalg.norm(ring.recurrent, axis=0), np.linalg.norm(original.recurrent, axis=0))

    def test_shd_grid_changes_occupancy_and_preserves_time_order_control_totals(self):
        time = np.array([0., .005, .009, .01, .02, 1.])
        units = np.repeat(1, len(time))
        fine, fine_stats = shd.bin_events(time, units, 200)
        coarse, coarse_stats = shd.bin_events(time, units, 50)
        counts, mult = shd.bin_events(time, units, 100, occupancy=False)
        assert_array_equal(np.flatnonzero(fine[:, 0]), [0, 1, 2, 4])
        assert_array_equal(np.flatnonzero(coarse[:, 0]), [0, 1])
        self.assertEqual((fine_stats[1], coarse_stats[1], mult[1]), (1, 1, 1))
        self.assertEqual(counts.sum(), 5)
        sample = np.sqrt(np.minimum(counts[None, ...], 10) / 10).astype(np.float32)
        assert_array_equal(sample.sum(axis=1, dtype=float), audit.shuffled(sample, [89]).sum(axis=1, dtype=float))

    def test_recurrent_initializer_scale_only_changes_feedback(self):
        torch = supervised.torch
        base = supervised.AdaptiveSNN("fixture", recurrent_scale=1, cohort=dev.ROOT)
        scaled = supervised.AdaptiveSNN("fixture", recurrent_scale=.5, cohort=dev.ROOT)
        torch.testing.assert_close(base.inputs, scaled.inputs)
        torch.testing.assert_close(base.output, scaled.output)
        torch.testing.assert_close(base.recurrent_edges * .5, scaled.recurrent_edges)
        x = torch.zeros(2, 3, 70)
        y, f = scaled(x, return_features=True)
        torch.testing.assert_close(y, scaled(x))
        self.assertEqual(tuple(f.shape), (2, 32))
