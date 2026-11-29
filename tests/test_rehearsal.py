from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from sqsn import pairing, rehearsal


class RehearsalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.path = Path(cls.directory.name) / "rehearsal"
        cls.summary = rehearsal.rehearse(cls.path)
        cls.frozen = json.loads((cls.path / "freeze.json").read_text())
        cls.manifest = json.loads((cls.path / "manifest.json").read_text())
        cls.predictions = json.loads((cls.path / "predictions.json").read_text())
        cls.primary = [cell for cell in rehearsal.score_predictions(cls.manifest, cls.predictions)
                       if cell.width != 32]

    def test_complete_mock_and_reordered_keys(self):
        self.assertEqual(self.summary["primary_cells"], 64)
        self.assertEqual(self.summary["all_cells"], 96)
        self.assertEqual(self.summary["selection_rows"], 288)
        self.assertLess(self.summary["max_independent_readout_abs_residual"], 1e-10)
        actual = pairing.paired(self.primary[::-1], self.manifest)
        self.assertEqual(actual, self.summary["result"])
        correct = np.array(actual["accuracies_pp"])
        expected = correct @ np.array([-1, 1, 1, -1])
        np.testing.assert_allclose(expected, actual["interactions_pp"], rtol=0, atol=1e-12)

    def test_invalid_missing_or_duplicate_cell_suppresses_entire_interval(self):
        rows = self.primary
        for invalid in (rows[1:], rows + rows[:1],
                        [replace(rows[0], correct=float("nan"))] + rows[1:],
                        [replace(rows[0], total=25)] + rows[1:],
                        [replace(rows[0], graph_hash="a"*64)] + rows[1:],
                        [replace(rows[0], uniform_hash="b"*64)] + rows[1:],
                        [replace(rows[0], example_hash="c"*64)] + rows[1:],
                        [replace(rows[0], fit_hash="d"*64)] + rows[1:],
                        [replace(rows[0], replicate="unexpected")] + rows[1:]):
            with self.assertRaises(ValueError):
                pairing.paired(invalid, self.manifest)

    def test_label_changes_follow_frozen_prediction_and_no_test_data(self):
        frozen_path = self.path / "freeze.json"
        selection = frozen_path.read_bytes()
        changed = rehearsal.score_predictions(self.manifest, self.predictions, lambda y: np.roll(y, 1))
        present = rehearsal.score_predictions(self.manifest, self.predictions)
        self.assertNotEqual(present, changed)
        self.assertEqual(frozen_path.read_bytes(), selection)
        with self.assertRaises(ValueError):
            rehearsal.predict_frozen({"cohort": "final"})

    def test_degenerate_roster_and_strict_containment(self):
        constant = [replace(row, correct=row.total // 2) for row in self.primary]
        result = pairing.paired(constant, self.manifest)
        self.assertTrue(result["degenerate"])
        self.assertEqual(result["t95_pp"], [0, 0])
        self.assertEqual(result["direction"], "unresolved")
        self.assertEqual(result["practical"], "bounded")
        self.assertEqual(pairing.interpretation(-2, 2), ("unresolved", "unresolved"))
        self.assertEqual(pairing.interpretation(0.2, 1.5), ("positive", "bounded"))
        self.assertEqual(pairing.interpretation(2.01, 4), ("positive", "beyond +2"))

    def test_mock_shd_has_shared_utterance_and_eight_complete_model_pairs(self):
        from sqsn import shd_rehearsal

        manifest, rows = shd_rehearsal.rehearse(self.path / "shd")
        result = pairing.paired_shd_mock(rows[::-1], manifest)
        self.assertEqual(len(result["gaps_pp"]), 8)
        self.assertEqual(len({row.example_hash for row in rows}), 1)
        self.assertEqual(len({row.fit_hash for row in rows}), 1)
        self.assertEqual(len({row.graph_hash for row in rows}), 8)
        with self.assertRaises(ValueError):
            pairing.paired_shd_mock(rows[:-1], manifest)
        with self.assertRaises(ValueError):
            pairing.paired_shd_mock([replace(rows[0], example_hash="0"*64), *rows[1:]], manifest)
