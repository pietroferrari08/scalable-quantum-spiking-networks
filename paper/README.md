# Manuscript build

**Population Scaling and the Stochastic Observation Bottleneck in Quantum Spiking Neural Networks** is a research manuscript by Ferrari Pietro (Independent Research Project). Its subtitle is *A Confirmatory Simulation Study of Temporal Memory Accessibility*. The [v1.0.1 release](https://github.com/pietroferrari08/scalable-quantum-spiking-networks/releases/tag/v1.0.1) contains the official PDF, source and evidence. The verified scientific baseline is source snapshot `ad009beafe24b43a2a7b19d71f02f425a579a90d`.

## Compile from source

Use a TeX Live distribution with `latexmk`, pdfLaTeX, BibTeX, `newtx`, `microtype`, `natbib`, `booktabs`, `caption`, `hyperref` and PGF/TikZ. From the repository root:

```sh
latexmk -cd -pdf -interaction=nonstopmode -halt-on-error -outdir=build paper/manuscript.tex
```

The output is `paper/build/manuscript.pdf`. The checked-in `paper/manuscript.pdf` is the visually inspected build. The bibliography, supplementary source and vector artwork are included. Compilation uses no network service, Python package, raw dataset or scientific execution.

## Optional artwork and table preparation

`prepare_assets.py` applies print typography and contrast to the five archived SVGs and converts them to vector PDFs and formats the existing draw-level data for the supplement. The input hashes are pinned in `supplementary/SOURCE_SHA256SUMS`. This step uses `svglib==2.5.0` and `reportlab==5.1.2` and preserves the archived data coordinates and statistics. The original architecture schematic compiles directly from TikZ.

```sh
python -m pip install svglib==2.5.0 reportlab==5.1.2
python paper/prepare_assets.py --snapshot /path/to/verified/snapshot
```

The `--snapshot` value is the root of a checkout or unpacked source tree. The project root is the default if its archive inputs match the pinned hashes. SVG conversion can change PDF font embedding across platforms. [Release inventory](../release/MANUSCRIPT.json) · [Scientific reproducibility guide](../REPRODUCIBILITY.md)
