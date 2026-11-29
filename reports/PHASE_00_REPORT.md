# Phase 00 scientific review report

**25 November 2026 · Local design complete · Scientific sign-off pending**

## Recommendation

Study whether widening a recurrent network from 16 to 64 spiking modules changes the contribution of **local coherence retained between time bins** to delayed-XOR accuracy. At each width, compare the intact circuit simulation with the same circuit after erasing the off-diagonal entries of each module's memory at bin boundaries. Both emit one classical bit per module per bin. The dephased network has an exact classical population filter that can independently verify its predictions. Measure both within-width gaps and their difference. Run a separately specified application comparison on Spiking Heidelberg Digits (SHD).

Wider networks could compensate for lost local memory through classical spike feedback or improve decoding simply by providing more features. They could also expose a small difference between local mechanisms more reliably. These alternatives motivate fixed-coordinate readouts, zero-feedback conditions, and classical spiking and continuous-state competitors. Either direction, a sufficiently precise small effect, or an inconclusive comparison would answer part of the question. The study would establish a property of this learning and measurement interface. The local density matrices remain classically simulable.

## Literature decision

| Rank | Candidate contribution | What the closest evidence already covers | What further evidence would matter |
|---:|---|---|---|
| 1 | Width dependence of a controlled local memory intervention | Chen v3 gives classically communicating stochastic modules, fixed-circuit reservoir interpretation, large hidden layers and multi-qubit variants. Palacios et al. examine coherence and temporal capacity in spin reservoirs. Hidden quantum Markov models already formalize outcome-conditioned memory. | Paired, seed-resolved width interaction at matched gates and recorded spikes, exact diagonal limit, strong alternative dynamics, feedback and feature-count diagnostics, and a test of transfer to SHD. Feasible conditionally. |
| 2 | Measurement-budget sensitivity of QLIF versus single-shot SQS | Brand and Petruccione already give a scalar population update; Chen et al. distinguish estimated populations from single-shot spikes. Finite-resource reservoir studies address backaction. | Quantify threshold errors and their recurrent propagation at comparable total measurements. Cheap to simulate but device-level claims would require measured hardware evidence. Use its resource accounting in the core. |
| 3 | Allocation of network width and local register size on speech | Chen v3 already varies register sizes on FMNIST. Nakajima et al. study spatial expansion of reservoirs. SHD has established competitive classical models. | A replicated accuracy–cost frontier with independent width and register axes, strong supervised controls, multiple implementations and speaker-aware validation. A full frontier is too costly to make the December deliverable depend on it. |

The strongest candidate changes a mechanism while holding the spike interface and learned readout family fixed. Applying a known architecture to a new dataset, demonstrating that a scalar formula reproduces its circuit, or reaching 1,024 units would each have limited independent scientific value. The source-by-source evidence, revision check, search strategy, uncertainties and publication assessment for each alternative are in the [literature review](../BIBLIOGRAPHY.md).

## Scope of the proposed core

| Required component | Planned evidence |
|---|---|
| Single-neuron and network correctness | Independently derived QLIF population, coherent instrument and diagonal-filter checks, analytical branches, delayed-feedback fixture and deliberate mutation failures |
| Memory and scaling | Delayed copy and two XOR targets. N=16,32,64 at one memory qubit, plus a fixed-width two-memory-qubit condition. N=1,2 for validation. Preserve 16 independent final pairs. |
| Classical comparisons | Recurrent LIF, adaptive stochastic LIF, nonlinear stochastic state space, continuous echo state, QLIF scalar equivalence, delay oracle and single-shot controls. Show parameter- and CPU-budget comparisons. |
| Application generalization | SHD 20-class classification at N=32 with eight fresh model pairs. Reserve training speakers for validation; report the mixed official test and each of its two unseen speakers. Include a supervised recurrent adaptive comparator and static channel counts. |
| Measurement and mechanism | Local dephasing, memory reset, disabled I/O–memory coupling, disabled classical feedback, hidden firing rates, reduced readout width, shot and reset counts and actual CPU resources |
| Optional extensions | Larger N through 1,024, broader register sweeps, MNIST ten-class classification, finite-shot/noise curves and local quantum learning. Each requires headroom and a phase release. |

The [mathematical specification](../RESEARCH_SPEC.md) defines the gates and local maps. The [protocol](../EXPERIMENT_PROTOCOL.md) defines the primary interaction, ±2 percentage point practical band, paired analysis, failure policy, training-only selection, matched comparisons and release conditions. SHD is mandatory for a completed core programme. A reviewed synthetic-only fallback would be reported explicitly as partial completion.

## Feasibility and risks

The available MacBook Air has an M2 CPU and 8 GB of unified memory, with about 42 GiB disk free at intake. A label-free batch of complex matrix products reached median rates of 35.0, 23.7 and 7.32 million products/s at sides 2, 4 and 8. It measures one cache-resident primitive. Integrated model throughput, sustained CPU load, training memory and time to fit the supervised baseline remain unmeasured.

At N=1,024, batch 32 and two local memory qubits, one persistent density array takes 8 MiB. Materializing one all-time, all-training-example spike-feature tensor at that width on SHD takes about 3.11 GiB in float32. Streaming and fixed fan-in matter as much as the local register representation. Development and final SHD C/D alone imply about 1.16 billion module updates. At a hypothetical 100,000 full updates/s this would take 3.22 hours plus fitting and I/O; at 10,000/s it takes 32.2 hours. A measured training-only pilot must decide the matrix. The [resource plan](../AI_AUTONOMY_REPORT.md) gives the full workload, storage, runtime and training-memory estimates.

| Risk or methodological weakness | Decision rule or implication |
|---|---|
| Dephasing changes effective state dimension and can change firing rates and feedback histories. | Interpret the total effect of that channel, report firing-rate and readout controls and compare to independently designed classical dynamics. It cannot identify an entanglement mechanism. |
| Small delayed-XOR effects or trajectories at floor/ceiling could make the interaction imprecise. | Publish every cell and interval. Use the practical band, analytic oracle and training-only diagnostics. An interval spanning meaningful effects in opposite directions stays inconclusive. |
| Strong conventional speech models learn their representations; a frozen reservoir may underfit. | Include the trained recurrent adaptive comparator and fit diagnostics. Restrict learning claims to the actual training regime; report benchmark shortfalls. |
| A 100-bin window, binary channel grouping and two held-out speakers constrain acoustic interpretation. | Audit training truncation and event loss, retain static and timing controls and speaker-specific results. Support only the tested preprocessing and population. |
| Classical initialization, finite readout sample size and independent width draws contribute to scaling. | Share data and within-width draws across channel arms, report raw pairs and condition inference on the frozen selection. Three widths cannot establish an asymptotic performance law. |
| Default interpreter lacks scientific dependencies. BPTT or recurrent sampling may dominate wall time. | Verify a project environment, one supervised epoch and sustained complete module throughput before scheduling. Stop or reduce scope prospectively if the costed matrix exceeds budget. |
| A narrower novelty claim may already exist under different terminology. | Repeat forward-citation and terminology searches at freeze. Reframe as replication if a direct predecessor is found. |

The proposed limits are 72 host-job hours, 3 GiB peak process-tree memory, 6 GiB additional disk and zero paid compute. Reserve Dec 8–10 for verification and writing. Cut optional breadth first. If the mandatory set still cannot fit, return to scientific review with the timing evidence. Reducing seeds after seeing test scores or omitting failed arms would invalidate the proposed analysis.

## Methodological review performed

Read the existing Quantum Neural Dynamics protocol and its Phase 00 and 02 reviews at local revision `c0217dc`. The previous reviews identified errors that superficially reasonable tests could miss, including wrong physical feedback delay and silently incomplete paired rosters. This design imports their testing principles, adds an exactly solvable stochastic filter and requires the actual final driver to pass a synthetic rehearsal. No sibling experiment, dataset, final cohort or code was used. No files in that project were changed.

## Publication feasibility

A **private scientific report by 10 December** is a credible target if Phase 01 is released promptly and measured integrated throughput fits the plan. There is no empirical basis yet for promising core completion or a submission date. A manuscript could center on an identified channel intervention, validated independently and interpreted alongside classical alternatives. A reproducible null with uncertainty narrow enough to exclude a practically relevant width interaction could be publishable even if no model excels on SHD. Broad intervals, a failed equivalence check, or an uncompetitive and unverified baseline would support a methods/feasibility report with narrower claims.

A preprint warrants consideration only after a renewed novelty review, complete matched evidence, archived reproducibility materials, independent recomputation and full human verification of derivations, citations, code, results and wording. A journal case would be stronger with an independent implementation or replication and evidence across additional circuit families or acoustic settings. Hardware advantage, energy savings and entanglement necessity have no evidentiary basis here. Obtain human approval, verify dataset/software rights, list accountable human authors and document the AI systems, affected sections and extent of assistance under the then-current venue policy. The application deadline does not determine the publication decision. [arXiv and IEEE policy sources](../BIBLIOGRAPHY.md#primary-policy-sources-for-a-future-human-submission)

## Review disposition

**Ready for human scientific review.** The ten requested Phase 00 documents cover the proposed science, execution, governance and reproducibility record. No scientific experiments, data downloads, model implementation, training or external publication took place. Only host inventory and generic array arithmetic were measured.

The reviewer should record a decision on four points before authorizing Phase 01.

1. Accept or amend the width interaction, retained local basis, fixed-reservoir scope and practical 2 pp threshold.
2. Accept or amend the 16/8 replicate rosters, SHD speaker split, one-second window, classical comparators and equal tuning allowances.
3. Approve the pilot caps and the distinction between a complete core and a synthetic-only fallback.
4. Name the human responsible for independent verification and release of held-out evaluation. A Phase 01 approval releases validation and development-data feasibility only.

Decision status is tracked in the [decision register](../AI_AUTONOMY_REPORT.md).
