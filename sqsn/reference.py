"""Small complex128 oracles built from the explicit joint circuit."""

import numpy as np


def ry(angle):
    c, s = np.cos(angle / 2), np.sin(angle / 2)
    return np.array([[c, -s], [s, c]])


def joint_gate(beta, gamma):
    """Ancilla is the leading tensor axis, memory 0 the next axis."""
    count = len(beta) + 1
    size = 2**count
    gate = np.eye(2, dtype=complex)
    for angle in beta:
        gate = np.kron(gate, ry(angle))
    for memory, angle in enumerate(gamma, 1):
        swapped = np.eye(size).reshape((2,) * count + (size,))
        swapped = swapped.swapaxes(0, memory).reshape(size, size)
        gate = (np.cos(angle) * np.eye(size) - 1j * np.sin(angle) * swapped) @ gate
    return gate


def full_unitary(drive, beta, gamma):
    theta = np.pi * (1 + np.tanh(drive)) / 4
    rx = np.cos(theta) * np.eye(2) - 1j * np.sin(theta) * np.array([[0, 1], [1, 0]])
    return joint_gate(beta, gamma) @ np.kron(rx, np.eye(2**len(beta)))


def density_branches(state, drive, beta, gamma, dephase=False):
    """Project the evolved joint density matrix onto each ancilla outcome."""
    gate = full_unitary(drive, beta, gamma)
    dim = len(state)
    prepared = np.zeros_like(gate)
    prepared[:dim, :dim] = state
    joint = gate @ prepared @ gate.conj().T
    branches = np.stack([joint[:dim, :dim], joint[dim:, dim:]])
    if dephase:
        branches = np.array([np.diag(np.diag(branch)) for branch in branches])
    return branches


def population_branches(populations, drive, beta, gamma):
    """Enumerate transitions of the classical emission/transition kernel."""
    gate = full_unitary(drive, beta, gamma)
    dim = len(populations)
    mass = np.zeros((2, dim))
    for prior, weight in enumerate(populations):
        for outcome in range(2):
            for target in range(dim):
                mass[outcome, target] += weight * abs(gate[outcome * dim + target, prior])**2
    return mass


def normalized(branch):
    mass = np.trace(branch).real if branch.ndim == 2 else branch.sum()
    if mass <= 0:
        raise ValueError("conditional branch has zero probability")
    return branch / mass


PAULI = np.array([np.eye(2), [[0, 1], [1, 0]], [[0, -1j], [1j, 0]], [[1, 0], [0, -1]]])


def pauli_branches(coordinates, drive, beta, gamma):
    """Build both Pauli transfer maps by joint evolution of basis operators."""
    projected = np.stack(
        [density_branches(basis / 2, drive, beta, gamma) for basis in PAULI], axis=-1
    )
    transfer = np.einsum("kji,yijl->ykl", PAULI, projected).real
    return transfer @ coordinates


def qlif(drive, population):
    angle = 2 * np.arcsin(np.sqrt(population))
    rho = np.outer([np.cos(angle / 2), -1j * np.sin(angle / 2)],
                   [np.cos(angle / 2), 1j * np.sin(angle / 2)])
    if drive > 0:
        half = min(np.pi - angle, np.pi * np.tanh(drive)) / 2
        gate = np.array([[np.cos(half), -1j * np.sin(half)],
                         [-1j * np.sin(half), np.cos(half)]])
        rho = gate @ rho @ gate.conj().T
    else:
        survival = np.exp(-0.25)
        no_jump = np.diag([1, np.sqrt(survival)])
        jump = np.array([[0, np.sqrt(1 - survival)], [0, 0]])
        rho = no_jump @ rho @ no_jump.T + jump @ rho @ jump.T
    return rho[1, 1].real
