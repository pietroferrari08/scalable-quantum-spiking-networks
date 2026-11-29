"""CPU adaptive SNN with exact BPTT under the defined surrogate rule."""

import math

import numpy as np
import torch
from torch import nn
from torch.autograd import Function

from .reservoir import rng, seed

ALPHA = math.exp(-0.25)
DECAY = math.exp(-0.125)
DRIVE_GAIN = 2 * (1 - ALPHA)


class Spike(Function):
    @staticmethod
    def forward(ctx, x):
        ctx.save_for_backward(x)
        return (x >= 0).to(x.dtype)

    @staticmethod
    def backward(ctx, grad):
        (x,) = ctx.saved_tensors
        return grad * (1 - x.abs()).clamp_min(0)


def unroll_reference(projected, recurrent):
    """Torch autograd oracle for validating the custom discrete BPTT."""
    state = torch.zeros_like(projected[:, 0])
    adaptation = torch.zeros_like(state)
    spikes = torch.zeros_like(state)
    total = torch.zeros_like(state)
    for external in projected.unbind(dim=1):
        candidate = ALPHA * state + (1 - ALPHA) * (1 + 2 * (external + spikes @ recurrent))
        spikes = Spike.apply(candidate - 1 - adaptation)
        adaptation = DECAY * adaptation + 0.25 * spikes
        state = candidate * (1 - spikes.detach())
        total = total + spikes
    return total / projected.shape[1]


class PooledSpikes(Function):
    """Save spike history and surrogate slopes, then backpropagate through bins."""

    @staticmethod
    def forward(ctx, projected, recurrent):
        if projected.device.type != "cpu":
            raise ValueError("Phase 01 BPTT implementation is CPU-only")
        external = projected.detach().numpy().swapaxes(0, 1)
        weights = recurrent.detach().numpy()
        voltage = np.zeros_like(external[0])
        adaptation = np.zeros_like(voltage)
        history = np.zeros_like(voltage)
        spikes = np.empty_like(external, order="C")
        slopes = np.empty_like(spikes)
        for t, frame in enumerate(external):
            candidate = ALPHA * voltage + (1 - ALPHA) * (1 + 2 * (frame + history @ weights))
            logit = candidate - 1 - adaptation
            spikes[t] = logit >= 0
            history = spikes[t]
            slopes[t] = np.maximum(0, 1 - abs(logit))
            adaptation = DECAY * adaptation + 0.25 * history
            voltage = candidate * (1 - history)
        ctx.spikes, ctx.slopes = spikes, slopes
        ctx.save_for_backward(recurrent)
        return torch.from_numpy(spikes.mean(axis=0))

    @staticmethod
    def backward(ctx, upstream):
        (recurrent,) = ctx.saved_tensors
        weights = recurrent.detach().numpy()
        spikes, slopes = ctx.spikes, ctx.slopes
        bins, batch, width = spikes.shape
        pooled = upstream.detach().numpy() / bins
        voltage = np.zeros_like(pooled)
        adaptation = np.zeros_like(pooled)
        feedback = np.zeros_like(pooled)
        drive = np.empty_like(spikes)
        for t in range(bins - 1, -1, -1):
            logit = (pooled + feedback + 0.25 * adaptation) * slopes[t]
            candidate = voltage * (1 - spikes[t]) + logit
            drive[t] = DRIVE_GAIN * candidate
            feedback = drive[t] @ weights.T
            voltage = ALPHA * candidate
            adaptation = DECAY * adaptation - logit
        grad_weights = (spikes[:-1].reshape(-1, width).T
                        @ drive[1:].reshape((bins - 1) * batch, width))
        return torch.from_numpy(drive.swapaxes(0, 1)), torch.from_numpy(grad_weights)


class AdaptiveSNN(nn.Module):
    def __init__(self, draw, input_dim=70, width=32, classes=20,
                 recurrent_scale=1.0, cohort="phase01"):
        super().__init__()
        if width < 2:
            raise ValueError("adaptive SNN requires at least two units")
        gen = torch.Generator().manual_seed(seed("shd", cohort, draw, "initializer"))
        self.inputs = nn.Parameter(torch.empty(input_dim, width))
        self.recurrent_edges = nn.Parameter(torch.empty(width, width - 1))
        self.bias = nn.Parameter(torch.zeros(width))
        self.output = nn.Parameter(torch.empty(width, classes))
        self.intercept = nn.Parameter(torch.zeros(classes))
        self.offsets = (torch.arange(width)[:, None] != torch.arange(width)).nonzero(as_tuple=True)
        with torch.no_grad():
            for tensor, fan in ((self.inputs, input_dim), (self.recurrent_edges, width - 1),
                                (self.output, width)):
                bound = math.sqrt(3 / fan)
                tensor.uniform_(-bound, bound, generator=gen)
            self.recurrent_edges.mul_(recurrent_scale)

    def forward(self, inputs, reference=False, return_features=False):
        width = self.bias.numel()
        recurrent = self.bias.new_zeros((width, width))
        recurrent[self.offsets] = self.recurrent_edges.flatten()
        projected = inputs @ self.inputs + self.bias
        kernel = unroll_reference if reference else PooledSpikes.apply
        features = kernel(projected, recurrent)
        logits = features @ self.output + self.intercept
        return (logits, features) if return_features else logits


def optimizer_for(model, learning_rate, weight_decay):
    return torch.optim.Adam(model.parameters(), lr=learning_rate, weight_decay=weight_decay,
                            betas=(0.9, 0.999), eps=1e-8, amsgrad=False,
                            foreach=False, fused=False, decoupled_weight_decay=False)


def epoch(model, optimizer, frames, labels, ids, draw, index, batch_size=32, reference=False,
          cohort="phase01"):
    model.train()
    ids = rng("shd", cohort, draw, "epoch", index).permutation(ids)
    return pass_batches(model, frames, labels, ids, batch_size, optimizer, reference)


def validate(model, frames, labels, ids, batch_size=32, reference=False):
    model.eval()
    with torch.no_grad():
        return pass_batches(model, frames, labels, ids, batch_size, reference=reference)


def pass_batches(model, frames, labels, ids, batch_size, optimizer=None, reference=False):
    total_loss, correct, steps = 0.0, 0, 0
    for start in range(0, len(ids), batch_size):
        batch = ids[start:start + batch_size]
        x = torch.from_numpy(frames[batch].astype(np.float32))
        y = torch.from_numpy(labels[batch])
        logits = model(x, reference=reference)
        loss = nn.functional.cross_entropy(logits, y)
        if not torch.isfinite(loss):
            raise ArithmeticError("non-finite supervised loss")
        if optimizer is not None:
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
        total_loss += loss.item() * len(batch)
        correct += int((logits.argmax(1) == y).sum())
        steps += 1
    return {"loss": total_loss / len(ids), "accuracy": correct / len(ids), "batches": steps}
