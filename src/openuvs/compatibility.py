"""Three-class comparability assessment for two evaluated runs.

This builds on the protocol classifier in `protocol_configuration.py` (four
protocol levels) and adds the model-side factors that decide whether a
comparison is meaningful: prediction representation, feature backbone,
supervision, training conditions and checkpoint provenance.

Classes:
  fully_comparable      protocol identical AND every model-side factor known and equal
  partially_comparable  comparable only with disclosed differences or gaps
  not_comparable        a result-defining difference, or too little information

"Fully comparable" is a statement about recorded metadata. It is not a
guarantee of a fair head-to-head comparison: it does not show identical
training, feature extraction or checkpoint selection beyond what was recorded.
OpenUVS never establishes Level 3 evidence (independent reproduction).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .model_registry import ModelRecord
from .protocol_configuration import classify_compatibility
from .protocol_registry import ProtocolProfile

FULL = "fully_comparable"
PARTIAL = "partially_comparable"
NOT = "not_comparable"

EVIDENCE_NOTE = (
    "Level 2 (same-protocol comparison) improves comparability but does not establish identical "
    "training conditions, supervision, feature representations or checkpoint provenance. "
    "Level 3 (independent reproduction under controlled conditions) is never established by OpenUVS."
)

_HARD_PROTOCOL_FIELDS = (
    "dataset_name", "dataset_version", "summary_budget", "segmentation", "metric_set",
    "random_baseline_algorithm", "random_baseline_budget_rule",
)
_SOFT_PROTOCOL_FIELDS = (
    "split_set_hash", "partition_family", "aggregation_convention",
    "random_baseline_trials", "random_baseline_seed",
)


@dataclass(frozen=True)
class FactorResult:
    factor: str
    status: str  # "match" | "differs" | "unknown"
    detail: str


@dataclass(frozen=True)
class ComparabilityAssessment:
    classification: str
    protocol_level: int
    protocol_label: str
    factors: tuple
    reasons: tuple
    comparative_evidence_level: Optional[int]
    evidence_note: str = EVIDENCE_NOTE


def _pf(factor: str, a, b) -> FactorResult:
    if a == b:
        return FactorResult(factor, "match", str(a))
    return FactorResult(factor, "differs", f"{a} versus {b}")


def _mf(factor: str, a, b, unknown_values=(None, "", "unspecified")) -> FactorResult:
    if a in unknown_values or b in unknown_values:
        return FactorResult(factor, "unknown", f"{a or 'not recorded'} versus {b or 'not recorded'}")
    return _pf(factor, a, b)


def assess(
    model_a: Optional[ModelRecord], protocol_a: ProtocolProfile,
    model_b: Optional[ModelRecord], protocol_b: ProtocolProfile,
) -> ComparabilityAssessment:
    verdict = classify_compatibility(protocol_a.to_protocol_fingerprint(), protocol_b.to_protocol_fingerprint())
    factors = [_pf(f, getattr(protocol_a, f), getattr(protocol_b, f))
               for f in _HARD_PROTOCOL_FIELDS + _SOFT_PROTOCOL_FIELDS]

    def mval(m, attr):
        return getattr(m, attr) if m is not None else None

    factors += [
        _mf("prediction_representation", mval(model_a, "adapter_name"), mval(model_b, "adapter_name")),
        _mf("feature_backbone", mval(model_a, "feature_backbone"), mval(model_b, "feature_backbone")),
        _mf("supervision", mval(model_a, "supervision"), mval(model_b, "supervision")),
        _mf("training_conditions", mval(model_a, "training_conditions"), mval(model_b, "training_conditions")),
    ]
    ckpt_a, ckpt_b = mval(model_a, "checkpoint_sha256"), mval(model_b, "checkpoint_sha256")
    factors.append(
        FactorResult("checkpoint_provenance", "match", "checkpoint hash recorded for both")
        if ckpt_a and ckpt_b else
        FactorResult("checkpoint_provenance", "unknown", "checkpoint hash missing for at least one model")
    )
    factors.append(_pf("implementation_version", protocol_a.software_version, protocol_b.software_version))

    by_name = {f.factor: f for f in factors}
    reasons: list[str] = []
    hard = [n for n in _HARD_PROTOCOL_FIELDS if by_name[n].status == "differs"]

    if verdict.level == 4 or hard:
        if verdict.level == 4 and not hard:
            reasons.append("Protocol level 4: " + verdict.rationale)
        for n in hard:
            reasons.append(f"Result-defining protocol difference: {n} ({by_name[n].detail}).")
        cls = NOT
    else:
        soft_diff = [n for n in _SOFT_PROTOCOL_FIELDS if by_name[n].status == "differs"]
        model_diff = [n for n in ("prediction_representation", "feature_backbone", "supervision",
                                  "training_conditions", "implementation_version")
                      if by_name[n].status == "differs"]
        unknown = [n for n, f in by_name.items() if f.status == "unknown"]
        for n in soft_diff:
            reasons.append(f"Protocol difference to disclose: {n} ({by_name[n].detail}).")
        for n in model_diff:
            reasons.append(f"Model-side difference to disclose: {n} ({by_name[n].detail}).")
        for n in unknown:
            reasons.append(f"Not recorded, cannot be assessed: {n}.")
        if verdict.level == 1 and not model_diff and not unknown:
            cls = FULL
            reasons.append("Protocol identical and all model-side factors recorded and equal.")
        else:
            cls = PARTIAL

    evidence = 2 if (verdict.level == 1 and cls != NOT) else None
    return ComparabilityAssessment(
        classification=cls, protocol_level=verdict.level, protocol_label=verdict.level_label,
        factors=tuple(factors), reasons=tuple(reasons), comparative_evidence_level=evidence,
    )


# ---------------------------------------------------------------------------
# Experiment-level assessment: compare what was actually run, not what was declared.
# ---------------------------------------------------------------------------

_HARD_RECORD_FACTORS = (
    "record_integrity", "dataset_name_in_record", "reference_file_sha256",
    "split_manifest_sha256", "evaluated_video_ids",
)
_SOFT_RECORD_FACTORS = (
    "split_index", "aggregation_in_record", "random_baseline_trials_in_record",
    "random_baseline_seed_in_record", "scoring_implementation_version", "adapter_version",
    "completeness",
)
_REQUIRED_KNOWN = ("split_manifest_sha256", "completeness", "scoring_implementation_version", "adapter_version")


def _evaluated_ids(rec) -> tuple:
    return tuple(sorted(r["video_id"] for r in rec.rows if r.get("error") is None))


def record_factors(a, b) -> list:
    """Factors computed from two stored experiment records (not from their declared profiles)."""
    out = []
    va, vb = a.verify(), b.verify()
    out.append(FactorResult(
        "record_integrity", "match" if (va and vb) else "differs",
        "both records match their identity and integrity hashes" if (va and vb) else
        f"integrity check failed for: {[r.experiment_id for r, ok in ((a, va), (b, vb)) if not ok]}"))
    out.append(_pf("dataset_name_in_record", a.dataset_name, b.dataset_name))
    out.append(FactorResult(
        "reference_file_sha256", "match" if a.h5_sha256 == b.h5_sha256 else "differs",
        a.h5_sha256[:12] if a.h5_sha256 == b.h5_sha256 else f"{a.h5_sha256[:12]} versus {b.h5_sha256[:12]}"))
    ma, mb = a.split_manifest_sha256, b.split_manifest_sha256
    if ma is None or mb is None:
        out.append(FactorResult(
            "split_manifest_sha256", "unknown",
            "no split manifest recorded for " + ", ".join(r.experiment_id for r, m in ((a, ma), (b, mb)) if m is None)
            + ": expected test videos are not independently known"))
    elif ma == mb:
        out.append(FactorResult("split_manifest_sha256", "match", ma[:12]))
    else:
        out.append(FactorResult("split_manifest_sha256", "differs", f"{ma[:12]} versus {mb[:12]}"))
    ia, ib = _evaluated_ids(a), _evaluated_ids(b)
    if ia == ib:
        out.append(FactorResult("evaluated_video_ids", "match", f"{len(ia)} identical videos"))
    else:
        only_a, only_b = sorted(set(ia) - set(ib)), sorted(set(ib) - set(ia))
        out.append(FactorResult(
            "evaluated_video_ids", "differs",
            f"{len(ia)} versus {len(ib)} videos; only in {a.experiment_id}: {only_a[:5]}"
            f"{'...' if len(only_a) > 5 else ''}; only in {b.experiment_id}: {only_b[:5]}{'...' if len(only_b) > 5 else ''}"))
    out.append(_pf("split_index", a.split_index, b.split_index))
    out.append(_pf("aggregation_in_record", a.eval_metric, b.eval_metric))
    out.append(_pf("random_baseline_trials_in_record", a.n_trials, b.n_trials))
    out.append(_pf("random_baseline_seed_in_record", a.random_baseline_seed, b.random_baseline_seed))
    out.append(_mf("scoring_implementation_version", a.openuvs_version, b.openuvs_version))
    if a.adapter_name == b.adapter_name:  # versions of two different adapters are not comparable quantities
        out.append(_mf("adapter_version", a.adapter_version, b.adapter_version))
    if a.completion_status == "complete" and b.completion_status == "complete":
        out.append(FactorResult("completeness", "match", "both evaluations are complete against a split manifest"))
    elif "coverage_unverified" in (a.completion_status, b.completion_status):
        out.append(FactorResult("completeness", "unknown",
                                f"{a.completion_status} versus {b.completion_status}: coverage cannot be confirmed"))
    else:
        out.append(FactorResult("completeness", "differs", f"{a.completion_status} versus {b.completion_status}"))
    return out


def assess_experiments(a, b, model_a: Optional[ModelRecord], model_b: Optional[ModelRecord],
                       protocol_a: ProtocolProfile, protocol_b: ProtocolProfile) -> ComparabilityAssessment:
    """Assess two experiment RECORDS. Starts from the declared-profile assessment and adds
    evidence from the records themselves. Matching protocol identifiers never suffice."""
    base = assess(model_a, protocol_a, model_b, protocol_b)
    extra = record_factors(a, b)
    by = {f.factor: f for f in extra}
    reasons: list[str] = [r for r in base.reasons
                          if not r.startswith("Protocol identical and all model-side factors")]
    hard = [n for n in _HARD_RECORD_FACTORS if n in by and by[n].status == "differs"]
    soft = [n for n in _SOFT_RECORD_FACTORS if n in by and by[n].status == "differs"]
    unknown = [n for n, f in by.items() if f.status == "unknown"]
    for n in hard:
        reasons.append(f"Result-defining difference in the records: {n} ({by[n].detail}).")
    for n in soft:
        reasons.append(f"Record difference to disclose: {n} ({by[n].detail}).")
    for n in unknown:
        reasons.append(f"Not evidenced in the records, cannot be assessed: {n} ({by[n].detail}).")
    if base.classification == NOT or hard:
        cls = NOT
    elif base.classification == FULL and not soft and not unknown:
        cls = FULL
        reasons.append("Protocols identical, model-side factors recorded and equal, and both records "
                       "evidence the same reference file, split manifest, videos and complete coverage.")
    else:
        cls = PARTIAL
    evidence = 2 if (base.protocol_level == 1 and cls != NOT) else None
    return ComparabilityAssessment(
        classification=cls, protocol_level=base.protocol_level, protocol_label=base.protocol_label,
        factors=tuple(base.factors) + tuple(extra), reasons=tuple(reasons),
        comparative_evidence_level=evidence,
    )
