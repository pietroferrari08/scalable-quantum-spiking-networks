# Phase 03A mechanistic scaling feasibility report

**27 November 2026 · Europe/Rome · Scientific review gate.** The supervisor accepted the independent Phase 02B review and closed the original endpoint investigation as a documented negative development result. Neither delayed XOR nor lag-1 copy was promoted. The old protocols, cohorts, archived evidence and decisions remain intact. This report concerns the separate population-scaling proposal and disposable CPU fixtures. [Independent review](PHASE_02B_REVIEW.md) · [Original protocol](../EXPERIMENT_PROTOCOL.md) · [Prospective pilot design](PHASE_03A_PILOT_DESIGN.md) · [Mechanistic protocol proposal](../MECHANISTIC_PROTOCOL.md)

**Disposition. The pilot produced partial feasibility evidence.** The complete paired natural-width timing matrix reaches **64 units**. At **128**, all six dense closed-loop end-to-end cases completed, as did sparse C. This establishes engineering feasibility for those paths on this host. The full primary parent remains **unadmitted** because its matched sparse cases, open controls, nested M/K panel and sustained timing are incomplete. Widths 256, 512 and 1,024 were outside the completed measurement sequence. The preflight suite passed **35 tests**.

## Execution interruption and cap

No Phase 03A timing process was active at recovery. The ledger parses with **46 attempts, 45 completed timing records, four seeded numerical path checks and three complete bulk-equivalence records**. Its last row opens the N=128 CSR D case. There is no matching completion, failure reason or global end-of-run record. We retained that attempt as unclosed and did not infer a numerical or memory failure. The completed cases sum to **63.03 s wall and 53.92 s CPU**, excluding untimed setup and the unclosed case. Their timestamps span much longer. File clocks show test output creation at 08:05:20, ledger creation at 08:06:14 and last write at 08:51:01. The ledger span is **44 min 47 s** and the preflight-to-last-write span is **45 min 41 s**. The reason for the discontinuity and process exit is unknown. The run therefore lacks a certified global stopwatch and 45-minute compliance on the file clock. This report charges a conservative **48 min** from preflight to rounded-up process-absence verification, independently of the 45-minute authorization. No further benchmark or performance run followed recovery. This is a conservative budget charge, not measured compute or a retroactive extension. [Raw timing ledger](PHASE_03A_TIMINGS.jsonl) · [Counts, provenance and timings](PHASE_03A_RESULTS.json)

Recovered source and prospective design hashes still match the prelaunch records. The timing ledger was preserved unchanged, and every completed row's local witness matched its original SHA-256 and byte count. The witness files use disposable synthetic data and remain in the ignored pilot directory. The fixture seeds, mathematical model definitions, layout, mode and decoder dimension are reproducible from code and the ledger. The old data archives were untouched. No new science accuracy or coherence-dependent setting selection was performed. [Preflight test log](PHASE_03A_TESTS.txt) · [Pilot source](../sqsn/scaling_pilot.py)

## Measured natural-width workloads

Apple M2 CPU, batch 32, one requested BLAS thread, 1,024 fit plus 2,048 score episodes per row. Dummy binary labels independent of the inputs were used to time five standardized affine decoders. Each row includes the 24-bin sampled or native continuous evolution, five matched target/placebo-shaped paired replays, 64 backgrounds × eight independent histories for covariance, terminal state and probability features where defined, fixed observation dimensions, and synchronized compressed I/O. There are no study scores here. Throughput counts all simulated module-bin updates and divides by time in simulation calls. Multiplication and fitting are measured separately. Dense timings use the original separate primal heads. CSR timings use the shared-factorization head and Gram-based diagnostics, and C CSR also checks the full XYZ head against the old solver. The total comparison therefore bundles layout and solver differences.

| Natural width | Family | Dense / CSR M module-bins/s | Dense / CSR recurrent multiplication (s) | Dense / CSR total (s) |
|---:|---|---:|---:|---:|
| 16 | C | 4.833 / 4.445 | 0.013 / 0.051 | 1.158 / 1.253 |
| 16 | D | 5.293 / 5.202 | 0.013 / 0.049 | 1.053 / 1.062 |
| 16 | nonlinear | 29.517 / 27.452 | 0.015 / 0.042 | 0.230 / 0.236 |
| 16 | adaptive | 20.464 / 21.286 | 0.016 / 0.042 | 0.317 / 0.294 |
| 16 | lif | 33.709 / 35.587 | 0.015 / 0.040 | 0.211 / 0.189 |
| 16 | echo | 39.869 / 19.731 | 0.015 / 0.167 | 0.148 / 0.297 |
| 32 | C | 6.116 / 6.356 | 0.016 / 0.060 | 1.846 / 1.769 |
| 32 | D | 6.105 / 7.686 | 0.018 / 0.054 | 1.841 / 1.434 |
| 32 | nonlinear | 43.099 / 41.954 | 0.018 / 0.052 | 0.334 / 0.315 |
| 32 | adaptive | 11.875 / 33.126 | 0.034 / 0.053 | 1.096 / 0.387 |
| 32 | lif | 52.622 / 53.910 | 0.019 / 0.055 | 0.300 / 0.263 |
| 32 | echo | 57.651 / 56.686 | 0.018 / 0.055 | 0.216 / 0.201 |
| 64 | C | 6.569 / 4.977 | 0.028 / 0.159 | 3.437 / 4.609 |
| 64 | D | 7.858 / 4.093 | 0.028 / 0.286 | 2.859 / 5.416 |
| 64 | nonlinear | 58.724 / 30.845 | 0.026 / 0.132 | 0.495 / 0.909 |
| 64 | adaptive | 12.668 / 34.350 | 0.084 / 0.093 | 2.848 / 0.777 |
| 64 | lif | 29.500 / 68.714 | 0.084 / 0.087 | 1.468 / 0.453 |
| 64 | echo | 30.880 / 72.495 | 0.070 / 0.081 | 1.148 / 0.317 |
| 128 | C | 7.498 / 7.948 | 0.063 / 0.203 | 6.095 / 5.617 |
| 128 | D | 9.536 / — | 0.056 / — | 4.755 / — |
| 128 | nonlinear | 65.519 / — | 0.055 / — | 0.898 / — |
| 128 | adaptive | 51.900 / — | 0.052 / — | 1.112 / — |
| 128 | lif | 111.852 / — | 0.056 / — | 0.621 / — |
| 128 | echo | 96.814 / — | 0.056 / — | 0.515 / — |

A dash means the paired backend timing is absent. Individual rows are one fixture case per configuration. These are unsustained observations. At width 128 C, exact recurrent multiplication took **0.063 s dense** versus **0.203 s CSR** on the same graph. Dense BLAS was faster for the measured recurrence kernel. This small-width result does not establish a larger-width crossover. CSR still retains the dense generator matrix in the present code, so an independent sparse-only storage saving was not measured.

| N=128 check | Dense C | CSR C | Dense D |
|---|---:|---:|---:|
| Fit all timed heads (s) | 0.052 | 0.047 | 0.040 |
| Score all timed heads (s) | 0.140 | 0.032 | 0.096 |
| Fit and score feature matrices (MiB) | 24.02 | 24.02 | 24.02 |
| Compressed observation witness (bytes) | 453,772 | 453,772 | 334,153 |

The observed high-water RSS was **104.5 MiB** for the one-process run, at width 128. The historical Phase 02 high-water of 1,135.8 MiB remains the larger programme observation. Pending work and later allocations can have higher peaks. The covariance probe did not retain study covariances or scientific outcomes.

## Storage and numerical checks

The witness packs the first 32 trajectories' binary bin histories and archives the first 64 terminal records, with one float per continuous value. It is distinct from storing the complete fit and score features or all histories. Width-128 dense C cost 453,772 compressed bytes for this sample, and its complete fit-plus-score feature arrays took 24.02 MiB. The width-128 dense echo witness cost 812,295 bytes, with continuous feedback and no native Bernoulli tier. The primary C/D operation was one simulated ancilla bit per module-bin. The D filter exactly implements the conditional diagonal channel. Nonlinear and adaptive simulate independent classical stochastic update rules with their conditional p and one committed bit per unit-bin. LIF is deterministic threshold output, so conditional p equals its bit. Echo uses continuous state for both observation and feedback.

The following sizes are layout arithmetic for 3,072 total episodes and 24 bins, absent allocator, solver and scratch overhead. The measured fixture byte counts above illustrate width-128 I/O with a small trace sample. The wider widths remain unmeasured.

| Width | One terminal float64 p tier (MiB) | One terminal float64 XYZ tier (MiB) | Packed binary full histories (MiB) | Continuous float64 full histories (MiB) |
|---:|---:|---:|---:|---:|
| 128 | 3 | 9 | 1.125 | 72 |
| 256 | 6 | 18 | 2.25 | 144 |
| 512 | 12 | 36 | 4.50 | 288 |
| 1,024 | 24 | 72 | 9.00 | 576 |

Raw dense recurrent weights cost 8N² bytes. CSR float64 values, int32 indices and int32 row offsets for k=8 use 100N+4 bytes, excluding object overhead. For the full XYZ head, d=3N. The existing primal Gram allocates 8d² bytes. At 512/1,024 C the 1,024-example fit instead admits a 1,024² dual Gram in the new solver, with rank ≤1,023. It still needs the feature matrix, trained weights, factorization and temporary workspace. These are estimates for the unrun wider shapes.

All 35 preflight tests passed, including the independent joint-density fixture near a spike threshold, causal CSR orientation, reordered/partial seeded entries, rank-limited primal/dual margins and the conditional Bernoulli variance law. Widths 16/32/64 passed bulk spike-digest equality for the five binary families. At 128 the seeded path fixture passed for all six families. The fully timed C pair also has identical bulk bit digests. The seeded path maximum residual was zero on the exercised traces. The maximum full XYZ reference/optimized decoder margin difference was **6.28×10⁻¹⁵**. Near-threshold differences could still change trajectories on other graphs or platforms. CSR and dense paths require release-specific verification. Full 128 adaptive/nonlinear/D sparse end-to-end replay equality remains unverified. No full fixed-parent observation workload was run. Code and small fixtures establish the shared-history masks and resampling identities within their fixture scope. [Tests](PHASE_03A_TESTS.txt) · [Scaling implementation](../sqsn/scaling.py)

## Resource reconciliation and return gate

| Item | Amount and status |
|---|---|
| Historical work and enclosed QA | 1.012 h, including measured old workloads and Phase 01 allowance |
| Reserves retained | 10 h replay/audit and 8 h contingency |
| Old evaluation forecast | 0.294 h, inactive because the original endpoint programme closed. Historical records remain intact. |
| Phase 03A | 0.800 h conservative wall charge. See stopwatch limitation above. |
| Current accounted work plus retained reserves | 19.812 h. With inactive original forecast still carried, 20.105 h. |
| Remaining inherited development allocation | 16.480 h of the 18 h allocation after the conservative pilot charge and prior development. |
| Proposed strategy-C development balance | 3.200 h remaining within a proposed 4 h ceiling inclusive of this pilot. No additional development release. |
| Prospective proposal ceiling | 29.012 h if later releases fund the full 4 h development and 6 h independent validation, with retained reserves and no old evaluation. This is a ceiling scenario. |
| Disk at recovery | Approximately 1.03 GiB in project working directories and 43.1 GiB free. Cap ≤6 GiB new disk and floor ≥12 GiB free retained. |

A provisional partial 2× estimate for the natural widths, six families, C/D open proxies and width-16 reset is **822 s for six development draws** and **2,193 s for 16 independent draws**, using the development fixture sizes for both estimates. It sums the slower available time per family and width, and uses closed timing as an open C/D proxy. C is the largest per-family subtotal at 358 s for six draws before the unpriced panel and overhead. This is a model for the measured natural portion only. The full parent M/K workload, actual open timings, sustained slowdown, audit-scale I/O, additional approved sensitivities and all larger widths remain unpriced. The ≤90 min family and job caps can bind independently of the 72 h global ceiling and inherited phase allocations. A complete proposal must retain a 48 h human review window. [Budget calculations](PHASE_03A_RESULTS.json)

**Scientific boundary.** Recommend 64 as the largest complete dual-layout natural timing demonstration. Keep 128 as the only proposed primary parent pending an independently released complete anchor, sustained run and full-matrix forecast. No complete scientific width matrix was admitted. The fixed-parent versus natural design, counted samples, exact controls, 6/16 replication plan, signed gap and absolute accuracy components are specified separately. A useful-compensation claim requires a directly substantial spike gain so a falling probability score cannot supply the minimum positive closure. The independent gate must see completed width-128 results and adequate precision before any full protocol decision. [Proposed study](../MECHANISTIC_PROTOCOL.md)

**Novelty and publication.** Prior work already separates internal history, readout access and finite measurements. The paired comparison of more observed modules on an unchanged sampled history against a wider natural system is the plausible contribution, with signed responses in both arms and independent classical controls. No priority or scientific effect follows from the present timing evidence. A verified methods or negative development account under the original programme remains viable on its own terms. External use requires human verification, appropriate licensing, external review and separate authorization. [Primary-source comparison](../MECHANISTIC_PROTOCOL.md#novelty-and-limitations)

**Completed.** Prospective timing design, code, 35 tests, complete 16/32/64 measurement matrices, partial 128 timing, archive checks and mechanistic protocol proposal. **Incomplete or failed gate.** Final timing closure, 45-minute file-clock verification, the sustained run, full 128 panel and any larger-width conformance. No measured numerical discrepancy triggered the stop. The full mechanistic study, freeze, final evaluation and external release remain outside Phase 03A.
