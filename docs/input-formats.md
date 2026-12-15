# Input Formats

OpenUVS needs two files per video: the dataset's HDF5 reference file, and
your model's prediction file for that video.

## HDF5 reference data

Format: `eccv16_dataset_{summe,tvsum}_google_pool5.h5`, the standard
HDF5 layout used throughout this line of UVS research, with per-video
groups keyed by `video_id` and the reference annotations, segment
boundaries, and pool5 features each dataset ships with. OpenUVS validates
that all required per-video keys are present and fails cleanly, naming
the missing key, if not.

## Prediction files (per-video, one file each)

| Schema | Filename | Contents |
|---|---|---|
| `DSNet` | `{video_id}_raw_pred.npz` | `.npz` archive, key `derived_frame_importance_scores`: 1-D array, one float per frame |
| `CA-SUM` | `{video_id}_importance_scores.npy` | `.npy` file: 1-D array, one float per frame |
| `VASNet-XAI-SUM` | `{video_id}_importance_scores.npy` | `.npy` file: 1-D array, one float per frame |

See [`../templates/prediction_format/`](../Phase%202%20%28Video%20Evaluation%20and%20CLI%20Scoring%29/examples/templates/prediction_format/)
for a minimal, copy-pasteable example of writing each format, and
[`../internal_archive/specs/PREDICTION_IMPORT_SPEC.md`](../Phase%201%20%28Core%20Toolkit%20and%20Packaging%29/internal_archive/specs/PREDICTION_IMPORT_SPEC.md)
for the complete, authoritative specification (including how the
per-frame array is normalized against the HDF5 reference data's segment
boundaries).

## Error handling

A missing file, a wrong schema for a given file, a filename that doesn't
match `--video-id`, or a prediction array whose length is incompatible
with the paired HDF5 file's frame count, all produce a specific, named
error and a non-zero exit code, never a silently wrong score. See
[`faq.md`](faq.md) for the exact error messages and what they mean.
