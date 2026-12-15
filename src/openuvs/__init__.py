"""OpenUVS - An evaluation and reproducibility toolkit for Unsupervised
Video Summarization (UVS).

Current public release (v1.1.0). Implemented components:

Core toolkit (since v0.5.0): Dataset Registry (registration, validation,
persistence), Prediction Import (DSNet, CA-SUM, VASNet-XAI-SUM schemas),
Human-Reference Aggregation, Random-Baseline generation, Metric Engine
(S/F/H/PoR/PoH), Protocol Configuration (fingerprinting and 4-level protocol
compatibility), Sensitivity Analysis (nested-bootstrap PoR uncertainty,
aggregation-convention sweeps), Reproducibility Auditor (5-dimension
provenance audit), and the `video_evaluation`/`score` CLI orchestration for
one video at a time.

Ecosystem layer (v1.1.0): model registry (metadata only), adapter registry
(three built-in adapters plus contributor-registered adapters), prediction
submission (structural validation and hashing), versioned immutable protocol
registry, three-class comparability assessment (fully, partially, not
comparable), batch execution over a submission, a persistent tamper-evident
experiment registry, and comparison reports that never rank models.

Not implemented: a public or hosted catalogue (all registries are local JSON
files), automatic discovery or download of models, training of any model,
independent reproduction of any method, and any ranking of methods. See
README.md and the Phase 4 KNOWN_LIMITATIONS.md for the current, complete
scope and limitations.

This package depends on the Python standard library plus numpy and h5py
(both required runtime dependencies; h5py is imported lazily where used).
"""

__version__ = "1.1.0"
