# Phase 01 implementation and feasibility review

**26 November 2026 · Europe/Rome.** The supervisor released this phase from `8f2b525`. This packet covers a corrected design, implementation, validation and local M2 feasibility. Delayed XOR remains the sole primary endpoint, SHD the secondary application benchmark, and the planned rosters are 16 synthetic and eight SHD pairs. Widths are 16/32/64 with a fixed-width extra register comparison. The official SHD test and fresh final synthetic cohort remain sealed. Phase 02 and the frozen evaluation each need separate human release. December 10 is a progress milestone.

## Phase 00 findings and disposition

| Review finding | Correction and Phase 01 evidence | Outstanding condition |
|---|---|---|
| 1. Novelty | Narrowed to a paired change in the free-running accuracy gap at fixed local register size, boundary dephasing and one observed bit per module-bin. Added the Dudas feature-count/dephasing comparison, beneficial pure-dephasing precedent and buffered measurement-width comparison. | Refresh forward citations before freeze and submission. [Literature gap](../BIBLIOGRAPHY.md#phase-01-novelty-boundary) |
| 2. Instrument | Implemented independently constructed joint-density and scalar transition references, Pauli transfer, optimized kets and populations, positive-branch normalization, four-bin history enumeration, two-bin joint law, two-module feedback and second-memory ordering. | Repeat equivalence on the immutable final environment. [Validated models](../RESEARCH_SPEC.md#circuit-defined-stochastic-module) |
| 3. Total effect | Corrected the identical-drive statement. Logged pilot open- and closed-loop firing, covariance, populations, coherence, disagreement, rate and restricted heads. A one-step fork holds the state before dephasing and the drive fixed for a local emission check. | Repeat prescribed diagnostic draws in Phase 02. Interpret primary accuracy as the total effect, including later feedback and readout fitting. |
| 4. XOR shortcut | Verified the exact raw-count baseline and implemented paired swaps with opposite labels, identical input counts, addressed draws and a locked head. Implemented the privileged delay-line oracle and single-lag indexing fixtures. | Continue to qualify lag-specific claims if development or locked diagnostics give weak evidence of lag retrieval. |
| 5. Pairing and precision | Mocked a full primary paired roster, arm-shared draws, example hashes, widths, denominators and complete-ID joins. Implemented t and whole-vector bootstrap intervals. Recorded a task-anchored ±2 pp follow-up and reporting tolerance. | Owner approval of the practical threshold and development precision review precede freeze. Roster changes require prospective approval. |
| 6. Width and measurement | Retained 16/32/64 and m=2 at 16. Measured projections, edge density, covariance, active features, training gaps and simulated measurement counts. First-16 head at width 64 reuses its full-graph trajectories. | Width changes topology, observation and compute simultaneously. The midpoint is descriptive. |
| 7. Competitive controls | Implemented LIF, adaptive stochastic LIF, spike-emitting nonlinear recurrence, continuous echo state, ideal QLIF, static count ridge and a trained recurrent adaptive SNN. Distinct numerical oracles verify the SQS models. Defined optimizer, fit adequacy, equal search and timing policy. | The one-config supervised pilot is below the static count baseline. A completed matched development grid and adequacy review are still needed. |
| 8. SHD preprocessing | Verified official training archive, zero-based channels and time origin, all 20 classes in both partitions, true original IDs, event fixtures, occupancy counts and whole-frame shuffle. Stored raw and partition checksums and class/speaker audits. | Held validation speakers lose events in more utterances. Review this shift before freeze. |
| 9. Compute | Integrated CPU pilot with actual training/validation data, full supervised epoch and validation, sustained measurement, margin-based row forecasts and a prospective scope fallback. | Revalidate resource admissions for the selected configurations and frozen run. The estimates depend on the measured host, software and frozen matrix. |

## Validation and interpretation

The simulator stores one local conditional state per module per realized spike history. C uses complex128 kets with identity carryover. D uses a float64 nonnegative emission/transition kernel mathematically equivalent to the circuit with boundary dephasing. Both model one sampled ancilla bit per module-bin on a classical CPU. The joint-density and scalar transition references explicitly project branches. The Pauli map verifies the coherent single-memory update by projected basis operators. Stored posteriors preserve normalization, Hermiticity and positivity at the prescribed tolerances. The reachable two-bin fixture reproduces P(01)=3/16 in C and 5/16 in D. Four-bin tiny paths sum to one under classical recurrence. Shared addressed noise preserves traces across batch boundaries, reordering and equivalent kernels for the exercised inputs.

Spiking classical models expose sampled or deterministic simulated spikes. The continuous echo model exposes continuous state and uses it for feedback. QLIF uses its ideal population as a thresholding observable, and its equality case was repaired by comparing the monotone half angle to π/4. The trained adaptive SNN uses hard spikes in the forward pass, a triangular surrogate for BPTT and 3,924 trainable scalars. The optimized CPU path uses a discrete adjoint checked against direct autograd, with the reset multiplier detached in both. The width-32 spiking reservoir head fits 660 coefficients, 83.2% fewer trainable scalars.

The independent exact count tally and conditional probability formula agree at **52.117753%** population accuracy. Counts alone give zero both-correct predictions on eligible swap pairs. The separately trained output-rate head, explicit delay-line oracle, target mutations and same-count swap probe different properties. Training or validation accuracies here describe a fixed development pilot only.

The disposable synthetic rehearsal validates all 64 primary cells and 32 midpoint cells, and selects from 288 mock search rows before scoring. It archives mock predictions before joining labels. It rejects missing and duplicate cells, bad counts, mismatched hashes or IDs and nonfinite predictions before a paired interval. A separate speech-shaped mock uses one fixed utterance set with eight independent topology/sampling pairs. The freeze-phase rehearsal must rerun on the eventual locked release with full configuration and environment manifests. No real final dataset or seed material was used here.

**24 validation tests passed.** The largest absolute specialized-versus-generic differences across exercised reservoir trajectories were 7.6e-15 in state coordinates and 8.9e-16 in emission probability, with identical sampled bits. The independent augmented least-squares mock readout agreed with the production ridge to 1.9e-12. The BPTT oracle check on 32 SHD fit records had maximum gradient residuals of 2.1e-17 in float64 and 7.5e-09 in float32. [Test log](PHASE_01_TESTS.txt) · [Mock summary](PHASE_01_MOCK_SUMMARY.json)

In the one-draw delayed-XOR diagnostic, the count rule scored 50.20% on 512 validation episodes, and the current-only fitted head scored 50.78%. The paired swap results below use the unchanged decoder and draw addresses. Both-correct rates can reflect either changed input position as well as stochastic dynamics, so interpret them alongside the copy, short parity and rate controls.

| Width | Symbol-sensitive rows | C / D XOR validation | C / D both correct on swaps | C / D delayed copy | C / D shorter XOR |
|---:|---:|---:|---:|---:|---:|
| 16 | 7 | 52.34% / 52.15% | 4.88% / 1.56% | 55.08% / 53.12% | 44.34% / 46.29% |
| 32 | 16 | 51.37% / 52.15% | 8.40% / 2.15% | 50.78% / 52.34% | 51.37% / 55.27% |
| 64 | 32 | 46.48% / 47.85% | 7.62% / 3.12% | 52.15% / 53.91% | 48.05% / 53.52% |

At width 64 the closed-loop mean absolute drive difference reached 0.121 at bin 23, with 7.4% spike disagreement on the 64-example trace. The open-loop drive difference was 0.0. The median across bins of the same-drive one-step emission probability difference was 0.061. The restricted C / D first-16 heads scored 50.78% / 50.98%. Per-bin states and firing records, covariance, theoretical shot counts and additional ablations are in the supplemental ledger. [Supplemental measurements](PHASE_01_CHECKS.jsonl.gz)

## Official training data audit

The downloaded archive passed the maintainer’s MD5 check. The manifest records the observed archive SHA-256. The reader also verifies the decompressed HDF5 SHA-256 before accessing groups. It observed IDs 0–699, seconds with minimum 0 and a maximum last spike of 1.36914 s. The 10 training speakers span 20 classes. No duplicate raw event sequences were observed. Hashed speaker holdout selected IDs 7 and 1. The manifest records fit/validation indices, class and speaker counts, event collisions, occupancy and last-spike summaries. Binned input is cached in RAM for the timed passes, using 100×70 uint8 per example. Git stores metadata, checksums and the split manifest. [Original data description and CC BY 4.0 terms](https://zenkelab.org/resources/spiking-heidelberg-datasets-shd/) · [Training manifest](PHASE_01_SHD_MANIFEST.json)

| Official training partition | Examples | Utterances with late events | Events lost | Collisions among retained events |
|---|---:|---:|---:|---:|
| Fit | 6,483 | 117 (1.80%) | 3,452 of 47,975,158 (0.0072%) | 38,826,018 |
| Speaker-held validation | 1,673 | 158 (9.44%) | 7,489 of 16,018,430 (0.0468%) | 13,205,754 |
| All official training | 8,156 | 275 (3.37%) | 10,941 of 63,993,588 (0.0171%) | 52,031,772 |

The fitting and official training fractions pass the 5% truncation review rule. The validation asymmetry is a concern for speaker-generalization interpretation. The whole-frame permutation preserves the 70 channel counts and instantaneous patterns exactly. It can move both silence and onset. The 100-bin state evolution includes the silent tail.

## M2 throughput, resource envelope and feasibility

CPU measurements used the Apple M2 MacBook Air with 8 GB unified memory, native arm64 CPython 3.13.7, pinned dependencies, one process, no data workers, batch 32 and one requested BLAS/Torch thread. The HDF5 elapsed time includes file verification, label/speaker and event loading, and binning. Each reservoir row includes input projection, causal recurrence, sampling where relevant, pooling, training/validation feature batches and four ridge fits plus scoring. Full supervised epoch times include input conversion, forward, backward, Adam and online training metrics. Validation is a separate complete pass. CPU and wall time are recorded separately where measured. Thermals, power and energy were unavailable.

The sustained mixed workload ran **605.7 s in 41 complete cycles**. Peak scientific-process RSS was **392.2 MiB** across the pilot and supplemental checks. The sustained run peaked at 300.1 MiB. Topology construction runs before the reservoir wall clock. HDF5 preparation and search/ledger overhead have separate forecast lines. Rates below use millions of module-bins per second as median / slowest complete pass.

| Synthetic family, m=1 | Width 16 | Width 32 | Width 64 |
|---|---:|---:|---:|
| C | 4.69 / 1.28 | 6.54 / 2.60 | 7.87 / 3.25 |
| D | 5.19 / 2.77 | 7.32 / 3.95 | 9.18 / 4.09 |
| lif | 36.19 / 19.87 | 61.02 / 30.41 | 87.10 / 40.02 |
| adaptive | 20.50 / 8.92 | 30.94 / 14.65 | 43.31 / 16.97 |
| nonlinear | 28.87 / 10.25 | 41.63 / 15.18 | 53.88 / 21.22 |
| echo | 42.25 / 17.01 | 64.28 / 26.00 | 84.19 / 38.88 |
| qlif | 22.79 / 8.17 | 31.02 / 19.48 | 37.49 / 18.91 |

At width 16 with two memory qubits, the slowest rates were 0.50 million/s in C and 1.22 million/s in D. For QLIF, rate estimates pool the sustained timing of the pre-correction equality path and five remeasured complete passes per width of the corrected path. The forecast uses the slower observations.

| SHD CPU path | Width | Median / slowest, million updates/s | Original / frame-shuffled validation at pilot setting |
|---|---:|---:|---:|
| C | 32 | 6.10 / 2.39 | 18.35% / 18.17% |
| D | 32 | 7.13 / 3.08 | 17.39% / 18.47% |
| adaptive | 32 | 31.09 / 15.38 | 23.73% / 23.37% |
| echo | 32 | 62.08 / 20.97 | 31.56% / 26.60% |
| count | 70 | occupancy sum | 28.45% / 28.45% |

The original SHD supervised setting used lr 0.001, decay zero and 12 epochs. A full fit epoch took 0.687 s median for 203 batches, and full validation took 0.111 s median for 53 batches. Across original, sustained and shuffled paths the maxima were 1.368 s and 1.398 s respectively. The SHD HDF5 hashes, read and bin pass took 5.28 s and whole-frame permutation took 0.20 s.

Supervised validation accuracy was 5.56% at initialization and 21.70% at epoch 12. The corresponding frame-shuffled pilot was 16.14%. Fit loss moved from 2.978 to 2.803 and was nonmonotone. Static count validation was 28.45% at λ=0.001, and 31.08% at the highest-scoring measured penalty. These fixed-setting results expose an adequacy risk. [Raw pilot timings](PHASE_01_PILOT.jsonl.gz) · [Timing controls](PHASE_01_CHECKS.jsonl.gz)

| Resource provision | 2× forecast or observed allowance | Ceiling |
|---|---:|---:|
| Phase 01 elapsed upper bound | 0.29 h | 6 h |
| Phase 02 development | 0.50 h | 18 h |
| Locked evaluation | 0.40 h | 30 h |
| Replay and audit reserve | 10.00 h | 10 h |
| Contingency reserve | 8.00 h | 8 h |
| Combined with reserves | 19.20 h | 72 h |
| Largest development family grid including diagnostics | 10.58 min | 90 min |
| Largest final seed × family × task job | 0.75 min | 90 min |
| Observed peak RSS | 392.2 MiB | 3 GiB |
| Observed local workspace data, environment and pilot files | 1.01 GiB | 6 GiB new disk |
| Observed free disk after pilot | 47.3 GiB | ≥12 GiB |

The 2× forecast for development plus locked evaluation is 0.90 h. The complete envelope includes the 10 h replay/audit reserve and 8 h contingency, plus a conservative Phase 01 elapsed bound that includes noncompute intervals. The current time forecast and observed RSS are within their caps. The observed footprint includes the 125 MiB gzip, 256 MiB HDF5 and a 0.64 GiB environment. Full planned score matrices would fit within the existing 1 GiB score-and-manifest allocation. Archive sizes outside training remain forecasts. Keep the 6 GiB new disk cap, ≥12 GiB free and a protected 48 h human review window. [Per-condition time forecast and precision scenarios](PHASE_01_FORECAST.json)

For paired SD scenarios of 2, 4 and 6 pp, the retained 16-roster produces half-widths of 1.07, 2.13 and 3.20 pp. The forecast also prices 24 and 32 draws with all required synthetic controls. Their half-width multipliers are 0.422 and 0.361 times the SD. These scenarios support a prospective review. They leave the authorized roster at 16 pairs.

Forecast rows use maximum observed fit/validation seconds per actual batch and maximum fitting time across dedicated and sustained paths, plus a 2× wall margin. Forecasts include inherited controls, 60/30 s equal-time qualification repeats, count-preserving diagnostic work, timing permutation, 144 supervised development epochs plus 48 checkpoint evaluations, up to 12 supervised epochs per final seed, I/O, audit and a contingency reserve. Published SHD test size enters the forecast only. Live enforcement of 90-minute family and job ceilings remains required after release.

If a reforecast exceeds a limit, first drop all optional widths, noise/shot sweeps, MNIST and local training. Use only equivalence-checked optimization and same-trajectory feature reuse. If the mandatory SHD matrix still exceeds a cap or its comparator fails adequacy, bring a prospective synthetic-only partial report to the owner. Preserve 16 paired synthetic draws, widths 16/32/64, register check, shortcut and feedback diagnostics and competitive controls. If that design exceeds a hard limit, deliver methods and feasibility evidence and leave the effect unestimated. The application calendar does not trigger cuts.

## Review status and publication

**Completed.** Phase 01 protocol amendments, validated model implementations, fixed-configuration development and sustained feasibility checks, SHD training provenance, and disposable paired-analysis rehearsals.

**Observed limitation.** The compact supervised SHD comparator learns under one pilot setting, with nonmonotone optimization and validation accuracy below the static count head. The single synthetic diagnostic draw gives limited evidence of useful delayed-XOR decoding. These findings call for the prescribed development-stage adequacy and precision checks. A Phase 01 performance pilot cannot resolve either scientific endpoint.

**Pending.** Scientific owner review of the practical band, supervised and temporal adequacy under the matched development grid, a development-based precision decision and independent freeze approval. A final report needs full keyed rosters, signed contrasts, validated classical baselines, the locked rerun, uncertainty and provenance. Publication additionally requires thorough human verification and appropriate external scientific feedback. A circuit-specific software effect can answer the defined intervention question. Claims about physical quantum advantage or hardware scaling would require separate evidence.

## Application status summary

I am developing a reproducible computational study of whether retaining local quantum memory between spikes changes temporal decoding as recurrent network width increases. The project now includes classical CPU simulators of both memory conditions, independent analytical and numerical validation, classical comparators and a paired evaluation workflow. The first feasibility study covers delayed XOR and the official training partition of Spiking Heidelberg Digits, with held-out speakers reserved for development validation. The final cohorts remain sealed. The next research stage is a matched development study to assess baseline adequacy and precision before confirmatory evaluation.
