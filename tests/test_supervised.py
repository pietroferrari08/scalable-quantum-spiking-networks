import unittest

import numpy as np
import torch

from sqsn import supervised


class SupervisedTests(unittest.TestCase):
    def test_bptt_reference_equivalence_and_parameter_count(self):
        torch.set_num_threads(1)
        model = supervised.AdaptiveSNN("gradient")
        self.assertEqual(sum(v.numel() for v in model.parameters()), 3924)
        random = np.random.default_rng(302)
        frames = random.binomial(1, 0.2, size=(5, 100, 70))
        for dtype, tolerance in ((torch.float64, 1e-10), (torch.float32, 2e-6)):
            model.to(dtype)
            optim = supervised.optimizer_for(model, 0.001, 0)
            x = torch.tensor(frames, dtype=dtype)
            y = torch.arange(len(x))
            optim.zero_grad(set_to_none=True)
            derived = model(x)
            torch.nn.functional.cross_entropy(derived, y).backward()
            analytic = [p.grad.clone() for p in model.parameters()]
            optim.zero_grad(set_to_none=True)
            expected = model(x, reference=True)
            torch.nn.functional.cross_entropy(expected, y).backward()
            torch.testing.assert_close(derived, expected, rtol=0, atol=tolerance)
            for first, p in zip(analytic, model.parameters(), strict=True):
                torch.testing.assert_close(first, p.grad, rtol=0, atol=tolerance)
                self.assertGreater(torch.linalg.norm(first).item(), 0)

    def test_supervised_small_train_fit_and_reproducibility(self):
        torch.set_num_threads(1)
        x = np.zeros((32, 30, 4), np.uint8)
        y = np.arange(32) % 2
        x[np.arange(32), :, y] = 1
        x[np.arange(32), :, y + 2] = 1
        ids = np.arange(32)
        traces = []
        for _ in range(2):
            model = supervised.AdaptiveSNN("tiny", input_dim=4, width=8, classes=2)
            optimizer = supervised.optimizer_for(model, 0.025, 0)
            before = supervised.validate(model, x, y, ids)
            for index in range(25):
                supervised.epoch(model, optimizer, x, y, ids, "tiny", index)
            after = supervised.validate(model, x, y, ids)
            self.assertLess(after["loss"], 0.5 * before["loss"])
            self.assertEqual(after["accuracy"], 1)
            traces.append(after)
        self.assertEqual(*traces)
