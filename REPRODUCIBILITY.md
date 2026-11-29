# Reproduce the research release

The [v1.0.1 release](https://github.com/pietroferrari08/scalable-quantum-spiking-networks/releases/tag/v1.0.1) preserves the verified scientific baseline. The scientific production freeze was `49f7c57efa6dbd4604f9933f5b87d4a8181b37f5`, the closed run was recorded at `4b4f21458b51c5ff5a5b582b2f3031dff0d2fae8`, and the final AI-assisted review at `1c8e7bc80d71`. These are historical revision identifiers. The sanitized release checkout has its own Git root. Verification checks the frozen files by SHA-256 from the release checkout. [Freeze](reports/PHASE_04B_FREEZE.json) · [Final scientific review](reports/FINAL_SCIENTIFIC_REVIEW.md)

## 1. Check the result with counts only

Run from the root of an extracted source distribution or a Git checkout with CPython 3.13. No pip packages or evidence downloads are needed for these commands.

```sh
python3 scripts/release_audit.py counts --out verification-counts
```

The command requires a fresh output path. It reads the checked-in keyed CSV, verifies its digest, rebuilds the signed paired primary and component vectors, and checks the count baseline, lag-1 14-of-16 rule and compensation guards. It writes `count-audit.json`, `audit.json` and `release-summary.svg`. This route verifies reported arithmetic given the exported counts. Use the full route to verify the individual predictions that produce those counts.

## 2. Install the numerical environment

Use a fresh CPython 3.13 environment. The clean installation was exercised on arm64 macOS. Other OS and architecture combinations require compatible builds of the pinned packages. The complete dependency pin file covers the tests, including optional SHD-related PyTorch code. For the full read-only evidence route alone, install just NumPy, SciPy and h5py at the same pinned versions.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 \
  .venv/bin/python -m unittest discover -s tests -v
```

For a read-only installation without the optional supervised models:

```sh
.venv/bin/python -m pip install numpy==2.3.5 scipy==1.16.3 h5py==3.15.1
```

The production lab runner requires a boot-bound watchdog, historical runtime fingerprint and supervisor records. The release verifier uses explicit paths and the frozen analytical functions, with numerical tolerance for compatible library builds. None of these commands dispatches the historical production runner.

## 3. Obtain and verify the evidence assets

Download the two evidence archives from the [v1.0.1 release](https://github.com/pietroferrari08/scalable-quantum-spiking-networks/releases/tag/v1.0.1). Their original filenames and internal schema identify the previously verified archives. v1.0.1 preserves those bytes. The [asset index](release/ASSETS.json) and [evidence checksums](release/SHA256SUMS) identify both files.

| Asset | Contents |
|---|---|
| `sqsn-1.0.0-rc.1-confirmation.tar` | All 544 original compressed HDF5 payloads and unchanged result markers. Includes registry, event and closure records, recovery, sanitized freeze/custody/provenance copies and figure inputs. |
| `sqsn-1.0.0-rc.1-development.tar` | All 204 mechanistic development HDF5s, compressed losslessly with raw SHA-256 preserved, plus their result markers, development inventory, execution metadata, figure inputs and split registration. |

Each tar includes a member manifest. Worker commands are made portable and host, boot and private runtime fields are removed from derivative metadata. Historical raw metadata hashes are retained in the asset manifests and [public provenance index](release/PROVENANCE.json). Original scientific payloads, private operational records, the partial worker payload and feasibility/rehearsal archives remain preserved by the project. The latter describe aborted or non-scientific cases. Compact earlier scientific and SHD derivative records are included in `reports/`. The raw SHD data remain with the [dataset source and terms](https://zenkelab.org/resources/spiking-heidelberg-datasets-shd/). [Official training manifest](reports/PHASE_01_SHD_MANIFEST.json)

With the two `.tar` files next to the source or in an `assets/` directory, run the following using their released checksums:

```sh
confirmation=assets/sqsn-1.0.0-rc.1-confirmation.tar
development=assets/sqsn-1.0.0-rc.1-development.tar
confirmation_sha=$(awk '/-confirmation.tar$/ {print $1}' release/SHA256SUMS)
development_sha=$(awk '/-development.tar$/ {print $1}' release/SHA256SUMS)
python3 scripts/release_audit.py extract --asset "$confirmation" --sha256 "$confirmation_sha" --out evidence-confirmation
python3 scripts/release_audit.py extract --asset "$development" --sha256 "$development_sha" --out evidence-development
.venv/bin/python scripts/release_audit.py full --confirmation evidence-confirmation \
  --development evidence-development --out verification-full
```

Reserve several GiB for both downloads, their extracted compressed archives, the environment and regenerated outputs. Individual HDF5s are restored in bounded scratch space. The extractor checks the tar fingerprint, distribution manifest and safe paths. The full route verifies members against the scientific inventory, binds draw/mask/replay identities, restores original HDF5 bytes, recounts decisions, reapplies stored fitted heads to archived witnesses, recomputes the registered intervals and secondary outputs, and compares figures. With the optional development path, it verifies all raw archive checksums, audits the 12 parent C/D archives used in the development comparison and reproduces the full and nested development contrasts. The audit leaves inputs read-only and writes results to `verification-full/`.

A watchdog interruption during R16 left one partial work product privately. The same frozen run resumed with 512 verified checkpoints and ended with 544 complete cells. The production descriptive exporter needed an adapter to forward the readout selector under its existing keyword name. The primary uses its separate registered implementation. [Interruption record](reports/PHASE_04B_INTERRUPTION.json) · [Reporting adapter](scripts/phase04b_export.py)

## Result-to-source map

| Result | Inputs and code |
|---|---|
| Registered closure, guards, development comparison | [Paired vectors](reports/PHASE_04B_STATISTICS.json), [keyed counts](reports/PHASE_04B_COUNTS.csv.gz), [frozen inference](sqsn/confirmatory.py), [count audit](scripts/release_audit.py) |
| Main reader summary | [SVG](reports/figures/release-summary.svg), [figure source](scripts/release_figures.py) |
| Absolute temporal profiles and natural scaling | [Temporal profiles](reports/figures/phase-04b-temporal.svg), [scaling curves](reports/figures/phase04b_scaling.svg), [regeneration](scripts/release_audit.py) |
| Dimensionality and sampling | [Population figure](reports/figures/phase04b_population.svg), [diagnostics inputs](reports/PHASE_04B_DIAGNOSTICS.json), [diagnostics code](scripts/phase04b_diagnostics.py) |
| Scientific cell and fitted-head audit | [Archive inventory](reports/PHASE_04B_ARCHIVES.json), [independent count and archive reader](scripts/release_audit.py), [reference predictions](sqsn/population_stats.py) |
| Original and nested development | [Development estimates](reports/PHASE_03B_RESULTS.json), [development bundle](release/ASSETS.json), [matched statistics](sqsn/population_stats.py) |

Full packed predictions and counts permit recounting all score decisions. Full numerical feature rows are retained for 64-episode witnesses per tier. Exhaustive cross-platform re-simulation and alternative independent implementation are outside the clean-checkout verification reported here. [Release readiness](reports/RELEASE_READINESS_REPORT.md)
