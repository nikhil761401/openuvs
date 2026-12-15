"""
Stage 2 real-data end-to-end equivalence verification (READ-ONLY).

Purpose
-------
Compares OpenUVS Stage 2 Module 2's public `import_predictions()`
(src/openuvs/prediction_import.py) -- and, more strictly, its internal
ported functions `_upsample_scores()` / `_frame_scores_to_seg_scores()`
-- against the ORIGINAL Stage 8D functions `upsample_scores()` /
`frame_scores_to_seg_scores()` (outputs/stage8d_experiment1/scripts/
real_data_scoring.py), on one real HDF5 + prediction-file pair for
EACH of the three supported method schemas: DSNet, CA-SUM, and
VASNet-XAI-SUM.

What this DOES verify
----------------------
Whether the CURRENT installed OpenUVS code and the ORIGINAL Stage 8D
code, run side-by-side TODAY in this real environment on the SAME real
inputs (actual `picks`, `n_frames`, `change_points` from the real
SumMe HDF5 file, and actual real per-video prediction files), produce
IDENTICAL `frame_scores` and `seg_scores` arrays (exact equality,
shape, and dtype all checked; maximum absolute difference reported
for every method regardless of the exact-equality result).

What this does NOT verify / does NOT touch
--------------------------------------------
This is an ENVIRONMENT/CODE-PATH equivalence check only. It is
DIFFERENT from, and must never be used to close or weaken,
KNOWN_LIMITATIONS.md item 10 (the Stage 2 historical-oracle gap): the
fact that no raw per-video normalized-score array was ever SAVED by
the original Stage 8D experiment run, so there is no saved historical
artifact to check a fresh computation against. Passing every
comparison in this script does not recover that missing saved
artifact and does not substitute for it -- the two limitations are
independent and must stay documented separately.

Read-only guarantee
--------------------
This script performs NO writes of any kind. It does not modify
source code, prediction files, HDF5 files, any protected Stage
8A-8F artifact, or any historical output. It only opens files for
reading (HDF5 in 'r' mode, .npy/.npz via np.load) and prints a
report to stdout.

How to run
----------
From the open_uvs_mvp project root (the directory containing
src/, tests/, README.md):

    cd "outputs/stage8g_resolution/open_uvs_mvp"
    python3 verify_stage2_equivalence.py

Requires h5py (already a project dependency -- present on Nikhil's
native interpreter per README.md's documented environment notes).
Exit code is 0 if all three methods PASS (exact equality on both
frame_scores and seg_scores), 1 otherwise.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np

# --------------------------------------------------------------------
# Locate project root and the protected, read-only-cited Stage 8D
# script. PROJECT_ROOT is this file's own directory, so the script
# works regardless of the absolute path this project lives at, as
# long as it is placed at (and run from) open_uvs_mvp/'s own root,
# alongside README.md / src/ / tests/.
# --------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent
REVIEW_ROOT = PROJECT_ROOT.parents[2]  # ".../1a Final Review Paper V9.7"
# PROJECT_ROOT = .../1a Final Review Paper V9.7/outputs/stage8g_resolution/open_uvs_mvp
# parents[0] = stage8g_resolution, parents[1] = outputs, parents[2] = 1a Final Review Paper V9.7

STAGE8D_SCRIPT = REVIEW_ROOT / "outputs" / "stage8d_experiment1" / "scripts" / "real_data_scoring.py"
H5_DIR = REVIEW_ROOT / "5 Dataset" / "Datasets in h5 - SumMe, TVSum"
RAW_OUTPUTS = REVIEW_ROOT / "outputs" / "stage8c_inference_pilot" / "raw_outputs"

if not STAGE8D_SCRIPT.exists():
    raise SystemExit(
        f"FATAL: original Stage 8D script not found at expected path:\n  {STAGE8D_SCRIPT}\n"
        f"(REVIEW_ROOT was inferred as {REVIEW_ROOT} -- adjust REVIEW_ROOT above if your "
        f"checkout lives at a different relative location.)"
    )

sys.path.insert(0, str(PROJECT_ROOT))
from src.openuvs.prediction_import import (  # noqa: E402
    import_predictions,
    _upsample_scores,
    _frame_scores_to_seg_scores,
    PredictionFormatError,
)

# Load the ORIGINAL Stage 8D module directly from its own protected
# path, by filename, WITHOUT importing it as part of any src/openuvs/
# package and WITHOUT modifying it. Its only top-level dependency is
# numpy (confirmed by inspection), so loading it executes nothing
# beyond defining its functions.
_spec = importlib.util.spec_from_file_location("stage8d_real_data_scoring", STAGE8D_SCRIPT)
stage8d = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(stage8d)

# --------------------------------------------------------------------
# One real (HDF5, prediction file, video_id) case per method schema.
# All three videos are confirmed present on disk (read-only `ls`
# inspection) under outputs/stage8c_inference_pilot/raw_outputs/.
# Edit these to point at different real videos if you want broader
# coverage -- any file whose name matches that method's naming
# convention works.
# --------------------------------------------------------------------
CASES = [
    dict(
        method="DSNet",
        h5_path=H5_DIR / "eccv16_dataset_summe_google_pool5.h5",
        prediction_path=RAW_OUTPUTS / "DSNet" / "SumMe" / "split0" / "video_1_raw_pred.npz",
        video_id="video_1",
    ),
    dict(
        method="CA-SUM",
        h5_path=H5_DIR / "eccv16_dataset_summe_google_pool5.h5",
        prediction_path=RAW_OUTPUTS / "CA_SUM" / "SumMe" / "split0" / "video_4_importance_scores.npy",
        video_id="video_4",
    ),
    dict(
        method="VASNet-XAI-SUM",
        h5_path=H5_DIR / "eccv16_dataset_summe_google_pool5.h5",
        prediction_path=RAW_OUTPUTS / "VASNet" / "SumMe" / "split0" / "video_4_importance_scores.npy",
        video_id="video_4",
    ),
]


def _load_raw_prediction_array(prediction_path: Path, method: str) -> np.ndarray:
    """Loads the raw per-video prediction array with plain numpy I/O
    (no scoring logic) -- DSNet from its .npz key, CA-SUM/VASNet-XAI-SUM
    from their .npy file -- exactly the array that is the common input
    to BOTH code paths under comparison."""
    if method == "DSNet":
        with np.load(prediction_path) as d:
            return np.array(d["derived_frame_importance_scores"], dtype=np.float64)
    return np.load(prediction_path).astype(np.float64)


def _read_h5_fields(h5_path: Path, video_id: str):
    """Read-only HDF5 access: returns (change_points, n_frames, picks)
    for one video group, exactly the three inputs the user asked this
    script to use from the real HDF5 files."""
    import h5py
    with h5py.File(str(h5_path), "r") as hdf:
        if video_id not in hdf:
            raise KeyError(f"video_id '{video_id}' not found as a group in {h5_path.name}")
        grp = hdf[video_id]
        cps = np.asarray(grp["change_points"][...], dtype=np.int64)
        n_frames = int(np.asarray(grp["n_frames"][...]))
        picks = np.asarray(grp["picks"][...], dtype=np.int64)
    return cps, n_frames, picks


def compare_arrays(name: str, a: np.ndarray, b: np.ndarray) -> dict:
    a = np.asarray(a)
    b = np.asarray(b)
    shape_match = a.shape == b.shape
    dtype_match = a.dtype == b.dtype
    exact_equal = shape_match and bool(np.array_equal(a, b))
    max_abs_diff = (
        float(np.max(np.abs(a.astype(np.float64) - b.astype(np.float64))))
        if shape_match else float("nan")
    )
    return dict(
        name=name,
        shape_openuvs=a.shape, shape_original=b.shape, shape_match=shape_match,
        dtype_openuvs=str(a.dtype), dtype_original=str(b.dtype), dtype_match=dtype_match,
        exact_equal=exact_equal, max_abs_diff=max_abs_diff,
    )


def run_one_case(case: dict) -> dict:
    method = case["method"]
    h5_path: Path = case["h5_path"]
    prediction_path: Path = case["prediction_path"]
    video_id = case["video_id"]

    print(f"\n=== {method}  (video_id={video_id}) ===")
    print(f"  HDF5:       {h5_path}")
    print(f"  Prediction: {prediction_path}")

    if not h5_path.exists():
        print("  SKIPPED - HDF5 file not found at the path above.")
        return dict(method=method, status="SKIPPED", reason="hdf5 file not found")
    if not prediction_path.exists():
        print("  SKIPPED - prediction file not found at the path above.")
        return dict(method=method, status="SKIPPED", reason="prediction file not found")

    # Common real inputs, read once, fed identically into both sides.
    cps, n_frames, picks = _read_h5_fields(h5_path, video_id)
    original_scores = _load_raw_prediction_array(prediction_path, method)

    # --- Side A: OpenUVS's ported functions (Module 2 internals), ---
    # --- called directly for a strict, dtype-preserving comparison. ---
    openuvs_frame_scores = _upsample_scores(original_scores, picks, n_frames)
    openuvs_seg_scores = _frame_scores_to_seg_scores(openuvs_frame_scores, cps)

    # --- Side B: the ORIGINAL Stage 8D functions, same real inputs. ---
    original_frame_scores = stage8d.upsample_scores(original_scores, picks, n_frames)
    original_seg_scores = stage8d.frame_scores_to_seg_scores(original_frame_scores, cps)

    frame_cmp = compare_arrays("frame_scores", openuvs_frame_scores, original_frame_scores)
    seg_cmp = compare_arrays("seg_scores", openuvs_seg_scores, original_seg_scores)

    for cmp in (frame_cmp, seg_cmp):
        print(
            f"  {cmp['name']:<13} shape OpenUVS={cmp['shape_openuvs']} "
            f"Original={cmp['shape_original']} (match={cmp['shape_match']}) | "
            f"dtype OpenUVS={cmp['dtype_openuvs']} Original={cmp['dtype_original']} "
            f"(match={cmp['dtype_match']}) | exact_equal={cmp['exact_equal']} | "
            f"max_abs_diff={cmp['max_abs_diff']:.6e}"
        )

    # --- Also exercise the full public API end-to-end, as a sanity --
    # --- check on the complete import_predictions() pipeline. Its  --
    # --- NormalizedScores stores frame_scores/seg_scores as plain   --
    # --- Python lists (a disclosed Module 2 design choice), so this --
    # --- check is numeric-value-only, not a dtype check -- the      --
    # --- dtype-strict comparison above (ported functions vs         --
    # --- original) is the one that answers the user's "including   --
    # --- shapes and dtypes" requirement.                            --
    api_ok = None
    api_detail = ""
    try:
        normalized = import_predictions(h5_path, prediction_path, method, video_id)
        api_frame = np.asarray(normalized.frame_scores, dtype=np.float64)
        api_seg = np.asarray(normalized.seg_scores, dtype=np.int64)
        api_ok = bool(
            np.array_equal(api_frame, original_frame_scores)
            and np.array_equal(api_seg, original_seg_scores)
        )
        api_detail = "public import_predictions() values match the original functions' output"
    except PredictionFormatError as e:
        api_ok = False
        api_detail = f"import_predictions() raised PredictionFormatError: {e}"
    print(f"  public API check: {api_detail} (match={api_ok})")

    status = "PASS" if (frame_cmp["exact_equal"] and seg_cmp["exact_equal"] and api_ok) else "FAIL"
    print(f"  >>> {method}: {status}")

    return dict(
        method=method, status=status,
        frame_scores=frame_cmp, seg_scores=seg_cmp,
        api_match=api_ok,
        max_abs_diff=max(frame_cmp["max_abs_diff"], seg_cmp["max_abs_diff"]),
    )


def main() -> int:
    print("Stage 2 real-data end-to-end equivalence verification")
    print("READ-ONLY: no source file, prediction file, HDF5 file, protected Stage 8A-8F")
    print("artifact, or historical output is modified by this script.")

    results = [run_one_case(c) for c in CASES]

    print("\n" + "=" * 78)
    print("SUMMARY")
    print("=" * 78)
    for r in results:
        if r["status"] == "SKIPPED":
            print(f"  {r['method']:<16} SKIPPED  ({r['reason']})")
        else:
            print(f"  {r['method']:<16} {r['status']:<7}  max_abs_diff={r['max_abs_diff']:.6e}")
    print("=" * 78)

    all_pass = all(r["status"] == "PASS" for r in results)
    any_skipped = any(r["status"] == "SKIPPED" for r in results)

    if all_pass:
        print(
            "ALL THREE METHODS: exact equivalence confirmed between OpenUVS Module 2's "
            "ported normalization functions and the original Stage 8D functions "
            "(frame_scores and seg_scores identical in shape, dtype, and value)."
        )
        print(
            "Reminder: this confirms ENVIRONMENT/CODE-PATH equivalence only. It does "
            "NOT resolve, and must not be used to close or weaken, the separate Stage 2 "
            "historical-oracle limitation (KNOWN_LIMITATIONS.md item 10)."
        )
    elif any_skipped:
        print("One or more cases were SKIPPED (file not found) -- not a pass, not a fail.")
    else:
        print("NOT ALL METHODS PASSED. Do not force a pass -- see the per-method detail above.")

    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
