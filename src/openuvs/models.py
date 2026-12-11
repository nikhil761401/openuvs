"""Core data model for Stage 1 (Dataset Registry + Reproducibility
Auditor) + Stage 2 (Prediction Import).

Standard-library only. No third-party dependency - this module itself
never imports h5py or numpy; Stage 2's prediction_import.py is the
only file in this package with a third-party dependency (h5py and
numpy, both already used elsewhere in this project's own environment,
e.g. outputs/stage8d_experiment1/scripts/score_experiment1.py), and it
imports h5py lazily (inside function bodies, not at module load time)
so that importing this models.py or prediction_import.py itself never
requires h5py to be installed - only calling import_predictions() does.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class FileStatus(str, Enum):
    """Per-file validation outcome within a dataset manifest."""
    OK = "OK"
    MISSING = "MISSING"
    HASH_MISMATCH = "HASH_MISMATCH"
    UNEXPECTED = "UNEXPECTED"


class RegistryStatus(str, Enum):
    """Overall status of a registered dataset entry.

    A registry entry being VALIDATED means only that the files it
    references match the hashes recorded for them. It does NOT mean
    the dataset is scientifically valid, correctly annotated, licensed
    for redistribution, or suitable for any particular experiment -
    this registry represents only what the available file-level
    evidence supports.
    """
    REGISTERED = "REGISTERED"        # entry created, not yet validated
    VALIDATED = "VALIDATED"          # all files present, hashes match
    INVALID = "INVALID"              # at least one hash mismatch or missing required file
    UNAVAILABLE = "UNAVAILABLE"      # dataset root path does not exist / is unreadable


class AuditStatus(str, Enum):
    """Per-dimension outcome for the Reproducibility Auditor.

    PASS: the dimension's checks were run and all passed.
    FAIL: the dimension's checks were run and at least one failed.
    INDETERMINATE: the dimension could not be checked at all (missing
    required input, out-of-scope dimension, or unregistered reference)
    - this is distinct from FAIL and must never be silently treated as
    a pass.
    """
    PASS = "PASS"
    FAIL = "FAIL"
    INDETERMINATE = "INDETERMINATE"


@dataclass
class FileEntry:
    """One file's recorded identity within a dataset manifest."""
    relative_path: str
    sha256: str
    size_bytes: int


@dataclass
class FileCheckResult:
    """Result of checking one manifest file entry against disk."""
    relative_path: str
    status: FileStatus
    expected_sha256: Optional[str] = None
    actual_sha256: Optional[str] = None
    detail: str = ""


@dataclass
class DatasetManifest:
    """A dataset version's declared set of files and their hashes."""
    dataset_name: str
    dataset_version: str
    files: list[FileEntry] = field(default_factory=list)
    notes: str = ""


@dataclass
class ValidationReport:
    """Result of validating a DatasetManifest against disk."""
    dataset_name: str
    dataset_version: str
    status: RegistryStatus
    file_results: list[FileCheckResult] = field(default_factory=list)
    generated_at: str = field(
        default_factory=lambda: _dt.datetime.now(_dt.timezone.utc).isoformat()
    )

    def summary_counts(self) -> dict:
        counts = {s.value: 0 for s in FileStatus}
        for r in self.file_results:
            counts[r.status.value] += 1
        return counts


@dataclass
class RegistryRecord:
    """One entry in the Dataset Registry: a registered dataset version
    plus its most recent validation outcome (if any)."""
    dataset_name: str
    dataset_version: str
    manifest: DatasetManifest
    status: RegistryStatus
    registered_at: str
    last_validated_at: Optional[str] = None
    last_validation_report: Optional[ValidationReport] = None


@dataclass
class ProtocolFingerprint:
    """Minimal protocol fingerprint for Stage 1's Reproducibility
    Auditor. Field names and semantics are carried from
    outputs/stage8f_manuscript/05_openuvs_blueprint/
    OPENUVS_PROTOCOL_FINGERPRINT_SCHEMA.json (design-only schema);
    this is its first coded representation."""
    dataset_name: Optional[str] = None
    dataset_version: Optional[str] = None
    partition_family: Optional[str] = None
    split_set_hash: Optional[str] = None
    aggregation_convention: Optional[str] = None  # "avg" | "max"
    random_baseline_trials: Optional[int] = None
    random_baseline_seed: Optional[int] = None
    metric_set: Optional[list[str]] = None
    checkpoint_hash: Optional[str] = None
    software_version: Optional[str] = None  # free-form, e.g. "python3.10.12"
    # --- Additive fields (MVP-register Module 3 / Protocol configuration) ---
    # Disclosed, minimal extension: the original Stage 1 ProtocolFingerprint
    # above carried random_baseline_trials/random_baseline_seed but not the
    # algorithm/budget_rule sub-fields that OPENUVS_PROTOCOL_FINGERPRINT_
    # SCHEMA.json's "random_baseline" object also declares and that
    # classify_compatibility()'s Level 4 rule ("differ on
    # random_baseline.algorithm or budget_rule") needs to check. Added here
    # rather than inventing a parallel fingerprint type. Both default to
    # None (never guessed); this project's own runs use a single fixed
    # value for each ("knapsack-key-shot-v1" / "15pct-knapsack" per the
    # schema's const/description), which build_fingerprint() records only
    # when the caller actually supplies it.
    random_baseline_algorithm: Optional[str] = None
    random_baseline_budget_rule: Optional[str] = None


@dataclass
class EnvironmentFingerprint:
    """Minimal environment fingerprint (Stage 1 scope only).

    Flagged in OPENUVS_MVP_REQUIREMENT_FREEZE.md as 'NOT YET DESIGNED
    in detail' at the schema level; this is a deliberately minimal,
    disclosed implementation (python_version + platform only), not a
    silent expansion of the frozen data model's existing field.
    """
    python_version: str
    platform: str


@dataclass
class ProvenanceRecord:
    """One experiment run's declared provenance, as submitted to the
    Reproducibility Auditor for checking."""
    run_id: str
    protocol_fingerprint: ProtocolFingerprint
    environment_fingerprint: Optional[EnvironmentFingerprint] = None


REQUIRED_FINGERPRINT_FIELDS = (
    "dataset_name",
    "dataset_version",
    "partition_family",
    "split_set_hash",
    "random_baseline_trials",
    "random_baseline_seed",
    "metric_set",
    "checkpoint_hash",
)


@dataclass
class DimensionResult:
    """Outcome for exactly one of the auditor's 5 distinct dimensions."""
    dimension: str
    status: AuditStatus
    detail: str


@dataclass
class AuditReport:
    """The Reproducibility Auditor's full output for one run.

    Deliberately NOT a single collapsed score. Each of the 5 dimensions
    named in the Stage 1 brief is reported independently:
    metadata_completeness, artifact_integrity, protocol_consistency,
    execution_reproducibility, scientific_validity. The last two are
    always INDETERMINATE in this auditor's current scope (see their
    DimensionResult.detail) - a complete, PASSing provenance record
    on the first three dimensions never implies the experiment is
    reproducible or scientifically valid.
    """
    run_id: str
    metadata_completeness: DimensionResult
    artifact_integrity: DimensionResult
    protocol_consistency: DimensionResult
    execution_reproducibility: DimensionResult
    scientific_validity: DimensionResult
    generated_at: str = field(
        default_factory=lambda: _dt.datetime.now(_dt.timezone.utc).isoformat()
    )

    def dimensions(self) -> dict:
        return {
            "metadata_completeness": self.metadata_completeness,
            "artifact_integrity": self.artifact_integrity,
            "protocol_consistency": self.protocol_consistency,
            "execution_reproducibility": self.execution_reproducibility,
            "scientific_validity": self.scientific_validity,
        }


# ---------------------------------------------------------------------------
# Stage 2 additions (Prediction Import). Purely additive: nothing above
# this point was changed by Stage 2 - see ARCHITECTURE.md's Stage 2
# section and KNOWN_LIMITATIONS.md for the full disclosure.
# ---------------------------------------------------------------------------


class MethodSchema(str, Enum):
    """The three prediction-file schemas Stage 2 is authorized to
    import, per the Stage 2 authorization brief's frozen decision #4.
    Deliberately closed - no other value is accepted; a string outside
    this set raises PredictionFormatError (see prediction_import.py),
    never a silent best-effort parse."""
    DSNET = "DSNet"
    CA_SUM = "CA-SUM"
    VASNET_XAI_SUM = "VASNet-XAI-SUM"


@dataclass
class NormalizedScores:
    """Module 2 (Prediction Import)'s output: one video's model output,
    normalized to full-frame resolution and per-segment scores, with
    enough provenance to trace it back to its exact source files.

    This is an INDEPENDENT representation, per the Stage 2 brief's
    frozen decision #3 - it is never registered with, or derived from,
    DatasetRegistry, and DatasetRegistry's schema/semantics were not
    changed to accommodate it. `dataset_reference` is a free-form,
    caller-supplied label only (e.g. "SumMe") - Stage 2 does not look
    it up against, or validate it with, any DatasetRegistry entry.

    Constructed ONLY on a successful import. There is no 'failed'
    NormalizedScores value - any invalid, malformed, incompatible, or
    ambiguous input raises PredictionFormatError instead (see
    prediction_import.py's import_predictions()), never a silently
    degraded or partially-filled object.
    """
    method_schema: str
    video_id: str
    dataset_reference: Optional[str]
    h5_file_path: str
    h5_file_sha256: str
    prediction_file_path: str
    prediction_file_sha256: str
    original_scores: list[float]
    frame_scores: list[float]
    seg_scores: list[int]
    n_frames: int
    n_segments: int
    validation_status: str = "OK"
    validation_detail: str = ""
    generated_at: str = field(
        default_factory=lambda: _dt.datetime.now(_dt.timezone.utc).isoformat()
    )


# ---------------------------------------------------------------------------
# MVP-register Module 3 (Protocol configuration) + Module 5 (Sensitivity
# analysis) additions. Purely additive: nothing above this point was
# changed by this addition beyond the two new optional ProtocolFingerprint
# fields documented at their own definition above. See ARCHITECTURE.md's
# "Modules 3 & 5 addendum" for the full implementation disclosure and the
# three-way blueprint/MVP-register/Stage-N numbering disambiguation.
# ---------------------------------------------------------------------------


@dataclass
class CompatibilityVerdict:
    """classify_compatibility()'s output (MVP-register Module 3).

    `level` is 1-4 per OPENUVS_COMPATIBILITY_RULES.md's own numbering.
    `level_label` is that document's prose label for the level;
    `freeze_doc_label` is OPENUVS_MVP_REQUIREMENT_FREEZE.md's own,
    differently-worded label for the SAME four levels (both documents
    describe one scheme; this field exists so a caller familiar with
    either document's vocabulary can recognize the verdict - it is not
    a second, different classification).

    `scope_disclaimer` is ALWAYS populated (never empty/None) per the
    binding constraint carried from OPENUVS_MVP_REQUIREMENT_FREEZE.md's
    Module 3 section: "Do not treat matching fingerprints as proof of
    scientific equivalence."
    """
    level: int
    level_label: str
    freeze_doc_label: str
    rationale: str
    scope_disclaimer: str
    caveat: Optional[str] = None
    generated_at: str = field(
        default_factory=lambda: _dt.datetime.now(_dt.timezone.utc).isoformat()
    )


@dataclass
class UncertaintyEstimate:
    """bootstrap_por_uncertainty()'s output (MVP-register Module 5).

    `addresses` is MANDATORY (per OPENUVS_API_DESIGN.md's MVP3 section)
    and must never include "split_independence" - this estimate
    addresses random-baseline sampling uncertainty only, never the
    repeated-split-dependence threat (Stage 8B.1's
    REPEATED_SPLIT_DEPENDENCE_ANALYSIS.md applies unchanged).
    """
    kind: str  # always "random_baseline_bootstrap" for this function
    method: str  # "nested_bootstrap" (the only method this function implements)
    point_estimate: float
    ci_low: float
    ci_high: float
    ci: float
    n_resamples: int
    seed: Optional[int]
    addresses: list[str] = field(default_factory=lambda: ["random_baseline_sampling"])
    generated_at: str = field(
        default_factory=lambda: _dt.datetime.now(_dt.timezone.utc).isoformat()
    )


@dataclass
class AggregationSweepResult:
    """One (video, convention) result from aggregation_sensitivity_sweep()
    (MVP-register Module 5). S and H are re-aggregated under `convention`
    via human_reference_aggregation.aggregate_reference_f1()/
    compute_human_reference_upper_bound(); F (the random-baseline
    denominator) is convention-independent and is passed through
    unchanged. PoR/PoH are computed via metric_engine.compute_video_metric()
    - this result type stores no new math of its own."""
    video_id: str
    method: str
    dataset: str
    convention: str
    S: float
    F: float
    H: float
    PoR: Optional[float]
    PoH: Optional[float]
    PoR_error: Optional[str] = None
    PoH_error: Optional[str] = None
