"""Batch execution: evaluate every video of a submission under one protocol.

Per-video orchestration mirrors `video_evaluation.evaluate_video()` exactly
(same reference reader, same budget, summary construction, random baseline and
metric functions); the only difference is that the prediction scores come from
a registered adapter instead of the closed three-schema importer. For the three
built-in adapters the results are identical to `evaluate_video()` (tested).

Every video is attempted. A video that fails is recorded with its error and the
record is marked incomplete; failures are never dropped silently.

Seeds: one seed (the protocol's) is used for every video. The published
per-split seed-registry convention of the earlier pipeline is not reproduced
here; use the `score` command with a seed registry for that.
"""
from __future__ import annotations

import platform
import sys
from pathlib import Path
from typing import Optional

import numpy as np

from . import __version__
from .adapters import AdapterRegistry
from .ecosystem_common import EcosystemError, utc_now_iso
from .experiment_registry import ExperimentRecord, make_experiment_id
from .hashing import sha256_file
from .human_reference_aggregation import aggregate_reference_f1, compute_human_reference_upper_bound
from .metric_engine import VideoMetricRecord, VideoMetricResult, compute_video_metric
from .model_registry import ModelRegistry
from .prediction_import import _frame_scores_to_seg_scores, _read_h5_video_group, _upsample_scores
from .protocol_registry import ProtocolProfile
from .random_baseline_engine import compute_summary_budget, run_random_baseline, select_keyshot_summary
from .submissions import PredictionSubmission
from .video_evaluation import read_reference_data

ENGINE_SEGMENTATION = "change-points-from-hdf5-reference"
ENGINE_BASELINE_ALGORITHM = "knapsack-key-shot-v1"
ENGINE_METRICS = ("S", "F", "H", "PoR", "PoH")


class BatchError(EcosystemError):
    pass


def evaluate_video_with_adapter(
    *, adapters: AdapterRegistry, adapter_name: str, h5_path, prediction_path, video_id: str,
    dataset: str, partition_family: str, split_index: int, eval_metric: str,
    random_baseline_seed: int, n_trials: int, proportion: float,
) -> VideoMetricResult:
    original = adapters.load(adapter_name, prediction_path)
    cps, n_frames, nfps, picks = _read_h5_video_group(Path(h5_path), video_id)
    if len(original) != len(picks):
        raise BatchError(f"{video_id}: {len(original)} scores but {len(picks)} sampled positions.")
    frame_scores = _upsample_scores(original, picks, n_frames)
    seg_scores = _frame_scores_to_seg_scores(frame_scores, cps)
    ref = read_reference_data(h5_path, video_id)
    capacity = compute_summary_budget(ref.n_frames, proportion)
    summary = select_keyshot_summary(seg_scores, ref.cps, ref.nfps, ref.n_frames, capacity)
    S = aggregate_reference_f1(summary, ref.user_summary, eval_metric).aggregated_f1
    baseline = run_random_baseline(
        ref.cps, ref.n_frames, ref.nfps, ref.user_summary, eval_metric, random_baseline_seed,
        n_trials=n_trials, proportion=proportion, partition_family=partition_family,
        dataset=dataset, video_id=video_id, split_index=split_index,
    )
    H = compute_human_reference_upper_bound(ref.user_summary, eval_metric).H
    record = VideoMetricRecord(
        video_id=video_id, dataset=dataset, method=adapter_name, partition_family=partition_family,
        split_index=split_index, S=S, F=baseline.F, H=H, eval_metric=eval_metric,
        algorithm1_seed=random_baseline_seed, n_trials=n_trials, n_frames=ref.n_frames,
        n_segments=int(len(cps)), n_annotators=ref.user_summary.shape[0],
        h5_file_sha256=sha256_file(Path(h5_path)), prediction_file_sha256=sha256_file(Path(prediction_path)),
        prediction_file=str(prediction_path),
    )
    return compute_video_metric(record)


def _check_engine_supports(protocol: ProtocolProfile) -> None:
    problems = []
    if protocol.segmentation != ENGINE_SEGMENTATION:
        problems.append(f"segmentation {protocol.segmentation!r} (engine supports {ENGINE_SEGMENTATION!r})")
    if protocol.random_baseline_algorithm != ENGINE_BASELINE_ALGORITHM:
        problems.append(f"random baseline algorithm {protocol.random_baseline_algorithm!r}")
    expected_rule = f"{protocol.summary_budget * 100:g}pct-knapsack"
    if protocol.random_baseline_budget_rule != expected_rule:
        problems.append(f"budget rule {protocol.random_baseline_budget_rule!r} (expected {expected_rule!r})")
    unsupported = [m for m in protocol.metric_set if m not in ENGINE_METRICS]
    if unsupported:
        problems.append(f"metrics {unsupported}")
    if problems:
        raise BatchError("The protocol declares settings the evaluation engine does not implement: "
                         + "; ".join(problems) + ".")


def _mean(values: list) -> Optional[float]:
    return float(np.mean(values)) if values else None


def run_batch(
    *, models: ModelRegistry, adapters: AdapterRegistry, submission: PredictionSubmission,
    protocol: ProtocolProfile, h5_path, split_index: int = 0,
) -> ExperimentRecord:
    model = models.get(submission.model_id, submission.model_version)
    if model is None:
        raise BatchError(f"Model {submission.model_id} {submission.model_version} is not registered.")
    if protocol.dataset_name != submission.dataset_name:
        raise BatchError(f"Protocol dataset {protocol.dataset_name!r} differs from submission dataset "
                         f"{submission.dataset_name!r}.")
    _check_engine_supports(protocol)
    h5_sha = sha256_file(Path(h5_path))
    if h5_sha != submission.h5_sha256:
        raise BatchError("The HDF5 reference differs from the one recorded in the submission (SHA-256 mismatch).")

    rows = []
    for f in submission.files:
        row = {"video_id": f.video_id, "prediction_sha256": f.sha256, "S": None, "F": None, "H": None,
               "PoR": None, "PoH": None, "PoR_error": None, "PoH_error": None, "error": None}
        try:
            if sha256_file(Path(f.path)) != f.sha256:
                raise BatchError("prediction file changed since submission (SHA-256 mismatch)")
            r = evaluate_video_with_adapter(
                adapters=adapters, adapter_name=submission.adapter_name, h5_path=h5_path,
                prediction_path=f.path, video_id=f.video_id, dataset=protocol.dataset_name,
                partition_family=protocol.partition_family, split_index=split_index,
                eval_metric=protocol.aggregation_convention,
                random_baseline_seed=protocol.random_baseline_seed,
                n_trials=protocol.random_baseline_trials, proportion=protocol.summary_budget,
            )
            row.update(S=r.S, F=r.F, H=r.H, PoR=r.PoR, PoH=r.PoH, PoR_error=r.PoR_error, PoH_error=r.PoH_error)
        except Exception as e:  # recorded, never dropped
            row["error"] = f"{type(e).__name__}: {e}"
        rows.append(row)

    ok = [r for r in rows if r["error"] is None]
    aggregates = {
        "mean_S": _mean([r["S"] for r in ok]), "mean_F": _mean([r["F"] for r in ok]),
        "mean_H": _mean([r["H"] for r in ok]),
        "mean_PoR": _mean([r["PoR"] for r in ok if r["PoR"] is not None]),
        "mean_PoH": _mean([r["PoH"] for r in ok if r["PoH"] is not None]),
        "n_PoR_defined": sum(1 for r in ok if r["PoR"] is not None),
        "n_PoH_defined": sum(1 for r in ok if r["PoH"] is not None),
    }
    payload = {
        "model": [model.model_id, model.version], "submission": submission.submission_id,
        "protocol": [protocol.protocol_id, protocol.version, protocol.fingerprint_hash()],
        "dataset": protocol.dataset_name, "h5": h5_sha, "split_index": split_index,
        "n_trials": protocol.random_baseline_trials, "seed": protocol.random_baseline_seed,
        "eval_metric": protocol.aggregation_convention, "rows": rows, "aggregates": aggregates,
    }
    exp_id, digest = make_experiment_id(payload)
    return ExperimentRecord(
        experiment_id=exp_id, model_id=model.model_id, model_version=model.version,
        submission_id=submission.submission_id, adapter_name=submission.adapter_name,
        protocol_id=protocol.protocol_id, protocol_version=protocol.version,
        protocol_fingerprint_sha256=protocol.fingerprint_hash(), dataset_name=protocol.dataset_name,
        h5_sha256=h5_sha, split_index=split_index, n_trials=protocol.random_baseline_trials,
        random_baseline_seed=protocol.random_baseline_seed, eval_metric=protocol.aggregation_convention,
        rows=tuple(rows), aggregates=aggregates, n_videos_ok=len(ok), n_videos_failed=len(rows) - len(ok),
        complete=len(ok) == len(rows) and len(rows) > 0, openuvs_version=__version__,
        python_version=sys.version.split()[0], platform=platform.platform(), numpy_version=np.__version__,
        created_utc=utc_now_iso(), content_sha256=digest,
    )
