# OpenUVS ecosystem layer (version 1.1.0, with unreleased additions)

The ecosystem layer was released in 1.1.0. Work since then (split manifests with coverage accounting, two separate hashes per record, data-only adapters, comparability assessed from stored records) is in the repository but **unreleased**; it is proposed as version 1.2.0 and the package version is still 1.1.0. Items from that work are marked *(unreleased)* below.

OpenUVS remains software and evaluation infrastructure. It is not a summarization model, a trainer, a ranking authority, or an established community standard. The ecosystem layer is additive: the scoring engine (metric computation, human-reference aggregation, random baseline) is unchanged from the 1.0.0 toolkit, and the batch runner is tested for exact equality with the single-video path.

## Components

### A. Model and prediction contribution
- **Model registry** (`model_registry.py`): metadata records (identifier, version, adapter, supervision, feature backbone, training conditions, checkpoint SHA-256, upstream citation, URL and licence, contributors). Registered models have status `registered`, which asserts nothing about quality.
- **Adapter registry** (`adapters.py`): an adapter is a loader that returns one finite 1-D score array per sampled position, plus a file-name convention. Three adapters are built in (DSNet, CA-SUM, VASNet-XAI-SUM). Custom adapters can be added in two ways: as a data-only declarative specification from the command line *(unreleased)*, or as a Python class through the API. The command line never imports or runs user code.
- **Prediction submission** (`submissions.py`): structural validation only (file names, loadability, length against the dataset, hashes). A passing submission has status `structurally_valid`. This is not evidence of provenance, correct training or reproducibility.

### B. Versioned protocol registry and split manifests
`split_manifest.py` *(unreleased)* defines a sealed manifest that lists the test (and optionally train and validation) video identifiers of one split, with a SHA-256 over its sorted contents. A protocol may pin one. Coverage is then computed, never assumed: `complete`, `partial`, `incomplete_failures`, `coverage_unverified` (no manifest) or `invalid`.

`protocol_registry.py` stores immutable protocol profiles per (identifier, version): dataset and version, partition family, split-set hash, aggregation convention (average or maximum, both explicit), summary budget, segmentation, metric set, random-baseline settings and software version. Each profile has a SHA-256 fingerprint, verified on load.

### C. Evaluation and compatibility
- **Batch runner** (`batch.py`) evaluates every video of a submission under a protocol. Per-video failures are recorded and the run is marked incomplete rather than hidden. With a split manifest, duplicate or unexpected videos stop the run and missing videos stop it unless `--allow-partial` is given, in which case the record is marked partial. Without a manifest the expected video set is unknown, so the record is `coverage_unverified` and never complete. It refuses a protocol field the engine cannot honour.
- **Comparability** (`compatibility.py`) classifies a pair of experiments as fully, partially or not comparable (rules below). After 1.1.0 *(unreleased)* it is assessed from the stored experiment records, not only from protocol and model metadata.

### D. Reproducible records
- **Experiment registry** (`experiment_registry.py`): each record carries two hashes *(unreleased)*: an **identity hash** over the declared inputs only (so the same declared experiment has the same identity) and a **record integrity hash** over the whole stored record (so any edit is detectable). `verify()` recomputes both. This is tamper evidence, not tamper prevention. Records written by 1.1.0 use the older layout and are refused with a message to re-run `batch-run`.
- **Comparison report** (`comparison.py`): a side-by-side table with pairwise comparability, the differences to disclose, and fixed caveats. It never ranks.

## Comparability rules (author-designed, unit-tested, not externally validated)
- **Not comparable**: the existing protocol compatibility level is 4, or any hard field differs (dataset name or version, summary budget, segmentation, metric set, random-baseline algorithm or budget rule). From the stored records *(unreleased)*, also: a failed integrity check, a different dataset name or reference file hash, different split manifests, or different evaluated video sets.
- **Fully comparable**: protocol level 1, and every model-side factor (adapter, backbone, supervision, training conditions, implementation version) is known and equal, and checkpoint hashes are recorded for both.
- **Partially comparable**: everything else, with each difference listed for disclosure. From the stored records *(unreleased)* this includes a different split index, aggregation, trials or seed, a different scoring implementation version, partial coverage, or a fact that was never recorded (for example a missing manifest).

## Three levels of comparative evidence
1. Published-score comparison (numbers copied from papers).
2. Same-protocol comparison (the same evaluation protocol and engine). OpenUVS can support this, and only when protocol level is 1 and the class is not "not comparable".
3. Independent head-to-head reproduction under controlled conditions. OpenUVS never establishes this.

Level 2 does not guarantee identical training conditions, supervision, feature representations or checkpoint provenance.

## Current versus future
Current: everything above (items marked unreleased are in the repository but not in the 1.1.0 release). Not implemented: a public or hosted catalogue, a submission portal, plug-in discovery, automatic model discovery or download, a contributor validation pipeline for adapters and protocols, training, independent reproduction, ranking, a standalone report generator, a graphical interface. Any community-scale use of the registries is a future direction, not a present fact.

Workspaces are local JSON files (`models.json`, `protocols.json`, `submissions.json`, `experiments.json`, `adapters.json`); nothing is uploaded anywhere. The staged direction is in [`DEVELOPMENT_ROADMAP.md`](../DEVELOPMENT_ROADMAP.md).
