# Extending OpenUVS

## Adapting your own model's output to a supported schema

The fastest path to evaluating your own model is to adapt its output
into one of the three already-supported prediction schemas (see
[`input-formats.md`](input-formats.md)), usually a few lines of NumPy
to reshape per-segment or per-shot scores into a 1-D per-frame array and
save it under the expected filename.

## Proposing support for a new prediction schema

If your model's output genuinely doesn't fit any existing schema (for
example, a fundamentally different score representation), you can
propose adding a new one:

1. Read [`project/internal_archive/specs/PREDICTION_IMPORT_SPEC.md`](../project/internal_archive/specs/PREDICTION_IMPORT_SPEC.md)
   to understand exactly how `prediction_import.py` normalizes each
   existing schema against its paired HDF5 reference data.
2. Follow the existing pattern in `src/openuvs/prediction_import.py` for
   your new schema (filename convention, array loading, normalization).
3. Add a corresponding schema value and CLI wiring in `cli.py`.
4. Add tests mirroring `tests/test_prediction_import.py`, including at
   least one real-data equivalence check if you have a reference
   implementation to compare against.
5. Open a pull request; see [`../CONTRIBUTING.md`](../.github/CONTRIBUTING.md).

## Adding support for a new dataset

Dataset support means adding a new `eval_metric_for_dataset()` entry
(the per-dataset aggregation convention) in
`human_reference_aggregation.py`, plus validating that your dataset's
HDF5 file carries the same required per-video keys OpenUVS already
expects (`prediction_import.py`'s module docstring lists them). There is
no dataset "plugin" mechanism beyond this; a new dataset is a small,
explicit code change, not a configuration option.

## What extending does not mean

Extending OpenUVS does not mean building a multi-video run orchestrator,
a persisted run registry, or a browser-based evaluation interface; see
the root `README.md`'s "What OpenUVS does not do" section for what's
explicitly out of scope for this release, and feel free to open an issue
if you'd like to discuss adding one of these as a future, separately
authorized feature.
