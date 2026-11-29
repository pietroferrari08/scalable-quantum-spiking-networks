# Phase 02B mechanistic diagnostics and endpoint validation

**26 November 2026 · Europe/Rome.** The supervisor released limited development from `b843c82`. The [prospective design](PHASE_02B_DESIGN.md) kept lag-1 last-bin copy as the sole candidate endpoint. It was nominated from Phase 02's inspected recent-symbol profiles, and Phase 02B used new development episodes, graphs and trajectory coins. The paired contrast retained widths 16 and 64, with 32 intermediate and one persistent memory qubit per module. The current protocol and held-out cohort remain sealed.

**90/90 planned cells completed and 31 validation tests passed.** The diagnostic cost 175.34 s on the local M2. The complete conditional resource envelope is **19.305 h** within 72 h. A disposable lag-1 run exercised 64 keyed cells and rejected all 5 malformed rosters.

## Experiment and evidence

C is the coherent conditional circuit simulated on a classical Apple M2 CPU. D is the exact dephased population filter with the same one-bit simulated observation per module-bin. Each received the same addresses and original examples at a width and mode. Stochastic spikes and their recurrence followed the model normally. Reset C replaces the persistent state at each bin. Echo uses continuous state for both observation and feedback. The retained Phase 02 QLIF comparison employs an ideal population threshold. These observation interfaces differ in information and measurement resources.

The snapshots use the state immediately before bin 23, the actual (p_1) given that state and its actual drive, and the spikes drawn from this same probability and addressed coin. The (p_1) probe with an external-only terminal drive omits that bin's recurrent contribution while retaining all previous natural history. Its paired terminal drives agree for C/D and swaps with the same final symbol. For open loop, the actual and external-only probabilities agree to (10^{-12}). The state and probability probes require privileged simulator access. The measurement and feedback contrasts address expression and accessibility in the tested paths. Isolating conditional backaction would require a different intervened instrument.

Every fit uses split-specific training standardization and the specified affine ridge penalty. Population Z, fixed-axis Bloch projection, actual and fixed probabilities, and raw outputs each have N nominal inputs. Full Bloch has 3N and fixed cyclic products have 2N. At closed-loop width 64, the centered training rank was 192 for C XYZ and 64 for D XYZ. Both actual probability and ordinary spike matrices had rank 64. D's transverse coordinates vanish. The inherited ordinary network readout is the affine head on the actual final spike vector and gives the same results as the observed tier. In echo, the output coordinate and rate controls use continuous values. [Design, matrix and gate](PHASE_02B_DESIGN.md) · [Prelaunch manifest](PHASE_02B_PRELAUNCH.json) · [Packed split bits and keyed predictions](PHASE_02B_LEDGER.jsonl.gz) · [Recomputed results](PHASE_02B_RESULTS.json)

## Temporal memory profiles

| Width | Arm | Representation | Lag 1 | Lag 2 | Lag 4 | Lag 8 | 4/8 XOR |
|---:|---|---|---:|---:|---:|---:|---:|
| 16 | C | Pre-bin Z | 91.31% | 71.40% | 64.32% | 53.91% | 50.37% |
| 16 | C | Pre-bin fixed axis | 88.75% | 76.97% | 61.83% | 52.44% | 50.81% |
| 16 | C | Pre-bin XYZ | 97.04% | 88.18% | 67.97% | 54.22% | 50.46% |
| 16 | C | Actual terminal probability | 87.76% | 69.86% | 58.73% | 50.81% | 50.30% |
| 16 | C | External-only terminal probability | 89.67% | 74.15% | 60.34% | 52.73% | 50.20% |
| 16 | C | Actual sampled spikes | 63.10% | 55.68% | 52.09% | 50.24% | 50.24% |
| 16 | C | Spike products | 62.26% | 55.24% | 52.47% | 50.25% | 49.60% |
| 16 | D | Pre-bin Z | 97.75% | 74.48% | 58.09% | 50.90% | 50.42% |
| 16 | D | Pre-bin fixed axis | 97.75% | 74.48% | 58.09% | 50.90% | 50.42% |
| 16 | D | Pre-bin XYZ | 97.75% | 74.48% | 58.09% | 50.90% | 50.42% |
| 16 | D | Actual terminal probability | 91.21% | 66.39% | 52.58% | 48.98% | 50.31% |
| 16 | D | External-only terminal probability | 97.36% | 72.16% | 55.55% | 50.45% | 50.12% |
| 16 | D | Actual sampled spikes | 61.34% | 52.82% | 50.63% | 50.54% | 50.46% |
| 16 | D | Spike products | 60.78% | 52.55% | 50.65% | 50.17% | 49.78% |
| 32 | C | Pre-bin Z | 94.89% | 76.49% | 66.19% | 55.79% | 49.63% |
| 32 | C | Pre-bin fixed axis | 94.13% | 83.06% | 66.37% | 54.49% | 49.67% |
| 32 | C | Pre-bin XYZ | 99.13% | 93.60% | 71.74% | 56.93% | 50.02% |
| 32 | C | Actual terminal probability | 93.75% | 76.33% | 61.50% | 52.18% | 49.57% |
| 32 | C | External-only terminal probability | 94.52% | 79.17% | 65.55% | 54.72% | 49.65% |
| 32 | C | Actual sampled spikes | 67.91% | 58.30% | 52.42% | 50.65% | 50.07% |
| 32 | C | Spike products | 66.95% | 57.75% | 52.11% | 50.74% | 49.50% |
| 32 | D | Pre-bin Z | 99.48% | 78.48% | 60.26% | 51.87% | 50.16% |
| 32 | D | Pre-bin fixed axis | 99.48% | 78.48% | 60.26% | 51.87% | 50.16% |
| 32 | D | Pre-bin XYZ | 99.48% | 78.48% | 60.26% | 51.87% | 50.16% |
| 32 | D | Actual terminal probability | 95.10% | 69.46% | 52.38% | 50.61% | 48.89% |
| 32 | D | External-only terminal probability | 99.36% | 77.09% | 58.11% | 50.71% | 50.25% |
| 32 | D | Actual sampled spikes | 64.94% | 54.13% | 49.98% | 50.21% | 50.10% |
| 32 | D | Spike products | 64.14% | 53.51% | 49.93% | 50.11% | 49.37% |
| 64 | C | Pre-bin Z | 99.07% | 83.63% | 70.61% | 56.37% | 49.63% |
| 64 | C | Pre-bin fixed axis | 99.20% | 90.14% | 71.68% | 56.82% | 49.92% |
| 64 | C | Pre-bin XYZ | 99.98% | 97.83% | 75.71% | 57.98% | 50.05% |
| 64 | C | Actual terminal probability | 99.02% | 84.84% | 65.68% | 52.59% | 50.28% |
| 64 | C | External-only terminal probability | 98.99% | 87.19% | 70.13% | 56.16% | 49.77% |
| 64 | C | Actual sampled spikes | 74.65% | 59.77% | 53.22% | 50.85% | 49.58% |
| 64 | C | Spike products | 73.26% | 58.12% | 52.78% | 50.58% | 49.28% |
| 64 | D | Pre-bin Z | 99.98% | 85.51% | 61.12% | 51.78% | 49.80% |
| 64 | D | Pre-bin fixed axis | 99.98% | 85.51% | 61.12% | 51.78% | 49.80% |
| 64 | D | Pre-bin XYZ | 99.98% | 85.51% | 61.12% | 51.78% | 49.80% |
| 64 | D | Actual terminal probability | 99.50% | 78.91% | 55.09% | 49.72% | 50.37% |
| 64 | D | External-only terminal probability | 99.97% | 85.19% | 58.89% | 51.03% | 50.33% |
| 64 | D | Actual sampled spikes | 71.13% | 54.39% | 51.05% | 50.61% | 49.76% |
| 64 | D | Spike products | 69.87% | 54.47% | 50.90% | 49.72% | 49.50% |

All entries are means over six independent development draws on the 2,048 validation episodes. The raw ledger and results include open-loop, reset and absolute target/placebo responses and all matched signed diagnostic contrasts.

| Observed-affine control | Lag 1 | Lag 2 | Lag 4 | Lag 8 | 4/8 XOR |
|---|---:|---:|---:|---:|---:|
| 16 C open | 68.10% | 56.60% | 52.62% | 50.91% | 51.02% |
| 16 D open | 63.93% | 51.26% | 50.82% | 50.33% | 50.64% |
| 64 C open | 80.81% | 63.03% | 53.71% | 50.32% | 49.10% |
| 64 D open | 76.53% | 52.93% | 50.40% | 49.78% | 49.94% |
| 16 reset closed | 54.35% | 50.81% | 50.34% | 49.87% | 50.25% |
| 16 reset open | 49.85% | 49.61% | 50.52% | 49.89% | 50.45% |
| 64 echo closed | 98.01% | 79.12% | 73.18% | 67.50% | 56.56% |

**Terminal sampling is a strong observation bottleneck in the tested interface.** On the same ordinary closed-loop paths, terminal probabilities beat sampled spikes at lag 1 by 24.37–30.16 pp over the six widths-by-arm cells. The direction held in all six draws in every cell, and each better tier passed the prespecified same-background swap check. At width 64, C reached 65.68% at lag 4 in actual probabilities and 53.22% in sampled spikes, a 12.46 pp gap with the control check passing. The strongest C open-loop lag-4 pair was 81.90% versus 53.71% at width 64. Its lag-8 pair reached 64.71% versus 50.32%. In that condition the drive is external only, so the probability signal supports a local state-to-emission pathway without recurrence. These comparisons replace only what a decoder sees at the terminal bin. They leave earlier stochastic spikes and histories intact, and do not estimate the effect of making the whole network probability-driven.

**Some internally recoverable signal is weakly expressed in the selected emission.** Closed-loop width-64 C recovered lag 4 at 75.71% from XYZ, 65.68% from actual probabilities and 70.13% at the common external-only drive. The two XYZ advantages cleared the paired screening rule, with gains of 10.03 and 5.58 pp. Full XYZ gives the decoder up to three coordinates per module. The same-N population head was 70.61%, close to the 70.13% external-only probability head, so the broad XYZ contrast does not isolate the measurement as the sole cause of the difference. A matched-dimension example is width-16 D at lag 2. Z scored 74.48%, compared with 66.39% from actual and 72.16% from fixed-drive probabilities. Both paired differences passed in that cell. On open-loop width-64 C, XYZ retained 87.37% lag-4 and 70.77% lag-8 accuracy, with agreement from the target/placebo controls. The drop between state and probability therefore depends on arm, lag and drive, and the sum of observation differences has no causal share interpretation.

**Feedback altered expression and accessible memory.** Removing feedback raised the ordinary width-64 lag-1 spike scores by 6.16 pp C and 5.40 pp D, meeting the paired screening rule in both. At width 16 the local-reset control reached 69.29% from actual closed-loop probabilities, dropping to 50.01% when the terminal recurrent input was omitted. With reset and open loop the probability score was also 50.01%, consistent with the remaining feedback-only pathway in the closed-loop case. Reset makes its pre-bin features constant, leaving finite-split class preference to the fitted head. This is a diagnostic comparison of two network regimes and a terminal-drive intervention. The primary coherent-minus-dephased accuracy contrast remains a total network effect.

**Parities and the fitted head.** Across the closed-loop C/D affine spike tiers, original 4/8 XOR ranged from 49.58% to 50.46%, versus 52.118% analytically for the count rule. The best C/D privileged XOR mean was 52.76% with open-loop width-32 C XYZ. Neither the privileged affine parity fits nor the fixed product spike heads established robust joint parity retrieval. No product-over-observed contrast met the prespecified gain and control rule. Some individual old symbols survive even where the tested decoders fail XOR. These results leave more general nonlinear decoding, altered gate regimes and independent backaction interventions unresolved.

## Lag-1 candidate gate and precision

Lag-1 count accuracy was **58.059% analytically and 58.00% empirically**. The current-only head scored 50.01%, and the explicit delay-line oracle scored 100%. The raw-count and current-only controls have zero both-correct predictions on the jointly eligible, label-flipping pairs. The oracle recovered every target swap and never flipped on placebo. Eligibility, split hashes and predictions are keyed in the archive.

| Width | Arm | Ordinary lag-1 accuracy | Accuracy cutoff | Draws above count | Both correct | Target minus placebo flips (pp) | Headroom | Competence |
|---:|---|---:|---:|---:|---:|---:|---:|---|
| 16 | C | 63.10% | 60.06% | 6/6 | 27.55% | +13.14 | 36.90 pp | fail |
| 16 | D | 61.34% | 60.06% | 6/6 | 23.10% | +13.75 | 38.66 pp | fail |
| 32 | C | 67.91% | 60.06% | 6/6 | 36.68% | +21.53 | 32.09 pp | pass |
| 32 | D | 64.94% | 60.06% | 6/6 | 30.43% | +18.98 | 35.06 pp | pass |
| 64 | C | 74.65% | 60.06% | 6/6 | 49.50% | +33.14 | 25.35 pp | pass |
| 64 | D | 71.13% | 60.06% | 6/6 | 42.30% | +29.98 | 28.87 pp | pass |
| 64 | echo | 98.01% | 60.06% | 6/6 | 95.00% | +91.35 | 1.99 pp | pass |

| Development evaluation size | Mean paired interaction (pp) | SD (pp) | Nominal 16-pair half-width (pp) | With upper SD (pp) |
|---:|---:|---:|---:|---:|
| 1024 | +2.91 | 3.46 | 1.84 | 3.85 |
| 2048 | +1.77 | 2.97 | 1.58 | 3.31 |

The nested 1,024 preserves the original 4/8 target-pair strata and matches the planned final size. It overlaps the 2,048 pool. Six draws leave substantial uncertainty in the SD. The reported paired interactions are development planning evidence. Signed raw points and all four component accuracies appear in the results. A lag-1 ±2 pp margin would bound a change in classifier accuracy and uses the separate decision rationale recorded before scoring. A narrow interval around a floor still has limited mechanistic meaning.

**Gate failed at width 16.** All four mandatory cells exceeded both count thresholds and beat empirical count in every draw. All cleared the target-minus-placebo flip rule. Width-16 C and D fell short of the 30% both-correct criterion at **27.55% and 23.10%**. Width 64 passed both arms, as did the intermediate width 32. No mandatory arm had a floor flag or reached the 95% ceiling in any draw. Width-64 echo averaged 98.01%, and several privileged state/probability means approached 100%. Those ceilings qualify interpretation of the references and diagnostics. They do not explain the ordinary spike-head failure at width 16.

The nested planning mean interaction was +2.91 pp with an SD of 3.46 pp, versus +1.77 pp and 2.97 pp over the larger pool. The sign is preserved as development evidence. Both the observed uncertainty and the failed competence test block a confirmatory interpretation. The candidate remains a scientifically useful recent-memory diagnostic. Present evidence does not justify adopting it as the primary endpoint for this coherence-by-width study.

## Independent review findings

| Mandatory finding | Phase 02B response and remaining review condition |
|---|---|
| 1. Original primary at floor | Kept the hold on mechanistic evaluation, replayed the original XOR stress test and preserved its prior criterion. Lag 1 was the only nominated candidate and failed at width 16. |
| 2. Unknown information bottleneck | Measured pre-bin populations and Bloch coordinates, actual and common-drive probability, sampled outputs and ordinary/fixed-product decoding on shared paths. Open loop and reset clarify local and feedback pathways within the tested simulator. Allocation to backaction remains outside this design. |
| 3. SHD interpretation | Retained the archived width-32 descriptive setting, fixed same-encoding static and four-window heads and ordered/shuffled chronology interpretation. Retained the small SNN as contextual with its failed adequacy criterion. Future speaker-level test outcomes require release. |
| 4. Precision and practical equivalence | Prespecified the candidate, exact data, exposure, gate, width estimand and ±2 pp decision rationale. Recomputed six-draw planning dispersion at planned sample size. Ran a 16-vector disposable paired rehearsal with original t and 20,000-resample whole-vector bootstrap machinery. An approved frozen protocol and its final end-to-end rehearsal remain for a separately released phase. |
| 5. Provenance | Recorded prelaunch source/settings/environment hashes, regenerated and checked split and swap addresses, and preserved per-ID binary predictions and explicit target associations. The mock rejected missing, duplicate, mismatched and invalid cells. |
| 6. Comparison labels | Corrected the original report's fit/validation firing populations, width-restriction language and the interaction-profile and rounding labels. The underlying archives are byte-for-byte unchanged. |
| 7. Resource accounting | Charged measured diagnostics and QA to the prior envelope and retained the reserves, 72 h and subsidiary caps. The 2× candidate-head increment is separately costed. |

The original Phase 02 width-128 screen fit final-bin firing was **50.04% C and 50.21% D** across all fit episodes and units. Its separate 32-example-per-draw validation traces yielded **50.47% and 50.53%**. The Phase 02B ledger separately labels fit and validation final-bin observation means and silent fit coordinates. Across the full new Phase 02B validation pool, the last-bin spike means at closed-loop width 64 were 49.87% C and 50.28% D. [Original evidence](PHASE_02_AUDIT.jsonl.gz) · [Corrected report](PHASE_02_REPORT.md) · [Artifact SHA-256 values](PHASE_02B_PROVENANCE.json) · [Preflight tests](PHASE_02B_TESTS.txt)

## Configuration proposal, resource and publication disposition

**Measured and modeled resources.** Phase 02B wall time was 175.34 s and CPU time was 172.95 s. Its one-process tree peaked at 102.2 MiB. The prior Phase 02 peak for the wider programme was 1,135.8 MiB. The local workspace footprint was 1.02 GiB with 44.6 GiB free. The inherited 2× evaluation estimate is 1056.94 s. Reusing those trajectories and adding the candidate readout for all seven synthetic families would add at most 0.79 s at 2× the largest observed width-specific head cost. This estimate uses fitting, scoring and swap-head overhead from the 2,048 validation paths as a conservative upper bound. No revised evaluation was run. The accounted envelope is 19.305 h, including 1 s for the original Phase 00 probe, the prior Phase 01/02 workloads and QA, 60 s for this diagnostic QA, and the untouched 10 h replay/audit and 8 h contingency reserves. The diagnostic uses the unused development allocation. The earlier independent review falls within the audit allowance. Total, family, job, memory and disk checks are within their limits. [Detailed results and forecast](PHASE_02B_RESULTS.json)

**Configuration and stopping decision.** Lag-1 copy is not recommended for promotion. The [review-only configurations](PHASE_02B_PROPOSED_SETTINGS.json) record the rejected candidate, unchanged 16/32/64 context, fixed XOR stress test and SHD descriptive heads. SHD's 10 ms input has one same-input count head with cyclic coordinate products and λ=0.1, plus an affine ridge on four successive 25-bin windows with λ=0.1. The earlier ordered/shuffled contrast includes the timing of silence and onset. Report future class, known/unseen speaker and model-draw summaries if released. Primary protocol revisions and margin confirmation remain supervisor decisions. The only alternatives from the independent review are a separately approved narrow predictive-failure study or concluding at development. This phase ended after its bounded roster.

**Publication feasibility.** The strongest current evidence concerns access to recent and older symbols in local state and terminal probabilities versus one-shot observation under sampled recurrence. This supports a methods and development account with condition-specific limitations and either sign of an interaction. A confirmatory width-by-coherence interpretation requires a prospectively approved adequate regime, fresh evaluation, complete provenance and human and external scientific review. No device or computational-advantage inference follows from these privileged simulation probes.

**Completed at the gate.** Required diagnostic execution, provenance and swap checks, floor/ceiling assessment, archived Phase 02 correction, disposable rehearsal and resource forecast. **Failed.** The candidate missed both-correct competence at width 16. **Pending.** Any higher-level protocol decision, immutable freeze and final cohort release. Evaluation remains sealed.
