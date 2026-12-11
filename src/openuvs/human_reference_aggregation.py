"""Blueprint M5 (Human-Reference Aggregation) for OpenUVS.

SCOPE (per the authorizing brief, Part 2): this module owns
human-reference aggregation — combining per-annotator F1 scores for a
predicted (or left-out-annotator) summary into one video-level result
under either the Average or Maximum convention — and the leave-one-out
construction of H (the human-upper-bound score Module 4 consumes).

It does NOT own: keyshot selection, knapsack optimization, random-
baseline trial generation (blueprint M6, see random_baseline_engine.py),
or PoR/PoH computation (blueprint M4, see metric_engine.py). This
module's outputs (H, and the general per-reference aggregation
primitive used to compute it) are consumed, never recomputed, by those
other modules.

NAMING NOTE (resolves the governance gap flagged in KNOWN_LIMITATIONS.md
item 15): "blueprint M5" here refers to the IEEE-manuscript blueprint's
8-module numbering (as already used by metric_engine.py's own
docstring and KNOWN_LIMITATIONS items 15-16), NOT to
`OPENUVS_MODULE_STATUS_REGISTER.csv`'s mvp_module_id numbering, which
assigns id 5 to an unrelated component ("Sensitivity analysis":
bootstrap uncertainty + aggregation-convention resweeping of already-
computed metric results) and id 6 to the already-implemented
Reproducibility Auditor (`audit.py`, Stage 1). This module is filed
under its blueprint identity, as a new source file
(`human_reference_aggregation.py`), precisely so it is never confused
with either of those existing, differently-numbered MVP register
entries. See ARCHITECTURE.md's "Blueprint vs. MVP module numbering"
addendum for the full disambiguation.

PORT, NOT IMPORT: per the binding rule in ARCHITECTURE.md ("no file
under src/openuvs/ may import from, or hold a runtime dependency on,
any file under outputs/stage8a_* through outputs/stage8f_*"), the two
mathematical primitives below are ported (not imported) from:
  - `_f1_score_binary()`  <- outputs/stage8b_por_poh/random_baseline.py's
    `f1_score_binary()`, confirmed line-for-line equivalent to
    outputs/stage8d_experiment1/scripts/real_data_scoring.py's use of
    the same function (that file imports it from Stage 8B unmodified).
  - `_aggregate_reference_f1()` <- the per-reference aggregation logic
    inside outputs/stage8d_experiment1/scripts/real_data_scoring.py's
    `get_summ_f1score_real()`.
  - the leave-one-out loop in `compute_human_reference_upper_bound()`
    <- the same file's `compute_human_upper_bound_f1()`.
This follows the same precedent already established by
prediction_import.py (Stage 2) and metric_engine.py (Module 4):
documented as a justified adaptation, not a stop-and-report conflict.

FROZEN DATASET CONVENTION: SumMe uses Maximum aggregation; TVSum uses
Average aggregation (`eval_metric_for_dataset()`). This module records
the convention as provenance; it does not invent or override it. An
alternative eval_metric may still be supplied explicitly (e.g. for a
sensitivity-analysis comparison) without touching the dataset default
or mutating any input array — see `aggregate_reference_f1()`'s and
`compute_human_reference_upper_bound()`'s docstrings for the exact
non-mutation guarantee.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Sequence

import numpy as np


class HumanReferenceError(ValueError):
    """The single explicit error type for this module (analogous to
    MetricInputError / PredictionFormatError / RegistryStoreError
    elsewhere in this package). Raised on any invalid input: shape
    mismatch, unsupported eval_metric, fewer than 2 annotators for a
    leave-one-out computation, or an unknown dataset name passed to
    eval_metric_for_dataset()."""


_SUPPORTED_EVAL_METRICS = ("avg", "max")

# Frozen dataset -> evaluation-convention mapping (Stage 7 Rev2 /
# DSNet-master/src/evaluate.py: "eval_metric = 'avg' if 'tvsum' in
# test_key else 'max'" — i.e. SumMe=Maximum, TVSum=Average). Recorded
# here as provenance only; this module never infers a dataset's
# convention from anything other than this explicit, frozen table.
_DATASET_EVAL_METRIC = {
    "SumMe": "max",
    "TVSum": "avg",
}


def eval_metric_for_dataset(dataset: str) -> str:
    """Return the frozen evaluation convention ('avg' or 'max') for a
    known dataset name. Raises HumanReferenceError for any dataset not
    in the frozen table — this function never guesses a convention for
    an unrecognized dataset."""
    try:
        return _DATASET_EVAL_METRIC[dataset]
    except KeyError:
        raise HumanReferenceError(
            f"No frozen evaluation convention recorded for dataset "
            f"{dataset!r}; known datasets are "
            f"{sorted(_DATASET_EVAL_METRIC)}."
        ) from None


def _f1_score_binary(pred: np.ndarray, truth: np.ndarray) -> float:
    """Verbatim port of Stage 8B random_baseline.f1_score_binary() /
    the equivalent logic real_data_scoring.py uses unmodified. Empty-
    selection rule preserved exactly: if either vector selects nothing,
    F1 = 0.0 rather than raising."""
    pred = np.asarray(pred, dtype=bool)
    truth = np.asarray(truth, dtype=bool)
    if pred.shape != truth.shape:
        raise HumanReferenceError(
            f"shape mismatch: pred {pred.shape} vs truth {truth.shape}"
        )
    overlap = int(np.logical_and(pred, truth).sum())
    pred_count = int(pred.sum())
    truth_count = int(truth.sum())
    if pred_count == 0 or truth_count == 0:
        return 0.0
    precision = overlap / pred_count
    recall = overlap / truth_count
    if precision + recall == 0:
        return 0.0
    return float(2 * precision * recall / (precision + recall))


def _validate_eval_metric(eval_metric: str) -> None:
    if eval_metric not in _SUPPORTED_EVAL_METRICS:
        raise HumanReferenceError(
            f"Invalid eval_metric {eval_metric!r}; must be one of "
            f"{_SUPPORTED_EVAL_METRICS}."
        )


@dataclass
class ReferenceAggregationResult:
    """One prediction's (or left-out annotator's) F1 aggregated across
    a set of reference summaries under one eval_metric."""
    aggregated_f1: float
    eval_metric: str
    n_references: int
    per_reference_f1: Optional[list] = None  # populated iff requested


def aggregate_reference_f1(
    pred_summary: Sequence,
    reference_summaries: Sequence,
    eval_metric: str,
    *,
    return_per_reference: bool = False,
) -> ReferenceAggregationResult:
    """Score one binary prediction against a set of human reference
    summaries, aggregated by the frozen Average or Maximum convention.

    Ported from real_data_scoring.get_summ_f1score_real() — this is the
    GENERAL per-reference aggregation primitive: it is used directly
    for scoring a real or random-baseline prediction against all
    annotators, and reused (one call per left-out annotator) inside
    compute_human_reference_upper_bound() below. Neither caller ever
    duplicates this aggregation logic.

    Non-mutation guarantee: this function reads `pred_summary` and
    `reference_summaries` via np.asarray (which copies only if the
    input is not already a compatible ndarray) and never writes back
    into either argument — swapping `eval_metric` between calls never
    touches the predictions or references supplied.

    pred_summary : (n_frames,) bool-like
    reference_summaries : (n_references, n_frames) bool-like
    eval_metric : 'avg' (TVSum convention) or 'max' (SumMe convention)
    """
    _validate_eval_metric(eval_metric)
    pred = np.asarray(pred_summary, dtype=bool)
    refs = np.asarray(reference_summaries, dtype=bool)
    if refs.ndim != 2:
        raise HumanReferenceError(
            f"reference_summaries must be 2-D (n_references, n_frames), "
            f"got shape {refs.shape}"
        )
    n_references, n_frames = refs.shape
    if n_references == 0:
        raise HumanReferenceError("reference_summaries has zero references")
    if pred.ndim != 1:
        raise HumanReferenceError(
            f"pred_summary must be 1-D (n_frames,), got shape {pred.shape}"
        )
    if pred.shape[0] != n_frames:
        raise HumanReferenceError(
            f"pred_summary length {pred.shape[0]} does not match "
            f"reference_summaries' n_frames {n_frames}"
        )
    per_ref = [_f1_score_binary(pred, refs[i]) for i in range(n_references)]
    if eval_metric == "avg":
        aggregated = float(np.mean(per_ref))
    else:  # "max"
        aggregated = float(np.max(per_ref))
    return ReferenceAggregationResult(
        aggregated_f1=aggregated,
        eval_metric=eval_metric,
        n_references=n_references,
        per_reference_f1=list(per_ref) if return_per_reference else None,
    )


@dataclass
class HumanReferenceResult:
    """One video's leave-one-out human-reference-upper-bound result
    (this is Module 4's "H" input). per_annotator_f1[i] is the F1 of
    annotator i's own summary, scored (under eval_metric) against the
    OTHER (n_annotators - 1) annotators — populated iff requested."""
    H: float
    eval_metric: str
    n_annotators: int
    per_annotator_f1: Optional[list] = None  # populated iff requested


def compute_human_reference_upper_bound(
    user_summary: Sequence,
    eval_metric: str,
    *,
    return_per_reference: bool = False,
) -> HumanReferenceResult:
    """Leave-one-out human-upper-bound F1 for one video (= Module 4's H).

    For each annotator i among U total, scores annotator i's own binary
    summary as the "prediction" against the OTHER (U-1) annotators
    (treated as ground truth), via aggregate_reference_f1() under the
    same eval_metric. Returns the mean over i.

    Ported from real_data_scoring.compute_human_upper_bound_f1(), same
    "requires >=2 annotators" validation (SumMe/TVSum both have >=15
    annotators per video, so this should never trigger on real data —
    disclosed rather than silently relaxed).

    Non-mutation guarantee: user_summary is read via np.asarray once;
    np.delete() used inside the loop returns a NEW array per iteration
    and never modifies the original user_summary array or any prior
    iteration's view of it.
    """
    _validate_eval_metric(eval_metric)
    arr = np.asarray(user_summary, dtype=bool)
    if arr.ndim != 2:
        raise HumanReferenceError(
            f"user_summary must be 2-D (n_annotators, n_frames), got "
            f"shape {arr.shape}"
        )
    n_annotators = arr.shape[0]
    if n_annotators < 2:
        raise HumanReferenceError(
            f"compute_human_reference_upper_bound requires >=2 "
            f"annotators to leave one out, got {n_annotators}"
        )
    loo_f1s = []
    for i in range(n_annotators):
        pred_i = arr[i]
        others = np.delete(arr, i, axis=0)
        result = aggregate_reference_f1(pred_i, others, eval_metric)
        loo_f1s.append(result.aggregated_f1)
    return HumanReferenceResult(
        H=float(np.mean(loo_f1s)),
        eval_metric=eval_metric,
        n_annotators=n_annotators,
        per_annotator_f1=list(loo_f1s) if return_per_reference else None,
    )
