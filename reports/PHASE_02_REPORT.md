# Phase 02 matched development and temporal capability assessment

**26 November 2026, Europe/Rome.** The firing-rate population and comparison labels below were clarified in Phase 02B using the unchanged original archives. The independently reviewed text is preserved at `db3178d`. [Independent review, finding 6](PHASE_02_REVIEW.md#finding-6--minor--a-firing-rate-label-and-several-comparison-descriptions-need-precision)

The supervisor released this phase from `c90c2e5`, provisionally accepting the Phase 01 computational feasibility finding. The primary estimand remains the synthetic width-by-boundary-dephasing interaction at widths 16 and 64, with width 32 descriptive. SHD is the secondary application. This packet stops at scientific review before any freeze release or held-out data access. December 10 remains a progress milestone.

**Disposition.** The complete development packet is ready for review. **28 tests passed.** The original delayed-XOR interpretation criterion remains open. Phase 02 ran 3,600 reservoir grid scores, 96 supervised checkpoint scores, 32 static count configurations and the fresh-draw audits.

The compute envelope is **19.24 h** including the original reserves. **0 of 56** synthetic arm-width/block audits cleared every descriptive competence condition. SHD chronology and static-baseline results are reported separately. [Validation log](PHASE_02_TESTS.txt) · [Machine-readable results](PHASE_02_RESULTS.json)

## Interruption and recovery

The Codex usage limit interrupted supervision of the audit. On resumption the original search and audit both ended in complete records. No Phase 02 Python process was active. All 928 search and 529 audit attempt keys matched unique successful timing records. The original JSONL files parsed through their final records, and the expected score, probe and epoch rosters were complete. Speaker denominators and paired data and graph references passed cross-checks. The SHD training file matched its Phase 01 SHA-256. There was no incomplete experiment to restart or restore from a model-weight checkpoint. The saved checkpoint metrics, raw outputs and original validation log were preserved. All 28 tests passed again on recovery. [Recovery hashes and inventory](PHASE_02_RECOVERY.json) · [Both validation runs](PHASE_02_TESTS.txt)

## Design and provenance

The [development design](PHASE_02_DESIGN.md) specified the search spaces, matched selection, validity criteria and width-extension gate before the associated evaluations. Core and screen each used the same fit and validation examples, graph draws and addressed uniform coins within a matched C/D cell. C/D used a common accuracy objective over both independently fitted heads and all core widths. The objective never used their signed accuracy difference. Other reservoirs selected each family on the same absolute objective and candidate counts. The supervised optimizer grid learns hidden weights and has its own disclosed training allowance. The screen compares each dynamics setting with its anchor, crossing each with two readouts and two penalties. The cyclic-product head doubles the number of raw features presented to the affine fit at each width. Effects of factors outside this local screen and interactions among factors remain uncertain.

Phase 02 used fresh balanced synthetic splits in D01–D03 for search and D04–D09 for audit. The audit repeats the same validation episodes when increasing training size and shares the original 512 examples with the 2,048-example precision sensitivity. SHD uses the unchanged CC BY 4.0 official training archive, with 6,483 fit utterances and 1,673 utterances for validation, with 770 from speaker 7 and 903 from speaker 1. D04–D06 change model draws on that same validation set. The alternate encodings rebin the same verified raw events in RAM. Each original/shuffled comparison preserves channel sums on the given encoding. [SHD provenance](PHASE_01_SHD_MANIFEST.json) · [Complete search ledger](PHASE_02_SEARCH.jsonl.gz) · [Complete audit ledger](PHASE_02_AUDIT.jsonl.gz)

C and D are classical CPU simulations of the one-ancilla circuit and exact dephased transition filter, with one sampled emission per simulated bin. All inter-unit links carry only classical prior-bin observations. Continuous echo exposes continuous state. QLIF uses an ideal exact-population threshold. Classical stochastic reservoir emissions have the same one-bit per unit/bin interface as C/D. Supervised SNN learns 3,924 scalars at width 32 through surrogate BPTT. The measurements apply to classical CPU simulation on the Apple M2 and the stated observation interfaces.

| Task and family | Selected core setting | Search validation | Selected screen setting | Search validation |
|---|---|---:|---|---:|
| xor C/D shared | core, g=0.5, r=0.75, λ=0.01, affine | 50.04% | anchor, g=1, r=0.5, λ=0.1, coordinate products | 50.66% |
| xor lif | core, g=1.5, r=0.25, λ=0.1, affine | 50.72% | tonic, g=1, r=0.5, λ=0.1, affine | 51.76% |
| xor adaptive | core, g=0.5, r=0.25, λ=0.1, affine | 50.89% | fine, g=1, r=0.5, λ=0.001, affine | 51.78% |
| xor nonlinear | core, g=1.5, r=0.25, λ=0.0001, affine | 51.28% | time_alternative, g=1, r=0.5, λ=0.001, affine | 51.84% |
| xor echo | core, g=1.5, r=0.75, λ=0.0001, affine | 57.47% | anchor, g=1, r=0.5, λ=0.001, coordinate products | 57.62% |
| xor qlif | core, g=1.5, r=0.75, λ=0.1, affine | 52.11% | encoding, g=1, r=0.5, λ=0.001, coordinate products | 52.17% |
| shd C/D shared | core, g=1.5, r=0.25, λ=0.0001, affine | 18.80% | local, g=1, r=0.5, λ=0.001, coordinate products | 19.56% |
| shd adaptive | core, g=1.5, r=0.25, λ=0.1, affine | 22.83% | tonic, g=1, r=0.5, λ=0.001, coordinate products | 23.73% |
| shd echo | core, g=0.5, r=0.75, λ=0.001, affine | 31.80% | encoding, g=1, r=0.5, λ=0.001, coordinate products | 36.38% |

The supervised search used matched initializers across optimizer alternatives within each draw. Its two blocks each contributed 16 checkpoint candidates per draw, matching each reservoir’s 16-candidate core and 16-candidate affine screen. The additional 16 reservoir screen choices are the readout expressivity control, applied symmetrically among the frozen families. Equal search counts do not equate optimizer compute. Static controls use eight count-head candidates per representation. The ledger retains each attempted configuration, including low accuracies and incomplete scientific criteria. [Selection with separate-arm sensitivity](PHASE_02_SEARCH_SELECTION.json)

| Supervised block | Learning rate | Decay | Recurrent init scale | Epochs | Search validation |
|---|---:|---:|---:|---:|---:|
| core | 0.001 | 0.0001 | 1 | 3 | 19.59% |
| screen | 0.003 | 0 | 1 | 36 | 26.70% |

| Screen factor with matched hyperparameter counts | Synthetic C/D | SHD C/D | Synthetic echo | SHD echo |
|---|---:|---:|---:|---:|
| anchor | 50.66% | 16.99% | 57.62% | 30.88% |
| encoding | 50.27% | 15.07% | 56.99% | 36.38% |
| fine | 50.13% | 18.57% | 56.29% | 31.66% |
| time_alternative | 49.58% | 15.02% | 56.94% | 28.17% |
| feedback | 49.57% | 15.91% | 56.05% | 29.33% |
| ring | 50.08% | 17.11% | 57.40% | 31.34% |
| local | 49.91% | 19.56% | 55.66% | 32.78% |
| tonic | 49.86% | 17.11% | 57.25% | 31.96% |

The factor table is descriptive on the search draws and optimizes the same readout/penalty choices within each factor. Search accuracy includes selection optimism. The audit below repeats the selected settings on independent synthetic episodes or new SHD model draws.

## Synthetic temporal capability

The primary classifier sees only the final-bin feature vector. The two operand probes read the same features with separate linear heads under the selected feature transformation. The task-informed compositional diagnostic combines their predictions by XOR and uses auxiliary supervision. The exact count baseline remains 52.118%, and the same-count swaps flip the label, with nearby non-target swaps as sensitivity controls. A pass requires each arm/width to satisfy the complete descriptive rule in the design.

| Block | Width | Arm | XOR | 4/8 lag copy | Swap both correct 19/15 | XOR with shuffled sequences |
|---|---:|---|---:|---:|---:|---:|
| core | 16 | C | 50.00% | 50.81% / 50.36% | 6.32% / 4.88% | 49.93% |
| core | 16 | D | 50.72% | 49.32% / 50.98% | 1.99% / 0.75% | 50.10% |
| core | 32 | C | 49.45% | 51.50% / 50.62% | 8.33% / 7.45% | 50.23% |
| core | 32 | D | 49.32% | 50.68% / 49.93% | 4.23% / 1.69% | 49.90% |
| core | 64 | C | 48.76% | 54.62% / 50.91% | 8.89% / 7.62% | 49.84% |
| core | 64 | D | 49.12% | 51.27% / 50.72% | 4.85% / 2.80% | 51.46% |
| core | 128 | C | 48.76% | 55.60% / 49.71% | 8.63% / 7.58% | 50.29% |
| core | 128 | D | 48.86% | 51.89% / 50.72% | 5.21% / 2.99% | 50.36% |
| screen | 16 | C | 51.89% | 51.27% / 48.80% | 5.86% / 3.26% | 50.78% |
| screen | 16 | D | 49.84% | 51.50% / 50.13% | 1.40% / 0.23% | 50.94% |
| screen | 32 | C | 48.73% | 51.63% / 50.72% | 8.14% / 5.05% | 50.65% |
| screen | 32 | D | 49.61% | 50.98% / 49.93% | 2.57% / 0.52% | 50.59% |
| screen | 64 | C | 50.59% | 52.99% / 51.63% | 7.75% / 5.66% | 51.95% |
| screen | 64 | D | 49.54% | 50.49% / 50.13% | 3.87% / 0.72% | 51.37% |
| screen | 128 | C | 48.60% | 54.79% / 50.81% | 7.94% / 5.40% | 49.84% |
| screen | 128 | D | 49.54% | 53.45% / 50.23% | 4.00% / 1.17% | 49.12% |

The empirical count rule obtained 52.02% across the independent validation draws. The privileged true-operand oracle was 100.00%.

| Core family | Best core-width audit XOR | Fit | Long-fit validation | Rate-only | Short XOR | Operand-based privileged readout |
|---|---:|---:|---:|---:|---:|---:|
| C at 16 | 50.00% | 54.31% | 50.29% | 50.91% | 50.72% | 49.74% |
| D at 16 | 50.72% | 54.31% | 51.11% | 52.47% | 50.49% | 50.16% |
| lif at 32 | 51.20% | 54.98% | 50.81% | 50.81% | 72.30% | 50.46% |
| adaptive at 64 | 51.17% | 59.46% | 49.77% | 50.13% | 48.89% | 50.36% |
| nonlinear at 64 | 50.26% | 59.91% | 50.20% | 50.85% | 49.74% | 50.62% |
| echo at 64 | 55.89% | 62.00% | 58.20% | 48.80% | 92.38% | 57.36% |
| qlif at 64 | 50.52% | 55.75% | 49.28% | 50.07% | 86.69% | 50.42% |

The best core-width table describes the audit observations and did not select models. Full per-width records include both target and placebo flip rates, operand accuracy across lags 1–12, silent features, rank, firing, rate heads, and the alternate readout. The raw audit also contains open-loop, reset, zero-coupling, two-memory and paired trace checks.

**Recent memory survives.** At width 128 under screen selections, immediate-lag accuracy was 95.1% for C and 91.5% for D. Lag 8 accuracy stayed close to chance in both. The screen produced essentially balanced last-bin firing at this width (50.0% for C and 50.2% for D across all fit episodes and units, from `quality.mean_observation` in the audit archive). The final-bin means from the first 32 validation episodes per draw were 50.47% and 50.53%. No fit feature was silent across the audit draws. Fit accuracy reached 70.7% and 70.3% with the selected product features, with validation at 48.6% and 49.5%. At width 64, the larger fit sensitivity moved screen C/D validation to 52.0% and 51.1%. Extra examples reduced some estimation problems. The larger fit, alternate head and privileged operand readout still gave weak evidence of usable 4/8-lag parity. The tested regime points to limited usable long-lag signal and variance in decoder fitting, with gross silence or universal saturation an unlikely explanation.

**The continuous baseline retrieves both operands.** Core echo at width 64 reached 73.7% / 67.5% for the separate lags and 55.9% direct XOR, with 58.2% XOR after the larger fit. The raw audit preserves echo’s shuffled refits, same-count swaps and lag-matched placebo responses. Both-correct rates of 24.8% and 21.4% and small excess flip rates leave the stricter realignment criterion open. Echo exposes richer continuous observations. Its result shows some temporal information is recoverable under this setup, while the specific joint-lag test remains demanding.

No synthetic family at width 128 cleared the complete temporal and restricted-readout extension gate. The stronger recent-input probes at 128 therefore do not qualify the proposed 256-width synthetic experiment. The bundled local setting leaves separate β and γ contributions unresolved.

## SHD temporal capability and supervised convergence

Each family is compared with the strongest affine or cyclic-product static count head at the same representation. The chronology contrast refits the model on permuted frames and evaluates on permuted frames. It preserves per-channel totals and instantaneous channel patterns, and changes the positions of silence/onsets as well. It identifies sensitivity to temporal organization of this representation. Speaker results describe the two fixed validation speakers.

| Block at N=32 | Family | Ordered | Shuffled refit | Matched static | Speaker 7 / 1 ordered | Temporal criterion |
|---|---|---:|---:|---:|---:|---|
| core | C | 19.11% | 19.13% | 32.52% | 18.53% / 19.60% | open |
| core | D | 19.90% | 19.25% | 32.52% | 19.70% / 20.08% | open |
| core | adaptive | 24.25% | 24.73% | 32.52% | 23.25% / 25.10% | open |
| core | echo | 33.61% | 27.08% | 32.52% | 30.48% / 36.29% | open |
| core | SNN | 15.66% | 11.36% | 32.52% | 12.25% / 18.57% | open |
| screen | C | 20.18% | 20.00% | 32.52% | 19.87% / 20.45% | open |
| screen | D | 20.28% | 20.60% | 32.52% | 19.44% / 21.00% | open |
| screen | adaptive | 24.79% | 24.59% | 32.52% | 23.77% / 25.66% | open |
| screen | echo | 34.85% | 29.13% | 35.56% | 33.16% / 36.29% | open |
| screen | SNN | 16.38% | 17.97% | 32.52% | 13.33% / 18.97% | open |

| Four-window affine control | Ordered | Shuffled |
|---|---:|---:|
| anchor | 44.23% | 29.17% |
| encoding | 44.11% | 30.96% |
| fine | 43.28% | 30.36% |
| time_alternative | 42.08% | 24.33% |

Supervised traces include every fit loss and the retained checkpoint validation, with original and permuted refits. At width 32 the SNN’s fixed-decoder shuffled values were 12.57% in the core and 7.67% in the screen. The fixed-decoder shift and the refitted temporal probe answer different questions.

The strongest original-encoding static reference uses scaled ridge with cyclic products at λ=0.1. The four-window affine control shows that the original encoding preserves useful chronology. It achieved **44.23% ordered versus 29.17% shuffled**. All four tested input encodings had a substantial ordered advantage in this control. The distinction matters for C/D. At width 32 their chronology gains were small or negative, and their best audited ordered accuracy was 20.28% versus 32.52% for the matched static head. The adaptive spiking reservoir showed the same basic limitation. Mean pooling, the sampled observation bottleneck and finite network dynamics are plausible contributors. This audit does not isolate their individual contributions.

Continuous echo passed the prespecified criterion at widths 64 and 128 in both blocks. The screen at width 128 scored **47.90% ordered, 35.17% shuffled and 35.56% static**. For speaker 7 the three scores were 44.16%, 34.68% and 37.01%. For speaker 1 they were 51.09%, 35.59% and 34.33%. The screen echo at width 32 gained 5.72 pp from chronology but scored 0.72 pp below its matched static head. This separates chronology sensitivity from practical improvement over counts.

The supervised screen improved the search mean from 19.59% to 26.70%. On fresh model seeds at width 32, the screen’s mean fit loss fell from 2.906 to 2.560 over 36 epochs, yet ordered validation reached 16.38%, versus 15.66% for the original checkpoint, 17.97% after shuffled refitting and 32.52% for the static head. The fresh gain of 0.72 pp missed the 2 pp review rule. The wider supervised screen rose to 28.61% at width 64 and fell to 21.16% at width 128. Longer training and width altered fit and score, which establishes optimization and seed sensitivity. These runs leave open whether a different supervised design or training strategy would resolve generalization. They do not qualify the current supervised comparator as a strong temporal benchmark.

SHD remains viable as a secondary benchmark with chronology and static controls. Across the fixed two-speaker validation split, the evidence supports a temporal conclusion for the wider continuous echo family and a limited-performance conclusion for the current sampled and supervised configurations. A future secondary comparison must report those qualifications and preserve the speaker-level breakdown.

## Width, precision and computational forecast

Width changes graph structure, number of recurrent states, nominal readout dimension and simulated measurement count. The first-64 head at width 128 matches the number of readout coordinates at width 64. The wider network has full width-128 recurrence and an independently addressed graph. In the core the width-64 first-16 head keeps width-64 recurrence and helps interpret observation dimensionality. The extrapolation uses a conservative 2× time margin and the retained limits.

| Task and block | Family | 64 to 128 full gain (pp) | 64 to 128 restricted gain (pp) | Temporal criterion at 128 |
|---|---|---:|---:|---|
| xor core | C | +0.00 | +0.65 | open |
| xor core | D | -0.26 | +0.49 | open |
| xor core | lif | +0.20 | +0.68 | open |
| xor core | adaptive | -1.07 | -2.02 | open |
| xor core | nonlinear | -0.68 | -0.39 | open |
| xor core | echo | +0.55 | +0.91 | open |
| xor core | qlif | +0.00 | +0.65 | open |
| xor screen | C | -1.99 | -1.37 | open |
| xor screen | D | +0.00 | -0.49 | open |
| xor screen | lif | +1.07 | +1.60 | open |
| xor screen | adaptive | +0.03 | -0.20 | open |
| xor screen | nonlinear | -2.90 | -2.93 | open |
| xor screen | echo | +0.68 | +1.11 | open |
| xor screen | qlif | -0.59 | +0.07 | open |
| shd core | C | +0.50 | -1.28 | open |
| shd core | D | +0.04 | -2.19 | open |
| shd core | adaptive | +2.11 | +0.18 | open |
| shd core | echo | +0.90 | -4.66 | passes |
| shd screen | C | +1.61 | -1.63 | open |
| shd screen | D | +0.06 | -2.75 | open |
| shd screen | adaptive | +1.59 | -0.38 | open |
| shd screen | echo | +1.77 | -6.08 | passes |

| Core SHD complete ordered path | N=32 max seconds | N=64 max seconds | N=128 max seconds |
|---|---:|---:|---:|
| C | 7.05 | 6.77 | 12.44 |
| D | 3.78 | 6.43 | 10.89 |
| adaptive | 0.82 | 1.17 | 2.00 |
| echo | 0.42 | 0.63 | 1.04 |
| SNN | 2.42 | 2.83 | 4.02 |

The supervised width replay changed ordered validation as follows by block. core 15.52% to 15.58%. screen 28.61% to 21.16%. The width-extension admission rule uses the frozen reservoir’s restricted readout. The width-32 SNN remains the nominal comparator.

**Primary width decision.** Keep 16/32/64. Width 128 strengthens immediate-symbol memory in C/D while their delayed XOR and SHD chronology criteria remain unmet. The strongest SHD echo screen rose from 46.12% at 64 to 47.90% at 128, a 1.77 pp gain (unrounded 1.7733 pp). Limiting the latter model to 64 observed states gave 40.05%, 6.08 pp below the full width-64 model. The matched readout comparison weakens the case that widening the recurrent graph itself explains the full-head gain. No family in either task satisfied the combined 2 pp full and restricted gain and temporal screen for width 256. The probe was therefore ineligible. The width-128 results remain descriptive development evidence.

| Synthetic paired planning sensitivity | Mean interaction (pp) | SD (pp) | 16-pair t half-width (pp) | Half-width using optimistic-normal upper SD (pp) |
|---|---:|---:|---:|---:|
| core_512 | +0.36 | 3.69 | 1.96 | 4.10 |
| screen_512 | -1.01 | 2.70 | 1.44 | 3.01 |
| core_2048 | -0.34 | 1.48 | 0.79 | 1.65 |

All signed paired points and component accuracies are archived, including the 48 shared-choice search-setting interaction profiles, each with three draw-level interactions. Six fresh synthetic audit draws and overlapping short/long validation cohorts make precision forecasts conditional and uncertain. The normal SD bound assumes independent, approximately normal draw-level interactions. The retained primary protocol plans 1,024 evaluation episodes per replicate. The 512- and 2,048-episode audits bracket that design size with overlapping episodes, so neither is a direct precision estimate for the retained protocol. The ±2 pp tolerance remains provisional. It still defines an interpretable difference in accuracy for the tested readout and circuit. On a task where both arms are near chance, even a precisely bounded interaction would limit changes in classifier accuracy only. It could also occur when neither arm reliably recovers the queried lags. At 512 episodes the observed core SD gives a 1.96 pp nominal 16-pair half-width, rising to 4.10 pp under the planning upper SD. The longer audit gives 0.79 pp and 1.65 pp respectively. This strengthens the case for separating precision from task competence.

The measured development jobs used 38.26 minutes in total including data preparation, with 60 s additional QA allowance in the forecast. Peak process RSS was 1135.8 MiB. The largest charged development family was shd/SNN at 17.01 min. The largest projected final dynamic-model job is SHD C at 21.92 s per replicate, with a separate 4 min SHD I/O allowance.

| Resource | Used or forecast | Retained cap |
|---|---:|---:|
| Phase 01 elapsed bound | 0.29 h | 6 h |
| Phase 02 including QA | 0.65 h | 18 h |
| Future locked evaluation at 2× | 0.29 h | 30 h |
| Replay/audit and contingency reserves | 10 h and 8 h | 10 h and 8 h |
| Total incl. reserves | 19.24 h | 72 h |
| Data, environment and local work products | 1.01 GiB | 6 GiB |
| Free disk | 45.8 GiB | ≥12 GiB |

The 60 s fit / 30 s inference comparison uses complete repeated 1,024-example paths. All candidate widths fit both time cutoffs. The validation-selected equal-time widths are C 64, D 64, LIF 64, adaptive 16, nonlinear 64, echo 64 and QLIF 32. All final model timing remains a forecast from training-only and synthetic development observations.

## Proposed settings and review disposition

| Component | Configuration proposed for review | Scientific status |
|---|---|---|
| Synthetic C/D | Original input encoding, gates and affine head with g=0.5, r=0.75 and λ=0.01. Retain widths 16/32/64 and the 16 paired replicates. | Complete development selection. Lag-specific validity criterion failed. |
| SHD C/D | Original 10 ms occupancy bins, pooled spike observations, affine head with g=1.5, r=0.25 and λ=0.0001. Retain width 32 and eight paired replicates. | Secondary application is viable. These model settings failed its temporal comparison. |
| Independent reservoirs | Retain the matched core winners listed in the selection table and machine-readable proposal. | Preserve complete comparisons and report each family's scope of competence. |
| SHD supervised | Original width 32, lr=0.001, decay=0.0001, recurrent initializer scale 1, checkpoint epoch 3. | Existing reference setting. The 36-epoch screen missed the fresh-draw rule for replacing it, and neither qualifies as a strong temporal comparator. |
| SHD time control | Four windows on original 10 ms occupancy with affine ridge λ=0.1, alongside the matched static head and frame permutation. | Development diagnostic with a clear ordered advantage. Any addition to the later matrix requires approval. |

The unchanged core winners are a conditional configuration proposal. The failed adequacy checks keep the hold on locked evaluation in force. [Proposed settings and gate flags](PHASE_02_PROPOSED_SETTINGS.json)

**Is delayed XOR still informative?** It is a useful stress test of simultaneous long-lag retrieval, and the paired width interaction remains well-defined on its accuracy scale. The present C/D models show enough recent memory to rule out a blanket absence of temporal behavior, with insufficient evidence that the 4/8-lag readout can exercise the mechanism the primary test is meant to compare. All 56 arm/width/block audits missed at least one competence predicate. The current evidence therefore supports testing a narrow predictive-failure question or reviewing the endpoint before a mechanistic confirmatory study. It does not support treating a null interaction as evidence that coherence has no role in temporal processing.

**Decision for the supervisor.** One option is to retain the current endpoint and describe the study prospectively as a test of predictive failure in the specified circuit and readout, with inference confined to that setting. A second option is to retain the width-by-coherence estimand and prospectively approve a separate task-calibration step using independently justified lags or an observation rule. Set task-competence criteria before examining new calibration scores, apply the same criterion to both arms and classical references, and use fresh cohorts if a revised endpoint is selected. Neither option changes the current protocol in this phase. The findings do not justify promoting width 128, choosing settings by the sign of the interaction, or relaxing the competence threshold.

**Review state.** The bounded search, fresh-draw synthetic and two-speaker SHD audits, statistical planning sensitivity, resource forecast and recovery verification are complete. Primary lag-specific competence, C/D temporal adequacy on SHD and the small supervised benchmark's temporal adequacy failed their stated criteria. Supervisor disposition on the scientific question, the contextual SHD comparator and the practical margin remains pending. The 72-hour envelope can support the evaluated matrix, so compute does not resolve those scientific issues.

**Publication feasibility.** The verified simulator, paired controls, temporal-positive echo and classical time-window results and clearly bounded negative or inconclusive findings support a methods and development account. A confirmatory mechanistic manuscript needs an adequate task regime, a prospectively reviewed protocol and locked evaluation before any submission decision. Human verification and external scientific feedback remain required. The final cohorts remain sealed at the Phase 02 review gate.
