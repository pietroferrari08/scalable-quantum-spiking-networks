# Phase 03B mechanistic development and population scaling

**27 November 2026, Europe/Rome.** The supervisor accepted the feasibility extension at `f580d47` and approved width 128 as the initial parent. Six newly addressed joint synthetic draws assess population compensation under fixed realized histories and separately under natural width changes. The original delayed-XOR and lag-1 endpoint investigation remains a closed negative development result. [Prespecified development protocol](../MECHANISTIC_PROTOCOL.md) · [Phase 02B review](PHASE_02B_REVIEW.md) · [Phase 03A review](PHASE_03A_REVIEW.md)

**Gate result.** Completed all 204 mandatory cells through the approved width-128 parent. The primary failed the joint useful-compensation criteria. At fixed width 128, increasing the observed population from 16 to 128 widened the pooled probability-to-spike gap by **4.43 pp** (paired 95% CI 3.21–5.64). Spike accuracy rose by 6.78 pp and exact-probability accuracy by 11.20 pp. This is development evidence. The phase ends at scientific review.

## Design, controls and verification

A 24-bin episode supplies all four predefined copy labels at lags 1, 2, 4 and 8, plus the 4/8-lag XOR stress label. Each draw has 1,024 fit and 2,048 validation episodes. The nested balanced 1,024 validation subset supports precision planning at the proposed independent evaluation size. A draw is the paired statistical unit. Graph, episodes, random addresses and ordered masks are matched where appropriate. Each arm's realized feedback is natural. C and D can diverge because the dephasing treatment changes the conditional states and sampled histories.

The fixed-history intervention masks the terminal observation from a full width-128 trajectory. Nested label-free masks expose 16, 32, 64 or 128 units. Their decoded inputs include privileged preterminal Bloch XYZ and lower-dimensional Z/axis, exact terminal p, the committed spike bits and eligible terminal K-sample means. Full observations and fixed-16 views reuse their archived trajectory at width 128. The natural network intervention instead changes the graph and history. It holds fixed eight signed non-self incoming edges, 1/√8 recurrent scaling and the two-channel input normalization. A fixed-16 view additionally controls the number of observed units and compares different dynamical systems.

The coherent conditional instrument and the diagonal classical transition kernel are classical CPU simulations. Independent instrument fixtures verify C and D, including shared-uniform outcomes near a spike threshold and the diagonal posterior. The C/D contrast estimates the total effect of implementing boundary dephasing in the simulated network. Open-loop evolution disables all feedback. An external-only terminal read changes only the last drive on its existing pre-bin state. Reset at 16 removes local persistence in both modes. The independent nonlinear Bernoulli and adaptive logistic architectures test generic stochastic population behavior. Deterministic LIF checks p=s and the continuous echo comparator retains its native output. The tabulated controls include ordered-copy oracle, fit-only count and current-symbol lookups, terminal rate and XOR stress.

All decoders are fit-only standardized affine ridge heads with registered family-specific penalties and a common-penalty sensitivity. Each main score uses the original fitted head for ordinary, same-donor target and placebo inputs. Rate, projected 16-coordinate, fixed-weight, and 256/512-episode prefix checks constrain different explanations. The fixed-weight diagnostic compares complete conditional K-tuple resampling with extra draws after holding the committed first bit fixed. Only the committed bit enters the primary spike readout. Absolute scores, rank, effective df and all signed decision counts are preserved.

The paired rehearsal verified 384,000 disposable decisions and rejected all 3 invalid roster cases. Archive verification recomputed counts from 293,262,872 packed development decisions and separately reproduced 387,520 predictions from saved feature witnesses, fit transforms and decoder weights. All 40 tests passed. Eligible swaps preserve counts, current input, episode ID and earlier donor sets. Lag 4 and XOR share the same input replays. Lag 1 and lag 2 exchange replay roles when the matched inputs coincide. Pair scoring preserves the task-specific labels, roles and denominators.

## Fixed-history compensation

| Arm | p at 16 (%) | p at 128 (%) | Spikes at 16 (%) | Spikes at 128 (%) | Gap reduction (pp) |
|---|---|---|---|---|---|
| C/D pooled | 65.21 | 76.41 | 54.70 | 61.48 | -4.43 [-5.64, -3.21] |
| Coherent C | 66.42 | 79.52 | 55.48 | 63.63 | -4.95 [-6.25, -3.65] |
| Dephased D | 63.99 | 73.30 | 53.92 | 59.32 | -3.91 [-5.16, -2.65] |
| Nonlinear Bernoulli | 64.87 | 64.57 | 57.28 | 57.07 | +0.09 [-0.57, +0.74] |
| Adaptive logistic | 56.21 | 59.90 | 52.59 | 54.46 | -1.82 [-2.90, -0.73] |
| LIF | 56.87 | 62.99 | 56.87 | 62.99 | +0.00 [+0.00, +0.00] |

| Decision component | Estimate in pp with paired 95% interval | Pass |
|---|---|---|
| Starting gap is positive | +10.51 [+9.66, +11.35] | Yes |
| Gap closure >2 pp | -4.43 [-5.64, -3.21] | No |
| Spike accuracy gain >2 pp | +6.78 [+6.03, +7.52] | Yes |
| Probability accuracy gain >−2 pp | +11.20 [+10.12, +12.28] | Yes |

| Full-parent lag-1 p | Accuracy | Empirical count | Both correct | Target−placebo flips | Count wins | Pass |
|---|---|---|---|---|---|---|
| Coherent C | 99.92% | 57.12% | 99.83% | +99.69 pp | 6/6 | No |
| Dephased D | 100.00% | 57.12% | 99.97% | +99.93 pp | 6/6 | No |

Each entry averages the four copy delays and prescribed masks within draw. The C-minus-D difference of gap closure was -1.04 [-1.80, -0.28] pp. The whole-draw bootstrap interval for pooled closure was [-5.27, -3.58] pp. Student-t and bootstrap guard decisions agreed on all three primary thresholds. Signed draws, leave-one-out estimates and both interval types are archived. The interaction is descriptive and includes the change in trajectories induced by dephasing. The pooled guard applies once to the joint result. Both arms showed count-adjusted, lag-specific retrieval at the full parent, yet the near-perfect probabilities exceeded the registered 95% ceiling and therefore failed the headroom gate.

With terminal projection to 16 coordinates, the 128-minus-16 accuracy changes were C +1.01 pp for p and -0.08 pp for spikes and D +0.71 pp for p and -0.04 pp for spikes. The projection holds the head at 16 coordinates as the represented directions change with the mask. The native spike gains did not persist with the projection. The two analyses use different represented directions, so this comparison cannot isolate decoder parameter count. The common-penalty and fit-prefix curves remain secondary. LIF supplies the p=s identity. Echo is reported only on its continuous tier. Any coherent advantage claim would require comparisons against both stochastic architectures under the same observation and decoding policies.

[Fixed-history observation curves](figures/phase03b_fixed_history.svg) · [Paired gap curves](figures/phase03b_gap.svg) · [Development contrasts](PHASE_03B_RESULTS.json)

## Internal retention, emission and sampled readout

Full width-128 validation accuracies, in percent.

| Arm | Lag | XYZ | Z | External-only p | Actual p | Committed spike | K=4 | K=16 |
|---|---|---|---|---|---|---|---|---|
| C | 1 | 100.00 | 99.88 | 99.91 | 99.92 | 83.33 | 95.50 | 99.32 |
| C | 2 | 99.15 | 90.25 | 94.04 | 91.76 | 65.52 | 76.78 | 85.80 |
| C | 4 | 80.10 | 77.33 | 76.84 | 72.30 | 54.65 | 60.03 | 65.58 |
| C | 8 | 61.42 | 60.38 | 59.25 | 54.11 | 51.03 | 51.66 | 52.51 |
| D | 1 | 100.00 | 100.00 | 100.00 | 100.00 | 78.43 | 92.90 | 99.07 |
| D | 2 | 91.53 | 91.53 | 90.78 | 87.18 | 57.79 | 67.08 | 76.59 |
| D | 4 | 63.83 | 63.83 | 62.18 | 55.84 | 50.85 | 51.75 | 53.61 |
| D | 8 | 52.96 | 52.96 | 51.15 | 50.19 | 50.22 | 50.19 | 49.63 |

C p passed the basic lag-specific rule for lag2, lag4. C spikes were at the count floor for lag4, lag8. The C full-parent spike XOR stress score was 49.82% against empirical count 50.83%. D p passed the basic lag-specific rule for lag2. D spikes were at the count floor for lag2, lag4, lag8. The D full-parent spike XOR stress score was 49.71% against empirical count 50.83%.

| Width-16 arm | Feedback | Lag-1 XYZ (%) | Lag-1 p (%) | Lag-1 spike (%) |
|---|---|---|---|---|
| C | closed | 98.22 | 92.85 | 68.55 |
| C | open | 99.93 | 99.10 | 73.01 |
| D | closed | 98.86 | 94.27 | 65.46 |
| D | open | 100.00 | 100.00 | 68.83 |
| reset | closed | 50.29 | 72.36 | 55.05 |
| reset | open | 50.29 | 49.96 | 50.17 |

Each adjacent pair below has the same number of exposed terminal bits. It leaves conditional trajectories, covariance and feature count free to differ. Entries are equally weighted copy accuracies in percent.

| Arm | 16×4 | 64×1 | 16×16 | 64×4 | 32×4 | 128×1 |
|---|---|---|---|---|---|---|
| C | 59.70 | 60.54 | 63.39 | 67.27 | 63.00 | 63.63 |
| D | 57.19 | 57.50 | 60.46 | 62.69 | 59.64 | 59.32 |
| nonlinear | 58.00 | 57.37 | 58.52 | 57.84 | 57.86 | 57.07 |
| adaptive | 54.10 | 53.94 | 55.02 | 55.37 | 54.80 | 54.46 |

The K-specific heads refit at each observation budget. The archived fixed-head checks vary the coins with the entire standardized affine head held constant. Complete resampling has modeled variance V/K. Holding the actual bit fixed gives (K−1)V/K². K=1 has zero fixed-first conditional variance. The policy separates information retained in the internal state, information exposed by the terminal emission map and losses introduced by a sampled observation. Finite-fit state and p tiers can differ in dimension and decoder regularity.

[Temporal memory profiles](figures/phase03b_memory_profiles.svg) · [All accuracy curves and six draw values](PHASE_03B_CURVES.csv)

## Natural dynamics, covariance and population diversity

Within each validation background, eight addressed natural histories allow the covariance of p and spikes to be estimated after centering by that entire input. The within-input matrix rank is bounded by min(N,448). Background-block range and standard error describe sensitivity within the finite repeat sample. Block participation ratios have a smaller rank ceiling of 56, so their spread describes block stability rather than a confidence interval for the 448-rank estimate. The analysis records class-centered and marginal covariance, participation ratios, signed pair correlations, the conditional Bernoulli diagonal, the fit-standardized eigenvalue spectrum and variance in each fitted spike-score direction. The same-input shuffle selectively removes cross-unit history alignment. It is an artificial sensitivity analysis. Absolute correlation is upward biased at finite repeats and does not measure causal coupling. For independent conditional coins, covariance between different units can arise from the shared histories and inputs encoded in p.

Paired natural width-128 minus width-16 contrasts. Positive closure means the natural probability-to-spike gap shrank.

| Arm | Head | Native output gain (pp) | Exact p gain (pp) | Gap closure (pp) |
|---|---|---|---|---|
| Coherent C | full | +6.60 [+5.18, +8.02] | +8.77 [+5.68, +11.87] | -2.17 [-4.42, +0.07] |
| Coherent C | fixed16 | -1.55 [-2.85, -0.25] | -4.32 [-7.44, -1.20] | +2.77 [+0.84, +4.70] |
| Dephased D | full | +4.57 [+3.15, +6.00] | +6.24 [+4.04, +8.44] | -1.66 [-3.59, +0.26] |
| Dephased D | fixed16 | -0.83 [-1.82, +0.16] | -3.07 [-5.51, -0.64] | +2.24 [+0.61, +3.87] |
| Nonlinear Bernoulli | full | -0.39 [-0.81, +0.02] | -0.64 [-1.45, +0.17] | +0.25 [-0.56, +1.05] |
| Nonlinear Bernoulli | fixed16 | -0.18 [-0.42, +0.06] | -0.34 [-1.07, +0.39] | +0.16 [-0.64, +0.96] |
| Adaptive logistic | full | +1.69 [+0.94, +2.44] | +2.79 [+0.63, +4.94] | -1.10 [-2.72, +0.52] |
| Adaptive logistic | fixed16 | -0.18 [-1.00, +0.65] | -0.90 [-2.73, +0.94] | +0.72 [-0.69, +2.13] |
| LIF | full | +6.50 [+4.50, +8.51] | +6.50 [+4.50, +8.51] | +0.00 [+0.00, +0.00] |
| LIF | fixed16 | +0.39 [-1.44, +2.22] | +0.39 [-1.44, +2.22] | +0.00 [+0.00, +0.00] |
| Continuous echo | full | +5.99 [+4.51, +7.46] | — | — |
| Continuous echo | fixed16 | +0.10 [-1.23, +1.44] | — | — |

The natural full-head closure minus fixed-parent closure was +2.51 [+0.76, +4.25] pp for pooled C/D. This difference changes topology, trajectory distributions and readout design. It cannot isolate recurrence. Actual graphs have 8 edges per receiver at each width, with density dropping as 8/(N−1).

Within-input diversity and recurrent activity at width 128. Native echo output is continuous and its mean is on the echo scale.

| 128 arm | Native PR | p PR | Shuffled PR | Mean r | Feedback RMS | Terminal output mean | Extreme p fraction | Lag-1 SNR |
|---|---|---|---|---|---|---|---|---|
| Coherent C | 96.910 | 72.665 | 97.258 | 0.000 | 0.521 | 0.494 | 0.001 | 3.934 |
| Dephased D | 97.065 | 59.736 | 97.128 | 0.001 | 0.523 | 0.495 | 0.000 | 2.613 |
| Nonlinear Bernoulli | 70.763 | 37.456 | 70.634 | 0.000 | 0.169 | 0.490 | 0.001 | 0.719 |
| Adaptive logistic | 84.721 | 59.950 | 84.927 | -0.000 | 0.087 | 0.122 | 0.115 | 0.440 |
| LIF | — | — | — | — | 0.074 | 0.314 | 1.000 | 2.768 |
| Continuous echo | — | — | — | — | 0.527 | -0.017 | — | 18.209 |

The archive stores per-unit terminal profiles, sampled bin traces, class-conditioned score separation and variance decomposition by mask, and per-bin output and p saturation. Coherent and dephased spikes had higher within-input participation ratios than exact probabilities, with little change after the artificial shuffle. Sampling noise can inflate participation ratio without improving the temporal signal. Deterministic LIF and echo repeated exactly for the same input. Their within-input variance is zero and their Pearson correlations and participation ratios are undefined. The exports suppress roundoff-only ratios from numerical centering and retain the raw witness arrays. The output and probability matrices have different raw scales, and their within-input estimators share the same finite repeat count.

[Natural scaling curves](figures/phase03b_natural.svg) · [Population diversity curves](figures/phase03b_population.svg) · [Per-draw population statistics](PHASE_03B_POPULATION.csv)

## Computational accounting and optional width ladder

The external supervisor uses a boot-bound suspend-inclusive clock, a persisted remaining phase allocation, a single worker process group, a progress-stall guard and per-family limits. Independent benchmark campaigns use the shared allowance. Each completed cell has an atomic HDF5 witness, a JSON sidecar and hash-checked terminal status. A worker is interrupted if time, memory, disk or stale progress crosses a guard. The later width gates use synthetic dummy-fit rehearsals with complete shapes and end-to-end data paths. No measured target advantage selects widths.

| N | Scope | Cases | Worker s | M updates/s, range | Peak worker MiB | Archive MiB | Fit and parameter I/O (s) | Score (s) |
|---|---|---|---|---|---|---|---|---|
| 16 | science | 60 | 39.2 | 2.77–29.36 | 88.6 | 62.5 | 0.3 | 0.3 |
| 32 | science | 48 | 44.8 | 3.12–34.42 | 121.4 | 147.5 | 1.1 | 1.4 |
| 64 | science | 48 | 64.2 | 5.60–52.70 | 154.7 | 187.9 | 1.1 | 1.7 |
| 128 | science | 48 | 149.5 | 3.97–42.91 | 277.7 | 721.3 | 7.1 | 11.7 |
| 256 | bench | 8 | 37.8 | 6.62–73.25 | 330.8 | 100.3 | 0.6 | 0.9 |
| 512 | bench | 8 | 70.9 | 7.27–78.58 | 595.7 | 268.2 | 1.4 | 2.1 |

| Width | Eight-cell rehearsal s | Peak worker MiB | Fixture archive MiB | Six-draw forecast min | Projected project GiB | Resource screen |
|---|---|---|---|---|---|---|
| 256 | 37.8 | 330.8 | 100.3 | 8.4 | 4.32 | Resource pass |
| 512 | 70.9 | 595.7 | 268.2 | 15.0 | 6.55 | Resource decline |

The optional scientific ladder stopped before width 256 because both 128 lag-1 p arms failed the ceiling guard. The watchdog recorded a generic probability-floor label. The audited accuracies and other gate components establish a ceiling failure. The separate continuation ran dummy-label resource fixtures only. Width 512 exceeded the six-draw project disk forecast limit of 6 GiB. The ladder therefore stopped before 1,024.

The Codex usage-limit interruption happened while the third draw was underway. The watchdog ran on and the durable ledger reached the sixth draw before the supervisor disappeared. Recovery verified 177 closed cells and the completed orphan for M06 width-16 echo. Its HDF5 digest, sidecar and result matched. The prior PID was absent and the run lock was free. The watchdog restored the missing completion pointer without repeating the case, recorded that the OS exit status was unavailable and resumed the same source manifest and deadline. The original idle-sleep assertion had released. The replacement assertion existed only during active execution.

The first window used 138.952 s and closed on a suspend-inclusive clock discontinuity during preflight. Its completed numerical fixture was reused without rerunning it. It contained no scientific scores. The main supervisor reached its scientific closure after 764.233 s. The separately guarded dummy-fit continuation used 118.502 s within the original deadline. The production window ran from 2026-11-27T17:47:07+01:00 to 2026-11-27T18:02:47+01:00 and used 940.141 s inclusive. Measured QA, archive reconciliation and the deterministic-repeat export recheck totalled 63.161 s. The production charge conservatively includes the inactive interruption interval within the original continuous deadline. Combined charge was 0.317 h and left 2.347 h of the existing study allocation.

The sampled process-tree peak was 561.9 MiB. The largest worker lifetime high-water plus the largest sampled supervisor RSS gives a conservative 773.0 MiB bound. Project allocation peaked at 3.41 GiB with at least 41.09 GiB free. Completed scientific and disposable HDF5 archives occupy 1.45 GiB. The worst single scientific width and its full-shape resource stages are recorded in the per-cell table. Fit timing includes parameter writes.

Historical work, this charge and the retained 18 h audit/contingency reserves account for 20.374 h. The conservative Phase 03A forecast of 2.159 h for sixteen independent 128-based draws remains the planning guard. The independent allowance remains separate and no phase capacity moved.

[Per-cell resource timings](PHASE_03B_RESOURCES.csv) · [Watchdog events](PHASE_03B_EXECUTION.jsonl.gz) · [Archive inventory and source hashes](PHASE_03B_PROVENANCE.json)

## Proposed independent protocol and publication implications

The proposal retains width 128, the single pooled fixed-history primary with the absolute-gain and p-retention guards, all four delays, the six development runs as calibration evidence, and sixteen fresh independent graph, episode and coin draws with 1,024 fit and 1,024 scored episodes. It retains the complete matched control matrix including natural scaling through 128. Larger development widths remain exploratory. Any release needs an independent review of signal and precision, threshold agreement, an exact immutable split/graph/draw manifest and a disposable signed-analysis rehearsal. The report includes the point and conservative SD-based precision forecasts. The outcome of the six development draws does not establish an independent confirmation.

| Component | Paired SD (pp) | 95% upper SD (pp) | 16-draw half-width (pp) | Upper-sensitivity half-width (pp) |
|---|---|---|---|---|
| Gap reduction | 0.99 | 2.06 | 0.53 | 1.10 |
| Probability accuracy gain | 0.98 | 2.05 | 0.52 | 1.09 |
| Spike accuracy gain | 0.78 | 1.62 | 0.41 | 0.86 |

The conservative dispersion screen meets a 2 pp nominal half-width for all components.

The statistical precision projection does not resolve the scientific ceiling guard. The proposed independent matrix stays at 128 and remains unfrozen. The results support independent review of the negative widening finding. They do not support promotion to an independent useful-compensation test under the current gate.

The ±2 pp tolerance amounts to two correct decisions per hundred equally weighted observations. It bounds useful effect size and permits some probability decline only when absolute spike gain and the closure criterion also pass. The tolerance cannot make a long-lag floor informative. A future adequacy decision should use the observed nested dispersion, the data-quality gate and a separate assessment of any broader replication or revised scientific aim. Preserve this negative or positive development evidence regardless of a future release.

Finite-shot loss, visibility of internal memory, heterogeneous population coding and conditional single-shot models have direct precedents. The distinct contribution under review is the paired combination of observation-only scaling on preserved spiking trajectories, natural dynamics controls, explicit shot budgets and stochastic classical comparators. Exact p, reconstructed internal state and conditional repeat copies use privileged simulator access. Local register count remains one even as width grows, and classical inter-module messages carry the recurrence. The M2 costs provide no device-cost estimate or quantum-advantage evidence. Publication depends on an independently verified protocol, sufficient additional evidence, human review and scientific feedback. December 10 remains a desirable progress milestone. [Keenan and Zambrini](https://arxiv.org/abs/2608.07677v3) · [Peng](https://arxiv.org/abs/2609.29570v1) · [Cao et al.](https://arxiv.org/abs/2609.23429v1) · [Chen et al.](https://arxiv.org/abs/2506.21324v3)

### Reproduction and custody

The committed provenance record binds source files, environment, draw registrations, generator addresses, masks, pair checksums and each local HDF5 archive. The compact compressed ledger preserves every scientific result record, including unsuccessful rows. Larger deterministic synthetic arrays, fitted decoder parameters, packed decisions, covariance arrays and sampled feature witnesses stay in the ignored `.phase03b` archive. The tracked figures use the tracked CSV exports. They can be regenerated using `python scripts/phase03b_figures.py reports`. On the original locally retained archive the registered effects can be re-derived with `python scripts/phase03b_results.py .phase03b/run-02 reports --previous .phase03b/run-01`. Independent evaluation data were never generated or accessed, and the confirmatory protocol remains unfrozen.

[Compact scientific ledger](PHASE_03B_DEVELOPMENT.jsonl.gz) · [Full paired summary](PHASE_03B_RESULTS.json) · [Validation transcript](PHASE_03B_TESTS.txt)
