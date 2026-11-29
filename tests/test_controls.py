from fractions import Fraction
from math import comb
import unittest

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal

from sqsn import diagnostics, readout, reference, reservoir, shd, tasks


class ControlTests(unittest.TestCase):
    def test_delayed_xor_lags_and_oracle(self):
        fixture = np.zeros((4, 24), dtype=np.uint8)
        fixture[:, 15] = [0, 1, 0, 1]
        fixture[:, 19] = [0, 0, 1, 1]
        for neighbor, target in ((14, 15), (16, 15), (18, 19), (20, 19)):
            fixture[:, neighbor] = 1 - fixture[:, target]
        xor = np.array([0, 1, 1, 0])
        assert_array_equal(tasks.labels(fixture)[:, 0], xor)
        assert_array_equal(tasks.labels(fixture)[:, 1], [0, 0, 1, 1])
        assert_array_equal((1 - tasks.delay_features(fixture)[:, 2]) // 2, xor)
        assert_array_equal(readout.fit(tasks.delay_features(fixture), xor, 2, 0.001).predict(
            tasks.delay_features(fixture)), xor)
        for mut, actual in ((18, 19), (20, 19), (14, 15), (16, 15)):
            other = 15 if actual == 19 else 19
            self.assertFalse(np.array_equal(fixture[:, mut] ^ fixture[:, other], xor))
        for lag in (15, 19):
            changed = fixture.copy()
            changed[:, lag] ^= 1
            assert_array_equal(tasks.labels(changed)[:, 0], 1 - xor)

    def test_count_preserving_counterfactual_and_bayes_accuracy(self):
        trials = tasks.episodes("development", "validation", "count-test", 128)
        bits = np.vstack([trials.bits, np.zeros((1, 24), dtype=np.uint8)])
        for target in tasks.TARGETS:
            originals, swaps = tasks.count_preserving_swap(bits, target)
            self.assertNotIn(len(bits) - 1, originals)
            assert_array_equal(swaps.sum(1), bits[originals].sum(1))
            assert_array_equal(tasks.labels(swaps)[:, 0], 1 - tasks.labels(bits[originals])[:, 0])
            assert_array_equal(np.count_nonzero(swaps != bits[originals], axis=1), 2)
            count_labels = tasks.count_rule(bits[originals])
            assert_array_equal(tasks.count_rule(swaps), count_labels)
            self.assertFalse(np.any((count_labels == tasks.labels(swaps)[:, 0])
                                    & (count_labels == tasks.labels(bits[originals])[:, 0])))
        all_counts = np.arange(24)[None, :] < np.arange(25)[:, None]
        assert_array_equal(np.flatnonzero(tasks.count_rule(all_counts)), np.arange(10, 15))
        analytical = sum(Fraction(comb(24, k), 2**24)
                         * max(p := Fraction(2*k*(24-k), 24*23), 1-p)
                         for k in range(25))
        self.assertEqual(tasks.count_accuracy_exact(), analytical)
        self.assertEqual(analytical, Fraction(2185977, 4194304))

    def test_ridge_ties_constants_and_no_refitting(self):
        train = np.array([[1., 2.], [2., 2.], [1., 2.], [2., 2.]])
        y = np.array([0, 1, 0, 1])
        head = readout.fit(train, y, 2, 0.001)
        assert_array_equal(head.active, [True, False])
        assert_array_equal(head.predict(train), y)
        np.testing.assert_allclose(head.decision(train), head.decision(train + (0, 7)))
        intercept_only = readout.fit(np.ones_like(train), y, 2, 0.001)
        assert_array_equal(intercept_only.predict(train), 0)
        assert_array_equal(tasks.majority_prediction(y, 2), 0)

    def test_lif_charge_reset_and_delayed_edge(self):
        state = np.zeros(1)
        for n in range(1, 9):
            observed, state, _ = reservoir.classical_step("lif", np.array([-0.25]), state, 0, None)
            self.assertFalse(observed[0])
            self.assertAlmostEqual(state[0], 0.5*(1 - reservoir.ALPHA**n))
        fired, state, _ = reservoir.classical_step("lif", np.array([4.]), state, 0, None)
        self.assertTrue(fired[0])
        assert_array_equal(state, 0)
        network = reservoir.Network(np.array([[3., 0.]]), np.array([[0., 3.], [0., 0.]]),
                                    np.zeros(2), np.zeros((2, 0)), np.zeros((2, 0)))
        _, trace = reservoir.run(np.array([[[1.], [0.], [0.]]]), network, "lif", 1,
                                 np.array([0]), g=1, r=1, trace=True)
        observations = np.concatenate([entry[1] for entry in trace])
        assert_array_equal(observations, [[1, 0], [0, 1], [0, 0]])
        current_drive = np.array([observations[0, 0] * network.recurrent[0, 1]])
        incorrect_current_bit, _, _ = reservoir.classical_step("lif", current_drive, 0, 0, None)
        self.assertNotEqual(incorrect_current_bit[0], observations[0, 1])

    def test_qlif_circuit_and_scalar(self):
        h = np.array([np.arctanh(1 / 3), -0.1, np.arctanh(0.5), 40])
        p = np.array([0.0, 0.5, 0.0, 0.9])
        result, fired = reservoir.qlif_update(h, p)
        assert_allclose(result, [0.25, np.exp(-0.25) / 2, 0.5, 1], rtol=0, atol=1e-12)
        assert_array_equal(fired, [False, False, True, True])
        memory, reference_memory = 0., 0.
        for drive in (0.20, 0.05, -0.2, 0.35, -0.4, 0.9, -0.6, 0.2):
            fired, posterior, _ = reservoir.classical_step("qlif", np.array([drive]),
                                                           np.array([memory]), 0, None)
            reference_probability = reference.qlif(drive, reference_memory)
            observed = reference_probability >= 0.5
            reference_memory = 0 if observed else reference_probability
            memory = posterior[0]
            self.assertEqual(fired[0], observed)
            self.assertAlmostEqual(reference_memory, memory, places=13)

    def test_adaptive_and_continuous_controls(self):
        injected = np.array([0.])
        observed, v, adaptation = reservoir.classical_step("adaptive", injected, 0, 0,
                                                            np.array([0.]))
        assert_array_equal(observed, True)
        assert_array_equal(v, 0.)
        assert_array_equal(adaptation, 0.25)
        observed, v, adapt = reservoir.classical_step("adaptive", injected, v, adaptation,
                                                       np.array([1.]))
        assert_array_equal(observed, False)
        assert_allclose(adapt, adaptation * np.exp(-0.125))
        outputs = {}
        for family in ("nonlinear", "echo"):
            outputs[family] = reservoir.classical_step(family, np.array([1.0]), 0, 0, np.array([0.4]))
        self.assertAlmostEqual(outputs["echo"][0][0], 0.5 * np.tanh(1))
        assert_array_equal(outputs["nonlinear"][0], True)
        assert_allclose(outputs["nonlinear"][1], outputs["echo"][1])

    def test_shd_bins_and_timing_control(self):
        times = np.array([0, 0, 0.009, 0.01, 0.01, 0.99, 1.0, 1.2])
        units = np.array([9, 9, 10, 9, 10, 699, 100, 100])
        frames, stats = shd.bin_events(times, units)
        self.assertEqual(stats, (8, 2, 1, 5, 1.2))
        np.testing.assert_array_equal(np.argwhere(frames), [[0, 0], [0, 1], [1, 0], [1, 1], [99, 69]])
        tail, _ = shd.bin_events(times[:5], units[:5])
        self.assertEqual(tail[2:].sum(), 0)
        inputs = np.stack([frames, tail])
        shuffled = shd.shuffled_frames(inputs, [5, 11])
        assert_array_equal(shuffled.sum(axis=1), inputs.sum(axis=1))
        for x, permutation in zip(inputs, shuffled, strict=True):
            self.assertEqual(sorted(map(tuple, x)), sorted(map(tuple, permutation)))
        assert_array_equal(shuffled[::-1], shd.shuffled_frames(inputs[::-1], [11, 5]))
        with self.assertRaises(ValueError):
            shd.TrainingSHD("shd_test.h5")
        with self.assertRaises(ValueError):
            shd.bin_events(np.array([0.]), np.array([700]))

    def test_trace_local_and_network_diagnostics(self):
        trial = tasks.episodes("development", "validation", "trace", 8)
        network = reservoir.make_network("xor", "fixture", "trace", 16, 2)
        options = (trial.inputs, network)
        layer = reservoir.Instrument(network.beta, network.gamma)
        for r in (0., 0.75):
            _, c = reservoir.run(*options, "C", 9, trial.ids, r=r, trace=True)
            _, d = reservoir.run(*options, "D", 9, trial.ids, r=r, trace=True)
            summary = diagnostics.paired_trace(c, d, layer)
            drive = summary["mean_abs_drive_difference_by_bin"]
            assert_array_equal(summary["spike_disagreement_by_bin"][:1], 0)
            assert_array_equal(drive[:2], 0)
            self.assertEqual(any(v > 0 for v in drive), bool(r))
            self.assertGreater(np.max(summary["mean_abs_one_step_local_p_difference_bins_1_to_23"]), 0)
