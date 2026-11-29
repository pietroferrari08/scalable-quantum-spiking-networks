from itertools import product
import unittest

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal

from sqsn import reference, reservoir, tasks

ATOL = 1e-10


class InstrumentTests(unittest.TestCase):
    def test_completeness_and_conditional_branches(self):
        random = np.random.default_rng(9)
        for memories in range(3):
            dim = 2**memories
            for drive in (-40, -0.85, 0.0, 0.98, 40):
                beta = random.normal(size=memories)
                gamma = random.normal(size=memories)
                gate = reference.full_unitary(drive, beta, gamma)
                assert_allclose(gate.conj().T @ gate, np.eye(2*dim), atol=ATOL, rtol=0)
                instrument = reservoir.Instrument(beta[None], gamma[None])
                k = random.normal(size=dim) + 1j*random.normal(size=dim)
                k /= np.linalg.norm(k)
                state = np.outer(k, k.conj())
                h = np.array([[drive]])
                coherent = instrument.branches(h, k[None, None], True)[0, 0]
                pop = instrument.branches(h, abs(k[None, None])**2, False)[0, 0]
                expected = reference.density_branches(state, drive, beta, gamma)
                dephased = reference.density_branches(np.diag(state.diagonal()), drive, beta, gamma, True)
                assert_allclose([np.outer(v, v.conj()) for v in coherent], expected, atol=ATOL, rtol=0)
                assert_allclose(pop, dephased.diagonal(axis1=-2, axis2=-1), atol=ATOL, rtol=0)
                assert_allclose(pop, reference.population_branches(abs(k)**2, drive, beta, gamma),
                                atol=ATOL, rtol=0)
                for value in expected:
                    if value.trace().real > 1e-12:
                        posterior = reference.normalized(value)
                        assert_allclose(posterior, posterior.conj().T, atol=ATOL, rtol=0)
                        self.assertAlmostEqual(posterior.trace().real, 1)
                        self.assertGreaterEqual(np.linalg.eigvalsh(posterior).min(), -1e-12)

    def test_two_bin_joint_law_from_reset_through_runner(self):
        net = reservoir.Network(np.zeros((1, 1)), np.zeros((1, 1)), np.zeros(1),
                                np.array([[0.]]), np.array([[np.pi / 4]]))
        inputs = np.zeros((128, 2, 1))
        ids = np.arange(128, dtype=np.uint32)
        for model, second, joint in (("C", 1/4, 3/16), ("D", 5/12, 5/16)):
            _, trace = reservoir.run(inputs, net, model, 71, ids, trace=True)
            first_p, second_p = trace[0][3][:, 0], trace[1][3][:, 0]
            zero = trace[0][1][:, 0] == 0
            self.assertTrue(zero.any() and (~zero).any())
            assert_allclose(first_p, 1/4, rtol=0, atol=ATOL)
            assert_allclose(second_p[zero], second, rtol=0, atol=ATOL)
            assert_allclose((1-first_p[zero])*second_p[zero], joint, rtol=0, atol=ATOL)
            expected_state = np.array([(1-1j)/2, -0.5]) / np.sqrt(0.75)
            if model == "C":
                expected_state = np.outer(expected_state, expected_state.conj())
                reached = trace[0][2][zero, 0]
                reached = reached[..., :, None] * reached[..., None, :].conj()
            else:
                expected_state = abs(expected_state)**2
                reached = trace[0][2][zero, 0]
            assert_allclose(reached, np.broadcast_to(expected_state, reached.shape), rtol=0, atol=ATOL)

    def test_one_step_fork_pauli_and_boundary(self):
        kets = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)
        beta, gamma, h = np.array([np.pi / 2]), np.array([np.pi / 2]), 0.4
        layer = reservoir.Instrument(beta[None], gamma[None])
        h_vector = np.full((2, 1), h)
        coherent = layer.branches(h_vector, kets[:, None], True)
        dephased = layer.branches(h_vector, abs(kets[:, None])**2, False)
        assert_allclose(np.sum(abs(coherent[:, 0, 1])**2, axis=1), [1, 0], atol=ATOL, rtol=0)
        assert_allclose(dephased[:, 0, 1].sum(axis=1), [0.5, 0.5], atol=ATOL, rtol=0)
        for ket in kets:
            state = np.outer(ket, ket.conj())
            coeff = np.einsum("kji,ij->k", reference.PAULI, state).real
            branches = reference.pauli_branches(coeff, h, beta, gamma)
            tensor = reference.density_branches(state, h, beta, gamma)
            reconstructed = np.einsum("yk,kij->yij", branches, reference.PAULI) / 2
            assert_allclose(reconstructed, tensor, rtol=0, atol=ATOL)
            self.assertAlmostEqual(np.linalg.norm(coeff[1:]), 1)

    def test_zero_branch_no_memory_and_second_memory_ordering(self):
        with self.assertRaises(ValueError):
            reference.normalized(np.zeros((2, 2)))
        net = reservoir.Network(np.zeros((1, 1)), np.zeros((1, 1)), np.array([-40.]),
                                np.zeros((1, 0)), np.zeros((1, 0)))
        _, trace = reservoir.run(np.zeros((2, 2, 1)), net, "C", 0, np.arange(2), trace=True)
        assert_array_equal(trace[-1][1], 0)
        assert_array_equal(trace[-1][3], 0)
        layer = reservoir.Instrument(np.array([[np.pi, 0.]]), np.array([[0, np.pi/2]]))
        ket = np.array([1, 0, 0, 0], dtype=complex)[None, None]
        branches = layer.branches(np.array([[40.]]), ket, True)
        # Start |10> after the rotation. The second-memory swap puts ancilla |1> in that memory.
        assert_allclose(abs(branches[0, 0])**2, [[0, 0, 0, 1], [0, 0, 0, 0]], rtol=0, atol=ATOL)
        uncoupled = reservoir.Instrument(np.zeros((1, 1)), np.zeros((1, 1)))
        b = uncoupled.branches(np.full((2, 1), 0.75), np.eye(2, dtype=complex)[:, None], True)
        assert_allclose(np.sum(abs(b[0])**2, -1), np.sum(abs(b[1])**2, -1), rtol=0, atol=ATOL)

    def test_four_bin_paths_width_1_2_with_endogenous_feedback(self):
        for width, memories in product((1, 2), (0, 1, 2)):
            n = reservoir.make_network("xor", "fixture", "law", width, 2, memories)
            dim = 2**memories
            layer = reservoir.Instrument(n.beta, n.gamma)
            possible = np.array(list(product((False, True), repeat=width)))
            drives = np.array([[1, 0], [0, 1], [0, 1], [1, 0]])
            for model in ("C", "D"):
                coherent = model == "C"
                ground = np.eye(dim)[0]
                rho = np.broadcast_to(np.diag(ground), (width, dim, dim)).copy()
                active = [(np.zeros(width), rho, np.tile(ground, (1, width, 1)).astype(
                    complex if coherent else float), 1.)]
                for t, frame in enumerate(drives):
                    next_paths = []
                    for previous, density, state, joint in active:
                        # Independent scalar recurrence and independent tensor circuit.
                        h = np.array([n.bias[i] + n.inputs[np.argmax(frame), i] * 1.5
                                      + 0.75 * sum(n.recurrent[j, i] * previous[j]
                                                   for j in range(width)) for i in range(width)])
                        direct = np.array([reference.density_branches(
                            density[i], h[i], n.beta[i], n.gamma[i], dephase=not coherent)
                            for i in range(width)])
                        probabilities = direct.trace(axis1=-1, axis2=-2).real
                        for bits in possible:
                            mass = probabilities[np.arange(width), bits.astype(int)]
                            if np.any(mass <= 1e-14):
                                continue
                            sampled, updated, p1 = layer.step(h[None], state,
                                                               np.where(bits[None], 0., 1.), coherent)
                            assert_array_equal(sampled[0], bits)
                            assert_allclose(p1[0], probabilities[:, 1], rtol=0, atol=ATOL)
                            exact = direct[np.arange(width), bits.astype(int)] / mass[:, None, None]
                            compact = (updated[0, :, :, None] * updated[0, :, None, :].conj()
                                       if coherent else np.array([np.diag(row) for row in updated[0]]))
                            assert_allclose(exact, compact, rtol=0, atol=ATOL)
                            next_paths.append((bits, exact, updated, joint * mass.prod()))
                    active = next_paths
                self.assertEqual(len(active), 2**(width * 4))
                self.assertAlmostEqual(sum(row[3] for row in active), 1)

    def test_optimized_shared_draws_and_batch_boundaries(self):
        trial = tasks.episodes("development", "fit", "equivalence", 32)
        for width, memories in ((16, 1), (32, 1), (64, 1), (16, 2)):
            net = reservoir.make_network("xor", "fixture", "equivalence", width, 2, memories)
            for family in ("C", "D"):
                args = (trial.inputs, net, family, 787, trial.ids)
                primary, main = reservoir.run(*args, trace=True)
                generic, test = reservoir.run(*args, trace=True, specialized=False)
                assert_array_equal(primary, generic)
                for actual, expected in zip(main, test, strict=True):
                    assert_array_equal(actual[1], expected[1])
                    for field in (0, 2, 3):
                        assert_allclose(actual[field], expected[field], rtol=0, atol=ATOL)
                order = np.arange(31, -1, -1)
                pieces = [reservoir.run(trial.inputs[idx], net, family, 787, trial.ids[idx])
                          for idx in np.array_split(order, 5)]
                assert_array_equal(np.concatenate(pieces), primary[order])
            prefix = reservoir.make_network("xor", "fixture", "equivalence", width, 2, 1)
            assert_array_equal(prefix.beta[:, 0], net.beta[:, 0])
            assert_array_equal(prefix.gamma[:, 0], net.gamma[:, 0])

    def test_two_bin_fixture_rejects_missing_normalization_and_identity_D(self):
        from unittest.mock import patch

        original_step = reservoir.Instrument.step

        def unnormalized(instrument, drive, state, noise, coherent, specialized=True):
            spikes, _, probability = original_step(instrument, drive, state, noise, coherent, specialized)
            branches = instrument.branches(drive, state, coherent, specialized)
            selected = np.take_along_axis(branches, spikes[..., None, None].astype(int), -2)
            return spikes, selected[..., 0, :], probability

        with patch.object(reservoir.Instrument, "step", unnormalized):
            with self.assertRaises(AssertionError):
                self.test_two_bin_joint_law_from_reset_through_runner()

        original_run = reservoir.run

        def identity_carryover(inputs, network, family, *args, **kwargs):
            return original_run(inputs, network, "C" if family == "D" else family, *args, **kwargs)

        with patch.object(reservoir, "run", identity_carryover):
            with self.assertRaises(AssertionError):
                self.test_two_bin_joint_law_from_reset_through_runner()
