from fractions import Fraction
from math import comb
import unittest

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal

from sqsn import mechanistic as m, reservoir, tasks


class MechanisticTests(unittest.TestCase):
    def test_lag_and_same_donor_fixture(self):
        bits = np.zeros((4, 24), dtype=np.uint8)
        bits[:, 2] = 1
        bits[1, 22] = 1
        bits[2, 21:23] = 1
        bits[:, 23] = 1
        eligible, donors, target, placebo = m.swaps(bits, "lag1")
        assert_array_equal(eligible, [0, 2, 3])
        assert_array_equal(donors, [2, 0, 2])
        for alternative in (target,placebo):
            assert_array_equal(alternative.sum(1), bits[eligible].sum(1))
            assert_array_equal(alternative[:, 23], bits[eligible, 23])
        assert_array_equal(m.outcome(target,"lag1"), 1-bits[eligible,22])
        assert_array_equal(m.outcome(placebo,"lag1"), bits[eligible,22])
        assert_array_equal(m.outcome(bits,"lag1"), m.oracle(bits,"lag1"))
        self.assertEqual(m.copy_count_accuracy(), Fraction(1,2)+Fraction(comb(24,12),2**25))
        self.assertEqual(m.copy_count(bits)[0], m.copy_count(target)[0])

    def test_balanced_nested_and_packed_labels(self):
        batch = tasks.episodes("mock","score","02B-nested",2048)
        take = m.nested_indices(batch.bits)
        strata = 2*batch.bits[:, 19]+batch.bits[:,15]
        assert_array_equal(np.bincount(strata[take]), [256]*4)
        self.assertEqual(len(set(take)),1024)
        assert_array_equal(m.unpack(m.pack(batch.bits),batch.bits.size).reshape(batch.bits.shape),batch.bits)
        with self.assertRaises(ValueError):
            m.unpack("81",1)
        for task in m.TARGETS:
            ix, _, target, placebo = m.swaps(batch.bits, task)
            assert_array_equal(m.outcome(batch.bits,task),m.oracle(batch.bits,task))
            assert_array_equal(m.outcome(target,task),1-m.outcome(batch.bits[ix],task))
            assert_array_equal(m.outcome(placebo,task),m.outcome(batch.bits[ix],task))

    def test_terminal_paths_and_basis_coordinates(self):
        episodes = tasks.episodes("mock","fit","02B-path",64)
        net = reservoir.make_network("xor","mock","02B-path",16,2)
        axis = np.ones((16,3))/np.sqrt(3)
        for family in ("C","D","reset"):
            for feedback in (0,.75):
                standard, trace = reservoir.run(episodes.inputs,net,family,81,episodes.ids,
                                                .5,feedback,trace=True)
                features,_ = m.snapshot_features(episodes.inputs,episodes.ids,net,family,81,.5,feedback,axis)
                assert_array_equal(standard,features["observed"])
                assert_allclose(trace[-1][3],features["probability"],atol=1e-12,rtol=0)
                assert_allclose(m.bloch(trace[-2][2],family!="D").reshape(64,-1),features["bloch"],
                                atol=1e-12,rtol=0)
                if feedback==0:
                    assert_allclose(features["probability"],features["fixed_probability"],
                                    atol=1e-12,rtol=0)
        assert_allclose(m.bloch(np.array([[1,1j]])/np.sqrt(2),True),[[0,1,0]],atol=1e-12,rtol=0)
        assert_allclose(m.bloch(np.array([[.2,.8]]),False),[[0,0,-.6]],atol=1e-12,rtol=0)
