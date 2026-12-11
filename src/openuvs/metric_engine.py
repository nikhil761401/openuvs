"""Metric Engine module (OpenUVS Module 4 — MVP crossref blueprint M4 only).

Authorization: "OpenUVS MODULE 4 — COMPLETE DESIGN FREEZE, IMPLEMENTATION,
TESTING AND VERIFICATION" (frozen decisions Part B of that brief).

Responsibility (frozen, Part B1 of the authorizing brief): given
already-computed per-video S (model performance), F (random-baseline
performance), and H (leave-one-out average-human-summarizer F1) —
produced entirely by an upstream evaluation layer this module never
calls into — compute PoR and PoH, produce per-video result records,
aggregate them to one split-level result, validate inputs explicitly,
and record enough provenance to trace every result back to its
inputs.

Explicitly OUT OF SCOPE (frozen, Part B1 — never silently absorbed
into this module):
- Prediction inference, frame- or segment-score normalization,
  keyshot/knapsack selection (Module 2's and the research pipeline's
  territory, not this module's).
- Human-reference aggregation / leave-one-out construction (blueprint
  M5 — a genuine, currently-unresolved gap in this project's own MVP
  module register; this module receives H as an already-aggregated
  scalar and never computes it).
- Random-summary generation / Algorithm-1 trial execution (blueprint
  M6 — this module consumes F, it does not generate random-baseline
  trials).
- Model training, dataset registration, repeated-split inferential
  statistics, manuscript-level reporting.

Why the PoR/PoH formulas are PORTED here, not imported
--------------------------------------------------------
This project's own binding architecture rule (ARCHITECTURE.md, "What
is explicitly NOT in this architecture", unchanged since Stage 1):
no file under `src/openuvs/` may import from, or hold a runtime
dependency on, any file under `outputs/stage8a_*` through
`outputs/stage8f_*` — those directories are read-only research
outputs, cited in documentation only, never a runtime import target.
`outputs/stage8b_por_poh/por_poh.py` (home of the preregistered PoR/PoH
formulas) lives inside that protected area.

The authorizing brief's Part B4 separately says "Reuse Stage 8B
mathematical functions where possible. Do not duplicate or
independently redefine the formulas." To honor both instructions
simultaneously, this module PORTS `por()`/`poh()` verbatim — the exact
formula and the exact zero-denominator-raises convention, cited to
their precise source — as private functions `_por()`/`_poh()`, exactly
the same strategy `prediction_import.py` already uses (and discloses)
for its own ported Stage 8D normalization functions. This is not an
independent redefinition: the arithmetic and error semantics are
unchanged from outputs/stage8b_por_poh/por_poh.py's `por()`/`poh()`,
reused only in scalar form (Module 4's own input model already
guarantees scalar, range-validated S/F/H per video before either
function is ever called — see `_validate_record` below — so the
array/broadcast machinery of the original is not needed here; this is
a documented, justified adaptation per the brief's Part B2: "Do not
blindly copy this conceptual list if the existing architecture has a
more appropriate equivalent. Document any justified adaptation.").

Preserved verbatim from the preregistered definition (Stage 7
Revision 2, Section 5.5, as carried into outputs/stage8b_por_poh/
por_poh.py and re-confirmed by the prior read-only Module 4 audit):
    PoR = S / F * 100
    PoH = S / H * 100
PoR means Performance over Random. PoH means Performance over Human.
Neither ratio is a probability. Neither ratio is bounded by 100.
Clipping at 100 is never performed. Infinity/NaN is never silently
returned — a zero or near-zero denominator (F == 0 or H == 0) raises
MetricInputError, this module's single explicit-error-raising
convention, playing the same role `PoRInputError` plays in the
ported-from source, `PredictionFormatError` in Module 2, and
`RegistryStoreError` in Stage 1.1's store.py.

Aggregation convention (frozen, Part B5 of the authorizing brief, and
independently confirmed by direct inspection of
outputs/stage8d_experiment1/scripts/score_experiment1.py's own
S_split/F_split/H_split computation — see lines ~205-207 there):
first take the mean of S, the mean of F, and the mean of H across all
videos belonging to the same (dataset, method, partition_family,
split_index); only THEN apply the PoR/PoH formula to those three
means. This is NOT the mean of per-video PoR/PoH ratios. A split whose
mean F (or H) is exactly zero reports PoR (or PoH) as None with an
explicit *_error message, rather than raising and discarding the
entire split result — this mirrors score_experiment1.py's own
try/except-around-por()/poh()-call pattern exactly. The identical
try/except-not-raise handling applies one level down too: a single
video whose own F or H happens to be exactly zero (both are
independently legitimate F1 values — see `compute_video_metric`'s
docstring) gets PoR=None/PoH=None plus a populated *_error message on
its own VideoMetricResult, never a raised exception that would abort
the whole computation. In both cases, every OTHER genuinely invalid
field (non-numeric, NaN/Inf, out of [0,1], bad identity, malformed
provenance) still raises MetricInputError immediately and
unconditionally — only the one derived ratio's zero-denominator case
degrades to an explicit error field instead of an exception.
"""
from __future__ import annotations

import datetime as _dt
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Union

import numpy as np

from .serialization import to_json

__version__ = "1.0.0"

PathLike = Union[str, "os.PathLike[str]"]

_VALID_EVAL_METRICS = ("avg", "max")


def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat()


class MetricInputError(ValueError):
    """Raised for any invalid, malformed, incompatible, or ambiguous
    Module 4 input — a bad numeric value, a missing/unknown identity
    field, a mixed-population aggregation request, or a structurally
    invalid serialized record. Explicit and loud, never a silent
    NaN/Inf/best-effort result — the same role `PoRInputError` plays
    in outputs/stage8b_por_poh/por_poh.py (this module's ported-from
    source), `PredictionFormatError` plays in prediction_import.py,
    and `RegistryStoreError` plays in store.py. A MetricInputError
    raised out of `compute_video_metric()` or `aggregate_split()`
    means NO VideoMetricResult / SplitMetricResult was constructed for
    the failing input — this module never returns a partially-filled
    or best-effort result on a genuinely invalid input (the one
    documented exception, at both the per-video and split levels, is
    a zero PoR/PoH denominator: that specific, internally-raised
    MetricInputError is caught and surfaces instead as a populated
    PoR_error/PoH_error string field on an otherwise fully-formed
    result object — see `compute_video_metric()`'s and
    `aggregate_split()`'s docstrings, and the module docstring's
    "Preserved verbatim from the preregistered definition" section)."""


# ---------------------------------------------------------------------------
# Ported formula layer (see module docstring, "Why the PoR/PoH formulas
# are PORTED here, not imported").
# ---------------------------------------------------------------------------


def _por(S: float, F: float) -> float:
    """Verbatim-formula port of outputs/stage8b_por_poh/por_poh.py's
    por(S, F) = S / F * 100. Scalar form only (see module docstring).
    Raises MetricInputError on F == 0 (zero denominator) — identical
    convention to the ported-from source's PoRInputError. S and F are
    assumed already range/finite-validated by `_validate_record`
    before this is ever called — this function's own job is only the
    arithmetic plus the one check the caller's input model cannot
    perform structurally in advance (F being exactly zero)."""
    if F == 0:
        raise MetricInputError(
            "F (random-baseline denominator) is zero: PoR is undefined (division by zero)."
        )
    return float(S) / float(F) * 100.0


def _poh(S: float, H: float) -> float:
    """Verbatim-formula port of por_poh.py's poh(S, H) = S / H * 100.
    See `_por()`'s docstring — identical convention, substituting H."""
    if H == 0:
        raise MetricInputError(
            "H (human-baseline denominator) is zero: PoH is undefined (division by zero)."
        )
    return float(S) / float(H) * 100.0


# ---------------------------------------------------------------------------
# Input model (Part D1).
# ---------------------------------------------------------------------------


@dataclass
class VideoMetricRecord:
    """A typed, additive input record: one video's already-computed
    S/F/H plus identity and provenance, supplied by an upstream
    evaluation layer (never computed here — see module docstring).

    Field names reuse this project's existing conventions wherever an
    equivalent already exists: `video_id`/`h5_file_sha256`/
    `prediction_file_sha256` match models.NormalizedScores; `dataset`/
    `method`/`partition_family`/`split_index`/`eval_metric`/
    `algorithm1_seed`/`n_trials`/`n_frames`/`n_segments`/
    `n_annotators`/`prediction_file` match
    outputs/stage8d_experiment1/scripts/score_experiment1.py's own
    real, already-executed per-video row and report schema exactly
    (confirmed by direct inspection of a real metrics JSON file) —
    this is the "more appropriate existing equivalent" the authorizing
    brief's Part B2 asks to prefer over inventing new names.
    """
    video_id: str
    dataset: str
    method: str
    partition_family: str
    split_index: int
    S: float
    F: float
    H: float
    eval_metric: str  # "avg" | "max"
    algorithm1_seed: Optional[int] = None
    n_trials: Optional[int] = None
    n_frames: Optional[int] = None
    n_segments: Optional[int] = None
    n_annotators: Optional[int] = None
    h5_file_sha256: Optional[str] = None
    prediction_file_sha256: Optional[str] = None
    prediction_file: Optional[str] = None


_RECORD_REQUIRED_KEYS = {
    "video_id", "dataset", "method", "partition_family", "split_index",
    "S", "F", "H", "eval_metric",
}
_RECORD_OPTIONAL_KEYS = {
    "algorithm1_seed", "n_trials", "n_frames", "n_segments", "n_annotators",
    "h5_file_sha256", "prediction_file_sha256", "prediction_file",
}
_RECORD_ALL_KEYS = _RECORD_REQUIRED_KEYS | _RECORD_OPTIONAL_KEYS


def video_metric_record_from_dict(d: dict) -> VideoMetricRecord:
    """Serialization-validation layer only (Part D1: "Separate
    scientific validation from serialization validation") — checks
    the dict's SHAPE (required/unknown keys), never the numeric
    content of S/F/H or any other scientific value. Mirrors store.py's
    `_require_exact_keys` strict-schema convention: an unknown field or
    a missing required field raises MetricInputError; nothing is
    silently repaired, defaulted, or dropped. Scientific validation of
    the resulting record happens separately, inside
    `compute_video_metric()` (via `_validate_record`), not here."""
    if not isinstance(d, dict):
        raise MetricInputError(
            f"Expected a JSON object for a video metric record; got {type(d).__name__}."
        )
    actual = set(d.keys())
    missing = _RECORD_REQUIRED_KEYS - actual
    unknown = actual - _RECORD_ALL_KEYS
    if missing:
        raise MetricInputError(f"video metric record: missing required field(s) {sorted(missing)}.")
    if unknown:
        raise MetricInputError(f"video metric record: unknown field(s) {sorted(unknown)}.")
    return VideoMetricRecord(
        video_id=d["video_id"], dataset=d["dataset"], method=d["method"],
        partition_family=d["partition_family"], split_index=d["split_index"],
        S=d["S"], F=d["F"], H=d["H"], eval_metric=d["eval_metric"],
        algorithm1_seed=d.get("algorithm1_seed"), n_trials=d.get("n_trials"),
        n_frames=d.get("n_frames"), n_segments=d.get("n_segments"),
        n_annotators=d.get("n_annotators"),
        h5_file_sha256=d.get("h5_file_sha256"),
        prediction_file_sha256=d.get("prediction_file_sha256"),
        prediction_file=d.get("prediction_file"),
    )


def _validate_scalar_f1_like(name: str, value, video_id: str) -> float:
    """Scientific-validation layer for one S/F/H value: must be
    numeric, finite, and lie in [0, 1] (an F1-like score) — legitimate
    zero values are explicitly preserved/allowed here (Part D1); only
    `_por`/`_poh`'s own zero-denominator check treats a zero F or H as
    an error, and only at ratio-computation time, never at input-
    validation time. Mirrors por_poh.py's `_validate_f1_like` range/
    NaN/Inf checks, specialized to a single scalar with video_id
    context for a more actionable error message."""
    try:
        v = float(value)
    except (TypeError, ValueError) as e:
        raise MetricInputError(f"{name} for video '{video_id}' is not numeric: {e}") from e
    if np.isnan(v):
        raise MetricInputError(f"{name} for video '{video_id}' is NaN.")
    if np.isinf(v):
        raise MetricInputError(f"{name} for video '{video_id}' is infinite.")
    if v < 0.0 or v > 1.0:
        raise MetricInputError(
            f"{name} for video '{video_id}' must lie in [0, 1] (F1-like score); got {v}."
        )
    return v


def _validate_positive_int_or_none(name: str, value, video_id: str) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, int):
        raise MetricInputError(
            f"{name} for video '{video_id}' must be an integer if supplied; got {value!r}."
        )
    if value <= 0:
        raise MetricInputError(
            f"{name} for video '{video_id}' must be positive if supplied; got {value!r}."
        )


def _validate_record(record: VideoMetricRecord) -> None:
    """Full scientific validation of one VideoMetricRecord. Raises
    MetricInputError on the first problem found; never returns a
    partial or best-effort validation result."""
    for name in ("video_id", "dataset", "method", "partition_family"):
        v = getattr(record, name)
        if not isinstance(v, str) or not v.strip():
            raise MetricInputError(f"{name} must be a non-empty string; got {v!r}.")
    if isinstance(record.split_index, bool) or not isinstance(record.split_index, int) \
            or record.split_index < 0:
        raise MetricInputError(
            f"split_index must be a non-negative integer; got {record.split_index!r} "
            f"for video '{record.video_id}'."
        )
    if record.eval_metric not in _VALID_EVAL_METRICS:
        raise MetricInputError(
            f"eval_metric must be one of {_VALID_EVAL_METRICS}; got "
            f"{record.eval_metric!r} for video '{record.video_id}'."
        )
    _validate_scalar_f1_like("S", record.S, record.video_id)
    _validate_scalar_f1_like("F", record.F, record.video_id)
    _validate_scalar_f1_like("H", record.H, record.video_id)
    if record.algorithm1_seed is not None and (
        isinstance(record.algorithm1_seed, bool) or not isinstance(record.algorithm1_seed, int)
    ):
        raise MetricInputError(
            f"algorithm1_seed must be an integer if supplied; got "
            f"{record.algorithm1_seed!r} for video '{record.video_id}'."
        )
    _validate_positive_int_or_none("n_trials", record.n_trials, record.video_id)
    _validate_positive_int_or_none("n_frames", record.n_frames, record.video_id)
    _validate_positive_int_or_none("n_segments", record.n_segments, record.video_id)
    _validate_positive_int_or_none("n_annotators", record.n_annotators, record.video_id)


# ---------------------------------------------------------------------------
# Per-video metric engine (Part D2).
# ---------------------------------------------------------------------------


@dataclass
class VideoMetricResult:
    """One video's deterministic Module 4 result: identity + S/F/H +
    PoR/PoH + evaluation convention + available seed/trial metadata +
    provenance. Never partially filled — only produced by
    `compute_video_metric()` on fully valid input."""
    video_id: str
    dataset: str
    method: str
    partition_family: str
    split_index: int
    S: float
    F: float
    H: float
    PoR: Optional[float]
    PoH: Optional[float]
    eval_metric: str
    PoR_error: Optional[str] = None
    PoH_error: Optional[str] = None
    algorithm1_seed: Optional[int] = None
    n_trials: Optional[int] = None
    n_frames: Optional[int] = None
    n_segments: Optional[int] = None
    n_annotators: Optional[int] = None
    h5_file_sha256: Optional[str] = None
    prediction_file_sha256: Optional[str] = None
    prediction_file: Optional[str] = None
    module_version: str = __version__
    generated_at: str = field(default_factory=_now_iso)


def compute_video_metric(record: VideoMetricRecord) -> VideoMetricResult:
    """Compute PoR/PoH for one already-validated-upstream video record.

    Raises MetricInputError (never returns a degraded result) for any
    genuinely invalid field (bad identity, out-of-[0,1]-range S/F/H,
    malformed provenance, etc).

    A zero F or zero H is scientifically legitimate per-video (S, F,
    H are each independently validated to lie in [0, 1], and 0 is a
    valid F1 score for any one of them) — it only makes THAT ONE
    RATIO undefined, not the record itself. Consistent with this
    project's one real precedent for this exact situation
    (outputs/stage8d_experiment1/scripts/score_experiment1.py wraps
    every por()/poh() call in try/except and records a *_error string
    rather than letting the exception propagate and abort the whole
    computation — see score_experiment1.py lines ~209-219, read-only
    cited), a zero denominator here is reported as PoR=None /
    PoH=None plus a populated PoR_error / PoH_error message on the
    returned VideoMetricResult, not as a raised exception — the one
    video is not silently dropped (B5: "do not silently discard"),
    and neither is an undefined-but-legitimate ratio allowed to abort
    a whole split just because one video's baseline or human
    reference happened to score exactly 0 for that video."""
    _validate_record(record)

    por_value: Optional[float]
    poh_value: Optional[float]
    por_error: Optional[str] = None
    poh_error: Optional[str] = None
    try:
        por_value = _por(record.S, record.F)
    except MetricInputError as e:
        por_value = None
        por_error = str(e)
    try:
        poh_value = _poh(record.S, record.H)
    except MetricInputError as e:
        poh_value = None
        poh_error = str(e)

    return VideoMetricResult(
        video_id=record.video_id,
        dataset=record.dataset,
        method=record.method,
        partition_family=record.partition_family,
        split_index=record.split_index,
        S=float(record.S), F=float(record.F), H=float(record.H),
        PoR=por_value, PoH=poh_value,
        PoR_error=por_error, PoH_error=poh_error,
        eval_metric=record.eval_metric,
        algorithm1_seed=record.algorithm1_seed,
        n_trials=record.n_trials,
        n_frames=record.n_frames,
        n_segments=record.n_segments,
        n_annotators=record.n_annotators,
        h5_file_sha256=record.h5_file_sha256,
        prediction_file_sha256=record.prediction_file_sha256,
        prediction_file=record.prediction_file,
    )


# ---------------------------------------------------------------------------
# Split-level aggregation (Part D3).
# ---------------------------------------------------------------------------


@dataclass
class SplitMetricResult:
    """One (dataset, method, partition_family, split_index)'s
    aggregated Module 4 result: mean-S/F/H-then-ratio PoR/PoH (never
    mean-of-per-video-ratios — see module docstring), video count,
    the full (never partially excluded) list of included video
    identities in deterministic sorted order, per-video result
    records for traceability, and split-level provenance."""
    dataset: str
    method: str
    partition_family: str
    split_index: int
    eval_metric: str
    n_videos: int
    included_video_ids: list
    S: float
    F: float
    H: float
    PoR: Optional[float]
    PoH: Optional[float]
    PoR_error: Optional[str]
    PoH_error: Optional[str]
    algorithm1_seed: Optional[int] = None
    n_trials: Optional[int] = None
    per_video: list = field(default_factory=list)
    module_version: str = __version__
    generated_at: str = field(default_factory=_now_iso)


def aggregate_split(records) -> SplitMetricResult:
    """Aggregate a list of VideoMetricRecord (all belonging to the
    SAME dataset/method/partition_family/split_index) to one
    SplitMetricResult.

    Validation policy (Part B5/D3 — "do not silently discard invalid
    records"): every record is scientifically validated exactly as in
    `compute_video_metric()`; any invalid record, any record belonging
    to a different (dataset, method, partition_family, split_index)
    population, any duplicate video_id, or any inconsistent
    algorithm1_seed/n_trials/eval_metric across the group raises
    MetricInputError immediately and aborts the whole aggregation —
    reject-the-whole-aggregation is this module's one documented
    policy; there is no silent partial-exclusion mode (see
    KNOWN_LIMITATIONS.md / the completion report's "Remaining
    limitations" section for this explicitly disclosed design choice).
    Because nothing is ever silently excluded, `included_video_ids`
    always equals the full input population when this function
    returns successfully.

    PoR/PoH themselves follow the one documented exception to
    "raise, never degrade": if the split's mean F (or H) is exactly
    zero, PoR (or PoH) is reported as None with a populated *_error
    message, matching score_experiment1.py's own established
    try/except-around-por()/poh() pattern — the aggregation as a whole
    still succeeds and returns a SplitMetricResult.
    """
    if not records:
        raise MetricInputError(
            "aggregate_split received an empty record list - at least one video is required."
        )

    per_video_results = [compute_video_metric(r) for r in records]

    first = per_video_results[0]
    seen_ids: set = set()
    seeds: set = set()
    n_trials_values: set = set()
    for r in per_video_results:
        population_key = (r.dataset, r.method, r.partition_family, r.split_index)
        first_key = (first.dataset, first.method, first.partition_family, first.split_index)
        if population_key != first_key:
            raise MetricInputError(
                f"Mixed-population aggregation rejected: video '{r.video_id}' belongs to "
                f"(dataset={r.dataset!r}, method={r.method!r}, "
                f"partition_family={r.partition_family!r}, split_index={r.split_index!r}), "
                f"which does not match this split's "
                f"(dataset={first.dataset!r}, method={first.method!r}, "
                f"partition_family={first.partition_family!r}, split_index={first.split_index!r})."
            )
        if r.eval_metric != first.eval_metric:
            raise MetricInputError(
                f"Inconsistent eval_metric within split: video '{r.video_id}' has "
                f"eval_metric={r.eval_metric!r}, expected {first.eval_metric!r}."
            )
        if r.video_id in seen_ids:
            raise MetricInputError(
                f"Duplicate video_id '{r.video_id}' within the same split aggregation."
            )
        seen_ids.add(r.video_id)
        seeds.add(r.algorithm1_seed)
        n_trials_values.add(r.n_trials)

    if len(seeds) > 1:
        raise MetricInputError(
            f"Inconsistent algorithm1_seed within split "
            f"({first.dataset}/{first.method}/{first.partition_family}/"
            f"split{first.split_index}): found {sorted(s for s in seeds if s is not None)} "
            f"(and/or a missing value) across videos; all videos in one split must share "
            f"one seed per SEED_REGISTRY.csv's (dataset, partition_family, split_index) keying."
        )
    if len(n_trials_values) > 1:
        raise MetricInputError(
            f"Inconsistent n_trials within split: found "
            f"{sorted(t for t in n_trials_values if t is not None)}."
        )

    ordered = sorted(per_video_results, key=lambda r: r.video_id)

    S_mean = float(np.mean([r.S for r in ordered]))
    F_mean = float(np.mean([r.F for r in ordered]))
    H_mean = float(np.mean([r.H for r in ordered]))

    por_split: Optional[float]
    poh_split: Optional[float]
    por_error: Optional[str] = None
    poh_error: Optional[str] = None
    try:
        por_split = _por(S_mean, F_mean)
    except MetricInputError as e:
        por_split = None
        por_error = str(e)
    try:
        poh_split = _poh(S_mean, H_mean)
    except MetricInputError as e:
        poh_split = None
        poh_error = str(e)

    seed_value = next(iter(seeds)) if seeds else None
    n_trials_value = next(iter(n_trials_values)) if n_trials_values else None

    return SplitMetricResult(
        dataset=first.dataset,
        method=first.method,
        partition_family=first.partition_family,
        split_index=first.split_index,
        eval_metric=first.eval_metric,
        n_videos=len(ordered),
        included_video_ids=[r.video_id for r in ordered],
        S=S_mean, F=F_mean, H=H_mean,
        PoR=por_split, PoH=poh_split,
        PoR_error=por_error, PoH_error=poh_error,
        algorithm1_seed=seed_value,
        n_trials=n_trials_value,
        per_video=ordered,
    )


# ---------------------------------------------------------------------------
# Serialization (Part D5) — reuses the project's existing deterministic
# JSON serializer and Stage 1.1's atomic-write convention; introduces no
# second persistence architecture.
# ---------------------------------------------------------------------------


def write_metric_result_json(result, path: PathLike) -> None:
    """Deterministically serialize a VideoMetricResult or
    SplitMetricResult to `path`, atomically.

    Reuses serialization.to_json() (the project's existing generic,
    deterministic dataclass serializer — sorted keys, stable output)
    for the payload, and the identical atomic-write pattern
    store.py's write_registry_snapshot() already uses for Stage 1.1
    persistence (write to a temp file in the SAME directory, flush,
    fsync, then os.replace) — not a second persistence architecture,
    just the same documented convention applied to a different payload
    type (store.py's own helpers are DatasetRegistry-specific and are
    not directly reusable for a different dataclass here). Either path
    is left exactly as it was before the call (on any failure) or
    fully replaced with the new content - no partial write is ever
    observable at `path`.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = to_json(result)

    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
