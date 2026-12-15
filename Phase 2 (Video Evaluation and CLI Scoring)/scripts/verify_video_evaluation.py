#!/usr/bin/env python3
"""Stage-2-style real-data equivalence verification for the new
src/openuvs/video_evaluation.py module (Phase 2, Option 2).

This script does NOT re-run Algorithm 1 from scratch against a fresh
random seed and hope for a close match - it calls the new
evaluate_video() with the EXACT same inputs (same h5 file, same
prediction file, same seed, same n_trials, same eval_metric, and the
same frozen 0.15 summary-budget proportion) that produced the
already-computed oracle row in
outputs/stage8d_experiment1/metrics/DSNet_SumMe_split0_metrics.json
for video_22, and asserts the new orchestration code reproduces that
oracle's S, F, and H EXACTLY (bit-for-bit, since run_random_baseline's
single-seeded Generator is deterministic given the same seed and trial
count - the same determinism guarantee Stage 2 already relies on).

ORACLE JSON SCHEMA (confirmed by direct inspection of the real file,
not assumed):
  Top level : execution_id, method, dataset, split_index,
              partition_family, eval_metric, algorithm1_seed, n_trials,
              n_videos, n_videos_expected, S, F, H, PoR, PoH, PoR_error,
              PoH_error, per_video (list), warnings, runtime_s,
              h5_sha256
  per_video entry (list, keyed by 'video_id'):
              video_id, S, F, H, n_frames, n_segments, n_annotators,
              prediction_file

Two things this real schema does NOT contain, confirmed by inspection
(not assumed or silently worked around):
  - No prediction-file hash of any kind, anywhere in the file. This
    script reports that explicitly (see PREDICTION_HASH_STATUS below)
    rather than claiming a prediction-file hash check was performed.
  - No 'proportion' / summary-budget field. The 0.15 value used below
    is the project's own frozen convention, confirmed by inspection of
    outputs/stage8d_experiment1/scripts/real_data_scoring.py
    (`capacity = int(n_frames * proportion)`, `proportion=0.15`
    default used throughout that script) - not invented here, and not
    silently assumed to be "in" the oracle when it is not.

Run this on the native machine (same Python/numpy/h5py environment
used throughout this project) from the open_uvs_mvp project root:

    python3 verify_video_evaluation.py

Exit code 0 and "ALL CHECKS PASSED" means: the oracle's HDF5 file hash
matched, the oracle's S/F/H for video_22 were reproduced exactly, and
every check this script is actually able to perform (given what the
oracle schema records) passed. It does NOT by itself mean every
conceivable check passed - see the printed PREDICTION_HASH_STATUS line
for the one check this oracle schema cannot support.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent  # .../open_uvs_mvp
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from openuvs.video_evaluation import evaluate_video  # noqa: E402

# ---------------------------------------------------------------------------
# REVIEW_ROOT / H5_DIR follow the exact same convention already established
# and verified by verify_stage2_equivalence.py (same file, same constants) -
# not re-derived or re-guessed here.
# ---------------------------------------------------------------------------
REVIEW_ROOT = PROJECT_ROOT.parents[2]  # ".../1a Final Review Paper V9.7"
H5_DIR = REVIEW_ROOT / "5 Dataset" / "Datasets in h5 - SumMe, TVSum"

ORACLE_METRICS_PATH = (
    REVIEW_ROOT / "outputs" / "stage8d_experiment1" / "metrics"
    / "DSNet_SumMe_split0_metrics.json"
)
VIDEO_ID = "video_22"
DATASET = "SumMe"
METHOD_SCHEMA = "DSNet"
PARTITION_FAMILY = "DSNet"
SPLIT_INDEX = 0

H5_PATH = H5_DIR / "eccv16_dataset_summe_google_pool5.h5"

# Frozen Stage 8D summary-budget convention (NOT stored in the oracle JSON -
# confirmed absent by inspection; asserted explicitly here rather than
# silently assumed). See real_data_scoring.py's own
# `capacity = int(n_frames * proportion)` with proportion=0.15 default,
# used identically by compute_summary_budget() in this package.
FROZEN_PROPORTION = 0.15


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fail(msg: str) -> int:
    print(f"FAIL: {msg}")
    return 1


def main() -> int:
    if not ORACLE_METRICS_PATH.exists():
        return fail(f"oracle metrics file not found: {ORACLE_METRICS_PATH}")
    oracle = json.loads(ORACLE_METRICS_PATH.read_text())

    # --- Required top-level oracle configuration: fail loudly if absent ---
    required_top_level = [
        "eval_metric", "algorithm1_seed", "n_trials", "h5_sha256", "per_video",
        "method", "dataset", "split_index", "partition_family",
    ]
    missing_top_level = [k for k in required_top_level if k not in oracle or oracle[k] is None]
    if missing_top_level:
        return fail(
            f"oracle metrics file is missing required top-level field(s): "
            f"{missing_top_level}. Cannot proceed without a documented "
            f"evaluation configuration."
        )

    # --- Oracle metadata must match the evaluation target: reject a mismatch
    # rather than silently evaluating against the wrong method/dataset/split. ---
    metadata_mismatches = []
    if oracle["method"] != METHOD_SCHEMA:
        metadata_mismatches.append(f"method: oracle={oracle['method']!r} expected={METHOD_SCHEMA!r}")
    if oracle["dataset"] != DATASET:
        metadata_mismatches.append(f"dataset: oracle={oracle['dataset']!r} expected={DATASET!r}")
    if oracle["split_index"] != SPLIT_INDEX:
        metadata_mismatches.append(f"split_index: oracle={oracle['split_index']!r} expected={SPLIT_INDEX!r}")
    if oracle["partition_family"] != PARTITION_FAMILY:
        metadata_mismatches.append(f"partition_family: oracle={oracle['partition_family']!r} expected={PARTITION_FAMILY!r}")
    if metadata_mismatches:
        return fail(
            "oracle metadata does not match the evaluation target: "
            + "; ".join(metadata_mismatches)
        )

    # --- Type/value validation of eval_metric, seed, n_trials: reject
    # malformed or inconsistent configuration rather than silently coercing
    # it (e.g. int("not a number") raising a raw ValueError deep inside). ---
    eval_metric = oracle["eval_metric"]
    if not isinstance(eval_metric, str) or eval_metric not in ("avg", "max"):
        return fail(
            f"oracle 'eval_metric' must be the string 'avg' or 'max'; "
            f"got {eval_metric!r}."
        )

    seed = oracle["algorithm1_seed"]
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        return fail(
            f"oracle 'algorithm1_seed' must be a non-negative integer; "
            f"got {seed!r}."
        )

    n_trials = oracle["n_trials"]
    if isinstance(n_trials, bool) or not isinstance(n_trials, int) or n_trials <= 0:
        return fail(
            f"oracle 'n_trials' must be a positive integer; got {n_trials!r}."
        )

    oracle_h5_sha256 = oracle["h5_sha256"]
    if not isinstance(oracle_h5_sha256, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", oracle_h5_sha256):
        return fail(
            f"oracle 'h5_sha256' must be exactly 64 hexadecimal characters "
            f"(a SHA-256 hex digest); got {oracle_h5_sha256!r}."
        )

    per_video = oracle["per_video"]
    oracle_video = None
    if isinstance(per_video, list):
        oracle_video = next((v for v in per_video if v.get("video_id") == VIDEO_ID), None)
    elif isinstance(per_video, dict):
        oracle_video = per_video.get(VIDEO_ID)
    if oracle_video is None:
        return fail(f"could not locate '{VIDEO_ID}' inside {ORACLE_METRICS_PATH.name}'s per_video data.")

    for key in ("S", "F", "H", "prediction_file"):
        if key not in oracle_video or oracle_video[key] is None:
            return fail(f"oracle video entry for '{VIDEO_ID}' is missing required field '{key}'.")

    prediction_path = Path(oracle_video["prediction_file"])

    print(f"Oracle config  : eval_metric={eval_metric!r} seed={seed} n_trials={n_trials}")
    print(f"Oracle target  : S={oracle_video['S']!r} F={oracle_video['F']!r} H={oracle_video['H']!r}")
    print(f"Proportion     : {FROZEN_PROPORTION} (frozen project convention - NOT stored in oracle JSON)")

    # --- File presence ---
    if not H5_PATH.exists():
        return fail(f"HDF5 file not found at expected path: {H5_PATH}")
    if not prediction_path.exists():
        return fail(f"prediction file not found at oracle-recorded path: {prediction_path}")

    # --- HDF5 hash verification against the oracle's recorded h5_sha256 ---
    computed_h5_sha256 = sha256_of(H5_PATH)
    h5_hash_ok = computed_h5_sha256 == oracle_h5_sha256
    print(f"H5 file        : {H5_PATH}")
    print(f"  oracle h5_sha256   : {oracle_h5_sha256}")
    print(f"  computed h5_sha256 : {computed_h5_sha256}")
    print(f"  -> {'MATCH' if h5_hash_ok else 'MISMATCH'}")
    if not h5_hash_ok:
        return fail(
            "HDF5 file hash does not match the oracle's recorded h5_sha256 - "
            "refusing to proceed, since this means the dataset file is not "
            "the same one the oracle values were computed from."
        )

    # --- Prediction-file hash: the oracle schema does NOT record one (confirmed by
    # inspection) - report this explicitly rather than silently skipping or
    # claiming the check succeeded. ---
    prediction_hash_status = (
        "NOT VERIFIED - the oracle JSON schema records no prediction-file "
        "hash of any kind (confirmed by direct inspection of its per_video "
        "entry's fields). This is disclosed, not silently skipped."
    )
    print(f"Prediction file: {prediction_path}")
    print(f"  prediction-file hash status: {prediction_hash_status}")

    result = evaluate_video(
        h5_path=H5_PATH,
        prediction_path=prediction_path,
        method_schema=METHOD_SCHEMA,
        video_id=VIDEO_ID,
        dataset=DATASET,
        partition_family=PARTITION_FAMILY,
        split_index=SPLIT_INDEX,
        eval_metric=eval_metric,
        random_baseline_seed=seed,
        n_trials=n_trials,
        proportion=FROZEN_PROPORTION,
    )

    print(f"Computed       : S={result.S!r} F={result.F!r} H={result.H!r}")

    checks = [
        ("S", oracle_video["S"], result.S),
        ("F", oracle_video["F"], result.F),
        ("H", oracle_video["H"], result.H),
    ]
    all_ok = True
    for name, expected, actual in checks:
        ok = expected == actual
        all_ok = all_ok and ok
        print(f"  {name}: expected={expected!r} actual={actual!r} -> {'MATCH' if ok else 'MISMATCH'}")

    if all_ok:
        print(
            "\nALL CHECKS PASSED: HDF5 hash matched the oracle, and "
            f"evaluate_video() reproduces the real Stage 8D oracle's S/F/H "
            f"for {VIDEO_ID} exactly. (Prediction-file hash was NOT "
            f"verified - see above; the oracle schema does not record one.)"
        )
        return 0
    return fail("one or more S/F/H values did not match the oracle exactly.")


if __name__ == "__main__":
    raise SystemExit(main())
