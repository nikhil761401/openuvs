"""OpenUVS - An evaluation and reproducibility toolkit for Unsupervised
Video Summarization (UVS).

Current public release (v0.5.0). Implemented components: Dataset Registry
(registration, validation, persistence), Prediction Import (DSNet, CA-SUM,
VASNet-XAI-SUM schemas), Human-Reference Aggregation, Random-Baseline
generation, Metric Engine (S/F/H/PoR/PoH), Protocol Configuration
(fingerprinting and compatibility classification), Sensitivity Analysis
(nested-bootstrap PoR uncertainty, aggregation-convention sweeps),
Reproducibility Auditor (5-dimension provenance audit), and the
`video_evaluation`/`score` CLI orchestration that ties the above together
for one video at a time.

Not implemented: a persisted multi-video run registry (`score` takes
direct file paths), and a separate report-generation system beyond
`score --output PATH`'s own JSON result. See README.md and
KNOWN_LIMITATIONS.md for the current, complete scope and limitations;
see IMPLEMENTATION_CHANGELOG.md for the module-by-module development
history that produced this state.

This package depends on the Python standard library plus numpy and h5py
(both required runtime dependencies; h5py is imported lazily where used).
"""

__version__ = "0.5.0"
