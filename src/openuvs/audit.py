"""Reproducibility Auditor module (Stage 1, Module B).

Checks a submitted ProvenanceRecord across 5 EXPLICITLY SEPARATE
dimensions and never collapses them into one pass/fail score:

  1. metadata_completeness  - are the required protocol fields present?
  2. artifact_integrity     - do referenced dataset/checkpoint hashes
                               match what the Dataset Registry has on
                               record?
  3. protocol_consistency   - are the fingerprint's own fields
                               internally consistent (e.g. a declared
                               aggregation convention is a recognized
                               value; baseline trials > 0 implies a
                               seed is present)?
  4. execution_reproducibility - ALWAYS INDETERMINATE in this
                               auditor's scope: confirming that
                               re-running the experiment actually
                               reproduces its result requires
                               independent re-execution, which this
                               auditor does not perform (and, per this
                               project's binding governance rules,
                               must never trigger on its own).
  5. scientific_validity    - ALWAYS INDETERMINATE in this auditor's
                               scope: a complete, internally consistent
                               provenance record does not establish
                               that an experiment's design, statistics,
                               or conclusions are sound. That judgment
                               belongs to peer review and the
                               project's own human researchers, not to
                               an automated check.

A caller must never read "PASS on dimensions 1-3" as "the experiment
is reproducible" - dimensions 4 and 5 being INDETERMINATE by design is
the auditor's explicit, permanent statement that it has not assessed
those questions at all.
"""
from __future__ import annotations

import platform
import sys
from typing import Optional

from .models import (
    REQUIRED_FINGERPRINT_FIELDS,
    AuditReport,
    AuditStatus,
    DimensionResult,
    EnvironmentFingerprint,
    ProvenanceRecord,
    RegistryStatus,
)
from .registry import DatasetRegistry

_VALID_AGGREGATION_CONVENTIONS = {"avg", "max"}

_EXECUTION_REPRODUCIBILITY_DETAIL = (
    "Not assessed by this auditor. Confirming that re-running the "
    "experiment reproduces its result requires independent "
    "re-execution, which is out of scope for an automated provenance "
    "check and is never triggered automatically, per this project's "
    "governance rules (no re-running of model inference)."
)

_SCIENTIFIC_VALIDITY_DETAIL = (
    "Not assessed by this auditor. A complete and internally "
    "consistent provenance record does not establish that an "
    "experiment's design, statistics, or conclusions are scientifically "
    "valid - that judgment is reserved for human review."
)


def current_environment_fingerprint() -> EnvironmentFingerprint:
    """Build a minimal environment fingerprint for the running interpreter.

    Deliberately minimal (see KNOWN_LIMITATIONS.md): python_version and
    platform string only. Does not enumerate installed packages.
    """
    return EnvironmentFingerprint(
        python_version=sys.version.split()[0],
        platform=platform.platform(),
    )


def _check_metadata_completeness(record: ProvenanceRecord) -> DimensionResult:
    fp = record.protocol_fingerprint
    missing = [
        name for name in REQUIRED_FINGERPRINT_FIELDS
        if getattr(fp, name) in (None, "", [])
    ]
    if missing:
        return DimensionResult(
            dimension="metadata_completeness",
            status=AuditStatus.FAIL,
            detail=f"Missing required field(s): {', '.join(missing)}.",
        )
    return DimensionResult(
        dimension="metadata_completeness",
        status=AuditStatus.PASS,
        detail="All required protocol-fingerprint fields are present.",
    )


def _check_artifact_integrity(
    record: ProvenanceRecord, registry: Optional[DatasetRegistry]
) -> DimensionResult:
    fp = record.protocol_fingerprint
    if registry is None:
        return DimensionResult(
            dimension="artifact_integrity",
            status=AuditStatus.INDETERMINATE,
            detail="No Dataset Registry supplied; cannot check referenced "
                   "dataset's hash against a registered manifest.",
        )
    if not fp.dataset_name or not fp.dataset_version:
        return DimensionResult(
            dimension="artifact_integrity",
            status=AuditStatus.INDETERMINATE,
            detail="Protocol fingerprint does not name a dataset/version to check.",
        )
    reg_record = registry.get(fp.dataset_name, fp.dataset_version)
    if reg_record is None:
        return DimensionResult(
            dimension="artifact_integrity",
            status=AuditStatus.INDETERMINATE,
            detail=f"Dataset '{fp.dataset_name}' version '{fp.dataset_version}' "
                   "is not registered in the supplied Dataset Registry.",
        )
    if reg_record.status == RegistryStatus.VALIDATED:
        return DimensionResult(
            dimension="artifact_integrity",
            status=AuditStatus.PASS,
            detail="Referenced dataset's most recent registry validation was VALIDATED.",
        )
    if reg_record.status in (RegistryStatus.INVALID, RegistryStatus.UNAVAILABLE):
        return DimensionResult(
            dimension="artifact_integrity",
            status=AuditStatus.FAIL,
            detail=f"Referenced dataset's most recent registry status is "
                   f"{reg_record.status.value}.",
        )
    return DimensionResult(
        dimension="artifact_integrity",
        status=AuditStatus.INDETERMINATE,
        detail="Referenced dataset is registered but has not yet been validated "
               "(status REGISTERED) - run DatasetRegistry.validate() first.",
    )


def _check_protocol_consistency(record: ProvenanceRecord) -> DimensionResult:
    fp = record.protocol_fingerprint
    issues = []
    if fp.aggregation_convention is not None and fp.aggregation_convention not in _VALID_AGGREGATION_CONVENTIONS:
        issues.append(
            f"aggregation_convention={fp.aggregation_convention!r} is not one of "
            f"{sorted(_VALID_AGGREGATION_CONVENTIONS)}."
        )
    if fp.random_baseline_trials is not None and fp.random_baseline_trials > 0 and fp.random_baseline_seed is None:
        issues.append(
            "random_baseline_trials > 0 but random_baseline_seed is not recorded "
            "(a random baseline with no declared seed is not reproducible)."
        )
    if fp.random_baseline_trials is not None and fp.random_baseline_trials < 0:
        issues.append("random_baseline_trials is negative.")
    if fp.metric_set is not None and len(fp.metric_set) == 0:
        issues.append("metric_set is present but empty.")

    if issues:
        return DimensionResult(
            dimension="protocol_consistency",
            status=AuditStatus.FAIL,
            detail=" ".join(issues),
        )
    return DimensionResult(
        dimension="protocol_consistency",
        status=AuditStatus.PASS,
        detail="No internal protocol-fingerprint inconsistency detected.",
    )


def audit(
    record: ProvenanceRecord,
    *,
    registry: Optional[DatasetRegistry] = None,
) -> AuditReport:
    """Run all 5 dimensions and return a structured AuditReport.

    `registry` is optional: without it, artifact_integrity is
    INDETERMINATE rather than FAIL, because the auditor has no
    evidence either way - this is a deliberate design choice (see
    REPRODUCIBILITY_AUDITOR_SPEC.md): absence of evidence is reported
    as INDETERMINATE, never silently treated as PASS or as FAIL.
    """
    return AuditReport(
        run_id=record.run_id,
        metadata_completeness=_check_metadata_completeness(record),
        artifact_integrity=_check_artifact_integrity(record, registry),
        protocol_consistency=_check_protocol_consistency(record),
        execution_reproducibility=DimensionResult(
            dimension="execution_reproducibility",
            status=AuditStatus.INDETERMINATE,
            detail=_EXECUTION_REPRODUCIBILITY_DETAIL,
        ),
        scientific_validity=DimensionResult(
            dimension="scientific_validity",
            status=AuditStatus.INDETERMINATE,
            detail=_SCIENTIFIC_VALIDITY_DETAIL,
        ),
    )


def human_readable_report(report: AuditReport) -> str:
    """Render an AuditReport as plain text for terminal/log output."""
    lines = [
        "Reproducibility Auditor Report",
        f"  Run ID:    {report.run_id}",
        f"  Generated: {report.generated_at}",
        "",
    ]
    for name, dim in report.dimensions().items():
        lines.append(f"  [{dim.status.value:13s}] {name}: {dim.detail}")
    lines.append("")
    lines.append(
        "  NOTE: a PASS on metadata_completeness, artifact_integrity, and "
        "protocol_consistency does NOT establish that this experiment is "
        "reproducible or scientifically valid. Those two questions are "
        "always INDETERMINATE in this auditor's current scope (see dimensions "
        "4-5 above)."
    )
    return "\n".join(lines)
