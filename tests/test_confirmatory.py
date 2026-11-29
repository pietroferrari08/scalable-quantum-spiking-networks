"""Independent sample-size and authorization regressions for Phase 04A."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import phase04a_gate
from sqsn import confirmatory as con, extension_records as records, population as pop


def lag1_cell(probability, count):
    return {
        "identity":{"draw":"R01","width":128,"family":"C","mode":"closed"},
        "results":[{"kind":"native","tier":"p","m":128,"mask":0,"prefix":1024,
                    "validation":[1024,probability,0,0,0,0],
                    "swaps":{"lag1":{"full":[400,200,249,19,0,0]}}},
                   {"kind":"baseline","tier":"count","validation":[1024,count,0,0,0,0]}],
    }


class ConfirmatoryTests(unittest.TestCase):
    def test_complete_declared_rosters(self):
        self.assertEqual(len(con.DRAWS),16)
        self.assertEqual(len(set(pop.ROSTER)),34)
        self.assertEqual(sum(len(con.head_roster(*row)) for row in pop.ROSTER),2198)
        self.assertEqual(pop.TARGETS,("lag1","lag2","lag4","lag8","xor"))

    def test_14_strict_wins_and_ceiling_are_separate(self):
        signal=con.score_signal([lag1_cell(850,559)]*14+[lag1_cell(560,560)]*2)
        self.assertEqual(signal["wins"],14)
        self.assertTrue(signal["passed"])
        self.assertFalse(con.score_signal([lag1_cell(850,559)]*13+[lag1_cell(560,560)]*3)["passed"])
        saturated=con.score_signal([lag1_cell(1000,559)]*16)
        self.assertTrue(saturated["ceiling"])
        self.assertFalse(saturated["count_floor"])
        self.assertFalse(saturated["passed"])

    def test_absent_release_reads_no_protected_metadata(self):
        with TemporaryDirectory() as temporary:
            candidate=Path(temporary)/"candidate.json"
            records.write_json(candidate,{"status":"awaiting supervisor authorization"})
            with patch.object(con,"sha",side_effect=AssertionError("must refuse before any release read")):
                with self.assertRaises(PermissionError):
                    phase04a_gate.release_admission(candidate,None,Path("unopened-release.json"))

    def test_release_is_bound_to_candidate_and_has_no_data_side_effect(self):
        with TemporaryDirectory() as temporary:
            candidate=Path(temporary)/"candidate.json"
            records.write_json(candidate,{"status":"awaiting supervisor authorization"})
            authorization=Path(temporary)/"fake-fixture-only.json"
            record={"decision":"authorize independent evaluation","candidate_sha256":con.sha(candidate),
                    "independent_registration_sha256":"f"*64,"frozen_source_revision":"a"*40,
                    "controlled_access_root":"nonexistent-disposable-location","independent_custodian":"test fixture"}
            records.write_json(authorization,record)
            self.assertEqual(phase04a_gate.release_admission(candidate,con.sha(authorization),authorization),record)
            other=con.sha(authorization)
            records.write_json(candidate,{"status":"awaiting supervisor authorization","changed":True})
            with self.assertRaises(PermissionError):
                phase04a_gate.release_admission(candidate,other,authorization)
