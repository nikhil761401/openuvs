"""Prediction Import module (Stage 2, Module 2).

Authorization: "OpenUVS Stage 2: Module 2 — Prediction Import" (frozen
decisions 1-5). Scope is deliberately narrow — see the module-level
exclusions below and KNOWN_LIMITATIONS.md's Stage 2 section.

Responsibility: ingest ONE video's raw prediction output (in one of
exactly three supported method schemas) together with its paired
dataset-side HDF5 metadata, and normalize it to full-frame and
per-segment scores via the already-validated Stage 8D normalization
functions (ported here verbatim, not imported — see "Why a port, not
an import" below). Returns a models.NormalizedScores. Never computes
PoR, PoH, F1, a random baseline, or any other evaluation metric —
those are explicitly out of scope for Stage 2 (Module 4 territory).

Why a port, not an import (disclosed design decision)
-------------------------------------------------------
The Stage 2 brief's §4.4 says to "wrap and reuse" the already-validated
Stage 8D functions `upsample_scores()`/`frame_scores_to_seg_scores()`
rather than rewriting their algorithm. However, this project's own
Stage 1 architecture (ARCHITECTURE.md, "What is explicitly NOT in this
architecture") establishes a binding, pre-existing rule: no file under
`src/openuvs/` may import from, or hold a runtime dependency on, any
file under `outputs/stage8a_*` through `outputs/stage8f_*` — those
directories are read-only research outputs, cited only in documentation,
never a runtime import target. `real_data_scoring.py`
(`outputs/stage8d_experiment1/scripts/`) lives inside that protected
area. To honor BOTH instructions simultaneously (reuse the algorithm
exactly; never import the protected directory at runtime), this module
PORTS the two functions verbatim — byte-for-byte identical logic,
cited to their exact source lines below — rather than importing them.
This is the same strategy Stage 1 used for hashing (its own
`hashing.py`, not an import of any outputs/stage8a_* ad hoc script)
and is disclosed here, not silently decided — see STAGE2_FINAL_REPORT.md
section C for the explicit call-out.

Explicitly OUT OF SCOPE for this module (binding, per the brief):
- Metric computation (PoR, PoH, F1, human-upper-bound) — Module 4.
- Protocol-compatibility classification — Module 3.
- Random-baseline / Algorithm 1 — Module 5.
- Any model inference, training, or checkpoint selection.
- Generalized import for any method beyond the 3 named schemas.
- Registering an imported prediction with DatasetRegistry (frozen
  decision #3 — NormalizedScores is an independent representation).
"""
from __future__ import annotations

import datetime as _dt
from pathlib import Path
from typing import Union

import numpy as np

from .hashing import sha256_file
from .models import MethodSchema, NormalizedScores

PathLike = Union[str, "Path"]

# Required HDF5 per-video dataset keys. All five are validated present
# as part of "HDF5 metadata requirements" (brief §4.2/§6's "Correct
# HDF5 metadata extraction" test), even though Module 2's own
# normalization math (see _upsample_scores/_frame_scores_to_seg_scores
# below) only consumes change_points, n_frames, and picks: nfps and
# user_summary are validated present (catching a truncated/incomplete
# video entry early) but not read into NormalizedScores, since Module
# 2's scope has no use for them - a future module (Metric Engine,
# Reproducibility Auditor) would read them directly from the h5 file
# by the same video_id, never through this module.
_REQUIRED_H5_KEYS = ("change_points", "n_frames", "n_frame_per_seg", "picks", "user_summary")

# Per-method prediction file conventions, exactly as established by
# outputs/stage8d_experiment1/scripts/score_experiment1.py's own
# load_prediction() (read-only citation, never imported):
#   DSNet:                 "{video_id}_raw_pred.npz", key "derived_frame_importance_scores"
#   CA-SUM / VASNet-XAI-SUM: "{video_id}_importance_scores.npy"
_NPZ_KEY_DSNET = "derived_frame_importance_scores"


class PredictionFormatError(Exception):
    """Raised for any invalid, malformed, incompatible, or ambiguous
    prediction-import input. Distinct from any exception type used by
    DatasetRegistry/store.py. A PredictionFormatError means NO
    NormalizedScores was constructed - this function never returns a
    partially-filled or best-effort result on invalid input."""


def _expected_prediction_filename(video_id: str, method_schema: MethodSchema) -> str:
    if method_schema is MethodSchema.DSNET:
        return f"{video_id}_raw_pred.npz"
    return f"{video_id}_importance_scores.npy"


def _upsample_scores(pred: np.ndarray, picks: np.ndarray, n_frames: int) -> np.ndarray:
    """Verbatim port of real_data_scoring.upsample_scores() (Stage 8D,
    lines ~76-85 of outputs/stage8d_experiment1/scripts/
    real_data_scoring.py, read-only cited, never imported — see this
    module's docstring for why this is a port, not an import).
    Independently cross-validated by Stage 8D's own
    test_real_data_scoring.py (8/8 synthetic seeds; see
    outputs/stage8d_experiment1/DECISION_REGISTER.md)."""
    picks = np.asarray(picks, dtype=np.int32)
    pred = np.asarray(pred, dtype=np.float64)
    frame_scores = np.zeros(n_frames, dtype=np.float64)
    for i in range(len(picks)):
        pos_lo = picks[i]
        pos_hi = picks[i + 1] if i + 1 < len(picks) else n_frames
        frame_scores[pos_lo:pos_hi] = pred[i]
    return frame_scores


def _frame_scores_to_seg_scores(frame_scores: np.ndarray, cps: np.ndarray) -> np.ndarray:
    """Verbatim port of real_data_scoring.frame_scores_to_seg_scores()
    (Stage 8D, same source and provenance as _upsample_scores above)."""
    cps = np.asarray(cps, dtype=np.int64)
    seg_scores = np.zeros(len(cps), dtype=np.int64)
    for seg_idx, (first, last) in enumerate(cps):
        seg_scores[seg_idx] = int(1000 * frame_scores[first:last + 1].mean())
    return seg_scores


def _load_prediction_array(prediction_path: Path, method_schema: MethodSchema) -> np.ndarray:
    suffix = prediction_path.suffix.lower()
    if method_schema is MethodSchema.DSNET:
        if suffix != ".npz":
            raise PredictionFormatError(
                f"DSNet predictions must be a .npz file; got '{prediction_path.suffix}'."
            )
        try:
            with np.load(prediction_path) as d:
                if _NPZ_KEY_DSNET not in d:
                    raise PredictionFormatError(
                        f"DSNet .npz file is missing required key '{_NPZ_KEY_DSNET}'."
                    )
                arr = np.array(d[_NPZ_KEY_DSNET], dtype=np.float64)
        except PredictionFormatError:
            raise
        except FileNotFoundError:
            raise PredictionFormatError(f"Prediction file not found: {prediction_path.name}")
        except Exception as e:
            raise PredictionFormatError(
                f"Could not read DSNet .npz prediction file '{prediction_path.name}': "
                f"{type(e).__name__}."
            ) from e
    else:
        if suffix != ".npy":
            raise PredictionFormatError(
                f"CA-SUM/VASNet-XAI-SUM predictions must be a .npy file; "
                f"got '{prediction_path.suffix}'."
            )
        try:
            arr = np.load(prediction_path).astype(np.float64)
        except FileNotFoundError:
            raise PredictionFormatError(f"Prediction file not found: {prediction_path.name}")
        except Exception as e:
            raise PredictionFormatError(
                f"Could not read .npy prediction file '{prediction_path.name}': "
                f"{type(e).__name__}."
            ) from e

    if arr.ndim != 1:
        raise PredictionFormatError(
            f"Prediction array must be 1-dimensional; got shape {arr.shape}."
        )
    if arr.size == 0:
        raise PredictionFormatError("Prediction array is empty.")
    if not np.isfinite(arr).all():
        raise PredictionFormatError(
            "Prediction array contains non-finite values (NaN or infinity)."
        )
    return arr


def _read_h5_video_group(h5_path: Path, video_id: str):
    """Opens h5_path read-only and returns the 5 validated arrays for
    video_id: (cps, n_frames, nfps, picks). user_summary's presence is
    validated but its contents are not returned (see _REQUIRED_H5_KEYS'
    docstring above)."""
    try:
        import h5py  # Lazy import: importing this module, or models.py,
                      # never requires h5py to be installed - only
                      # calling import_predictions() does. This mirrors
                      # Stage 8D's own score_experiment1.py convention
                      # (imports h5py inside main(), not at module top).
    except ImportError as e:
        raise PredictionFormatError(
            "The 'h5py' package is required to read HDF5 dataset files "
            "and is not installed in this interpreter. Per this project's "
            "environment constraints, no package may be installed to "
            "resolve this — run on an interpreter where h5py is already "
            "present (h5py is already a dependency of this project's own "
            "Stage 8D pipeline)."
        ) from e

    try:
        hdf = h5py.File(str(h5_path), "r")
    except FileNotFoundError:
        raise PredictionFormatError(f"HDF5 file not found: {h5_path.name}")
    except Exception as e:
        raise PredictionFormatError(
            f"Could not open '{h5_path.name}' as a valid HDF5 file: {type(e).__name__}."
        ) from e

    try:
        if video_id not in hdf:
            raise PredictionFormatError(
                f"Video '{video_id}' not found as a group in HDF5 file '{h5_path.name}'."
            )
        grp = hdf[video_id]
        missing = [k for k in _REQUIRED_H5_KEYS if k not in grp]
        if missing:
            raise PredictionFormatError(
                f"Video '{video_id}' in '{h5_path.name}' is missing required "
                f"HDF5 dataset(s): {missing}."
            )
        try:
            cps = np.asarray(grp["change_points"][...], dtype=np.int64)
            n_frames = int(np.asarray(grp["n_frames"][...]))
            nfps = np.asarray(grp["n_frame_per_seg"][...], dtype=np.int64)
            picks = np.asarray(grp["picks"][...], dtype=np.int64)
        except (TypeError, ValueError) as e:
            raise PredictionFormatError(
                f"Video '{video_id}' in '{h5_path.name}' has an invalid data "
                f"type in one of its required datasets: {type(e).__name__}."
            ) from e
    finally:
        hdf.close()

    if cps.ndim != 2 or cps.shape[1] != 2:
        raise PredictionFormatError(
            f"'change_points' for video '{video_id}' must have shape "
            f"(n_segments, 2); got {cps.shape}."
        )
    if len(nfps) != len(cps):
        raise PredictionFormatError(
            f"Inconsistent frame/segment metadata for video '{video_id}': "
            f"'n_frame_per_seg' has {len(nfps)} entries but 'change_points' "
            f"has {len(cps)} segments."
        )
    if n_frames <= 0:
        raise PredictionFormatError(
            f"'n_frames' for video '{video_id}' must be positive; got {n_frames}."
        )
    computed_lengths = cps[:, 1] - cps[:, 0] + 1
    if not np.array_equal(computed_lengths, nfps):
        raise PredictionFormatError(
            f"Inconsistent frame/segment metadata for video '{video_id}': "
            f"'n_frame_per_seg' does not match segment lengths implied by "
            f"'change_points'."
        )
    if cps[-1, 1] >= n_frames:
        raise PredictionFormatError(
            f"Inconsistent frame/segment metadata for video '{video_id}': "
            f"the last change_point ({int(cps[-1, 1])}) is outside "
            f"n_frames ({n_frames})."
        )
    if picks.ndim != 1 or len(picks) == 0:
        raise PredictionFormatError(
            f"'picks' for video '{video_id}' must be a non-empty 1-D array."
        )

    return cps, n_frames, nfps, picks


def import_predictions(h5_path, prediction_path, method_schema, video_id, *, dataset_reference=None) -> NormalizedScores:
    """Import and normalize one video's prediction for one of the 3
    approved method schemas.

    Parameters
    ----------
    h5_path : paired dataset-side HDF5 metadata file (read-only).
    prediction_path : the method's native prediction file for this
        one video (.npz for DSNet, .npy for CA-SUM/VASNet-XAI-SUM).
    method_schema : one of "DSNet", "CA-SUM", "VASNet-XAI-SUM" (or the
        corresponding models.MethodSchema member). Any other value
        raises PredictionFormatError - this function never guesses a
        schema or falls back to a default.
    video_id : the video's identifier - used BOTH to look up its group
        in the HDF5 file AND to verify prediction_path's filename
        matches this project's established per-method naming
        convention for that exact video_id (a mismatch raises
        PredictionFormatError - see "Disclosed interpretation" below).
    dataset_reference : an optional, free-form caller-supplied label
        (e.g. "SumMe") carried through to the result for traceability
        only. Never validated against DatasetRegistry (frozen
        decision #3 - NormalizedScores is independent of it).

    Disclosed interpretation (video_id as an explicit parameter)
    --------------------------------------------------------------
    The brief's §1 gives an "equivalent to" 3-argument signature
    (h5_path, prediction_path, method_schema). Since one HDF5 file
    contains many videos as top-level groups keyed by video_id (per
    score_experiment1.py's own `hdf[video_id]` access pattern,
    confirmed by direct inspection), a 3-argument signature cannot by
    itself identify which video's group to read, nor can it construct
    the brief's own required "mismatched video identifiers" test case
    (§4.5/§7.2) without a second, independent source of the identifier
    to compare against. This function therefore takes `video_id`
    explicitly as its 4th positional parameter: it is checked against
    the HDF5 file's own group keys (missing -> PredictionFormatError)
    AND against prediction_path's filename, which must exactly match
    this project's established convention
    ("{video_id}_raw_pred.npz" / "{video_id}_importance_scores.npy",
    per score_experiment1.py's load_prediction()) - a filename that
    does not match the given video_id raises PredictionFormatError
    ("mismatched video identifier"), rather than silently trusting
    either source alone. This is a disclosed, documented
    interpretation of an underspecified parameter list, not a silent
    change — see STAGE2_FINAL_REPORT.md section C.

    Raises
    ------
    PredictionFormatError
        For any unsupported schema, missing/unreadable/malformed file,
        missing HDF5 group or dataset, invalid dtype, empty or
        non-finite prediction array, incompatible dimensions, or
        mismatched video identifier. Never returns a degraded result.
    """
    try:
        schema = MethodSchema(method_schema)
    except ValueError:
        raise PredictionFormatError(
            f"Unsupported method schema {method_schema!r}; must be one of "
            f"{[m.value for m in MethodSchema]}."
        )

    h5_path = Path(h5_path)
    prediction_path = Path(prediction_path)

    if not video_id:
        raise PredictionFormatError("video_id must be a non-empty string.")

    expected_name = _expected_prediction_filename(video_id, schema)
    if prediction_path.name != expected_name:
        raise PredictionFormatError(
            f"Mismatched video identifier: prediction file '{prediction_path.name}' "
            f"does not match the expected name '{expected_name}' for video_id "
            f"'{video_id}' under schema '{schema.value}'."
        )

    original_scores = _load_prediction_array(prediction_path, schema)
    cps, n_frames, nfps, picks = _read_h5_video_group(h5_path, video_id)

    if len(original_scores) != len(picks):
        raise PredictionFormatError(
            f"Incompatible score and dataset dimensions for video '{video_id}': "
            f"prediction array has {len(original_scores)} values but 'picks' "
            f"has {len(picks)} sample positions."
        )

    frame_scores = _upsample_scores(original_scores, picks, n_frames)
    seg_scores = _frame_scores_to_seg_scores(frame_scores, cps)

    if not np.isfinite(frame_scores).all():
        raise PredictionFormatError(
            f"Normalization produced non-finite frame scores for video "
            f"'{video_id}' - refusing to return an invalid result."
        )

    try:
        h5_sha = sha256_file(h5_path)
        pred_sha = sha256_file(prediction_path)
    except OSError as e:
        raise PredictionFormatError(
            f"Could not hash a source file for provenance recording: {type(e).__name__}."
        ) from e

    return NormalizedScores(
        method_schema=schema.value,
        video_id=video_id,
        dataset_reference=dataset_reference,
        h5_file_path=str(h5_path),
        h5_file_sha256=h5_sha,
        prediction_file_path=str(prediction_path),
        prediction_file_sha256=pred_sha,
        original_scores=[float(x) for x in original_scores],
        frame_scores=[float(x) for x in frame_scores],
        seg_scores=[int(x) for x in seg_scores],
        n_frames=int(n_frames),
        n_segments=int(len(cps)),
        validation_status="OK",
        validation_detail=(
            f"{len(cps)} segments, {n_frames} frames, "
            f"{len(picks)} sampled positions - all required HDF5 fields present "
            f"and internally consistent."
        ),
    )
