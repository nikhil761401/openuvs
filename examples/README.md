# Examples

- **`example_commands/`** — real, runnable `openuvs` CLI invocations.
  `score_dsnet_summe.sh` is the exact command used to produce
  `example_results/video_22_DSNet_SumMe_result.json`.
- **`example_results/`** — a real, freshly-generated `openuvs score` output
  (not a fabricated/illustrative sample). It matches this project's own
  independently-computed research-pipeline result for the same video to
  floating-point precision; see `project/reports/phase4/` for the full 225-video
  validation this is drawn from.

## No sample prediction or dataset files are bundled here

This repository does not include SumMe/TVSum dataset files or sample
model-prediction files, because their redistribution rights have not been
independently verified (see `THIRD_PARTY_NOTICES.md`). To reproduce the
example above, you need your own copy of the SumMe HDF5 reference file
and a prediction file in one of the three supported schemas — see
`project/internal_archive/specs/PREDICTION_IMPORT_SPEC.md` for the exact expected
shape of each schema, or `examples/templates/prediction_format/` for a quick
starting point.
