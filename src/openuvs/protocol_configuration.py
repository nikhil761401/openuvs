"""MVP-register Module 3 (Protocol configuration) for OpenUVS.

NAMING NOTE (same disambiguation pattern used for every other
blueprint-numbered/MVP-register-numbered component in this package):
"Module 3" here is `OPENUVS_MODULE_STATUS_REGISTER.csv`'s own
mvp_module_id numbering ("Protocol configuration", cross-referenced
there to "M1+M6 fingerprint concept (new classifier)" in the IEEE-
manuscript blueprint's own, different numbering, where blueprint M3 is
instead "Model & Checkpoint Provenance"). It is also unrelated to this
project's own Stage-N implementation numbering. See ARCHITECTURE.md's
"Modules 3 & 5 addendum" for the full three-way disambiguation.

SCOPE (per OPENUVS_MVP_REQUIREMENT_FREEZE.md's Module 3 section):
record a run's protocol fingerprint (`build_fingerprint()`) and
classify two fingerprints' 4-level compatibility
(`classify_compatibility()`), per the rules in
OPENUVS_COMPATIBILITY_RULES.md. Before this module, NEITHER function
existed anywhere in this project: "No classifier that takes two
fingerprints and outputs one of the four compatibility labels has been
written or tested anywhere in this project.
OPENUVS_COMPATIBILITY_RULES.md ... describes the rules in prose; it is
a specification, not code." This module is that classifier's first
coded representation.

BINDING CONSTRAINT (restated from OPENUVS_MVP_REQUIREMENT_FREEZE.md,
reproduced verbatim where it matters): "Do not treat matching
fingerprints as proof of scientific equivalence" - a Level 1 /
DIRECTLY COMPARABLE verdict is a protocol-matching claim only, never a
claim that two runs' reported scores are scientifically
interchangeable (model-generalization uncertainty, implementation
correctness, and training stability are not checked by this classifier
and must never be implied as checked). `classify_compatibility()`
therefore ALWAYS populates `scope_disclaimer` with this constraint,
regardless of which level is returned.

DATA MODEL NOTE: `build_fingerprint()`/`classify_compatibility()` reuse
`models.ProtocolFingerprint`, Stage 1's own existing coded
representation of OPENUVS_PROTOCOL_FINGERPRINT_SCHEMA.json (created for
the Reproducibility Auditor), rather than inventing a second,
parallel fingerprint type. Two additional optional fields
(`random_baseline_algorithm`, `random_baseline_budget_rule`) were added
to that dataclass to carry the schema's `random_baseline.algorithm`/
`budget_rule` sub-fields, which Stage 1's auditor never needed but this
module's Level 4 rule does - see models.py's own disclosure comment at
their definition.

TWO LABEL VOCABULARIES, ONE SCHEME: OPENUVS_COMPATIBILITY_RULES.md
names its four levels "IDENTICAL PROTOCOL" / "COMPATIBLE WITH
DISCLOSED VARIANCE" / "COMPATIBLE ONLY AT A COARSER GRAIN" / "NOT
COMPARABLE WITHOUT FURTHER DISCLOSURE"; OPENUVS_MVP_REQUIREMENT_
FREEZE.md's own binding-definitions table names the SAME four levels
"DIRECTLY COMPARABLE" / "CONDITIONALLY COMPARABLE" / "NOT DIRECTLY
COMPARABLE" / "INSUFFICIENT PROTOCOL INFORMATION", with IDENTICAL
worked examples for each level (confirmed by direct comparison of both
documents' own example rows). `CompatibilityVerdict` carries both
labels (`level_label`, `freeze_doc_label`) so a caller familiar with
either document recognizes the verdict; this is one classifier
implementing one scheme, not two.
"""
from __future__ import annotations

import dataclasses
from typing import Optional

from .models import CompatibilityVerdict, ProtocolFingerprint

__version__ = "1.0.0"


class ProtocolConfigurationError(ValueError):
    """The single explicit error type for this module."""


SCOPE_DISCLAIMER = (
    "This is a PROTOCOL-matching classification only. It does not "
    "establish, and must never be read as establishing, that the two "
    "runs' reported scores are scientifically equivalent -- model-"
    "generalization uncertainty, implementation correctness, and "
    "training stability are not checked by this classifier. Per "
    "OPENUVS_MVP_REQUIREMENT_FREEZE.md's binding constraint: 'Do not "
    "treat matching fingerprints as proof of scientific equivalence.'"
)

_LEVEL_LABEL = {
    1: "IDENTICAL PROTOCOL",
    2: "COMPATIBLE WITH DISCLOSED VARIANCE",
    3: "COMPATIBLE ONLY AT A COARSER GRAIN",
    4: "NOT COMPARABLE WITHOUT FURTHER DISCLOSURE",
}
_FREEZE_DOC_LABEL = {
    1: "DIRECTLY COMPARABLE",
    2: "CONDITIONALLY COMPARABLE",
    3: "NOT DIRECTLY COMPARABLE",
    4: "INSUFFICIENT PROTOCOL INFORMATION",
}

# Fields a fingerprint must have a non-null/non-empty value for to be
# considered "complete" for classification purposes - restricted to
# the fields classify_compatibility() actually inspects below (a
# strict subset of OPENUVS_PROTOCOL_FINGERPRINT_SCHEMA.json's full
# "required" list, since fields like checkpoint_hash/seed_registry_ref
# are schema-required for OTHER purposes - M3's own audit use in
# audit.py - but are not inputs to THIS classifier's own stated rules).
_FIELDS_REQUIRED_FOR_CLASSIFICATION = (
    "dataset_name",
    "partition_family",
    "split_set_hash",
    "aggregation_convention",
    "random_baseline_trials",
    "random_baseline_seed",
    "random_baseline_algorithm",
    "random_baseline_budget_rule",
    "metric_set",
)

_FIELDNAMES = {f.name for f in dataclasses.fields(ProtocolFingerprint)}


def build_fingerprint(run_metadata: dict) -> ProtocolFingerprint:
    """Populate a ProtocolFingerprint from run metadata.

    Any `ProtocolFingerprint` field not present as a key in
    `run_metadata` is recorded as null (its dataclass default), never
    guessed or defaulted to a project-typical value - even for fields
    where this project's own runs always use one fixed value (e.g.
    `random_baseline_algorithm`), per this function's own docstring in
    design/api/README.md: "any field not present in run_metadata is
    recorded as null, never guessed." Keys in `run_metadata` that do
    not name a ProtocolFingerprint field are ignored (this is a
    best-effort builder, not a strict schema validator - validating a
    fingerprint's own internal consistency is audit.py's
    protocol_consistency dimension, a separate, already-implemented
    check this function does not duplicate).
    """
    kwargs = {name: run_metadata.get(name) for name in _FIELDNAMES}
    return ProtocolFingerprint(**kwargs)


def _missing_fields(fp: ProtocolFingerprint) -> list[str]:
    return [
        name
        for name in _FIELDS_REQUIRED_FOR_CLASSIFICATION
        if getattr(fp, name) in (None, "", [])
    ]


def _verdict(level: int, rationale: str, caveat: Optional[str] = None) -> CompatibilityVerdict:
    return CompatibilityVerdict(
        level=level,
        level_label=_LEVEL_LABEL[level],
        freeze_doc_label=_FREEZE_DOC_LABEL[level],
        rationale=rationale,
        scope_disclaimer=SCOPE_DISCLAIMER,
        caveat=caveat,
    )


def classify_compatibility(
    fp_a: ProtocolFingerprint, fp_b: ProtocolFingerprint
) -> CompatibilityVerdict:
    """Apply the 4-level classification rules from
    OPENUVS_COMPATIBILITY_RULES.md to two protocol fingerprints.

    Rule order (matches the rules document's own level ordering, most
    restrictive exit conditions checked first so a verdict is never
    silently upgraded past a disqualifying condition):

      1. Either fingerprint incomplete (missing a field this
         classifier needs) -> Level 4 / INSUFFICIENT PROTOCOL
         INFORMATION.
      2. `random_baseline_algorithm` or `random_baseline_budget_rule`
         differ -> Level 4 / NOT COMPARABLE WITHOUT FURTHER DISCLOSURE
         (no documented bounded-effect relationship for either field).
      3. `split_set_hash` differs:
         - dataset_name, metric_set, aggregation_convention all agree
           -> Level 3 / COMPATIBLE ONLY AT A COARSER GRAIN (the
           project's own DSNet-vs-CA-SUM/VASNet-XAI-SUM test case).
         - otherwise -> Level 4 (differing splits AND other fields;
           no documented bounded-effect relationship covers this
           combination).
      4. `split_set_hash` matches:
         - every other checked field also matches -> Level 1 /
           IDENTICAL PROTOCOL.
         - ONLY `aggregation_convention` and/or `random_baseline_seed`
           differ (algorithm, budget_rule, trial_count, dataset,
           metric_set all match) -> Level 2 / COMPATIBLE WITH
           DISCLOSED VARIANCE, with a caveat citing this project's own
           measured sensitivity range.
         - any other combination of differences -> Level 4 (a
           dimension with no project-measured bounded effect, e.g.
           trial_count or metric_set, differs).
    """
    missing_a = _missing_fields(fp_a)
    missing_b = _missing_fields(fp_b)
    if missing_a or missing_b:
        return _verdict(
            4,
            rationale=(
                "At least one fingerprint cannot be fully populated. "
                f"Fingerprint A missing: {missing_a or 'none'}. "
                f"Fingerprint B missing: {missing_b or 'none'}."
            ),
            caveat=(
                "Treat these two results as methodologically distinct "
                "until the missing field(s) are obtained from the "
                "original source (mirrors this project's own Section 5 "
                "finding: 61/119 reviewed studies under-report split-"
                "provenance or random-baseline construction)."
            ),
        )

    if (
        fp_a.random_baseline_algorithm != fp_b.random_baseline_algorithm
        or fp_a.random_baseline_budget_rule != fp_b.random_baseline_budget_rule
    ):
        return _verdict(
            4,
            rationale=(
                "Fingerprints differ on random_baseline.algorithm and/or "
                "budget_rule "
                f"({fp_a.random_baseline_algorithm!r} vs "
                f"{fp_b.random_baseline_algorithm!r}; "
                f"{fp_a.random_baseline_budget_rule!r} vs "
                f"{fp_b.random_baseline_budget_rule!r}), which has no "
                "documented bounded-effect relationship in this project's "
                "own measured results."
            ),
        )

    if fp_a.split_set_hash != fp_b.split_set_hash:
        if (
            fp_a.dataset_name == fp_b.dataset_name
            and fp_a.metric_set == fp_b.metric_set
            and fp_a.aggregation_convention == fp_b.aggregation_convention
        ):
            return _verdict(
                3,
                rationale=(
                    "Fingerprints differ on partition_family.split_set_hash "
                    "(different, non-identical splits) but agree on "
                    "dataset, metric_set, and aggregation_convention."
                ),
                caveat=(
                    "Only descriptive, corpus-level comparison is "
                    "defensible (e.g. 'both report PoR in a similar "
                    "numeric range across their respective 5-split "
                    "evaluations'); per-split comparison is NOT safe. "
                    "This mirrors why this project never directly "
                    "compares DSNet to CA-SUM/VASNet-XAI-SUM (confirmed-"
                    "disjoint partition families, per M1/"
                    "SPLIT_OVERLAP_MATRIX.csv)."
                ),
            )
        return _verdict(
            4,
            rationale=(
                "Fingerprints differ on split_set_hash AND on at least "
                "one of dataset_name/metric_set/aggregation_convention; "
                "this combination is not covered by Level 3's narrower "
                "same-dataset/metric_set/convention condition."
            ),
        )

    # split_set_hash matches from here on.
    diff_bounded = []
    if fp_a.aggregation_convention != fp_b.aggregation_convention:
        diff_bounded.append("aggregation_convention")
    if fp_a.random_baseline_seed != fp_b.random_baseline_seed:
        diff_bounded.append("random_baseline_seed")

    other_mismatches = [
        name
        for name in ("dataset_name", "metric_set", "random_baseline_trials")
        if getattr(fp_a, name) != getattr(fp_b, name)
    ]

    if not diff_bounded and not other_mismatches:
        return _verdict(
            1,
            rationale=(
                "Fingerprints match on every field this classifier checks: "
                "split_set_hash, random_baseline (algorithm, trial_count, "
                "seed, budget_rule), aggregation_convention, and "
                "metric_set. Direct numeric comparison is safe without "
                "caveat."
            ),
        )

    if diff_bounded and not other_mismatches:
        caveat = (
            "Comparison is possible but must be annotated with the "
            "measured sensitivity range for the differing field(s): "
            f"{diff_bounded}. "
        )
        if "aggregation_convention" in diff_bounded:
            caveat += (
                "This project's own Experiment 2 measured PoR shifts of "
                "up to +45.5% (DSNet/SumMe split 4) under an "
                "avg<->max aggregation-convention change - any such "
                "comparison must cite that range, not merely note that "
                "the convention differs."
            )
        return _verdict(
            2,
            rationale=(
                "Fingerprints differ only in a field this project's own "
                f"Experiment 1/2 has directly measured the sensitivity "
                f"of: {diff_bounded}."
            ),
            caveat=caveat.strip(),
        )

    return _verdict(
        4,
        rationale=(
            "Fingerprints agree on split_set_hash but differ in field(s) "
            "with no documented bounded-effect relationship in this "
            f"project's own measured results: {other_mismatches + diff_bounded}."
        ),
    )
