# Prediction Import — Implementation Specification (Stage 2, Module 2)

Implements Module 2 ("Prediction Import") of the 7-module OpenUVS MVP
blueprint, per the "OpenUVS Stage 2 Implementation / Module 2:
Prediction Import" authorization brief's 5 frozen decisions. Scope is
deliberately narrow: this stage implements Module 2 only. Module 4
(Metric Engine), and every other remaining module, is explicitly
excluded and will be authorized and implemented separately.

## Implemented

- **`import_predictions(h5_path, prediction_path, method_schema,
  video_id, *, dataset_reference=None) -> NormalizedScores`**
  (`src/openuvs/prediction_import.py`) — the module's sole public
  entry point.
- **Exactly 3 supported method schemas** (`models.MethodSchema`):
  `DSNet`, `CA-SUM`, `VASNet-XAI-SUM` — a closed enum; any other value
  raises `PredictionFormatError` rather than a best-effort parse.
- **Per-method prediction file conventions**, matching Stage 8D's own
  established naming (verified by direct inspection of
  `score_experiment1.py`'s `load_prediction()`, read-only cited, never
  imported): DSNet → `{video_id}_raw_pred.npz` (array under key
  `derived_frame_importance_scores`); CA-SUM / VASNet-XAI-SUM →
  `{video_id}_importance_scores.npy` (direct array).
- **HDF5 metadata extraction and validation** for the named
  `video_id`'s group: `change_points`, `n_frames`, `n_frame_per_seg`,
  `picks` are read and cross-checked for internal consistency (segment
  lengths implied by `change_points` must match `n_frame_per_seg`;
  the last change point must not exceed `n_frames`). `user_summary`'s
  presence is validated (catches a truncated/incomplete video entry)
  but its contents are not read into `NormalizedScores` — out of
  Module 2's scope; a future module reads it directly from the h5 file
  using the same `video_id`.
- **Normalization**, via a verbatim port (not a runtime import — see
  "Why a port, not an import" in `prediction_import.py`'s module
  docstring, and `ARCHITECTURE.md`'s Stage 2 section) of Stage 8D's
  own already-validated `upsample_scores()` /
  `frame_scores_to_seg_scores()` functions
  (`outputs/stage8d_experiment1/scripts/real_data_scoring.py`,
  read-only cited, independently cross-validated there by
  `test_real_data_scoring.py`, 8/8 synthetic seeds — see
  `outputs/stage8d_experiment1/DECISION_REGISTER.md`). No new
  normalization algorithm was written.
- **`NormalizedScores`** (`models.py`) — an INDEPENDENT representation
  (frozen decision #3): never registered with, derived from, or
  validated against `DatasetRegistry`. Fields: `method_schema`,
  `video_id`, `dataset_reference` (free-form, caller-supplied, never
  looked up), `h5_file_path`/`h5_file_sha256`,
  `prediction_file_path`/`prediction_file_sha256` (full provenance
  back to exact source files, hashed via the existing
  `hashing.sha256_file`), `original_scores`, `frame_scores`,
  `seg_scores`, `n_frames`, `n_segments`, `validation_status`,
  `validation_detail`, `generated_at`.
- **`PredictionFormatError`** — a single typed exception covering every
  required invalid-input case from the brief's §4.5: unsupported
  method schema, incorrect file extension, missing files, unreadable
  files, malformed/truncated NPZ/NPY, missing required NPZ key,
  invalid HDF5 file, missing required HDF5 group/dataset, invalid data
  types, empty prediction arrays, non-finite scores, incompatible
  score/dataset dimensions, mismatched video identifiers, inconsistent
  frame/segment metadata. No invalid input ever produces a
  partially-filled or best-effort `NormalizedScores` — construction
  either fully succeeds or raises.
- **CLI**: a single new `openuvs import` subcommand (`cli.py`) —
  `--h5`, `--prediction`, `--method-schema`, `--video-id`,
  `--dataset-reference` (optional), `--output` (optional JSON dump
  path). Prints the result via the existing generic
  `serialization.to_json()`. No scoring/metric command was added.

## Disclosed interpretation: `video_id` as an explicit 4th parameter

The brief's §1 describes an "equivalent to" 3-argument signature
(`h5_path`, `prediction_path`, `method_schema`). Since one HDF5 file
contains many videos as top-level groups keyed by `video_id` (per
`score_experiment1.py`'s own `hdf[video_id]` access pattern, confirmed
by direct inspection), a 3-argument signature alone cannot identify
which video's group to read, nor can it construct the brief's own
required "mismatched video identifier" test case without a second,
independent source of the identifier to check against. `video_id` is
therefore an explicit 4th positional parameter: it is checked against
the HDF5 file's own group keys and against `prediction_path`'s
filename (which must exactly match the established per-method naming
convention for that `video_id`) — a mismatch between the two raises
`PredictionFormatError`. This is a disclosed, documented
interpretation of an underspecified parameter list, not a silent scope
change.

## Explicitly NOT implemented (out of Stage 2's authorized scope)

- Metric computation: PoR, PoH, F1, random-baseline, human upper bound
  (Module 4 — Metric Engine, excluded by frozen decision #5).
- Protocol-compatibility classification (Module 3).
- Any model inference, training, or checkpoint selection.
- Generalized import for any method beyond the 3 named schemas.
- Registering an imported prediction with `DatasetRegistry`, or any
  new persistent prediction registry (frozen decision #3 — no
  persistence was added; "if persistence appears necessary, stop and
  request approval" per the brief, and none was found necessary for
  Module 2 alone).

## Known limitation: real Stage 8D oracle test blocked

See `KNOWN_LIMITATIONS.md`'s Stage 2 section and
`STAGE2_FINAL_REPORT.md` section F for the full disclosure: no raw
normalized-scores artifact exists on disk anywhere under
`outputs/stage8d_experiment1/` to serve as a real acceptance oracle
(only downstream aggregate `S`/`F`/`H`/`PoR`/`PoH` metrics were
saved). Per the brief's own instruction, this was reported rather than
worked around by implementing out-of-scope metric logic.
