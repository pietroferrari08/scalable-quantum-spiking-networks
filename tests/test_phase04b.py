"""Production binding tests exercised on mock inputs and metadata only."""

from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

from scripts import phase04b_run as production
from sqsn import confirmatory as con, population as pop


class ProductionBoundaryTests(unittest.TestCase):
    def test_missing_authorization_stops_before_any_split(self):
        with patch.object(production,"release_admission",side_effect=PermissionError("missing release")), \
             patch.object(production,"bound_split",side_effect=AssertionError("cannot materialize")):
            with self.assertRaises(PermissionError):
                production.custody("missing")

    def test_prospective_registration_separates_graphs_and_coins(self):
        nonce="1"*32
        with patch.object(production,"bound_split",side_effect=AssertionError("freeze cannot read inputs")):
            plan=production.make_plan(nonce)
            production.verify_separation(plan)
        self.assertEqual(tuple(plan),con.DRAWS)
        self.assertEqual(len({r["widths"]["128"]["graph"] for r in plan.values()}),16)
        self.assertTrue(all(row["address"][:2]==[production.PURPOSE,nonce] for row in plan.values()))

    def test_injected_split_preserves_mock_pipeline(self):
        args=(Path("."),"R01",16,"C","closed",con.MOCK,{},64,64)
        original=con.ConfirmatoryCell(*args)
        injected=con.ConfirmatoryCell(*args,split=pop.make_split("R01",con.MOCK,64,64))
        self.assertEqual(original.graph_hash,injected.graph_hash)
        self.assertEqual(original.val.checksum,injected.val.checksum)
        self.assertEqual(original.key("validation","history"),injected.key("validation","history"))
        np.testing.assert_array_equal(original.fit_y,injected.fit_y)
        self.assertEqual(set(original.logical),set(injected.logical))

    def test_custody_mismatch_denies_access_to_registry(self):
        with patch.object(production,"admitted",return_value={}), \
             patch.object(con,"sha",return_value="different fingerprint"), \
             patch.object(production.io,"read_json",side_effect=AssertionError("do not open registry")):
            with self.assertRaisesRegex(ValueError,"custody fingerprint"):
                production.protected_registration("authorization","registered custody")
