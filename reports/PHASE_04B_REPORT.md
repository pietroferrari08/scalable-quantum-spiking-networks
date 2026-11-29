# Phase 04B independent confirmatory evaluation

**28 November 2026, Europe/Rome.** Completed 16 fresh matched draws and all 544 frozen scientific cells. All scientific conclusions below await independent scientific review. [Frozen protocol](PHASE_04B_FROZEN_PROTOCOL.md) · [Phase 03B development report](PHASE_03B_REPORT.md)

**The independent study replicated the development pattern.** More observed modules improved spike decoding and widened the probability-to-spike gap. The fixed-history pooled contrast met the registered practical-widening rule. The original useful-compensation criteria failed.

## Production freeze and independence

The supervisor explicitly authorized this evaluation. Commit `49f7c57efa6dbd4604f9933f5b87d4a8181b37f5` fixed the production implementation, configuration and analysis before the custodian materialized independent episodes. A prospective fresh namespace fixed seeds, graph and mask addresses and partition-specific coin streams. Custody then bound all realized split and replay hashes before worker access. All 32 split hashes were distinct and disjoint from the development and disposable cohorts. All 64 draw-width graphs and the registered coin seeds passed separation checks. Each draw used 1,024 fit and 1,024 independent score episodes. Fitting and data transformations used fit episodes only. The custodian was a gated local software process. The human supervisor authorized its use. No external custodian or evaluator participated. Development results below are contextual and do not enter the primary estimate. [Freeze](PHASE_04B_FREEZE.json) · [Supervisor record](PHASE_04B_AUTHORIZATION.json) · [Custody](PHASE_04B_CUSTODY.json) · [Independent roster](PHASE_04B_REGISTRY.json)

## Confirmatory primary

All entries are means across matched joint draws. Accuracies are percentages and gains and signed changes are percentage points. Brackets contain paired 95% Student-t intervals. Positive Δ denotes gap narrowing. The signed primary weights the two arms and four lags equally within draw and uses four ordered M=16 masks and the one complete M=128 mask.

| Quantity | Independent, n=16 | Development, n=6 |
|---|---|---|
| Spike accuracy at 16 | 54.91 [54.41, 55.42] | 54.70 [53.90, 55.50] |
| Spike accuracy at 128 | 61.21 [60.41, 62.01] | 61.48 [60.22, 62.73] |
| Exact-p accuracy at 16 | 65.60 [64.79, 66.42] | 65.21 [64.14, 66.27] |
| Exact-p accuracy at 128 | 76.56 [76.08, 77.05] | 76.41 [75.28, 77.55] |
| Spike gain dₛ | +6.30 [+5.86, +6.74] | +6.78 [+6.03, +7.52] |
| Exact-p gain dₚ | +10.96 [+10.33, +11.59] | +11.20 [+10.12, +12.28] |
| Gap at 16 | +10.69 [+10.22, +11.16] | +10.51 [+9.66, +11.35] |
| Gap at 128 | +15.35 [+14.62, +16.08] | +14.93 [+13.30, +16.57] |
| Signed closure Δ | -4.66 [-5.49, -3.83] | -4.43 [-5.64, -3.21] |

The independent whole-draw bootstrap interval for Δ was [-5.37, -3.88] pp. The prespecified paired t classification was **practical widening**, and the bootstrap classification was **practical widening**. The raw signs were 16 negative, 0 zero and 0 positive. Leave-one-draw-out estimates ranged from -4.91 to -4.47 pp. [Primary and delay figure](figures/phase04b_primary.svg) · [Signed estimates and resampling](PHASE_04B_STATISTICS.json)

## Compensation and lag-1 guards

| Registered criterion | Observed lower bound or status | Pass |
|---|---|---|
| L(Δ) > +2 pp | -5.49 pp | No |
| L(dₛ) > +2 pp | +5.86 pp | Yes |
| L(dₚ) > −2 pp | +10.33 pp | Yes |
| Lag-1 exact-p adequacy in both arms | See arm table | No |
| Additional established-deficit bound L(G16) > 0 | +10.22 pp | Yes |

| Arm | Lag-1 exact p | Empirical count | Both correct | Flip excess | Strict wins | Ceiling | Adequacy |
|---|---|---|---|---|---|---|---|
| C | 99.84% | 58.00% | 99.72% | +99.44 pp | 16/16 | Yes | Fail |
| D | 99.97% | 58.00% | 99.91% | +99.85 pp | 16/16 | Yes | Fail |

The fitted-count, analytic-count, correct-pair and flip-excess checks are reported separately in the machine record. The ceiling criterion constrains the positive compensation claim even when order-sensitive retrieval is demonstrable. The 14-of-16 requirement counts strict per-draw wins over the fitted count rule, with the same eligible pairs for target and placebo. All delays stayed in the primary.

## Delay and coherence comparisons

These prespecified secondary contrasts have pointwise paired intervals. The registered practical boundary applies to the pooled primary.

| Lag | Pooled spike gain | Pooled p gain | Pooled Δ | C Δ | D Δ | C−D Δ |
|---|---|---|---|---|---|---|
| 1 | +16.75 [+15.68, +17.82] | +12.28 [+10.09, +14.46] | +4.47 [+2.22, +6.73] | +4.85 [+2.41, +7.30] | +4.10 [+1.93, +6.27] | +0.75 [-0.23, +1.73] |
| 2 | +7.77 [+6.95, +8.59] | +21.63 [+20.65, +22.62] | -13.87 [-14.99, -12.75] | -11.81 [-12.95, -10.67] | -15.92 [-17.29, -14.55] | +4.11 [+2.96, +5.26] |
| 4 | +0.90 [+0.24, +1.57] | +8.49 [+7.53, +9.46] | -7.59 [-8.62, -6.57] | -11.31 [-12.75, -9.88] | -3.87 [-4.93, -2.82] | -7.44 [-8.91, -5.98] |
| 8 | -0.22 [-0.76, +0.32] | +1.43 [+0.78, +2.08] | -1.65 [-2.48, -0.81] | -2.67 [-3.71, -1.63] | -0.63 [-1.81, +0.55] | -2.04 [-3.50, -0.57] |

The gap narrowed at lag 1 and widened at lags 2, 4 and 8. The lag-1 narrowing coincided with exact-p ceiling in both arms. The sign and size pattern supports a delay-dependent interpretation within this task and readout. These decompositions use pointwise intervals. [Absolute temporal profiles](figures/phase-04b-temporal.svg)

Pooled C−D closure was -1.15 [-1.67, -0.64] pp. Coherent networks showed modestly greater pooled widening. The pooled interval lies inside ±2 pp, used here as scale context. The lag-2 and lag-4 contrasts are larger and point in opposite directions. The effect is delay-dependent, with no consistent coherence-linked compensation. The C−D treatment jointly changes the state and realized network history through feedback. Interpret it as a network-level contrast. The exact dephased transition is implemented classically. Single-neuron and circuit-oracle equivalence tests remain in the validation suite.

The delayed-XOR stress task gave pooled closure of -0.04 [-1.01, +0.93] pp. The interval spans zero and does not enter the mean across copy delays.

## Classical controls and the width interventions

| Model | Fixed-history spike or native gain | Fixed-history p gain | Fixed-history Δ | Natural full Δ |
|---|---|---|---|---|
| C | +7.48 [+6.99, +7.97] | +12.72 [+11.91, +13.52] | -5.24 [-6.24, -4.23] | -4.41 [-5.53, -3.28] |
| D | +5.12 [+4.61, +5.63] | +9.20 [+8.62, +9.79] | -4.08 [-4.80, -3.36] | -2.75 [-4.10, -1.41] |
| nonlinear | -0.32 [-0.81, +0.17] | +0.02 [-0.41, +0.44] | -0.34 [-0.88, +0.21] | -0.23 [-0.97, +0.51] |
| adaptive | +2.16 [+1.77, +2.55] | +3.75 [+3.33, +4.16] | -1.59 [-2.08, -1.09] | -1.32 [-2.41, -0.23] |
| lif | +5.90 [+5.19, +6.60] | +5.90 [+5.19, +6.60] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| echo | +5.70 [+5.35, +6.04] | — | — | — |

| Pooled C/D across 16 → 128 | Spike gain | Exact-p gain | Δ |
|---|---|---|---|
| Fixed width-128 history | +6.30 [+5.86, +6.74] | +10.96 [+10.33, +11.59] | -4.66 [-5.49, -3.83] |
| Natural width, full observation | +6.72 [+5.67, +7.77] | +10.30 [+9.23, +11.37] | -3.58 [-4.67, -2.49] |
| Natural width, fixed-16 observation | +0.42 [-0.31, +1.15] | -0.66 [-1.64, +0.33] | +1.08 [+0.52, +1.63] |

The width-128 history stays fixed as observation count and native readout dimension change. Natural scaling also changes which modules participate in the recurrent dynamics and the distribution of trajectories. The fixed-16 natural view holds the observation size constant while the network changes. All widths retain expected out-degree and exact in-degree of eight, weights of magnitude 1/√8, and the same external scaling. Connection density falls with width. The paired difference in closure, natural full minus fixed history, was +1.08 [+0.52, +1.63] pp. This contrast combines a graph and history change with observation scaling.

The gap widened in the dephased and adaptive stochastic models. The nonlinear model’s interval included zero. Gap widening can therefore occur without coherence, and its size depends on the model. The stochastic comparison supports an observation mechanism without establishing a universal width law. LIF p equals its deterministic output in audited decisions. Echo supplies a continuous native-output reference with an inapplicable Bernoulli gap. [Scaling figure](figures/phase04b_scaling.svg) · [All fixed and natural levels and contrasts](PHASE_04B_STATISTICS.json)

## Sensitivity analyses and population structure

Selected width-128 sensitivity summaries are percentages, averaged over the four copy delays. Training-prefix and projection comparisons use their registered models. The shared p read uses the spike-trained head.

| Arm | Spike fit 256 | Spike fit 512 | Spike fit 1,024 | K=4 | K=16 | 16-coordinate spike | Shared-head p |
|---|---|---|---|---|---|---|---|
| C | 58.38 | 61.22 | 63.00 | 70.65 | 75.81 | 55.59 | 74.53 |
| D | 55.83 | 58.07 | 59.43 | 65.39 | 70.01 | 54.39 | 69.04 |

| Fixed-history width gain with 16 readout coordinates | Spike gain | Exact-p gain | Signed Δ |
|---|---|---|---|
| C | +0.22 [-0.35, +0.80] | +0.84 [-0.15, +1.83] | -0.61 [-1.49, +0.26] |
| D | +0.30 [-0.13, +0.73] | +0.78 [-0.09, +1.65] | -0.48 [-1.33, +0.37] |

The projection keeps the number of readout coordinates constant while varying the number of observed modules. The gain intervals in both arms span zero under this measured projection. Random mixing can discard signal, so the result sets a limit on what this 16-coordinate readout recovers. The complete sensitivity export preserves each registered fit prefix, common penalty, projection, K read, shared head, state and external-only tier, natural open/closed and reset modes, fitted count/current/rate and causal delay-line controls, XOR target, replay roles and eligible denominators. None supplies an alternate confirmatory endpoint. [Paired sensitivity summaries](PHASE_04B_STATISTICS.json) · [Open, reset and drive contrasts](PHASE_04B_DIAGNOSTICS.json) · [Full keyed counts](PHASE_04B_COUNTS.csv.gz)

| First lag-1 exact-p competence crossing | Coherent | Dephased |
|---|---|---|
| Fixed parent, number observed | 16 | 16 |
| Natural full width | 16 | 16 |

These descriptive crossings apply the original 14-of-16 win and headroom rules at each tested size. The full-parent binary guard remains the one registered for the primary.

Within-input population summaries at natural closed-loop width 128 use repeated histories of identical inputs. The last two columns describe the fitted full-width spike or native decoder design.

| Arm | Mean signed r | Mean absolute r | Spike PR | p PR | Design rank | Effective df |
|---|---|---|---|---|---|---|
| C | 0.000 | 0.038 | 97.022 | 72.580 | 128.000 | 126.519 |
| D | 0.000 | 0.038 | 96.923 | 59.621 | 128.000 | 126.522 |
| nonlinear | -0.000 | 0.038 | 71.979 | 38.193 | 128.000 | 127.983 |
| adaptive | 0.000 | 0.038 | 85.698 | 62.535 | 128.000 | 114.885 |
| lif | — | — | — | — | 69.438 | 46.022 |
| echo | — | — | — | — | 128.000 | 70.653 |

Near-zero mean signed correlation can coexist with nonzero absolute associations. The participation ratio describes dispersion across covariance directions. It differs from the training-matrix rank and the regularized fitted degrees of freedom. Deterministic repeated histories have zero within-input variance, so their correlation and PR are undefined. Raw covariance, shuffle controls, repeated observations and projected/privileged tiers are retained in the case archives. Exact p and repeated conditional sampling are simulator-privileged quantities. [Population figure](figures/phase04b_population.svg)

| Fixed history | Spike PR at 16 | Spike PR at 128 | Mean absolute r at 128 | K=16 / K=1 resampling variance at 128 |
|---|---|---|---|---|
| C | 14.954 | 97.022 | 0.038 | 0.062 |
| D | 14.963 | 96.923 | 0.038 | 0.062 |
| nonlinear | 10.677 | 71.979 | 0.038 | 0.063 |
| adaptive | 12.885 | 85.698 | 0.038 | 0.063 |

The resampling comparison holds the conditional state and spike-trained head fixed. Its predicted complete-resampling variance ratio is 1/16. The fixed-first and complete-resampling conventions are exported separately. [Rates, feedback and repeated-sampling diagnostics](PHASE_04B_DIAGNOSTICS.json)

## Interpretation and limits

The ±2 pp boundary governs practical classification of the registered average. The observed interval clears it in the widening direction. Lag-1 ceiling restricts a positive compensation interpretation and makes the lag profile important for future hypothesis formulation. The experiment measures held-out accuracy under declared decoders and observation budgets. Those accuracies do not directly estimate mutual information, entropy or a channel capacity. The results characterize these model circuits, addressed graph families, synthetic memory tasks and width range. They do not establish device performance or quantum computational advantage. The independent comparison provides a defensible empirical target for future work on how learning might improve single-shot spike access to task-relevant information. It leaves that learning hypothesis untested. [Research roadmap](../RESEARCH_ROADMAP.md)

## Independent evidence audit and resource accounting

All 544 named cells and 35,168 head/control records matched the frozen roster. Restored and fingerprinted all 544 HDF5 files byte for byte. Recomputed counts from 467,189,688 packed decisions and 1,341,440 saved-model witness decisions, plus every signed paired primary value and the t interval from the underlying predictions. A second reader matched all 483,840 keyed count records to the cell roster and reconstructed 45 primary component vectors and both 14-of-16 guards. The full suite passed 48 tests. [Execution events](PHASE_04B_EVENTS.jsonl.gz) · [Archive inventory](PHASE_04B_ARCHIVES.json) · [Validation transcript](PHASE_04B_TESTS.txt) · [Second reader audit](PHASE_04B_INDEPENDENT_AUDIT.json)

A reporting-only adapter forwards the existing readout selector under the correct keyword. It was exercised on all 544 disposable cases before the independent run closed. The production source, inputs, estimands and evidence stayed at their recorded hashes. [Adapter](../scripts/phase04b_export.py)

During R16 the watchdog terminated one unfinished case after a clock discontinuity. It recorded exit −15 and left the partial HDF5 and the original terminal event intact. Recovery verified 512 closed checkpoints, then used the same boot-bound allocation, deadline, authorization and roster to run the remaining cases. The suspend-inclusive charge includes the interruption and recovery gap. [Recovery code](../scripts/phase04b_recover.py) · [Original terminal record](PHASE_04B_INTERRUPTION.json)

| Resource | Status |
|---|---|
| Watchdog duration | 1082.515 s measured |
| Post-completion audit and test stage | 48.522 s measured |
| Second evidence reader and final renderer | 8.674 s measured |
| Phase 04B independent allocation charge | 1139.710 s measured |
| Preflight charging allowance in study development | 60 s conservative estimate |
| Total recorded aggregate including original reserves | 20.874 h against 72 h |
| Production worker and supervisor RSS | 405.4 MiB conservative bound against 3 GiB |
| Separate postflight child RSS | 440.3 MiB measured peak |
| Maximum sampled retained project storage | 5.303 GiB against 6 GiB |
| Independent packed archive | 0.841 GiB measured |
| Minimum free disk | 37.35 GiB sampled against 12 GiB |
| Conservative production forecast including margin | 5.499 GiB |
| Retained doubled worker-time estimate | 22.8 minutes from Phase 04A, for planning |

The boot-bound run started 2026-11-28T09:26:22+01:00 and closed 2026-11-28T09:44:24+01:00. No phase allocation moved. The complete large archive, including fitted decoder parameters, predictions and covariance tensors, remains local under `.phase04b/run-01/cells`. The tracked inventory links every artifact to both raw and compressed SHA-256. Archive verification and analysis can be rerun with `.phase01/venv/bin/python scripts/phase04b_export.py <approval-sha256> <custody-sha256>` on the retained local artifacts and frozen runtime. The approval and custody digests are the SHA-256 fingerprints of the two retained records. Run `python3 scripts/phase04b_review_audit.py` to reconstruct the independent roster and primary count checks. The secondary diagnostic and temporal-figure scripts read the closed archives and statistics. [Technical provenance](PHASE_04B_PROVENANCE.json) · [Diagnostics code](../scripts/phase04b_diagnostics.py) · [Temporal figure code](../scripts/phase04b_review_figures.py)

**Final scientific review gate.** The next action is independent review of the data, interpretation and release readiness. The study has no external release, and the subsequent programme remains a proposal.
