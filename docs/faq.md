# FAQ

## "error: one of the arguments --algorithm1-seed --seed-registry is required"

You must supply exactly one of `--algorithm1-seed INT` or
`--seed-registry PATH`. The random-baseline seed is never defaulted or
silently chosen for you; see [`reproducibility.md`](reproducibility.md).

## "PredictionFormatError: HDF5 file not found"

The path given to `--h5` doesn't exist. Double-check the path; this
error is raised before any evaluation logic runs.

## My `--prediction` or `--method-schema` is rejected with a filename-mismatch error

OpenUVS checks that your prediction filename matches the exact pattern
expected for the schema and video ID you specified (see
[`input-formats.md`](input-formats.md)): `{video_id}_raw_pred.npz` for
DSNet, `{video_id}_importance_scores.npy` for CA-SUM/VASNet-XAI-SUM.
A mismatch (wrong schema claimed for the file, wrong video ID, or a
nonexistent prediction path) is caught here, before any file is opened.

## "Incompatible score and dataset dimensions"

Your prediction file's frame count doesn't match the HDF5 reference
file's frame count for that video, most commonly because you scored a
prediction for one dataset (e.g. SumMe) against the wrong dataset's HDF5
file (e.g. TVSum). Double-check `--h5` matches `--dataset`.

## Can I evaluate a method OpenUVS doesn't list as "supported"?

Only if you can adapt its output into one of the three validated
prediction schemas; see [`extending-openuvs.md`](extending-openuvs.md).
OpenUVS does not claim to work with arbitrary model output.

## Can I score many videos in one command?

Yes, since version 1.1.0: register a model and a protocol, submit the
predictions, then run `openuvs batch-run`. It evaluates every video of the
submission under the protocol, records any per-video failure, and stores a
hash-verified experiment record. The single-video `openuvs score` command is
unchanged. See the Ecosystem page and the Phase 3 walkthrough in the
repository.

## Is there a web-based version of OpenUVS?

No. The GitHub Pages site is a static landing/documentation page, not an
interactive evaluation platform. All evaluation happens locally through
the CLI.

## Where do I report a bug or ask a question?

Open a GitHub issue; see [`../CONTRIBUTING.md`](../.github/CONTRIBUTING.md).
