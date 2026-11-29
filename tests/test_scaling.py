import unittest

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal

from sqsn import readout, reference, reservoir, scaling, scaling_pilot, tasks


class ScalingTests(unittest.TestCase):
    def test_graph_sparse_orientation_and_independent_branch_boundary(self):
        graph=reservoir.Network(np.eye(2),np.array([[0.,-1.],[.5,0.]]),np.zeros(2),
                                np.zeros((2,1)),np.full((2,1),np.pi/4))
        assert_array_equal(scaling.sparse_product(graph)(np.array([[1.,0.],[0.,1.]])),
                           [[0.,-1.],[.5,0.]])
        instrument=reservoir.Instrument(graph.beta,graph.gamma)
        for coherent in (True,False):
            initial=np.array([1.,0.])
            reference_mass=reference.density_branches(np.diag(initial),0,graph.beta[0],
                                                       graph.gamma[0],dephase=not coherent)
            p=reference_mass[1].trace().real
            assert_allclose(p,.25,atol=1e-12,rtol=0)
            for noise,bit in ((p-1e-13,True),(p+1e-13,False)):
                results=[instrument.step(np.zeros((1,2)),np.broadcast_to(initial,(1,2,2)),
                           np.full((1,2),noise),coherent,specialized) for specialized in (True,False)]
                for spike,next_state,probability in results:
                    assert_array_equal(spike,bit)
                    assert_allclose(probability,p,atol=1e-12,rtol=0)
                    exact=reference_mass[int(bit)]/reference_mass[int(bit)].trace()
                    normalized=next_state[0,0]
                    actual=(np.outer(normalized,normalized.conj()) if coherent else np.diag(normalized))
                    assert_allclose(actual,exact,atol=1e-10,rtol=0)

    def test_normal_paths_and_classical_terminal_sampling(self):
        scaling_pilot.path_check(32)
        sample=tasks.episodes("mock","fit","scaling",64)
        net=reservoir.make_network("xor","mock","scaling",16,2)
        for model in ("adaptive","nonlinear","lif","echo"):
            obs,(pre,p,h)=reservoir.run(sample.inputs,net,model,123,sample.ids,terminal=True)
            if model=="lif":
                assert_array_equal(obs,p)
            elif model=="echo":
                self.assertIsNone(p)
            else:
                coins=reservoir.uniforms(123,sample.ids,24,16)[:,-1]
                assert_array_equal(obs,coins<p)
            self.assertEqual(pre.shape,(64,16,2) if model=="adaptive" else (64,16))

    def test_primal_and_dual_agree_with_separate_reference_heads(self):
        random=np.random.default_rng(20)
        for d in (12,32,80):
            x=random.normal(size=(32,d))
            x[:,0]=17.
            y=random.integers(2,size=(32,5))
            z=random.normal(size=(13,d))
            h,info=scaling.fit_heads(x,y,.01,rank=True)
            original=np.concatenate([readout.fit(x,y[:,k],2,.01).decision(z) for k in range(5)],axis=1)
            assert_allclose(h.decision(z),original,atol=1e-10,rtol=0)
            assert_array_equal(h.decision(z).reshape(len(z),5,2).argmax(-1),
                               original.reshape(len(z),5,2).argmax(-1))
            self.assertGreater(info["effective_df"],0)
            self.assertEqual(info["solver"],"dual" if d-1>len(x) else "primal")

    def test_nested_history_and_bernoulli_variance_fixture(self):
        masks=scaling.nested_masks(128,"fixture")
        self.assertEqual([len(masks[m]) for m in (16,32,64,128)],[4,4,4,1])
        for m in (16,32):
            for a,b in zip(masks[m],masks[2*m],strict=True):
                assert_array_equal(a,b[:m])
        ids=np.arange(16_384)
        p=np.broadcast_to(.27,(len(ids),2))
        actual=(reservoir.uniforms(619,ids,1,2)[:,0]<p).astype(float)
        means=scaling.terminal_means(p,actual,23,ids)
        assert_array_equal(means[1],actual)
        # Conditional score has independent Bernoulli coordinates and weights 2, -1.
        for k,q in means.items():
            observed=np.var((q-p)@np.array([2.,-1.]))
            expected=5*.27*.73/k
            self.assertLess(abs(observed/expected-1),.04)
        zero,_=scaling.fit_heads(actual,np.zeros((len(ids),1)),.01)
        assert_array_equal(zero.decision(actual),zero.decision(actual.copy()))
