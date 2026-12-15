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

1. Read [`Phase 1 (Core Toolkit and Packaging)/internal_archive/specs/PREDICTION_IMPORT_SPEC.md`](../Phase%201%20%28Core%20Toolkit%20and%20Packaging%29/internal_archive/specs/PREDICTION_IMPORT_SPEC.md)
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

Since version 1.1.0 there is an adapter registry. An adapter is a loader
that returns one finite 1-D score array per sampled position, plus a
file-name convention. There are two ways to add one, and in the repository
after 1.1.0 (unreleased, proposed as 1.2.0) both are available:

- **Declarative (data-only) adapter.** For plain array files (`npy`, `npz`,
  `json`, `csv`, `txt`), register a specification with `openuvs adapter-register`
  (format, file-name template containing `{video_id}`, key for `npz` and `csv`).
  No user code is imported or run, and `openuvs adapter-check` tests it against
  your HDF5 file and prediction folder. It cannot rescale or transform scores.
- **Python adapter.** Anything that needs code is written as a Python class and
  registered through the API (`openuvs.adapters.AdapterRegistry.register`).
  The command line never imports or executes user code.

Only the three built-in adapters are validated on real data; declarative and
Python adapters have been tested with synthetic examples only, and passing
`adapter-check` shows that files load and have the right length, not that the
scores mean what you think. Extending OpenUVS does not mean building a hosted
catalogue, a browser-based evaluation interface or automatic model
discovery; none of these exists. Feel free to open an issue if you would like
to discuss one as a future feature.
