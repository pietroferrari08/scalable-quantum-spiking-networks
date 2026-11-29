# Release readiness and human authorization

The scientific programme is complete. The final scientific review approved it with specific release corrections. Version `1.0.0-rc.1` preserved the verified scientific baseline and two evidence attachments. Ferrari Pietro authorized the public `v1.0.1` release on 29 November 2026. [Final scientific review](FINAL_SCIENTIFIC_REVIEW.md) · [Scientific report](../SCIENTIFIC_REPORT.md)

## Release corrections

| Review item | Candidate remediation |
|---|---|
| Portable, checksummed evidence | Separate confirmation and development assets. Retain original HDF5 bytes and confirmatory result markers, archive provenance, freeze/registry links, checksums, recovery and figure inputs. The count-only and full audit commands use a fresh output path. [Asset index](../release/ASSETS.json) · [Reproduction instructions](../REPRODUCIBILITY.md) |
| Obsolete entry point and documentation | The public README summarizes the signed result, closed original endpoint, 16 independent draws, failed compensation, lag-1 ceiling and exact dephased control. The scientific report, progressively worked theory guide and phased reproducibility instructions link results to stored evidence and code. [Theory guide](../THEORY_GUIDE.md) |
| Rights, ownership and privacy | The candidate identifies third-party attribution and separates original code, prose, figures and data terms. It excludes working Git history and uses sanitized operational copies with original hashes. Human approval of rights and attribution remains open. [Notices](../NOTICE.md) |
| Contributions and scientific review | The contribution statement distinguishes supervisor decisions, Codex work, the independently addressed synthetic cohort and the limits of review using shared evidence. [AI contribution statement](../AI_AUTONOMY_REPORT.md) |
| Peak memory and timing | Production 405.4 MiB conservative worker/supervisor bound and postflight 440.3 MiB measured child peak are separate. Wall-clock limits, observed values, planning forecasts, energy and human labour status are explicitly labelled. [Resources](../SCIENTIFIC_REPORT.md#scope-and-computation) |
| Figures | The release summary annotates the signed pooled interval, ±2 pp thresholds and pointwise delay comparisons for n=16 confirmation and n=6 development. The temporal profile caption documents the axis clipping and the D lag-1 upper t limit of 100.02%. [Headline figure](figures/release-summary.svg) · [Figure interpretation](../SCIENTIFIC_REPORT.md#findings) |

## Clean-checkout verification completed

**Verdict. Technically ready for human publication authorization.** The sanitized immutable source root is `ad009beafe24b43a2a7b19d71f02f425a579a90d`. A fresh clone from its local Git bundle started and ended clean. On arm64 macOS, a fresh CPython 3.13.7 environment installed the pinned dependencies and `pip check` found no broken requirements. The count-only route ran with site-package loading disabled. It checked 483,840 rows, reconstructed 45 paired component vectors, reproduced both lag-1 guards and regenerated the release SVG. The full route checked all 544 confirmatory and 204 development archives. It reconciled 467,189,688 confirmation decisions and 1,341,440 saved-model witness decisions, checked 76,538,080 additional decisions on the 12 closed-loop development parents, and reproduced the frozen inference, both development contrasts, secondary diagnostics, count stream and four historical confirmatory SVGs. All 48 tests passed. [Machine verification record](../release/VERIFICATION.json) · [Test transcript](RELEASE_TESTS.txt)

The exact successful clean-checkout commands are given in the reproduction guide. The count-only, full archive and test commands took 1.12 s, 60.28 s and 7.21 s elapsed. The first staging pass exposed a missing return field and a JSON key-type mismatch in the release verifier. Both were corrected before the verified snapshot was built. The earlier HDF5 check took 46.94 s of CPU time with a long interrupted host interval. No scientific cell was rerun.

| Local release artifact | Bytes | Contents |
|---|---:|---|
| `sqsn-1.0.0-rc.1-confirmation.tar` | 948,930,560 | 544 original compressed HDF5s, 544 original result markers, checksummed registry, closure and recovery records, figure inputs and per-member manifest |
| `sqsn-1.0.0-rc.1-development.tar` | 381,143,040 | 204 byte-restorable HDF5s, matched result markers, split and event records, figure inputs and per-member manifest |
| `sqsn-1.0.0-rc.1-source.bundle` | 14,342,043 | Single sanitized Git root and its tracked source |
| `sqsn-1.0.0-rc.1-source.tar.gz` | 14,328,048 | Portable source tree at the same root |

The two evidence assets total 1,330,073,600 bytes. The source bundles remain in `.phase05/` and the evidence assets in `.phase05/evidence/` under private local custody. The raw datasets, production archive and working Git history remain preserved. The local release handoff records the verified snapshot hash and outputs separately from the snapshot it describes. [Evidence SHA-256s](../release/SHA256SUMS) · [Source SHA-256s](../release/SOURCE_SHA256SUMS)

## Phase 05B manuscript extension

The proposed public package adds a two-column manuscript and its complete LaTeX source, bibliography, six vector figures, supplementary derivations and paired draw table. The manuscript has 15 pages. Main text ends on page 13, where references begin. Supplementary material occupies pages 14–15. A fresh proposed package compiled with pdfLaTeX and BibTeX, with identical extracted text and resolved citations, equations and cross-references. All manuscript inventory hashes matched. The rendered pages were inspected for diagram flow, plot labels, table alignment and bibliography layout. The figure-conversion inputs and paired vectors match the verified snapshot hashes. [Manuscript PDF](../paper/manuscript.pdf) · [Compilation instructions](../paper/README.md) · [Manuscript inventory](../release/MANUSCRIPT.json)

The documentation build uses the immutable scientific baseline `ad009beafe24b43a2a7f0ae6ffd45d42882d02de`. The manuscript and proposed release inventory are additions for a future documentation successor. The original evidence checksums and release candidate remain intact. The draft uses a project label pending an approved human byline and explicitly identifies the review as AI-based. Human approval is still required for the exact manuscript and claims, author names and order, funding and interests, rights and attribution, privacy, and the external release. No new scientific analysis or simulation was run.

## Remaining limitations

Saved features for each fitted representation include a 64-episode witness per tier. The archives preserve full packed decisions, saved model parameters and raw inputs. Clean-checkout verification goes from saved artifacts to results. Independent full re-simulation on another platform, third-party implementation review and human scientific review remain open. The closed synthetic confirmation and development evidence stay separate. Original SHD audio or dataset archives are not release assets.

## Proposed public layout and releases

The new Git root contains the documentation, pinned dependencies, implementation, tests, compact evidence records, figure sources and SVGs. The two lossless cohort bundles accompany the Git release alongside `SHA256SUMS`, with the per-file manifests inside. If mirrored elsewhere, keep the same bytes, version and checksums and record the persistent location. The internal repository, raw operational records, partial worker outputs and disposable rehearsal and feasibility payloads stay under private custody. [Asset index](../release/ASSETS.json) · [Provenance](../release/PROVENANCE.json)

## Final editorial review and publication approval

The supervisor reported that a separate ChatGPT session accepted the manuscript and reproduced the primary paired Student intervals from the rounded Table 4 values. The editorial refinement names the framework, the fixed-history method and the fresh-draw confirmatory finding in the Introduction. The subtitle and Methods identify the confirmation as a simulation within the same project. Figure revisions improve contrast, typography and labels while preserving archived plot coordinates. The target table, held-out episode wording and simulator resampling terminology are corrected. [Final editorial PDF](../paper/manuscript.pdf) · [Inventory](../release/MANUSCRIPT.json)

## Public release

Ferrari Pietro is the sole human author under the label Independent Research Project. He declared no external funding and no competing interests and authorized MIT for original code and CC BY 4.0 for original content and synthetic evidence. The manuscript retains the full AI disclosure and third-party attribution. The release uses a new sanitized Git root and unchanged evidence archives. [Public repository](https://github.com/pietroferrari08/scalable-quantum-spiking-networks) · [v1.0.1 release](https://github.com/pietroferrari08/scalable-quantum-spiking-networks/releases/tag/v1.0.1)
