# Phase 3 (Models, Protocols and Experiments)

This phase holds the documentation and evidence for the ecosystem layer added in OpenUVS 1.1.0 (and the unreleased additions proposed for 1.2.0): model and adapter registries, prediction submission, versioned evaluation protocols, split manifests, comparability assessment, batch evaluation, experiment records and comparison reports.

The code lives in the installable package, in `src/openuvs/` (this folder holds no code that the package needs). Tests are in `tests/`.

A note on numbering: the original phase plan reserved Phase 3 for a standalone report generator. That generator was deliberately not built (see the Phase 2 and Phase 4 records). Phase 3 now covers models, protocols and experiments, and comparison reports are produced by `openuvs compare`.

| File | What it is |
|---|---|
| [`ECOSYSTEM.md`](ECOSYSTEM.md) | The four components, how they connect, comparability rules, evidence levels, and what is current versus future |
| [`IMPLEMENTATION_EVIDENCE_MATRIX.md`](IMPLEMENTATION_EVIDENCE_MATRIX.md) | Every capability with its status class and the exact evidence behind it |
| [`examples/ECOSYSTEM_WALKTHROUGH.md`](examples/ECOSYSTEM_WALKTHROUGH.md) | A command-line walkthrough from model registration to comparison report |
| Real-data comparison example (1.1.0, kept as generated) | [`ECOSYSTEM_COMPARISON_EXAMPLE.md`](../Phase%204%20%28Validation%20and%20Release%20Evidence%29/reports/ecosystem/ECOSYSTEM_COMPARISON_EXAMPLE.md) |
| Real-data comparison example (after hardening, with split manifests) | [`regression_after_hardening/`](../Phase%204%20%28Validation%20and%20Release%20Evidence%29/reports/ecosystem/regression_after_hardening/) |
| Staged plan | [`DEVELOPMENT_ROADMAP.md`](../DEVELOPMENT_ROADMAP.md) |

## Source modules (in `src/openuvs/`)

`ecosystem_common.py`, `adapters.py`, `split_manifest.py`, `model_registry.py`, `submissions.py`, `protocol_registry.py`, `compatibility.py`, `batch.py`, `experiment_registry.py`, `comparison.py`, `ecosystem_cli.py`.

## What this phase does not do

It does not host a public catalogue, discover or download third-party models, train models, rank methods, or establish independent reproduction. See `ECOSYSTEM.md`.
