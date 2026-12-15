# OpenUVS ecosystem layer (version 1.1.0)

OpenUVS remains software and evaluation infrastructure. It is not a summarization model, a trainer, a ranking authority, or an established community standard. The ecosystem layer is additive: the scoring engine (metric computation, human-reference aggregation, random baseline) is unchanged from the 1.0.0 toolkit, and the batch runner is tested for exact equality with the single-video path.

## Components

### A. Model and prediction contribution
- **Model registry** (`model_registry.py`): metadata records (identifier, version, adapter, supervision, feature backbone, training conditions, checkpoint SHA-256, upstream citation, URL and licence, contributors). Registered models have status `registered`, which asserts nothing about quality.
- **Adapter registry** (`adapters.py`): an adapter is a loader that returns one finite 1-D score array per sampled position, plus a file-name convention. Three adapters are built in (DSNet, CA-SUM, VASNet-XAI-SUM). Custom adapters are registered through the Python API.
- **Prediction submission** (`submissions.py`): structural validation only (file names, loadability, length against the dataset, hashes). A passing submission has status `structurally_valid`. This is not evidence of provenance, correct training or reproducibility.

### B. Versioned protocol registry
`protocol_registry.py` stores immutable protocol profiles per (identifier, version): dataset and version, partition family, split-set hash, aggregation convention (average or maximum, both explicit), summary budget, segmentation, metric set, random-baseline settings and software version. Each profile has a SHA-256 fingerprint, verified on load.

### C. Evaluation and compatibility
- **Batch runner** (`batch.py`) evaluates every video of a submission under a protocol. Per-video failures are recorded and the run is marked incomplete rather than hidden. It refuses a protocol field the engine cannot honour.
- **Comparability** (`compatibility.py`) classifies a pair of experiments as fully, partially or not comparable (rules below).

### D. Reproducible records
- **Experiment registry** (`experiment_registry.py`): each record carries a content hash that `verify()` recomputes, so edits are detectable. This is tamper evidence, not tamper prevention.
- **Comparison report** (`comparison.py`): a side-by-side table with pairwise comparability, the differences to disclose, and fixed caveats. It never ranks.

## Comparability rules (author-designed, unit-tested, not externally validated)
- **Not comparable**: the existing protocol compatibility level is 4, or any hard field differs (dataset name or version, summary budget, segmentation, metric set, random-baseline algorithm or budget rule).
- **Fully comparable**: protocol level 1, and every model-side factor (adapter, backbone, supervision, training conditions, implementation version) is known and equal, and checkpoint hashes are recorded for both.
- **Partially comparable**: everything else, with each difference listed for disclosure.

## Three levels of comparative evidence
1. Published-score comparison (numbers copied from papers).
2. Same-protocol comparison (the same evaluation protocol and engine). OpenUVS can support this, and only when protocol level is 1 and the class is not "not comparable".
3. Independent head-to-head reproduction under controlled conditions. OpenUVS never establishes this.

Level 2 does not guarantee identical training conditions, supervision, feature representations or checkpoint provenance.

## Current versus future
Current (1.1.0): everything above. Not implemented: a public or hosted catalogue, automatic model discovery or download, a contributor validation pipeline for adapters and protocols, training, independent reproduction, ranking, a standalone report generator, a graphical interface. Any community-scale use of the registries is a future direction, not a present fact.

Workspaces are local JSON files (`models.json`, `protocols.json`, `submissions.json`, `experiments.json`); nothing is uploaded anywhere.
