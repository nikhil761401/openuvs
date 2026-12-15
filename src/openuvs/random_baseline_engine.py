"""Blueprint M6 (Random Baseline and Summary Budget) for OpenUVS.

SCOPE (per the authorizing brief, Part 3): this module owns summary-
budget calculation, knapsack-based keyshot selection (reusable for both
random-baseline and real-method predictions), random importance-score
generation, and the repeated random-baseline trial procedure (Algorithm
1) that produces Module 4's "F" input. It does NOT own PoR/PoH
computation (blueprint M4), human-reference aggregation or leave-one-
out construction (blueprint M5, see human_reference_aggregation.py —
reused here, not duplicated, for per-reference F1 scoring), or model
inference / frame-score normalization (blueprint M2).

NAMING NOTE (resolves the governance gap flagged in KNOWN_LIMITATIONS.md
item 15, same disambiguation as human_reference_aggregation.py):
"blueprint M6" here is the IEEE-manuscript blueprint's numbering
("Random-baseline generation" — already named as Module 4's separate,
unimplemented dependency in metric_engine.py's own docstring and
KNOWN_LIMITATIONS item 15). It is NOT `OPENUVS_MODULE_STATUS_REGISTER
.csv`'s mvp_module_id 6, which is the ALREADY-IMPLEMENTED Reproducibility
Auditor (`audit.py`, Stage 1) — an entirely different, already-shipped
component. This module is filed under its blueprint identity, as a new
source file (`random_baseline_engine.py`), precisely to avoid that
collision. See ARCHITECTURE.md's "Blueprint vs. MVP module numbering"
addendum.

PORT, NOT IMPORT: per ARCHITECTURE.md's binding rule (no src/openuvs/
runtime dependency on outputs/stage8a_*-stage8f_*), the knapsack solver
below is ported (not imported) from
outputs/stage8b_por_poh/random_baseline.py's `knapsack_select()`
(unmodified 0/1-knapsack DP solver), and the real-data trial mechanics
(segment-level uniform random draw, real capacity/weight construction)
are ported from outputs/stage8d_experiment1/scripts/real_data_scoring
.py's `random_trial_keyshot_summary()` / `run_algorithm1_real()`. Per-
reference F1 aggregation is NOT re-ported here — it is imported from
this package's own human_reference_aggregation.py
(`aggregate_reference_f1()`), which already owns that logic; this
module never redefines it, per the brief's explicit "do not create
duplicate implementations of existing mathematical functions without
documented justification."

FROZEN METHODOLOGICAL REQUIREMENTS preserved exactly (see each
function's docstring for where): <=15% summary-length budget; same
knapsack-based keyshot-selection procedure for random and real
summaries; 100 trials per split by default; existing seed policy
(seeds are looked up from the approved, frozen SEED_REGISTRY.csv via
SeedRegistryReader — never recomputed or invented here); partition-
family-specific seed handling (the registry lookup key always includes
partition_family, and this module never shares a lookup across
incompatible partition families); the existing SumMe/TVSum evaluation
conventions (consumed via human_reference_aggregation.eval_metric_for_
dataset(), not reimplemented); the established F1 definition and
zero-denominator handling (F1 = 0.0 on an empty prediction or
reference, per aggregate_reference_f1() / its ported _f1_score_binary).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Sequence
import csv

import numpy as np

from .human_reference_aggregation import aggregate_reference_f1


class RandomBaselineError(ValueError):
    """The single explicit error type for this module (analogous to
    MetricInputError / HumanReferenceError elsewhere in this
    package)."""


# ---------------------------------------------------------------------------
# Ported math (private): 0/1 knapsack DP solver, verbatim from Stage 8B
# random_baseline.knapsack_select(). Not duplicated or independently
# redefined anywhere else in this package.
# ---------------------------------------------------------------------------

def _knapsack_select(values, weights, capacity) -> list:
    """Verbatim port of Stage 8B random_baseline.knapsack_select():
    0/1 knapsack via dynamic programming. Returns the sorted list of
    selected item indices maximizing total value subject to total
    weight <= capacity."""
    values = list(values)
    weights = [int(w) for w in weights]
    capacity = int(capacity)
    n = len(values)
    if n != len(weights):
        raise RandomBaselineError("values and weights must have equal length")
    if n == 0:
        return []
    if capacity < 0:
        raise RandomBaselineError("capacity must be >= 0")
    if any(w < 0 for w in weights):
        raise RandomBaselineError("weights must be >= 0")
    if capacity == 0:
        return []
    dp = np.zeros((n + 1, capacity + 1), dtype=np.float64)
    for i in range(1, n + 1):
        w_i, v_i = weights[i - 1], values[i - 1]
        dp[i, :] = dp[i - 1, :]
        if w_i <= capacity:
            cand = dp[i - 1, : capacity + 1 - w_i] + v_i
            dp[i, w_i:] = np.maximum(dp[i, w_i:], cand)
    selected = []
    c = capacity
    for i in range(n, 0, -1):
        if dp[i, c] != dp[i - 1, c]:
            selected.append(i - 1)
            c -= weights[i - 1]
            if c < 0:
                raise RuntimeError("internal knapsack backtrack error")
    selected.reverse()
    return selected


# ---------------------------------------------------------------------------
# Summary budget + keyshot selection (shared by random and real summaries).
# ---------------------------------------------------------------------------

def compute_summary_budget(n_frames: int, proportion: float = 0.15) -> int:
    """Frozen <=15% summary-length budget: capacity = floor(proportion
    * n_frames). Matches the real pipeline's own
    `capacity = int(n_frames * proportion)` construction
    (real_data_scoring.py), not Stage 8B's synthetic-only
    `generate_keyshot_binary_summary()` convention (which instead
    builds capacity from summed *segment* lengths) — this is the
    REAL-data convention, consistent with the brief's own frozen
    requirement of "at most 15%" and with score_experiment1.py's
    production usage."""
    if n_frames <= 0:
        raise RandomBaselineError(f"n_frames must be > 0, got {n_frames}")
    if not (0 < proportion <= 1):
        raise RandomBaselineError(
            f"proportion must be in (0, 1], got {proportion}"
        )
    return int(n_frames * proportion)


def select_keyshot_summary(
    seg_scores: Sequence,
    cps: Sequence,
    nfps: Sequence,
    n_frames: int,
    capacity: int,
) -> np.ndarray:
    """Knapsack-based keyshot selection + conversion to a frame-level
    binary summary. Ported from real_data_scoring.get_keyshot_summary_
    real()'s selection step (the part after frame/segment score
    construction, which belongs to blueprint M2 / prediction_import.py
    and is not duplicated here).

    Used identically for a real method's seg_scores (as already
    produced by Module 2's NormalizedScores.seg_scores) and for a
    random baseline's seg_scores (generate_random_segment_scores()
    below) — "the same selection procedure for random summaries and
    real-method summaries," per the brief.

    seg_scores : (n_segments,) int-like — knapsack VALUES
    cps        : (n_segments, 2) int-like — inclusive [first, last]
                 frame index per segment
    nfps       : (n_segments,) int-like — number of frames per segment;
                 knapsack WEIGHTS
    n_frames   : total frame count (for the output array's length)
    capacity   : knapsack capacity, e.g. from compute_summary_budget()
    """
    cps_arr = np.asarray(cps, dtype=np.int64)
    nfps_arr = np.asarray(nfps, dtype=np.int64)
    seg_scores_arr = np.asarray(seg_scores)
    if cps_arr.ndim != 2 or cps_arr.shape[1] != 2:
        raise RandomBaselineError(
            f"cps must have shape (n_segments, 2), got {cps_arr.shape}"
        )
    n_segments = cps_arr.shape[0]
    if nfps_arr.shape[0] != n_segments or seg_scores_arr.shape[0] != n_segments:
        raise RandomBaselineError(
            f"cps ({n_segments} segments), nfps ({nfps_arr.shape[0]}), "
            f"and seg_scores ({seg_scores_arr.shape[0]}) must all agree "
            f"on segment count"
        )
    if n_frames <= 0:
        raise RandomBaselineError(f"n_frames must be > 0, got {n_frames}")
    if capacity < 0:
        raise RandomBaselineError(f"capacity must be >= 0, got {capacity}")
    packed = _knapsack_select(seg_scores_arr.tolist(), nfps_arr.tolist(), capacity)
    summary = np.zeros(n_frames, dtype=np.bool_)
    for seg_idx in packed:
        first, last = cps_arr[seg_idx]
        summary[first:last + 1] = True
    return summary


def generate_random_segment_scores(n_segments: int, rng: np.random.Generator) -> np.ndarray:
    """Draw per-segment random importance scores at the same int(0,1000)
    scale the real pipeline's seg_scores use (frame_scores_to_seg_scores
    in prediction_import.py computes `int(1000 * mean(...))`). Ported
    verbatim from real_data_scoring.random_trial_keyshot_summary()'s
    inline draw: `(1000 * rng.random(n_segments)).astype(int64)`. This
    is the documented, minimal collapse of the real per-frame-score
    pipeline to the no-model-score random-baseline case (see
    real_data_scoring.py's module docstring for the full justification
    this ports from)."""
    if n_segments <= 0:
        raise RandomBaselineError(f"n_segments must be > 0, got {n_segments}")
    return (1000 * rng.random(n_segments)).astype(np.int64)


# ---------------------------------------------------------------------------
# Random-baseline trial + repeated-trial (Algorithm 1) procedure.
# ---------------------------------------------------------------------------

@dataclass
class RandomBaselineResult:
    """One (video, split)'s complete random-baseline (Algorithm 1)
    result — this is Module 4's "F" input, plus full provenance."""
    F: float
    n_trials: int
    eval_metric: str
    proportion: float
    seed: Optional[int]
    partition_family: Optional[str] = None
    dataset: Optional[str] = None
    video_id: Optional[str] = None
    split_index: Optional[int] = None
    trial_f1s: Optional[list] = None  # populated iff requested


def run_random_baseline_trial(
    cps: Sequence,
    n_frames: int,
    nfps: Sequence,
    reference_summaries: Sequence,
    eval_metric: str,
    rng: np.random.Generator,
    proportion: float = 0.15,
) -> float:
    """One Algorithm-1 trial: draw random per-segment importance
    scores, select a keyshot summary via the identical knapsack
    procedure used for real methods, score it against
    reference_summaries under the frozen avg/max convention. Returns
    the trial's F1.

    This never mutates cps/nfps/reference_summaries - each call reads
    them fresh via select_keyshot_summary()/aggregate_reference_f1(),
    both of which copy via np.asarray rather than write back."""
    cps_arr = np.asarray(cps, dtype=np.int64)
    n_segments = cps_arr.shape[0]
    seg_scores = generate_random_segment_scores(n_segments, rng)
    capacity = compute_summary_budget(n_frames, proportion)
    summary = select_keyshot_summary(seg_scores, cps_arr, nfps, n_frames, capacity)
    result = aggregate_reference_f1(summary, reference_summaries, eval_metric)
    return result.aggregated_f1


def run_random_baseline(
    cps: Sequence,
    n_frames: int,
    nfps: Sequence,
    reference_summaries: Sequence,
    eval_metric: str,
    seed: int,
    *,
    n_trials: int = 100,
    proportion: float = 0.15,
    partition_family: Optional[str] = None,
    dataset: Optional[str] = None,
    video_id: Optional[str] = None,
    split_index: Optional[int] = None,
    return_trial_f1s: bool = False,
) -> RandomBaselineResult:
    """Run n_trials (preregistered: 100) of Algorithm 1 for ONE video,
    using a single numpy Generator seeded once (trial-to-trial
    randomness advances the same Generator sequentially, matching
    real_data_scoring.run_algorithm1_real()'s "not re-seeded per
    trial" behavior exactly, for full reproducibility of the entire
    100-trial sequence from one seed). Returns F = mean F1 across all
    trials, plus full provenance.

    Does NOT look up or generate the seed itself - the caller supplies
    an already-resolved seed (e.g. from SeedRegistryReader below),
    consistent with "do not silently regenerate seeds or replace the
    established seed registry.\""""
    if n_trials <= 0:
        raise RandomBaselineError(f"n_trials must be > 0, got {n_trials}")
    if n_frames <= 0:
        raise RandomBaselineError(f"n_frames must be > 0, got {n_frames}")
    rng = np.random.default_rng(seed)
    trial_f1s = []
    for _ in range(n_trials):
        f1 = run_random_baseline_trial(
            cps, n_frames, nfps, reference_summaries, eval_metric, rng, proportion
        )
        trial_f1s.append(f1)
    return RandomBaselineResult(
        F=float(np.mean(trial_f1s)),
        n_trials=n_trials,
        eval_metric=eval_metric,
        proportion=proportion,
        seed=seed,
        partition_family=partition_family,
        dataset=dataset,
        video_id=video_id,
        split_index=split_index,
        trial_f1s=list(trial_f1s) if return_trial_f1s else None,
    )


# ---------------------------------------------------------------------------
# Seed registry (read-only lookup; never regenerates or invents seeds).
# ---------------------------------------------------------------------------

class SeedRegistryReader:
    """Read-only loader for an approved algorithm1_trial seed registry
    CSV (e.g. outputs/stage8b1_statistical_amendment/SEED_REGISTRY.csv).

    Ported logic, not an import: this re-derives
    outputs/stage8d_experiment1/scripts/seed_registry.py's
    SeedRegistry.get_algorithm1_seed() lookup (verbatim row match on
    dataset/partition_family/split_index, never a recomputation from
    any seed-derivation formula), so src/openuvs has zero runtime
    import from that outputs/ file. The CSV path is supplied by the
    caller at call time - this class never embeds or hardcodes a
    project-specific path, and never writes to the CSV.

    Preserves partition-family-specific seed handling: the lookup key
    always includes partition_family, so a DSNet-partition seed is
    never returned for, or confused with, an XAI-SUM_CA-SUM-partition
    lookup at the same (dataset, split_index) - this is the mechanism
    by which "do not share random-baseline results across incompatible
    partition families" is enforced structurally, not just by
    convention.
    """

    def __init__(self, csv_path):
        self.csv_path = Path(csv_path)
        with open(self.csv_path, newline="", encoding="utf-8") as f:
            self.rows = list(csv.DictReader(f))

    def get_algorithm1_seed(self, dataset: str, partition_family: str, split_index: int) -> int:
        matches = [
            r for r in self.rows
            if r.get("category") == "algorithm1_trial"
            and r.get("dataset") == dataset
            and r.get("partition_family") == partition_family
            and r.get("split_index") == str(split_index)
        ]
        if len(matches) != 1:
            raise RandomBaselineError(
                f"Expected exactly 1 algorithm1_trial seed row for "
                f"(dataset={dataset}, partition_family={partition_family}, "
                f"split_index={split_index}) in {self.csv_path}, found "
                f"{len(matches)}."
            )
        return int(matches[0]["seed"])
