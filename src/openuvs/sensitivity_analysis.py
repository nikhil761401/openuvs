"""MVP-register Module 5 (Sensitivity analysis) for OpenUVS.

NAMING NOTE (same disambiguation pattern as human_reference_aggregation.py
and random_baseline_engine.py): "Module 5" here is
`OPENUVS_MODULE_STATUS_REGISTER.csv`'s own mvp_module_id numbering
("Sensitivity analysis", cross-referenced there to blueprint M6+M7).
It is UNRELATED to the IEEE-manuscript blueprint's own "M5" (Human-
Reference Aggregation, implemented separately as
human_reference_aggregation.py) and unrelated to this project's Stage-N
implementation numbering (Stage 1 = Dataset Registry + Reproducibility
Auditor, Stage 2 = Prediction Import). Filed under a descriptive,
collision-free name for exactly the reason ARCHITECTURE.md's "Blueprint
vs. MVP module numbering" addendum already gives for the other two
blueprint-numbered modules. See ARCHITECTURE.md's "Modules 3 & 5
addendum" for the full disclosure.

SCOPE (per OPENUVS_MVP_REQUIREMENT_FREEZE.md's Module 5 section and
OPENUVS_MODULE_STATUS_REGISTER.csv row 5's key_blocker): this module
covers exactly the two sensitivity dimensions this project has itself
measured — random-baseline sampling uncertainty (nested bootstrap) and
aggregation-convention resweeping (avg vs. max) of an already-computed
run. It explicitly does NOT, and must NEVER, add a third dimension
that sweeps over split selection itself: "Must not expand to a
split-selection sweep (binding restriction, not a gap to fill)." A
split-selection sweep would silently imply the project's 5 standard
splits are independent draws, which Stage 8B.1's
REPEATED_SPLIT_DEPENDENCE_ANALYSIS.md has already shown they are not
(SumMe repeated-hold-out union covers 16/25 videos, TVSum 32/50 - see
SPLIT_OVERLAP_MATRIX.csv). This restriction is binding, not a scope gap
to be filled by a future revision of this file.

PORT, NOT IMPORT: per the same binding rule already applied to
human_reference_aggregation.py/random_baseline_engine.py/
metric_engine.py/prediction_import.py ("no file under src/openuvs/ may
import from, or hold a runtime dependency on, any file under
outputs/stage8a_* through outputs/stage8f_*"), `_nested_bootstrap_por()`
below is a verbatim port of outputs/stage8b_por_poh/bootstrap.py's
`nested_bootstrap_por()` (the Stage 8A decision-register's resolution
of Rev2 Section 6.1.4's open nested-vs-standard-bootstrap question,
unchanged — see that file's own docstring for the full preregistration
provenance, reproduced verbatim in this module's docstring below it).

aggregation_sensitivity_sweep() is a thin orchestration layer with NO
new math: it calls human_reference_aggregation.aggregate_reference_f1()
(S, and — via compute_human_reference_upper_bound() — H) once per
requested convention, holding F (the random-baseline denominator,
convention-independent per Algorithm 1's own construction) fixed, and
feeds the result into metric_engine.compute_video_metric() for PoR/PoH.
This is the exact disclosed signature correction already established
by metric_engine.py's own Module 4 docstring for
design/api/README.md's `compute_por()`/`compute_human_upper_bound_f1()`
naming mismatch: design/api/README.md's Module 5 section proposes
`bootstrap_por_uncertainty(video_scores: list[float], n_resamples,
seed) -> UncertaintyEstimate` and `aggregation_sensitivity_sweep(run:
RunRecord, conventions: list[str]) -> list[MetricResult]`. Neither
`video_scores` (a single flat list) nor the undefined `RunRecord` type
carries enough information to actually perform the computation each
docstring describes (nested_bootstrap_por needs per-split S values AND
per-split, per-trial F1 arrays; the sweep needs per-video prediction +
reference-annotator arrays). The ACTUAL signatures below are the
minimal concrete ones that make each function's own documented
behavior possible, left uncorrected in design/api/README.md itself per
that document's own stated nature ("Signatures Only — No
Implementation", historical record preserved).
"""
from __future__ import annotations

from typing import Optional, Sequence

import numpy as np

from .human_reference_aggregation import (
    aggregate_reference_f1,
    compute_human_reference_upper_bound,
)
from .metric_engine import compute_video_metric, VideoMetricRecord
from .models import AggregationSweepResult, UncertaintyEstimate

__version__ = "1.0.0"


class SensitivityAnalysisError(ValueError):
    """The single explicit error type for this module (analogous to
    HumanReferenceError / RandomBaselineError elsewhere in this
    package). Raised on any invalid input."""


# ---------------------------------------------------------------------------
# bootstrap_por_uncertainty (ports outputs/stage8b_por_poh/bootstrap.py's
# nested_bootstrap_por() verbatim, as a private function).
# ---------------------------------------------------------------------------

# Preregistered specification (Stage 7 Revision 2, Section 6 and 6.1.4),
# reproduced here verbatim from bootstrap.py's own docstring for
# provenance, since this function is a port of that one:
#   "Confidence intervals: 95% CI via bootstrap resampling across
#   splits/trials..." (Section 6). Section 6.1.4 (verbatim): "For a
#   given method and split-regime, the bootstrap 95% CI resamples
#   splits (with replacement) from that regime's set of per-split
#   F1/PoR/PoH scores -- not videos, not user annotations, and not the
#   100 random-summarizer trials directly." Stage 8A's decision
#   register (Task E, item 3) subsequently RESOLVED Section 6.1.4's
#   open item (whether the random-baseline denominator's own sampling
#   uncertainty is propagated into PoR's CI) by selecting the nested-
#   bootstrap approach implemented below.
def _nested_bootstrap_por(split_S, split_trial_f1s, n_resamples=10000, ci=0.95, seed=None):
    """Verbatim port of bootstrap.py's nested_bootstrap_por(). See that
    file (outputs/stage8b_por_poh/bootstrap.py) for the full 6-step
    docstring; logic reproduced unchanged here, not imported, per this
    package's binding port-not-import rule."""
    split_S = np.asarray(split_S, dtype=np.float64)
    n_splits = split_S.shape[0]
    if n_splits == 0:
        raise SensitivityAnalysisError("split_S is empty")
    if len(split_trial_f1s) != n_splits:
        raise SensitivityAnalysisError(
            "split_trial_f1s must have exactly one entry per split"
        )
    trials_arrays = []
    for i, trials in enumerate(split_trial_f1s):
        t = np.asarray(trials, dtype=np.float64)
        if t.size == 0:
            raise SensitivityAnalysisError(f"split {i}: trial_f1s is empty")
        if (t == 0).all():
            raise SensitivityAnalysisError(
                f"split {i}: all random-baseline trial F1s are zero "
                f"-- denominator F would be 0, PoR undefined"
            )
        trials_arrays.append(t)

    point_Fs = np.array([t.mean() for t in trials_arrays])
    if (point_Fs == 0).any():
        raise SensitivityAnalysisError(
            "a split's mean random-baseline F1 (denominator F) is zero: PoR undefined"
        )
    point_pors = split_S / point_Fs * 100.0
    point_estimate = float(point_pors.mean())

    rng = np.random.default_rng(seed)
    replicate_stats = np.empty(n_resamples, dtype=np.float64)
    for b in range(n_resamples):
        split_idx = rng.integers(0, n_splits, size=n_splits)
        replicate_pors = np.empty(n_splits, dtype=np.float64)
        for k, si in enumerate(split_idx):
            trials = trials_arrays[si]
            resampled_trials = trials[rng.integers(0, trials.size, size=trials.size)]
            F_resampled = resampled_trials.mean()
            if F_resampled == 0:
                F_resampled = np.nextafter(0.0, 1.0)
            replicate_pors[k] = split_S[si] / F_resampled * 100.0
        replicate_stats[b] = replicate_pors.mean()

    alpha = 1 - ci
    lo = float(np.percentile(replicate_stats, 100 * (alpha / 2)))
    hi = float(np.percentile(replicate_stats, 100 * (1 - alpha / 2)))
    return point_estimate, lo, hi


def bootstrap_por_uncertainty(
    split_S: Sequence[float],
    split_trial_f1s: Sequence[Sequence[float]],
    n_resamples: int = 10000,
    seed: Optional[int] = None,
    ci: float = 0.95,
) -> UncertaintyEstimate:
    """Nested-bootstrap PoR uncertainty for one method/dataset, across
    its own set of splits (MVP-register Module 5; blueprint M7's
    nested_bootstrap_por(), ported — see module docstring).

    split_S: one S (method F1) value per split.
    split_trial_f1s: one length-n_trials array of split-level random-
      baseline trial F1 values per split (= the mean, across that
      split's videos, of each trial index's per-video F1 — matching
      outputs/stage8e_strengthening/scripts/compute_dsnet_nested_
      bootstrap.py's own construction of this input, the real,
      already-executed, already-verified precedent for this exact
      computation).

    `addresses` on the returned UncertaintyEstimate is always exactly
    `["random_baseline_sampling"]` — this estimate never claims to
    address split/video non-independence (see module docstring's
    binding restriction).
    """
    point, lo, hi = _nested_bootstrap_por(
        split_S, split_trial_f1s, n_resamples=n_resamples, ci=ci, seed=seed
    )
    return UncertaintyEstimate(
        kind="random_baseline_bootstrap",
        method="nested_bootstrap",
        point_estimate=point,
        ci_low=lo,
        ci_high=hi,
        ci=ci,
        n_resamples=n_resamples,
        seed=seed,
        addresses=["random_baseline_sampling"],
    )


# ---------------------------------------------------------------------------
# aggregation_sensitivity_sweep (thin orchestration over
# human_reference_aggregation.py + metric_engine.py; no new math).
# ---------------------------------------------------------------------------

_SUPPORTED_CONVENTIONS = ("avg", "max")


def aggregation_sensitivity_sweep(
    *,
    video_id: str,
    method: str,
    dataset: str,
    partition_family: str,
    split_index: int,
    pred_summary: Sequence,
    reference_summaries: Sequence,
    F: float,
    conventions: Sequence[str] = _SUPPORTED_CONVENTIONS,
    **extra_record_fields,
) -> list[AggregationSweepResult]:
    """Re-score one video under each aggregation convention in
    `conventions` (MVP-register Module 5; the aggregation-convention
    half of Experiment 2's sweep, generalized into a callable
    interface — see module docstring for the scope restriction this
    does NOT also cover, split selection).

    `pred_summary` is the method's own binary keyframe/keyshot summary
    for this video; `reference_summaries` is the full
    (n_annotators, n_frames) array of per-annotator binary summaries —
    the SAME array is scored both as S's reference set (method vs.
    every annotator, aggregate_reference_f1) and, via leave-one-out,
    as H's own reference set (compute_human_reference_upper_bound),
    mirroring real_data_scoring.py's own real, already-executed
    construction exactly (both S and H are per-reference-aggregated
    quantities under the SAME convention — this is why both change
    between the avg and max columns of
    EXPERIMENT2_AGGREGATION_SENSITIVITY.csv, not only H).

    `F` (the random-baseline denominator) is convention-independent —
    Algorithm 1's knapsack key-shot selection does not depend on the
    human-reference aggregation convention — and is passed through to
    every convention's VideoMetricRecord unchanged, matching
    EXPERIMENT2_AGGREGATION_SENSITIVITY.csv's own schema, which tracks
    S/H/PoR/PoH per convention but never a convention-dependent F.

    Unsupported `conventions` entries raise SensitivityAnalysisError
    (only 'avg'/'max' are supported, per design/api/README.md's own
    stated restriction: "currently only 'avg'/'max' supported").
    """
    for c in conventions:
        if c not in _SUPPORTED_CONVENTIONS:
            raise SensitivityAnalysisError(
                f"unsupported convention {c!r}; only {_SUPPORTED_CONVENTIONS} "
                "are supported"
            )

    results: list[AggregationSweepResult] = []
    for convention in conventions:
        S = aggregate_reference_f1(
            pred_summary, reference_summaries, convention
        ).aggregated_f1
        H = compute_human_reference_upper_bound(
            reference_summaries, convention
        ).H
        record = VideoMetricRecord(
            video_id=video_id,
            dataset=dataset,
            method=method,
            partition_family=partition_family,
            split_index=split_index,
            S=S,
            F=F,
            H=H,
            eval_metric=convention,
            **extra_record_fields,
        )
        metric_result = compute_video_metric(record)
        results.append(
            AggregationSweepResult(
                video_id=video_id,
                method=method,
                dataset=dataset,
                convention=convention,
                S=metric_result.S,
                F=metric_result.F,
                H=metric_result.H,
                PoR=metric_result.PoR,
                PoH=metric_result.PoH,
                PoR_error=metric_result.PoR_error,
                PoH_error=metric_result.PoH_error,
            )
        )
    return results
