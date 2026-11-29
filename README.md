# Scalable Quantum Spiking Neural Networks

Can observing more spiking modules recover temporal signal that a simulator can read from exact firing probabilities? This research project compares the two readouts on the same recurrent histories, then measures what happens when the network itself grows. The modules exchange causal classical spikes. Every experiment ran on a classical CPU.

**Confirmation on fresh matched draws.** Increasing the observed population from 16 to 128 on fixed width-128 histories improved spike decoding by **6.30 percentage points** and exact-probability decoding by **10.96 points**. The gap widened by **4.66 points** (paired 95% CI 3.83–5.49). The gap widened in all 16 fresh, matched joint draws evaluated under the frozen project protocol. The registered compensation criterion failed. Lag 1 narrowed near the exact-probability ceiling, while lags 2, 4 and 8 widened. The dephased arm uses an exact classical diagonal transition kernel and also showed widening. [Scientific report](SCIENTIFIC_REPORT.md)

![The registered pooled closure estimate and four delay-specific comparisons](reports/figures/release-summary.svg)

The original delayed-XOR and lag-1 spike endpoint investigations ended at their development gates. The subsequent study registered a separate mechanistic estimand and confirmed it on fresh synthetic draws. Spiking Heidelberg Digits contributed training-only development diagnostics. [Original protocol](EXPERIMENT_PROTOCOL.md) · [Mechanistic protocol](MECHANISTIC_PROTOCOL.md) · [Frozen confirmatory protocol](reports/PHASE_04B_FROZEN_PROTOCOL.md)

## Verify the result

With CPython 3.13, from the repository root:

```sh
python3 scripts/release_audit.py counts --out verification-counts
```

This path needs only the standard library and the tracked count export. It reconstructs the paired primary and lag-1 guards and regenerates the headline SVG. The [reproducibility guide](REPRODUCIBILITY.md) covers dependencies, tests, portable evidence assets and verification against saved decisions and fitted decoder witnesses.

## Read the project

- [Research manuscript (PDF)](paper/manuscript.pdf) presents the simulation framework, the fixed-history method and the paired results from fresh matched draws. [LaTeX sources and compilation instructions](paper/README.md)
- [Scientific report](SCIENTIFIC_REPORT.md) for the study design, measured results and limitations.
- [Theory guide](THEORY_GUIDE.md) for the circuit, conditional measurement, exact classical comparison and paired estimand.
- [AI contribution and review statement](AI_AUTONOMY_REPORT.md) for responsibility, tool use and review limits.
- [Future work](FUTURE_WORK.md) and [roadmap](RESEARCH_ROADMAP.md) for the proposed Information-Aware Learning programme.
- [Citation metadata](CITATION.cff) and [rights and attribution](NOTICE.md) for release terms and third-party credit.

`sqsn/` contains the models and statistical routines, `scripts/` contains the verification and figure commands, `tests/` contains disposable validation fixtures, and `reports/` contains protocols, review and machine-readable results. The separate evidence assets hold the 544 confirmation and 204 development cell archives.

**v1.0.1** by Ferrari Pietro, Independent Research Project. The manuscript has not undergone human peer review or independent external replication. The [GitHub release](https://github.com/pietroferrari08/scalable-quantum-spiking-networks/releases/tag/v1.0.1) includes the manuscript, LaTeX sources, figures, evidence and checksums. Original [software](LICENSE) uses MIT. Original [content and synthetic evidence](LICENSE-CONTENT.md) use CC BY 4.0. [Manuscript inventory](release/MANUSCRIPT.json)
