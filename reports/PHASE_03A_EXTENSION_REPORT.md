# Phase 03A targeted feasibility extension

**27 November 2026, Europe/Rome.** The supervisor accepted the independent review at `c54f3e51fd98655907f86ad5790d39588cc77da7` and released this separate width-at-most-128 computational extension. We used the established synthetic disposable fixture and fit five independently randomized binary decoder columns for timing. No task accuracy or coherence effect was estimated. The original delayed-XOR and lag-1 endpoint dispositions stand. The mechanistic proposal returns to scientific review. [Independent review](PHASE_03A_REVIEW.md) · [Original separate protocol](../EXPERIMENT_PROTOCOL.md) · [Updated proposal](../MECHANISTIC_PROTOCOL.md)

**Resource disposition.** Recommend width 128 as the maximum initial parent for separately authorized mechanistic development, subject to review of the whole-case covariance bound. The extension completed the required 128 fixture roster, both layouts, all native panels, both open controls and the sustained benchmark within the cap. The whole proposed roster fits the measured-cost forecast with conservative proxies. Scientific signal, precision, owner approval of the thresholds and independent evaluation readiness remain open.

## Execution and evidence

The external supervisor starts the 1,800-second charge before source hashing, archive preflight, numerical checks and the disposable watchdog exercise. The charge ends at the terminal clock event fsynced with the final durable status. Source preparation, the initial read-only processor and boot check, and later report authoring precede or follow that benchmark window. Post-run numerical QA and evidence reconciliation are itemized separately. There was one numerical worker at a time. The supervisor owns each subprocess group and retains 60 seconds for closing. The 150-second per-case ceiling includes launch and shutdown. Lower-priority short cases preserve capacity for the required sustained run.

The allocation records UTC, standard monotonic time, Darwin's suspend-inclusive continuous clock, the same-host boot token, the immutable original deadline and SHA-256 provenance. Watchdog events include worker start, status, reason, samples of CPU/RSS/disk, and worker and supervisor terminal events. Launch and status writes are durable. The watchdog verifies a checkpoint's identity and checksum before recording completion. A supervisor restart requires the same boot, source inputs and deadline and blocks if a former worker's status or remaining allowance cannot be established. A worker whose compatible partial checkpoint survives can reuse it. The disposable test preserved a completed stage across externally enforced forced termination and a new process. The unit fixtures also cover a failed writer, an orphaned payload, incompatible and corrupt checkpoints and clock discontinuities. No physical sleep or boot interruption was induced on the benchmark host. [Watchdog](../scripts/phase03a_watchdog.py) · [Checkpoint implementation](../sqsn/extension_records.py) · [Apple continuous-clock semantics](https://developer.apple.com/documentation/driverkit/mach_continuous_time)

The execution used an Apple M2 CPU, macOS 27.0.1 arm64, Python 3.13.7, NumPy 2.3.5 and SciPy 1.16.3, batch 32, 24 network bins, and fit/score sizes 1,024/2,048. The supervisor explicitly requested one BLAS thread through the linked runtime environment. The preflight identified Accelerate for NumPy. The independent archive still contains the same 45 completed cases with their original checksums. The extension records its own checksums and keeps distinct attempts, cycle witnesses and stage sidecars. The portable evidence includes timing records and artifact digests. The larger synthetic feature and trace files stay in the ignored local archive and can be regenerated from the documented address and environment. [Previous ledger](PHASE_03A_TIMINGS.jsonl) · [Extension evidence](PHASE_03A_EXTENSION_TIMINGS.jsonl.gz) · [Verified summary and forecast](PHASE_03A_EXTENSION_RESULTS.json)

The allocation opened at 2026-11-27T13:35:41.342+01:00 and closed at 2026-11-27T13:48:13.897+01:00. Suspend-inclusive elapsed was **752.556 s**. UTC clock span was 752.555 s. The recorded closure was within the 1,800 s ceiling.

The mixed series kept the worker active for 602.315 s over 720.040 s and 358 completed cases. Worker CPU in the series was 600.099 s. The largest gap between recorded sustained monitor events was 5.033 s. The series includes 359 resource samples at worker starts or the five-second heartbeat. The largest gap between resource samples or series boundaries was 5.033 s. Most cases finished before their periodic heartbeat. Worker results record CPU deltas at each completion. The CPU-to-worker-wall ratio checks active core use for these shapes. A post-window probe with the same environment requested one thread and reported Accelerate threading enum 0. The active BLAS thread count per case remains unmeasured. The reported costs apply to the recorded launch configuration. [Accelerate threading API](https://developer.apple.com/documentation/accelerate/blas_threading)

The highest per-worker RSS was 221.6 MiB. Adding the separately sampled supervisor maximum gives a conservative 245.9 MiB process-tree bound. The sampled tree high-water was 201.7 MiB. Peak sampled new allocation was 651.1 MiB, with at least 42.09 GiB free. Per-worker RSS is the native lifetime high-water. The watchdog samples tree RSS and disk use.

The forced-interruption rehearsal is the only intentional incomplete attempt. It recorded SIGTERM, then SIGKILL and exit status −9 when the disposable process ignored SIGTERM. The retry verified and reused the same stage before exit 0. The closing audit verified 72 stage sidecars and all completed case witnesses. Timing archive SHA-256 is `bd49d4afbbc7e826d4506761bf13f06dc7733a3773ee0cf439c6cf6e4a0e0707`.

## Results

All cases use the same 24-bin fixture and address policy. The closed CSR completion cases retain the original unoptimized logical replay loop for dense comparison. The panel and open-loop cases use the deduplicated path. Rates based on worker wall include decoder, covariance and witness I/O for that fixture. They exclude the supervisor's worker launch and handoff, priced separately in the forecast. Legacy updates count executions of replay histories even when the inputs recur. The new counts report actual unique simulation work. [Benchmark driver](../sqsn/scaling_extension.py)

| Actual width | Completed closed cells | End-to-end updates/s range | Timing source |
|---:|---:|---:|---|
| 16 | 12 | 4.21–35.63 million | Original measured |
| 32 | 12 | 5.71–52.46 million | Original measured |
| 64 | 12 | 3.89–66.48 million | Original measured |
| 128 | 12 | 6.92–89.59 million | Original plus new CSR |

| Width-128 CSR closed | Worker wall (s) | Simulation (s) | CSR vs archived dense recurrence (ms) | Fit / score (s) | Worker peak (MiB) | Witness (KiB) |
|---|---:|---:|---:|---:|---:|---:|
| C (archived) | 5.617 | 5.304 | 203.3 / 63.2 | 0.047 / 0.032 | 104.5 | 443.1 |
| D | 4.262 | 4.061 | 118.0 / 56.1 | 0.020 / 0.021 | 112.4 | 326.3 |
| nonlinear | 0.811 | 0.616 | 113.1 / 55.5 | 0.006 / 0.013 | 85.8 | 195.7 |
| adaptive | 0.988 | 0.765 | 118.4 / 52.4 | 0.010 / 0.019 | 97.7 | 224.8 |
| lif | 0.560 | 0.374 | 115.4 / 55.7 | 0.006 / 0.010 | 85.6 | 49.7 |
| echo | 0.471 | 0.418 | 113.9 / 56.5 | 0.003 / 0.007 | 69.4 | 793.3 |

| Width-128 workload | End to end / simulation (s) | End-to-end updates/s | Fit (s) | Score (s) | Covariance plus other work (s, upper bound) | Checkpoint / compressed witness write (s) | Worker peak (MiB) | Checkpoint (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Panel C | 4.307 / 3.381 | 6.90 M | 0.077 | 0.142 | 0.252 | 0.226 / 0.026 | 211.0 | 91.56 |
| Panel D | 3.652 / 2.860 | 8.14 M | 0.067 | 0.133 | 0.209 | 0.183 / 0.022 | 199.5 | 91.56 |
| Panel nonlinear | 1.143 / 0.436 | 26.01 M | 0.062 | 0.126 | 0.204 | 0.102 / 0.017 | 177.9 | 55.77 |
| Panel adaptive | 1.304 / 0.527 | 22.79 M | 0.069 | 0.134 | 0.230 | 0.122 / 0.018 | 196.6 | 64.71 |
| Panel lif | 1.010 / 0.265 | 29.41 M | 0.047 | 0.096 | 0.255 | 0.118 / 0.006 | 175.0 | 55.77 |
| Panel echo | 0.455 / 0.289 | 65.25 M | 0.019 | 0.034 | 0.065 | 0.037 / 0.010 | 88.1 | 18.47 |
| Open C | 3.495 / 3.090 | 8.50 M | 0.018 | 0.026 | 0.115 | 0.119 / 0.022 | 192.0 | 72.66 |
| Open D | 2.976 / 2.628 | 9.99 M | 0.011 | 0.023 | 0.091 | 0.119 / 0.021 | 177.8 | 72.66 |

| Sustained case type | Completed | Worker wall min / median / max (s) | End-to-end median updates/s |
|---|---:|---:|---:|
| 128 C csr | 90 | 3.938 / 3.972 / 4.274 | 7.48 M |
| 128 echo dense | 89 | 0.321 / 0.326 / 0.380 | 91.24 M |
| 128 nonlinear csr | 89 | 0.613 / 0.620 / 0.876 | 47.94 M |
| 64 D dense | 90 | 1.711 / 1.729 / 3.082 | 8.59 M |

The sustained workload executed 9,301,899,264 module-bin updates in 720.040 s of supervisor wall, or 12.92 million end-to-end updates/s including handoffs. The archived dense jobs used separate ridge fits and CSR used shared-factorization heads. The recurrence and simulation columns time the same underlying graph independently of the decoder. Whole-case dense and CSR differences combine both changes and do not estimate a clean layout speedup.

### Fidelity and panel coverage

Each C/D panel records 13 masks, configured native p, spike, K=4 and K=16 fits and the 16-dimensional native p/spike projections. The two stochastic classical panels use the same native tiers. LIF exercises the native tiers for identity checks. Its deterministic p, committed bit and K means are exactly equal on all collected ordinary and replay rows. Echo supplies its continuous native output and a 16-dimensional projection. The full-pool sensitivity uses λ=.01 for the native K=1 p and observation heads where defined. Every full-length head prices ordinary, target and placebo margins. Native prefixes with 256/512 fit rows price training and ordinary scores. The 1,024-row native heads include training and variant scores. The fixed K=1 spike margin, scale and intercept are reused across native p and K=4/16 on ordinary and all logical variants. The checkpoint witnesses contain ordinary outputs and covariance arrays.

The parent is simulated once per eligible input history within a family and mode. It retains the sampled feedback of every neuron. Reuse keys bind the ordered episode IDs and actual input bits in a graph, model, split, mode and coin context. Lag 4 and XOR have identical target/placebo histories. Lag 1 and lag 2 swap the roles of the same histories. The ten logical replay comparisons require six unique trajectory sets. Reusing them preserves role, donor and denominator keys and separate decoder score calls. A physically realizable single-run observation uses the natural committed bit. Exact p, XYZ and extra conditional terminal copies are simulator-privileged.

Both natural modes retain the separate external-only terminal read on the original pre-bin state. Open loop removes recurrent feedback throughout the 24 bins. Zero-coefficient multiplication was eliminated only in that mode and matched its reference run. Dense and CSR use identical graph weights and causal orientation. The new closed CSR cases compared archived full sampled-bit digests where defined and continuous echo witnesses. The preflight and after-run audit independently check ordinary outputs and reordered partial-batch dense replays. Each repeated-input panel prices the within-input p/spike covariance, conditional Bernoulli coin contribution and fixed-head signal-aligned variance where applicable. With 64 backgrounds and eight histories each, the covariance rank bound is 448 before the width limit. The K=1 fixed-first-bit variance is zero up to roundoff. The result writer used the same key for covariance seconds and the diagnostic payload. The covariance results survived and the complete worker wall includes their computation. The standalone timer is unavailable. The tabulated bound subtracts only independently timed, disjoint work from the complete worker wall and includes covariance, transforms, validation and other unseparated overhead. The forecast carries the entire bound. No covariance pattern from these dummy fits is scientific evidence. [Validation fixtures](../tests/test_scaling.py) · [Extension fixtures](../tests/test_scaling_extension.py) · [Archive verification](../scripts/phase03a_extension_audit.py)

Width-128 preflight reported zero dense-versus-CSR residuals for drive, observed output, state and probability on the addressed, reordered and partial-batch trace fixture. Zero-feedback bypass also matched both open-loop traces exactly. The after-run archive audit verified 60 logical dense replay samples across the six families and all ordinary panel witness tiers against the archive. The maximum ordinary-tier residual was 0. The largest solver-margin difference in the run was 4.21e-12. The short panels and open controls checked 253 shared-versus-separate score sets and 0 tied binary decisions. The tracked test suite passed 40 tests. The successful archive audit and test pass used 9.045 s elapsed. The suspend-inclusive upper bound through reconciliation was 129.213 s, including intervening review and edits. Earlier audit passes identified the covariance timer collision, corrected the resource field location and retained the failed uniform slowdown stress screen. The benchmark records were unchanged.

## Resource forecast

The mandatory distinct-model roster is 34 cells per draw. C and D each use four actual widths and two feedback modes, the four independent families each use four natural closed widths, and reset uses two width-16 modes. The six fixed-parent panels are integrated into the width-128 natural closed cells. The six fresh development draws have 1,024 fit plus 2,048 validation episodes, with an embedded 1,024-score precision subset. The 16 later independent draws retain 1,024 fit plus 1,024 scores. Each draw is a complete keyed unit. Both cohorts keep the same full fit size. The exact task labels, counts, controls, scientific storage, and analysis manifest would be supplied by a separate prospective study driver.

Projection takes the slower observed baseline stage envelope and applies the largest sustained slowdown for the corresponding stage group versus the early mixed cases. The multipliers are 1.65× for dynamics, 7.65× for decoding, 5.10× for archive and overhead, and 1.78× on fixed allowances. A further 2× margin applies to all terms. Simulations and replay-dependent scores budget the full possible eligibility at each size. Sizes below 128 use the slower archived closed layout and separately add decoder costs for the additional masks. Open 16/32/64 uses the larger stage by stage of that closed proxy and 128 open. Smaller independent score sizes retain conservative observed floors. Numerical fit and archive runtimes for the 128 cells are directly measured at the development fixture size. The scientific signed record packing and per-draw manifest operations use explicit engineering allowances pending timing on a production driver. Keep one rolling checkpoint cell at a time and release it only after the durable compact scientific record is verified. The disk scenario retains the pilot files, allows 64 MiB per draw for compressed predictions/ties, sampled witnesses and metadata, 256 MiB for ancillary files and twice the largest measured temporary checkpoint. It also carries a 1.25 GiB prior-project allowance against the same cap.

| Proposal or envelope | Forecast |
|---|---:|
| One complete development draw at 1,024 fit / 2,048 score | 719.6 s |
| Six development draws including one-time QA allowance | 1.233 h |
| One complete independent draw at 1,024 fit / 1,024 score | 478.2 s |
| Sixteen independent draws including one-time QA allowance | 2.159 h |
| Largest single cell across both envelopes | 65.7 s |
| Largest development family over six draws, plus phase overhead | 25.6 min |
| Largest independent seed/family including phase overhead | 4.6 min |
| Project disk including prior allowance, rolling scratch and retained extension | 3.69 GiB |
| Total with history, QA, proposed workloads and 18 h unchanged reserves | 23.448 h |

An additional uniform stress scenario applies the 7.65× decoder outlier to every stage before the 2× margin. It prices development at 3.939 h and independent validation at 6.985 h, exceeding both phase limits. The large ratio came from a short width-64 D decoder stage. It is retained as a stress case. The admission recommendation uses the measured slowdown of each relevant stage group. If comparable slowdowns spread across simulation and other stages on the next authorized workload, stop and return for review.

The previously reconciled history and reserves were 19.812 h. Charging the actual inclusive window and the conservative QA interval puts the current total at 20.057 h. The arithmetic balances are 16.235 h in the inherited development allocation and 2.955 h under the tighter study-specific ceiling. Planning against the full 30-minute cap without post-window QA leaves 15.980 h and 2.700 h, respectively. Retain the cap-based planning balance of approximately 2.70 h, with separate QA charged against it. The 30 h locked allocation and 10 h audit plus 8 h contingency reserves stay in their original categories. The old endpoint evaluation is inactive. Neither balance authorizes more work.

## Protocol findings and open decisions

| Independent finding | Disposition in the proposal |
|---|---|
| Fixed-history and natural scaling | Natural and fixed windows now define mask weights, ordered hashes, matching within width and a descriptive contrast. At 128 the full natural and fixed views share trajectories. Natural scaling also changes the recurrent dynamical system. |
| Shot conventions | The primary keeps the committed bit. Complete repeated K-tuples have conditional variance V/K. With the actual first bit held fixed, the conditional variance is (K−1)V/K². Budget natural network measurements, exposed bits and actual extra synthetic draws separately. |
| Exact and independent controls | Retain paired C/D and independent oracle equivalence, both open arms, the terminal-only drive, both resets and all independent classical controls. Count, current symbol, rate, delay-line and XOR stress comparisons remain in the proposed matrix. |
| Matched decoders | Document active columns, rank tolerance, df, deterministic ties, fit-only transforms, prefix/penalty scope, projected heads, full variant scoring and the same-head variance calculation. Price them at the specified fixture size. |
| Compensation meaning | A paired interval must support closure >2 pp, actual spike gain >2 pp and probability gain >−2 pp jointly. A recovery-of-deficit claim also requires a positive starting gap. Show the four absolute accuracies and all signed arm/lag components. A gap sign reversal or an arm-concentrated gain is disclosed and receives the correspondingly limited claim. |
| Experimental unit and precision | Retain six fresh development draws and 16 fresh independent draws. Use paired t intervals for decisions plus 20,000 whole-vector bootstrap draws and report signs, leave-one-out sensitivity, floor, ceiling and task-specific swap checks. Keep the fixed thresholds and suspend inference for an incomplete roster. |

At 16 independent draws the nominal t half-width is 0.533 times the paired SD. A 2 pp half-width requires SD ≤3.75 pp for the closure and both gains. With six development draws, the one-sided normal-theory 95% upper SD is about 2.09 times the observed sample SD. The nested development cohort will estimate dispersion at the intended evaluation size. The fixture has no scientific paired SD, competence result, floor or ceiling verdict. Decisions near any threshold may remain unresolved even at the target precision. All replications and essential controls remain in scope. Threshold approval and an independent disposable rehearsal of the signed analysis, rejection of incomplete or mismatched rosters and verification of the future immutable manifest remain review requirements. [Protocol and stopping rules](../MECHANISTIC_PROTOCOL.md#replication-admission-and-stop-rules)

## Scientific limitations and publication

The feasibility extension establishes resource and numerical evidence on this M2 and fixture. It cannot show that added observed units recover temporal signals, that compensation depends on coherence, or that the simulator has a quantum advantage. C versus boundary-dephased D includes changes to the sampled recurrent history. A borrowed conditional state and exact p are diagnostic access. Device preparation, repeated full-shot effort, backaction, qubit growth and wider population scaling each need their own evidence.

Storage and readout accessibility, finite-measurement loss, temporal response visibility and single-shot spiking with persistent quantum memory already have direct precedents. The plausible contribution is a paired observation-population comparison on the same sampled histories alongside natural width scaling, explicit terminal-bit accounting and exact-equivalence and independent classical controls. Priority remains unresolved. Flat, widening or inconclusive gaps are interpretable within the constraints of the proposed controls and precision rules. Publication would require new scientific evidence, independent verification, human review, external scientific feedback and separate approval. December 10 remains a desirable progress milestone. [Keenan and Zambrini v3](https://arxiv.org/abs/2608.07677v3) · [Peng v1](https://arxiv.org/abs/2609.29570v1) · [Cao et al. v1](https://arxiv.org/abs/2609.23429v1) · [Chen et al. v3](https://arxiv.org/abs/2506.21324v3)
