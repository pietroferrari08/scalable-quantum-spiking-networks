"""Regression fixtures for feasibility recovery and the replay optimization."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from scripts.phase03a_watchdog import discontinuity
from sqsn import extension_records, mechanistic, scaling_extension, tasks


class ExtensionTests(unittest.TestCase):
    def test_compatible_stage_recovers_and_corrupted_stage_is_rejected(self):
        with TemporaryDirectory() as subdir:
            path = Path(subdir) / "stage.npz"
            address = {"episode_range": [0, 31], "coin_key": 7, "manifest": "fixture"}
            original = b"already complete"
            first = extension_records.checkpoint(path, address, lambda f: f.write(original))
            second = extension_records.checkpoint(path, address, lambda f: self.fail("checkpoint reran"))
            self.assertEqual(first, second)
            self.assertEqual(path.read_bytes(), original)
            with self.assertRaises(ValueError):
                extension_records.checkpoint(path, {**address, "coin_key": 8}, None)
            path.write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                extension_records.checkpoint(path, address, None)

    def test_failed_writer_or_orphan_does_not_claim_completion(self):
        def interrupt(handle):
            handle.write(b"partial")
            raise InterruptedError("disposable")
        with TemporaryDirectory() as subdir:
            path = Path(subdir) / "stage.npz"
            identity = {"manifest": "fixture"}
            with self.assertRaises(InterruptedError):
                extension_records.checkpoint(path, identity, interrupt)
            self.assertEqual(list(Path(subdir).iterdir()), [])
            path.write_bytes(b"orphan")
            proof = extension_records.checkpoint(path, identity, lambda f: f.write(b"recomputed"))
            self.assertEqual(proof["sha256"], extension_records.digest(path))
            self.assertEqual(next(Path(subdir).glob("*.orphan-*")).read_bytes(), b"orphan")

    def test_clock_mismatch_and_missing_heartbeat_stop_the_series(self):
        start = {"continuous_ns": 1_000_000_000, "monotonic_ns": 3_000_000_000}
        self.assertFalse(discontinuity(start, {"continuous_ns": 6_000_000_000, "monotonic_ns": 8_000_000_000}))
        self.assertTrue(discontinuity(start, {"continuous_ns": 7_000_000_000, "monotonic_ns": 6_000_000_000}))
        self.assertTrue(discontinuity(start, {"continuous_ns": 11_000_000_000, "monotonic_ns": 13_000_000_000}))

    def test_replay_sharing_checks_actual_bits_and_ordered_episode_ids(self):
        trial = tasks.episodes("mock", "score", "key-fixture", 240)
        pair_keys = {}
        for task in mechanistic.TARGETS:
            eligible, donors, target, placebo = mechanistic.swaps(trial.bits, task)
            ids = trial.ids[eligible]
            pair_keys[task] = [scaling_extension.array_key(ids, variant) for variant in (target, placebo)]
            np.testing.assert_array_equal(target.sum(1), trial.bits[eligible].sum(1))
            np.testing.assert_array_equal(placebo.sum(1), trial.bits[eligible].sum(1))
            self.assertNotEqual(scaling_extension.array_key(ids[::-1], target[::-1]), pair_keys[task][0])
            self.assertEqual(len(ids), len(donors))
        self.assertEqual(pair_keys["xor"], pair_keys["lag4"])
        self.assertEqual(pair_keys["lag1"], pair_keys["lag2"][::-1])
        self.assertEqual(len({v for values in pair_keys.values() for v in values}), 6)

    def test_covariance_rank_and_participation_ratio(self):
        cube = np.array([[[3, 2], [5, 2]], [[2, 7], [2, 11]]])
        covariance, pr = scaling_extension.covariance(cube)
        np.testing.assert_array_equal(covariance, [[1, 0], [0, 4]])
        self.assertAlmostEqual(pr, 25/17)
        _, pr = scaling_extension.covariance(np.ones((2, 2, 2)))
        self.assertIsNone(pr)


if __name__ == "__main__":
    unittest.main()
