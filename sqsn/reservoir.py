"""CPU simulators for frozen reservoirs. Each bin uses only prior outputs."""

from dataclasses import dataclass
from hashlib import sha256

import numpy as np

FAMILIES = ("C", "D", "lif", "adaptive", "nonlinear", "echo", "qlif")
ALPHA = np.exp(-0.25)
ADAPT = np.exp(-0.125)


def seed(*parts):
    return int.from_bytes(sha256("/".join(map(str, ("sqsn-v1", *parts))).encode()).digest()[:8], "little")


def rng(*parts):
    return np.random.default_rng(seed(*parts))


def uniforms(key, example_ids, bins, width):
    """Counter coordinates occupy 32 (example), 16 (bin), 16 (unit) bits."""
    ids = np.asarray(example_ids)
    if (ids.ndim != 1 or ids.dtype.kind not in "iu" or np.any(ids < 0)
            or np.any(ids >= 2**32) or not 0 < bins <= 2**16 or not 0 < width <= 2**16):
        raise ValueError("uniform coordinates outside v1 schema")
    counter = ((ids.astype(np.uint64)[:, None, None] << 32)
               | (np.arange(bins, dtype=np.uint64)[None, :, None] << 16)
               | np.arange(width, dtype=np.uint64))
    counter = counter + np.uint64(key)
    # SplitMix64 finalizer. All overflow in this integer mix is intentional.
    counter = (counter ^ (counter >> 30)) * np.uint64(0xbf58476d1ce4e5b9)
    counter = (counter ^ (counter >> 27)) * np.uint64(0x94d049bb133111eb)
    return ((counter ^ (counter >> 31)) >> 11).astype(float) * 2.0**-53


@dataclass(frozen=True)
class Network:
    inputs: np.ndarray
    recurrent: np.ndarray
    bias: np.ndarray
    beta: np.ndarray
    gamma: np.ndarray

    @property
    def width(self):
        return len(self.bias)


def make_network(task, cohort, replicate, width, inputs, memories=1):
    address = (task, cohort, replicate, width)
    topology = rng(*address, "graph")
    projection = rng(*address, "projection")
    a = np.zeros((inputs, width))
    w = np.zeros((width, width))
    for unit in range(width):
        k_input = min(8, inputs)
        source = projection.choice(inputs, size=k_input, replace=False)
        a[source, unit] = projection.choice([-1, 1], size=k_input) / np.sqrt(k_input)
        k = min(8, width - 1)
        if k:
            source = topology.choice(width - 1, size=k, replace=False)
            source += source >= unit
            w[source, unit] = topology.choice([-1, 1], size=k) / np.sqrt(k)
    bias = rng(*address, "bias").uniform(-0.25, 0.25, width)
    beta, gamma = np.empty((2, width, memories))
    for memory in range(memories):
        gates = rng(*address, "gates", memory)
        beta[:, memory] = gates.uniform(np.pi / 8, 3 * np.pi / 8, width)
        beta[:, memory] *= gates.choice([-1, 1], size=width)
        gamma[:, memory] = gates.uniform(np.pi / 8, 3 * np.pi / 8, width)
    return Network(a, w, bias, beta, gamma)


class Instrument:
    """Cache drive-independent blocks. Use conditional kets or populations."""

    def __init__(self, beta, gamma):
        width, memories = beta.shape
        self.dim = dim = 2**memories
        self.memories = memories
        values = np.arange(2 * dim)
        shifts = np.arange(memories - 1, -1, -1)
        output_bits = (values[:dim, None] >> shifts) & 1
        rotations = np.empty((width, memories, 2, 2))
        c, s = np.cos(beta / 2), np.sin(beta / 2)
        rotations[..., 0, 0] = rotations[..., 1, 1] = c
        rotations[..., 1, 0], rotations[..., 0, 1] = s, -s
        memory_gate = np.ones((width, dim, dim))
        for j in range(memories):
            bits = output_bits[:, j]
            memory_gate *= rotations[:, j, bits[:, None], bits]
        full = np.zeros((width, 2 * dim, 2 * dim), dtype=complex)
        full[:, :dim, :dim] = full[:, dim:, dim:] = memory_gate
        for j, shift in enumerate(shifts):
            different = ((values >> memories) ^ (values >> shift)) & 1
            swapped = values ^ ((different << memories) | (different << shift))
            c, s = np.cos(gamma[:, j]), np.sin(gamma[:, j])
            full = c[:, None, None] * full - 1j * s[:, None, None] * full[:, swapped]
        self.from_zero = full.reshape(width, 2, dim, 2, dim)[:, :, :, 0, :].copy()
        self.from_one = -1j * full.reshape(width, 2, dim, 2, dim)[:, :, :, 1, :].copy()
        left, right = self.from_zero, self.from_one
        self.probability_kernel = (abs(left)**2, abs(right)**2, 2 * (left.conj() * right).real)
        self.cos_beta = np.cos(beta[:, 0]) if memories == 1 else None
        self.sin_beta = np.sin(beta[:, 0]) if memories == 1 else None
        self.cos_half = np.cos(beta[:, 0] / 2) if memories == 1 else None
        self.sin_half = np.sin(beta[:, 0] / 2) if memories == 1 else None
        self.cos_gamma = np.cos(gamma[:, 0]) if memories == 1 else None
        self.sin_gamma = np.sin(gamma[:, 0]) if memories == 1 else None

    def branches(self, drive, state, coherent, specialized=True):
        """Return both unnormalized branches in outcome order 0, 1."""
        angle = (np.pi / 4) * (1 + np.tanh(drive))
        c, s = np.cos(angle), np.sin(angle)
        if specialized and self.memories == 1:
            return self.one_memory(c, s, state, coherent)
        c, s = c[..., None, None, None], s[..., None, None, None]
        if coherent:
            block = c * self.from_zero + s * self.from_one
        else:
            left, right, cross = self.probability_kernel
            block = c*c*left + s*s*right + c*s*cross
        return (block @ state[..., None, :, None])[..., 0]

    def one_memory(self, c, s, state, coherent):
        """Apply the one-memory rotation and partial swap in scalar coordinates."""
        cg, sg = self.cos_gamma, self.sin_gamma
        if coherent:
            ch, sh = self.cos_half, self.sin_half
            a, b = state[..., 0], state[..., 1]
            rotated0, rotated1 = ch*a - sh*b, sh*a + ch*b
            joint01, joint10 = c*rotated1, -1j*s*rotated0
            return np.stack([
                np.stack([(cg - 1j*sg)*c*rotated0, cg*joint01 - 1j*sg*joint10], -1),
                np.stack([cg*joint10 - 1j*sg*joint01, (cg - 1j*sg)*(-1j*s)*rotated1], -1),
            ], -2)
        imbalance = state[..., 0] - state[..., 1]
        total = state.sum(axis=-1)
        zero = 0.5 * (total + self.cos_beta * imbalance)
        one = 0.5 * (total - self.cos_beta * imbalance)
        interference = cg*sg*c*s*self.sin_beta*imbalance
        cross01 = cg**2*c*c*one + sg**2*s*s*zero - interference
        cross10 = cg**2*s*s*zero + sg**2*c*c*one + interference
        return np.stack([np.stack([c*c*zero, cross01], -1),
                         np.stack([cross10, s*s*one], -1)], -2)

    def step(self, drive, state, noise, coherent, specialized=True):
        branches = self.branches(drive, state, coherent, specialized)
        masses = (np.sum(abs(branches)**2, axis=-1) if coherent else branches.sum(axis=-1))
        probability = masses[..., 1] / masses.sum(axis=-1)
        emitted = noise < probability
        index = emitted[..., None, None].astype(np.intp)
        branch = np.take_along_axis(branches, index, axis=-2)[..., 0, :]
        mass = np.take_along_axis(masses, index[..., 0], axis=-1)
        if np.any(~np.isfinite(mass) | (mass <= 0)):
            raise ArithmeticError("invalid sampled branch mass")
        return emitted, branch / (np.sqrt(mass) if coherent else mass), probability


def qlif_update(drive, population, survival=ALPHA):
    phase = np.arcsin(np.sqrt(population))
    event_phase = np.minimum(np.pi / 2, phase + np.pi / 2 * np.tanh(drive))
    relaxed = survival * population
    probability = np.where(drive > 0, np.sin(event_phase)**2, relaxed)
    # On the positive, monotone half-angle interval, compare in angle space
    # so that the analytically exact threshold still fires in float64.
    fired = np.where(drive > 0, event_phase >= np.pi / 4, relaxed >= 0.5)
    return probability, fired


def classical_step(family, h, state, adaptation, noise, retention=False, emission=False):
    alpha = np.sqrt(ALPHA) if retention else ALPHA
    probability = None
    if family in ("lif", "adaptive", "adaptive_threshold", "adaptive_noaccum"):
        candidate = alpha * state + (1 - alpha) * (1 + 2*h)
        logit = candidate - 1 - adaptation
        if family in ("adaptive", "adaptive_noaccum"):
            probability = 1 / (1 + np.exp(-4*logit))
            observed = noise < probability
        else:
            observed = logit >= 0
        if family in ("adaptive", "adaptive_threshold"):
            adaptation = ADAPT * adaptation + 0.25 * observed
        state = np.where(observed, 0.0, candidate)
    elif family in ("nonlinear", "echo"):
        mix = 0.25 if retention else 0.5
        state = (1 - mix)*state + mix*np.tanh(h + 0.7*state)
        if family == "echo":
            observed = state
        else:
            probability = (1 + state) / 2
            observed = noise < probability
    elif family == "qlif":
        population, observed = qlif_update(h, state, alpha)
        state = np.where(observed, 0.0, population)
    else:
        raise ValueError(f"unknown family {family}")
    if emission:
        if probability is None and family != "echo":
            probability = observed.astype(float)
        return observed, state, adaptation, probability
    return observed, state, adaptation


def run(inputs, network, family, noise_key, example_ids, g=1.5, r=0.75,
        pool="last", trace=False, specialized=True, instrument=None, retention=False, terminal=False,
        recurrent_product=None):
    """Return batch features and optional terminal snapshots or full traces.

    recurrent_product may implement multiplication by the same graph in another layout.
    """
    batch, bins, channels = inputs.shape
    width = network.width
    if len(example_ids) != batch or channels != network.inputs.shape[0] or not bins:
        raise ValueError("input dimensions do not match the run")
    if pool not in ("last", "mean"):
        raise ValueError(f"unknown pooling rule {pool}")
    coherent = family in ("C", "reset")
    quantum = coherent or family == "D"
    if terminal and (pool != "last" or trace):
        raise ValueError("terminal snapshots require last-bin features without full tracing")
    if quantum:
        instrument = instrument or Instrument(network.beta, network.gamma)
        state = np.zeros((batch, width, instrument.dim), dtype=complex if coherent else float)
        state[..., 0] = 1
    else:
        state = np.zeros((batch, width))
    history = np.zeros((batch, width))
    pooled = np.zeros_like(history)
    adaptation = np.zeros_like(history)
    drives = g * (inputs @ network.inputs) + network.bias
    random = uniforms(noise_key, example_ids, bins, width) if family in (
        "C", "D", "reset", "adaptive", "adaptive_noaccum", "nonlinear"
    ) else None
    audit = []
    for t in range(bins):
        incoming = history @ network.recurrent if recurrent_product is None else recurrent_product(history)
        h = drives[:, t] + r * incoming
        noise = None if random is None else random[:, t]
        if quantum:
            if terminal and t == bins - 1:
                pre_bin = state
            observed, state, probability = instrument.step(h, state, noise, coherent, specialized)
            if family == "reset":
                state.fill(0)
                state[..., 0] = 1
        else:
            if terminal and t == bins - 1:
                pre_bin = np.stack((state,adaptation),axis=-1) if family.startswith("adaptive") else state
                observed, state, adaptation, probability = classical_step(
                    family, h, state, adaptation, noise, retention, emission=True)
            elif trace:
                observed, state, adaptation, probability = classical_step(
                    family, h, state, adaptation, noise, retention, emission=True)
            else:
                observed, state, adaptation = classical_step(family,h,state,adaptation,noise,retention)
                probability = None
        history = observed.astype(float)
        if pool == "mean":
            pooled += history
        if trace:
            audit.append((h, history, state, probability))
    features = pooled / bins if pool == "mean" else history
    if terminal:
        return features, (pre_bin, probability, h)
    return (features, audit) if trace else features
