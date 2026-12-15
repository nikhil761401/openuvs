"""Video Evaluation Orchestration module (OpenUVS — Phase 2, "unified
evaluation entry point" per the master development mandate's Phase 2
task list).

SCOPE: this module is new, additive glue — it does not reimplement or
duplicate any scientific formula. It composes, for ONE video, the
already-existing, already-verified building blocks elsewhere in this
package:

  prediction_import.import_predictions()           (Module 2)
  random_baseline_engine.select_keyshot_summary()   (blueprint M6)
  random_baseline_engine.compute_summary_budget()   (blueprint M6)
  random_baseline_engine.run_random_baseline()       (blueprint M6)
  human_reference_aggregation.aggregate_reference_f1()             (blueprint M5)
  human_reference_aggregation.compute_human_reference_upper_bound() (blueprint M5)
  metric_engine.VideoMetricRecord / compute_video_metric()          (Module 4)

into one callable, `evaluate_video()`, that takes the same raw inputs
a researcher already has (a paired HDF5 dataset file, a prediction
file, and a random-baseline seed) and returns one video's complete
VideoMetricResult — closing the gap the Phase 2 contract audit
identified: no existing function previously assembled S, F, and H for
one video starting from raw files.

WHY A NEW HDF5 READER, NOT A prediction_import.py EXTENSION
-------------------------------------------------------------
prediction_import.py's own module-level comment (next to
_REQUIRED_H5_KEYS) already discloses the intended design for exactly
this situation: "nfps and user_summary are validated present ... but
not read into NormalizedScores, since Module 2's scope has no use for
them - a future module (Metric Engine, Reproducibility Auditor) would
read them directly from the h5 file by the same video_id, never
through this module." This module is that future module. It does NOT
call prediction_import.py's private `_read_h5_video_group()` (which
would reach into another module's underscore-prefixed internals) and
it does NOT modify prediction_import.py in any way — Stage 2 is
already independently verified (see STAGE2_FINAL_REPORT.md /
verify_stage2_equivalence.py) and this module performs a second,
independent HDF5 read of the same file, scoped to the additional
fields (change_points, n_frame_per_seg, user_summary) this module
needs, with its own equivalent validation logic.

NOT IN SCOPE (disclosed, same restriction as every module it composes):
- Sensitivity-analysis convention re-sweeping — see
  sensitivity_analysis.aggregation_sensitivity_sweep() for that; this
  module computes one video under ONE eval_metric only.
- Split-level aggregation — see metric_engine.aggregate_split(); call
  that separately on a list of this function's results.
- Reproducibility auditing — see audit.py; unrelated to this module.
- Resolving KNOWN_LIMITATIONS.md item 10 (the historical normalized-
  score oracle gap) — this module computes CURRENT results from
  CURRENT inputs; it makes no claim about, and does not touch,
  historical Stage 8D evidence.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union

import numpy as np

from .human_reference_aggregation import (
    aggregate_reference_f1,
    compute_human_reference_upper_bound,
)
from .metric_engine import VideoMetricRecord, VideoMetricResult, compute_video_metric
from .prediction_import import import_predictions
from .random_baseline_engine import (
    compute_summary_budget,
    run_random_baseline,
    select_keyshot_summary,
)

PathLike = Union[str, Path]


class ReferenceDataError(ValueError):
    """The single explicit error type for this module's HDF5
    reference-data reader (analogous to PredictionFormatError /
    MetricInputError / HumanReferenceError / RandomBaselineError
    elsewhere in this package)."""


# Keys this module's independent HDF5 read validates presence of. A
# subset of prediction_import.py's own _REQUIRED_H5_KEYS, re-validated
# here independently per the design intent disclosed in this module's
# docstring above. "picks" is not read here — it is Module 2's own
# concern (frame/segment-score normalization), not this module's.
_REQUIRED_H5_KEYS = ("change_points", "n_frames", "n_frame_per_seg", "user_summary")


@dataclass
class ReferenceData:
    """One video's ground-truth reference data, read independently
    from its paired HDF5 file: segment boundaries/lengths (identical
    in meaning to the arrays prediction_import.py reads for its own,
    different purpose) plus the human-annotator ground-truth summaries
    (`user_summary`) that prediction_import.py validates as present
    but never reads — see this module's docstring."""
    cps: np.ndarray            # (n_segments, 2) int64 — inclusive [first, last] frame index per segment
    nfps: np.ndarray           # (n_segments,) int64 — frames per segment (knapsack weights)
    n_frames: int
    user_summary: np.ndarray   # (n_annotators, n_frames) bool — ground-truth reference summaries


def _as_integer_array(raw, name: str, video_id: str) -> np.ndarray:
    """Validate that `raw`, as read straight from HDF5 (before any
    canonical-dtype conversion), is integer-valued, then return it as
    np.int64. Refuses to silently truncate fractional floats: a stored
    value like 3.5 is a malformed input, not "really" 3.

    Raised as ReferenceDataError, never a bare TypeError/ValueError, so
    a malformed dataset never leaks an incidental exception type to
    the caller.

    Also refuses to silently overflow/wrap an oversized unsigned value
    (a uint64 value above int64's representable maximum) during the
    `.astype(np.int64)` conversion - such a value would otherwise wrap
    around into an arbitrary, often negative, int64 number rather than
    being rejected.
    """
    arr = np.asarray(raw)
    if np.issubdtype(arr.dtype, np.bool_):
        raise ReferenceDataError(
            f"'{name}' for video '{video_id}' has an unexpected boolean dtype; "
            f"expected integers."
        )
    if np.issubdtype(arr.dtype, np.integer):
        if arr.size:
            info = np.iinfo(np.int64)
            arr_max = arr.max()
            arr_min = arr.min()
            if arr_max > info.max or arr_min < info.min:
                raise ReferenceDataError(
                    f"'{name}' for video '{video_id}' contains value(s) "
                    f"outside the representable int64 range "
                    f"({info.min} to {info.max}); refusing to silently "
                    f"overflow/wrap during conversion (min={arr_min!r}, "
                    f"max={arr_max!r})."
                )
        return arr.astype(np.int64)
    if np.issubdtype(arr.dtype, np.floating):
        if arr.size and not np.all(np.isfinite(arr)):
            raise ReferenceDataError(
                f"'{name}' for video '{video_id}' contains non-finite "
                f"(NaN/inf) value(s)."
            )
        if arr.size and not np.array_equal(arr, np.floor(arr)):
            raise ReferenceDataError(
                f"'{name}' for video '{video_id}' contains non-integer "
                f"(fractional) value(s); refusing to silently truncate them."
            )
        return arr.astype(np.int64)
    raise ReferenceDataError(
        f"'{name}' for video '{video_id}' has an unsupported dtype "
        f"({arr.dtype}); expected an integer or whole-number floating dtype."
    )


def _as_binary_bool_array(raw, name: str, video_id: str) -> np.ndarray:
    """Validate that `raw` contains ONLY 0/1 (or 0.0/1.0, or True/False)
    values, then return it as a bool array. Refuses to silently coerce an
    arbitrary non-zero value (e.g. 2, -1, 0.5) to True via a bare
    `.astype(bool)`, which would hide a malformed annotation file instead
    of rejecting it.

    Dtype handling is gated explicitly (mirroring `_as_integer_array`'s
    own approach), rather than attempting a blind `.astype(float64)`/
    `.astype(bool)` first and hoping for the best:
      - boolean dtype: already a proper binary annotation array; every
        value is trivially 0/1, so it is accepted as-is (copied, not
        mutated in place).
      - integer dtype: accepted if every value is exactly 0 or 1.
      - floating dtype: accepted if every value is finite and exactly
        0.0 or 1.0 (no fractional/NaN/inf values silently coerced).
      - anything else (string, object, complex, ...): rejected outright
        as an unsupported dtype - never handed to `np.unique`/`.astype`
        and allowed to raise a bare TypeError/ValueError.

    Raised as ReferenceDataError in every failure case, including an
    unexpected TypeError/ValueError from the numpy calls themselves
    (a safety net, not the primary gate - the dtype check above should
    already prevent most such cases).
    """
    arr = np.asarray(raw)

    if np.issubdtype(arr.dtype, np.bool_):
        return arr.copy()

    if not (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating)):
        raise ReferenceDataError(
            f"'{name}' for video '{video_id}' has an unsupported dtype "
            f"({arr.dtype}); expected boolean, integer, or whole-number "
            f"floating values."
        )

    try:
        if arr.size:
            if np.issubdtype(arr.dtype, np.floating) and not np.all(np.isfinite(arr)):
                raise ReferenceDataError(
                    f"'{name}' for video '{video_id}' contains non-finite "
                    f"(NaN/inf) value(s)."
                )
            unique_vals = np.unique(arr)
            if not np.all(np.isin(unique_vals, (0, 1))):
                bad = sorted(v for v in unique_vals.tolist() if v not in (0, 1))[:5]
                raise ReferenceDataError(
                    f"'{name}' for video '{video_id}' must contain only "
                    f"binary values (0 and 1); found other value(s): {bad}."
                )
        return arr.astype(bool)
    except ReferenceDataError:
        raise
    except (TypeError, ValueError) as e:
        raise ReferenceDataError(
            f"'{name}' for video '{video_id}' could not be interpreted as "
            f"binary values: {type(e).__name__}: {e}"
        ) from e


def read_reference_data(h5_path: PathLike, video_id: str) -> ReferenceData:
    """Read one video's (cps, nfps, n_frames, user_summary) from its
    paired HDF5 file, independently of prediction_import.py (see this
    module's docstring for why).

    Validation order: every raw HDF5 value is checked (type, shape,
    integer/binary-valued-ness) BEFORE it is converted to a canonical
    NumPy dtype, so a malformed input is rejected rather than silently
    coerced (e.g. a fractional change-point truncated, or a non-binary
    `user_summary` entry coerced to True by a bare `.astype(bool)`).

    Segment-geometry convention (documented, not invented): this
    project's own `_read_h5_video_group()` in prediction_import.py
    checks only that `n_frame_per_seg` matches the per-segment lengths
    implied by `change_points` (`cps[:,1]-cps[:,0]+1`) and that the
    last change_point is inside `n_frames` — it does NOT itself check
    for negative, reversed, overlapping, or out-of-order segments. This
    reader adds those checks explicitly rather than inheriting that
    gap, since a reversed or overlapping segment would silently corrupt
    the knapsack selection and F1 scoring downstream. It does NOT
    additionally require segments to be contiguous (no gaps) or to sum
    to `n_frames` — nothing in the existing implementation asserts
    that, so this reader does not invent it either.

    Raises ReferenceDataError for any missing/malformed data — never
    returns a partially-populated ReferenceData, and never leaks a
    bare KeyError/IndexError/TypeError/ValueError from an unexpected
    HDF5 layout.
    """
    try:
        import h5py  # Lazy import, matching prediction_import.py's own
                      # convention: importing this module never
                      # requires h5py to be installed — only calling
                      # read_reference_data() (or evaluate_video(),
                      # which calls it) does.
    except ImportError as e:
        raise ReferenceDataError(
            "The 'h5py' package is required to read HDF5 dataset files "
            "and is not installed in this interpreter."
        ) from e

    h5_path = Path(h5_path)
    try:
        hdf = h5py.File(str(h5_path), "r")
    except FileNotFoundError:
        raise ReferenceDataError(f"HDF5 file not found: {h5_path.name}")
    except OSError as e:
        raise ReferenceDataError(
            f"Could not open '{h5_path.name}' as a valid HDF5 file: {e}"
        ) from e

    try:
        try:
            if video_id not in hdf:
                raise ReferenceDataError(
                    f"Video '{video_id}' not found as a group in HDF5 file "
                    f"'{h5_path.name}'."
                )
            grp = hdf[video_id]
            if not isinstance(grp, h5py.Group):
                raise ReferenceDataError(
                    f"'{video_id}' in '{h5_path.name}' is a dataset, not a "
                    f"group; expected a per-video group."
                )
            missing = [k for k in _REQUIRED_H5_KEYS if k not in grp]
            if missing:
                raise ReferenceDataError(
                    f"Video '{video_id}' in '{h5_path.name}' is missing "
                    f"required HDF5 dataset(s): {missing}."
                )
            not_datasets = [
                k for k in _REQUIRED_H5_KEYS if not isinstance(grp[k], h5py.Dataset)
            ]
            if not_datasets:
                raise ReferenceDataError(
                    f"Video '{video_id}' in '{h5_path.name}' has required "
                    f"key(s) that are not HDF5 datasets: {not_datasets}."
                )
            raw_cps = grp["change_points"][...]
            raw_n_frames = grp["n_frames"][...]
            raw_nfps = grp["n_frame_per_seg"][...]
            raw_user_summary = grp["user_summary"][...]
        except ReferenceDataError:
            raise
        except Exception as e:
            # Safety net: any unexpected h5py/numpy exception (KeyError,
            # IndexError, TypeError, OSError from a corrupt dataset, ...)
            # is wrapped rather than left to leak to the caller.
            raise ReferenceDataError(
                f"Could not read required data for video '{video_id}' from "
                f"'{h5_path.name}': {type(e).__name__}: {e}"
            ) from e
    finally:
        hdf.close()

    # --- n_frames: scalar (0-D), integer-valued, positive ---
    # Convention, confirmed by inspection (not assumed): the reference h5
    # dataset-format documentation shipped with this project's own vendored
    # repos (4 Repo/PGL-SUM-master/README.md, CA-SUM-main/README.md,
    # SUM-GAN-AAE-master/README.md, AC-SUM-GAN-main/README.md) describes
    # every per-video field EXCEPT n_frames with an explicit array shape
    # ("1D-array with shape (...)", "2D-array with shape (...)"), while
    # n_frames alone is described only as "number of frames in original
    # video" - i.e. a single number, not an array of any length. The
    # reference loaders agree: PGL-SUM-master/inference/inference.py does
    # `n_frames = np.array(hdf[f"{video}/n_frames"])` and then passes it
    # directly to `np.zeros(n_frames, ...)`, which requires a true 0-D
    # scalar - a shape-(1,) array there would raise a TypeError, not be
    # silently accepted. A one-element vector is therefore a malformed
    # input under this project's own documented/used convention, not an
    # equivalent spelling of a scalar, and must be rejected rather than
    # flattened away.
    raw_n_frames_arr = np.asarray(raw_n_frames)
    if raw_n_frames_arr.shape != ():
        raise ReferenceDataError(
            f"'n_frames' for video '{video_id}' must be a 0-dimensional "
            f"(true scalar) value, per the documented h5 dataset "
            f"convention; got shape {raw_n_frames_arr.shape} "
            f"(a {raw_n_frames_arr.size}-element array is not an "
            f"equivalent spelling of a scalar and is rejected)."
        )
    n_frames_arr = _as_integer_array(raw_n_frames_arr, "n_frames", video_id)
    n_frames = int(n_frames_arr)
    if n_frames <= 0:
        raise ReferenceDataError(
            f"'n_frames' for video '{video_id}' must be positive; got {n_frames}."
        )

    # --- change_points: non-empty, 2-D (n_segments, 2), integer-valued ---
    cps_raw_arr = np.asarray(raw_cps)
    if cps_raw_arr.ndim != 2 or cps_raw_arr.shape[1] != 2 or cps_raw_arr.shape[0] == 0:
        raise ReferenceDataError(
            f"'change_points' for video '{video_id}' must be a non-empty "
            f"array of shape (n_segments, 2); got shape {cps_raw_arr.shape}."
        )
    cps = _as_integer_array(cps_raw_arr, "change_points", video_id)

    # --- segment geometry: non-negative, non-reversed, non-overlapping/ordered, in-bounds ---
    if np.any(cps[:, 0] < 0):
        raise ReferenceDataError(
            f"'change_points' for video '{video_id}' contains a negative "
            f"segment start."
        )
    if np.any(cps[:, 1] < cps[:, 0]):
        raise ReferenceDataError(
            f"'change_points' for video '{video_id}' contains a reversed "
            f"segment (end before start)."
        )
    if cps.shape[0] > 1 and np.any(cps[1:, 0] <= cps[:-1, 1]):
        raise ReferenceDataError(
            f"'change_points' for video '{video_id}' contains overlapping "
            f"or out-of-order segments (each segment's start must be after "
            f"the previous segment's end)."
        )
    if np.any(cps[:, 1] >= n_frames):
        raise ReferenceDataError(
            f"'change_points' for video '{video_id}' has a segment end "
            f"at or beyond n_frames ({n_frames})."
        )

    # --- n_frame_per_seg: 1-D, length matches n_segments, positive integers ---
    nfps_raw_arr = np.asarray(raw_nfps)
    if nfps_raw_arr.ndim != 1:
        raise ReferenceDataError(
            f"'n_frame_per_seg' for video '{video_id}' must be 1-D; got "
            f"shape {nfps_raw_arr.shape}."
        )
    if len(nfps_raw_arr) != len(cps):
        raise ReferenceDataError(
            f"Inconsistent frame/segment metadata for video '{video_id}': "
            f"'n_frame_per_seg' has {len(nfps_raw_arr)} entries but "
            f"'change_points' has {len(cps)} segments."
        )
    nfps = _as_integer_array(nfps_raw_arr, "n_frame_per_seg", video_id)
    if np.any(nfps <= 0):
        raise ReferenceDataError(
            f"'n_frame_per_seg' for video '{video_id}' must contain only "
            f"positive values."
        )

    # --- consistency: n_frame_per_seg must match segment lengths implied by change_points ---
    computed_lengths = cps[:, 1] - cps[:, 0] + 1
    if not np.array_equal(computed_lengths, nfps):
        raise ReferenceDataError(
            f"Inconsistent frame/segment metadata for video '{video_id}': "
            f"'n_frame_per_seg' does not match segment lengths implied by "
            f"'change_points'."
        )

    # --- user_summary: 2-D, binary-valued, consistent with n_frames, >=2 annotators ---
    us_raw_arr = np.asarray(raw_user_summary)
    if us_raw_arr.ndim != 2:
        raise ReferenceDataError(
            f"'user_summary' for video '{video_id}' must be 2-D "
            f"(n_annotators, n_frames); got shape {us_raw_arr.shape}."
        )
    if us_raw_arr.shape[1] != n_frames:
        raise ReferenceDataError(
            f"'user_summary' for video '{video_id}' has {us_raw_arr.shape[1]} "
            f"frames but n_frames is {n_frames}."
        )
    if us_raw_arr.shape[0] < 2:
        raise ReferenceDataError(
            f"'user_summary' for video '{video_id}' has only "
            f"{us_raw_arr.shape[0]} annotator(s); at least 2 are required "
            f"for leave-one-out human-reference aggregation."
        )
    user_summary = _as_binary_bool_array(us_raw_arr, "user_summary", video_id)

    return ReferenceData(cps=cps, nfps=nfps, n_frames=n_frames, user_summary=user_summary)


def evaluate_video(
    *,
    h5_path: PathLike,
    prediction_path: PathLike,
    method_schema: str,
    video_id: str,
    dataset: str,
    partition_family: str,
    split_index: int,
    eval_metric: str,
    random_baseline_seed: int,
    n_trials: int = 100,
    proportion: float = 0.15,
    dataset_reference: Optional[str] = None,
) -> VideoMetricResult:
    """Evaluate one video end-to-end: import its prediction, read its
    ground-truth reference data, compute S (method F1), F (random-
    baseline F1, via `n_trials` Algorithm-1 trials under
    `random_baseline_seed`), and H (leave-one-out human upper bound),
    then compute PoR/PoH via metric_engine.compute_video_metric().

    This function introduces NO new scientific logic — every number it
    produces comes from an already-existing, already-tested function
    in this package (see module docstring for the full list). It is
    purely orchestration: deciding what calls what, and in which
    order, for one video.

    `eval_metric` ('avg' or 'max') should normally come from
    human_reference_aggregation.eval_metric_for_dataset(dataset) — it
    is accepted here as an explicit parameter (not looked up
    automatically) so a caller doing a sensitivity-analysis sweep can
    supply an alternate convention without this function silently
    overriding it; see sensitivity_analysis.aggregation_sensitivity_
    sweep() for that use case specifically.

    `random_baseline_seed` must be supplied by the caller (e.g. via
    random_baseline_engine.SeedRegistryReader) — this function never
    generates or guesses a seed itself, consistent with every module
    it composes.

    Raises whichever of PredictionFormatError / ReferenceDataError /
    RandomBaselineError / HumanReferenceError / MetricInputError the
    first invalid input triggers — never returns a partially-computed
    result.
    """
    scores = import_predictions(
        h5_path, prediction_path, method_schema, video_id,
        dataset_reference=dataset_reference,
    )
    ref_data = read_reference_data(h5_path, video_id)

    capacity = compute_summary_budget(ref_data.n_frames, proportion)
    pred_summary = select_keyshot_summary(
        scores.seg_scores, ref_data.cps, ref_data.nfps, ref_data.n_frames, capacity,
    )

    S = aggregate_reference_f1(
        pred_summary, ref_data.user_summary, eval_metric
    ).aggregated_f1

    baseline = run_random_baseline(
        ref_data.cps, ref_data.n_frames, ref_data.nfps, ref_data.user_summary,
        eval_metric, random_baseline_seed,
        n_trials=n_trials, proportion=proportion,
        partition_family=partition_family, dataset=dataset,
        video_id=video_id, split_index=split_index,
    )
    F = baseline.F

    H = compute_human_reference_upper_bound(
        ref_data.user_summary, eval_metric
    ).H

    record = VideoMetricRecord(
        video_id=video_id,
        dataset=dataset,
        method=method_schema,
        partition_family=partition_family,
        split_index=split_index,
        S=S, F=F, H=H,
        eval_metric=eval_metric,
        algorithm1_seed=random_baseline_seed,
        n_trials=n_trials,
        n_frames=ref_data.n_frames,
        n_segments=scores.n_segments,
        n_annotators=ref_data.user_summary.shape[0],
        h5_file_sha256=scores.h5_file_sha256,
        prediction_file_sha256=scores.prediction_file_sha256,
        prediction_file=str(prediction_path),
    )
    return compute_video_metric(record)
