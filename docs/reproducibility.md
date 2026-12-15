# Reproducibility

## Per-evaluation provenance (always recorded)

Every `openuvs score` result records, without needing to ask for it:

- SHA-256 of the exact HDF5 reference file used (`h5_file_sha256`).
- SHA-256 of the exact prediction file used (`prediction_file_sha256`).
- The exact random-baseline seed (`algorithm1_seed`) and trial count
  (`n_trials`) used to compute `F`.
- Which evaluation-metric convention (`avg`/`max`) was actually applied.

This means a result can be checked against its own inputs: re-run the
same command against files with the same hashes and the same seed, and
you should get the identical `S`/`F`/`H`/`PoR`/`PoH` values.

## Seed handling

The random-baseline seed is **required**, not defaulted; you must
supply either `--algorithm1-seed INT` directly, or `--seed-registry PATH`
to look it up from a CSV via an exact, non-regenerated row lookup on
`dataset`/`partition_family`/`split_index`
(`random_baseline_engine.SeedRegistryReader`). Supplying neither, or
both, is a hard argparse error before any evaluation logic runs; there
is no silent "pick a seed for me" path.

## The separate Reproducibility Auditor (`openuvs audit`)

`openuvs score` evaluates one video; it does not itself invoke the
Reproducibility Auditor. `openuvs audit` is a separate command that
checks a whole-run provenance record across 5 dimensions, each reported
as `PASS`, `FAIL`, or `INDETERMINATE`. Dimensions 4-5 are **permanently
fixed to `INDETERMINATE` by design**; a `PASS` on dimensions 1-3 is not,
and is never claimed to be, proof that an experiment is scientifically
reproducible or valid. See
[`Phase 1 (Core Toolkit and Packaging)/internal_archive/specs/REPRODUCIBILITY_AUDITOR_SPEC.md`](../Phase%201%20%28Core%20Toolkit%20and%20Packaging%29/internal_archive/specs/REPRODUCIBILITY_AUDITOR_SPEC.md)
for the full 5-dimension definition.

## Validation evidence

This project's own validation of the packaged CLI (225 videos, 30
method/dataset/split combinations, exact agreement with the authors' own earlier
pipeline to floating-point machine epsilon, which is a consistency check and not an independent validation) is documented in
[`../reports/phase4/PHASE4_VALIDATION_REPORT.md`](../Phase%204%20%28Validation%20and%20Release%20Evidence%29/reports/phase4/PHASE4_VALIDATION_REPORT.md),
including the explicit scope and environment caveats (it ran in a
Linux environment with Python 3.10.12, the primary validation environment; the author's earlier verification used a separate native macOS setup).

## Experiment records (version 1.1.0, extended after 1.1.0)

`openuvs batch-run` stores an experiment record. After 1.1.0 (unreleased,
proposed as 1.2.0) each record carries two different hashes. The **identity
hash** covers only the declared inputs (model, submission and per-video
prediction hashes, adapter, protocol fingerprint, dataset, reference file hash,
split manifest hash, trials, seed, metric); it excludes outputs, environment and
time, so the same declared experiment gets the same identity. The **record
integrity hash** covers the whole stored record, so a later edit to any field is
detectable. Both are tamper evidence, not tamper prevention, and a verified
record does not show that the underlying model was trained correctly. Records
written by 1.1.0 use the older layout and are refused with a message to re-run
`batch-run`. Protocol profiles are immutable per identifier and version and carry
their own fingerprint, and a sealed split manifest records which videos a run was
expected to cover.
