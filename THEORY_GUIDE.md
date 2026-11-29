# Theory guide

This guide builds from a classical spiking reservoir to the specific single-shot quantum instrument and the test used in this project. Equations through the measurement framework are general. Circuit settings, reservoir inputs, fitted readouts and all empirical results below describe this implementation. [Architecture specification](RESEARCH_SPEC.md) · [Model implementation](sqsn/reservoir.py)

## 1. A recurrent spiking reservoir

A discrete recurrent spiking network has a state per neuron and a clocked stream of events. At bin $t$, unit $i$ receives the vector $x_t$ and the previous bin's outputs. With the matrix indices transposed relative to row-vector array multiplication, the implemented drive is

$$h_{i,t}=b_i+g\sum_a A_{ai}x_{a,t}+r\sum_j W_{ji}s_{j,t-1}.$$

Each receiver has eight distinct presynaptic neighbours at the studied widths. Each nonzero recurrent weight is $\pm1/\sqrt{8}$. The two-channel one-hot input uses two signed projection weights of magnitude $1/\sqrt 2$ for each receiver. Bias lies in $[-0.25,0.25]$. The coherent and dephased models use $g=0.5$ and $r=0.75$ in the closed condition and $r=0$ in the open control. Previous outputs start at zero. The one-bin delay makes the simulation causal. The continuous echo comparator passes a continuous activation through the recurrent graph and to its native readout. [Registered design](MECHANISTIC_PROTOCOL.md) · [Network and model code](sqsn/reservoir.py)

In a classical leaky integrate-and-fire unit, $v^*=\alpha v+(1-\alpha)(1+2h)$ with $\alpha=e^{-1/4}$. A spike occurs at $v^*\ge1$, and the update resets voltage to zero on a spike. The adaptive stochastic version uses $p=[1+\exp(-4(v^*-1-a))]^{-1}$ and $a_{t+1}=e^{-1/8}a_t+0.25s_t$. The nonlinear Bernoulli comparison uses $\ell'=0.5\ell+0.5\tanh(h+0.7\ell)$ and emits with probability $(1+\ell')/2$. Echo uses the same leaky state with continuous outputs. These are distinct baselines with different update rules and measurement interfaces. [Classical update code](sqsn/reservoir.py)

Reservoir computing freezes the recurrences and fits a readout of their responses. Responses can bear traces of past inputs even though the readout receives just one time slice. The target lag and the features supplied to the head determine what that readout can recover. Fading memory describes declining sensitivity to input history and does not guarantee retrieval at a specified lag. The liquid-state machine is a primary example. [Maass, Natschläger and Markram](https://doi.org/10.1162/089976602760407955)

## 2. From a qubit to a conditional update

A normalized qubit ket $\psi=\alpha|0\rangle+\beta|1\rangle$ represents the pure density matrix $\rho=|\psi\rangle\langle\psi|$. A general density matrix is positive semidefinite with trace one. In the computational basis, its diagonal gives measurement populations and its off-diagonal entries encode coherence relative to that basis. For one qubit, $\rho=(I+xX+yY+zZ)/2$. Complete computational-basis dephasing is

$$\mathcal D(\rho)=\sum_{j=0}^1 |j\rangle\langle j|\rho|j\rangle\langle j|.$$

It preserves the populations and sets $x=y=0$. Choice of basis matters. For example $|+\rangle=(|0\rangle+|1\rangle)/\sqrt 2$ and $I/2$ have identical computational-basis populations. Measuring in the $X$ basis distinguishes their distributions. [Quantum operations](https://doi.org/10.1016/0003-4916%2871%2990108-4)

A quantum instrument specifies both an outcome probability and the posterior state for that outcome. Apply a unitary $U$ to a memory and an ancilla in $|0\rangle$, then measure the ancilla computationally. For $y\in\{0,1\}$ define the operation on memory

$$K_y=(\langle y|_a\otimes I_m)U(|0\rangle_a\otimes I_m),\qquad F_y=K_y\rho K_y^\dagger,\qquad p_y=\operatorname{tr} F_y.$$

The postmeasurement memory for the observed $y$ is $F_y/p_y$ when the mass is positive. Unitarity gives $\sum_y K_y^\dagger K_y=I$. The outcome-conditioned update changes the state that will process the next input. This is measurement backaction. Averaging the two branches gives the memory state of an observer who discards the outcome. The network uses the committed outcome and its matching conditional memory. [Kraus](https://doi.org/10.1016/0003-4916%2871%2990108-4)

## 3. The implemented stochastic quantum neuron

Each studied circuit module starts its memory in $|0\rangle$. Each bin prepares a fresh ancillary qubit in $|0\rangle$ and uses $u=(1+\tanh h)/2$. With the ancilla first in the tensor product,

$$U(h)=(\cos\gamma\,I-i\sin\gamma\,\mathrm{SWAP})\,[R_x(\pi u)\otimes R_y(\beta)],\qquad R_k(\theta)=\exp(-i\theta\sigma_k/2).$$

The magnitudes of $\beta$ and $\gamma$ are drawn on $[\pi/8,3\pi/8]$ and $\beta$ has an independent random sign. Angles are fixed per unit within a draw. This is a model variant of stochastic quantum spiking with persistent memory. Width counts modules, and each unit retains one memory qubit in scientific runs. The local ancilla outcome becomes the causal classical bit that traverses the recurrent connections. No joint state spanning the recurrent graph is propagated. [Originating stochastic spiking model](https://arxiv.org/abs/2506.21324v3) · [Instrument code](sqsn/reservoir.py)

**Coherent arm C.** Propagate the normalized local ket on each realised history when memory retains the conditional state. With masses $\lVert K_y\psi\rVert^2$, draw $s=1$ when an addressed uniform is below $p_1$ and retain $K_s\psi/\sqrt{p_s}$. Finite-precision code normalizes branch masses by their sum. The uniform comparison uses the normalized probability and leaves exact zero-mass branches unsampled.

**Dephased arm D.** Dephase after the sampled update. The input memory is then diagonal on the next bin. With populations $q_j=\rho_{jj}$ and $T_y[k,j]=|K_y[k,j]|^2$,

$$p_y=\boldsymbol 1^\top T_yq,\qquad q'=T_yq/p_y.$$

This follows by expanding the diagonal of $K_y\operatorname{diag}(q)K_y^\dagger$. It gives the exact classical transition for this boundary-dephased model. With identical histories and addressed uniforms, it agrees with the explicit density-matrix version by induction. The coherent arm and the dephased arm can eventually generate different histories. Their closed-loop contrast includes the resulting changes to drive, sampling, memory and fitted readout. The reset control instead replaces memory with its ground state between bins while classical recurrence can persist. [Reference implementation](sqsn/reference.py) · [Independent fixtures](tests/test_instrument.py)

**Work a bin by hand.** Set $h=0$, $\beta=0$, $\gamma=\pi/4$ and $\psi=|0\rangle$ for a transparent illustrative fixture outside the sampled rotation law. Then the ancilla before the interaction is $(|0\rangle-i|1\rangle)/\sqrt2$. After partial SWAP the three nonzero joint amplitudes for $|00\rangle,|10\rangle,|01\rangle$ are $e^{-i\pi/4}/\sqrt2$, $-i/2$ and $-1/2$. Hence $p_1=1/4$. For outcome 0 the conditional populations are $2/3,1/3$ and there is coherence. Applying D leaves those two numbers and removes their phase relation. For outcome 1 memory is $|0\rangle$ in both arms. This demonstrates how the emitting bit and subsequent memory can be related.

## 4. Observations and temporal readouts

For each 24-bin episode we decode the bit at bin $23-\ell$ for $\ell=1,2,4,8$ from a terminal representation. The XOR of two past bits is a separate stress target. The primary readout either sees the actual $s_i$ or the exact $p_{1,i}$ conditioned on the full pre-terminal history. Additional heads can use privileged state coordinates, a rate, a projected feature vector or a conditional average of $K$ sampled bits. The stored heads use fit-only centering and scaling, active coordinates with standard deviation above $10^{-12}$, and ridge regression with intercept. Two fitted class scores give a decision margin, with class zero selected at the $10^{-10}$ margin tolerance. Score examples never refit the transform. The spike-trained-head sensitivity feeds exact $p$ into that same fitted rule. [Readout code](sqsn/scaling.py) · [Assumptions and head sensitivities](MECHANISTIC_PROTOCOL.md)

For a fixed conditional state and affine margin $b+w^\top s$, independent terminal draws give conditional variance $\sum_i w_i^2p_i(1-p_i)$. Averaging $K$ fresh samples divides it by $K$. Keeping the actual first bit fixed and averaging it with $K-1$ fresh samples gives a variance factor $(K-1)/K^2$. This calculation conditions on all represented states and earlier inputs and does not remove history-to-history variation. The simulator can clone a conditional history and query exact p. Physical access typically requires repeated preparations or a different observation circuit. The primary counts one committed terminal bit per observed unit. [Finite-measurement precedent](https://doi.org/10.1103/PhysRevX.13.041020) · [Measurement and memory](https://arxiv.org/abs/2205.06809)

In fixed-history scaling all 128 modules evolve and communicate across the episode. A selected ordered set of them is revealed to a head at the terminal bin. Changing this set changes feature access and the native decoder dimension. In natural-width scaling 16, 32, 64 or 128 modules participate in the dynamics. Natural full observation changes both physical model size and head feature count. The fixed-16 natural view holds the observed count at 16, retaining a graph and history change. A separate random 16-coordinate projection probes sensitivity to dimension and feature mixing. [Experimental design](MECHANISTIC_PROTOCOL.md) · [Temporal profiles](reports/figures/phase-04b-temporal.svg)

## 5. Read the signed result

For a matched draw, define $G_M=A_p(M)-A_s(M)$ in percentage points and $\Delta=G_{16}-G_{128}$. Average over four ordered width-16 masks, then four lags and two arms inside the draw. The full-width mask is used once. Equivalently $\Delta=d_s-d_p$ for the two 128-minus-16 accuracy gains. The independent unit is one joint graph, episode and coin draw. The mean across 16 draws uses the paired standard error $s_\Delta/\sqrt{16}$ and a two-sided Student interval with 15 degrees of freedom. A whole-draw bootstrap keeps the components together. Masks, neurons, episodes, arms and lags provide no extra independent replicates.

Substituting $d_s=6.30$ and $d_p=10.96$ gives $\Delta=-4.66$ pp, with paired 95% CI [−5.49, −3.83]. Both absolute scores improved and the probability score pulled further ahead. The result clears the practical widening boundary of −2 pp. Both lag-1 exact-p arms exceeded the 95% ceiling even after beating the empirical count rule on 16/16 draws. Lag-1 spike catch-up is consistent with this bounded p headroom. That favourable lag was one of four registered terms. The other lags illustrate why a single delay is an incomplete description. [Frozen protocol](reports/PHASE_04B_FROZEN_PROTOCOL.md) · [Scientific results](SCIENTIFIC_REPORT.md)

## 6. Information bottleneck as context for future work

Classical information bottleneck work describes a representation $Z$ of inputs $X$ that keeps information about a relevant target $Y$ while limiting information about $X$. One form minimizes $I(X;Z)-\lambda I(Z;Y)$ over a stochastic encoder. Here a causal input history, delayed target bit and communicated spike population suggest an analogy. Future work would need to define the conditioning, accessible signals, resource costs and how mutual information or a learnable proxy could be measured. A fixed fitted accuracy with finite examples does not establish a numerical mutual information, an optimal readout or a channel capacity. The observed widening motivates a future question about training spike accessibility while protecting memory. No proposed learning objective was tested here. [Tishby, Pereira and Bialek](https://arxiv.org/abs/physics/0004057) · [Future work](FUTURE_WORK.md)

To check your understanding, derive D's diagonal recurrence from $F_y$, verify the hand-worked probabilities sum to one, then use the released counts to reproduce $\Delta=d_s-d_p$. Finally identify which experiment keeps the history constant and which result would change if p accuracy dropped as observation size grew. [Reproduction guide](REPRODUCIBILITY.md)
