# Reproducibility Auditor — Implementation Specification (Stage 1)

Implements `design/api/README.md`'s Module 6 contract, expanded per
this stage's authorization brief's critical scientific rule.

## The 5 distinguished dimensions (never collapsed into one score)

| # | Dimension | Possible status | Always/sometimes INDETERMINATE |
|---|---|---|---|
| 1 | `metadata_completeness` | PASS / FAIL | Never — always resolvable from the fingerprint alone |
| 2 | `artifact_integrity` | PASS / FAIL / INDETERMINATE | INDETERMINATE when no registry supplied, dataset unregistered, or registered-but-not-yet-validated |
| 3 | `protocol_consistency` | PASS / FAIL | Never — always resolvable from the fingerprint alone |
| 4 | `execution_reproducibility` | INDETERMINATE (always) | **Always** — this auditor never re-executes an experiment |
| 5 | `scientific_validity` | INDETERMINATE (always) | **Always** — reserved for human review |

**`AuditReport` has no single overall field.** Callers must read all
5 `DimensionResult`s individually; there is no `.overall_status`
property and none should ever be added without an explicit,
separately-documented decision about how it would be computed (the
brief: "Do not collapse these into one score or one PASS status").

## Per-dimension logic implemented

1. **metadata_completeness** — checks presence of all 8 fields in
   `models.REQUIRED_FINGERPRINT_FIELDS` (`dataset_name`,
   `dataset_version`, `partition_family`, `split_set_hash`,
   `random_baseline_trials`, `random_baseline_seed`, `metric_set`,
   `checkpoint_hash`). `software_version` is deliberately NOT required
   (optional metadata; its absence is reported, if at all, as part of
   the environment fingerprint, never as a FAIL here).
2. **artifact_integrity** — looks up the fingerprint's
   `(dataset_name, dataset_version)` in a caller-supplied
   `DatasetRegistry`. PASS only if that dataset's most recent
   validation status is `VALIDATED`; FAIL if `INVALID` or
   `UNAVAILABLE`; INDETERMINATE in every other case (no registry
   given; not registered; registered but never validated). This is
   the one dimension whose PASS/FAIL genuinely depends on Module 1
   (Dataset Registry) having already run — demonstrating the two
   modules' designed interaction.
3. **protocol_consistency** — checks internal consistency of the
   fingerprint's own fields, independent of any registry: aggregation
   convention must be `"avg"` or `"max"` if set; a positive
   `random_baseline_trials` requires a non-null
   `random_baseline_seed`; `random_baseline_trials` must not be
   negative; `metric_set` must not be an empty list if present.
4. **execution_reproducibility** — **always INDETERMINATE**, by
   explicit design, per the brief: "Confirming that re-running the
   experiment actually reproduces its result requires independent
   re-execution" — which this project's binding governance rules
   (no re-running model inference) make permanently out of scope for
   an automated check.
5. **scientific_validity** — **always INDETERMINATE**, by explicit
   design: "A complete provenance record does not prove that an
   experiment is scientifically valid or independently reproducible."

## Explicitly NOT implemented

- No code path anywhere upgrades dimension 4 or 5 to PASS or FAIL —
  verified by
  `test_pass_on_first_three_dimensions_never_implies_reproducible`,
  which deliberately constructs a fully-clean, fully-validated record
  and confirms dimensions 4-5 remain INDETERMINATE regardless.
- No additional check beyond the 3 implemented dimensions' logic was
  added; any future check must be clearly marked as proposed (per the
  brief) rather than silently becoming mandatory — none exists in this
  stage to mark.

## Test coverage (15 tests, all passing)

See `TEST_PLAN.md` for the full matrix; summarized here: fully
populated valid record passes metadata; missing mandatory field fails
metadata; missing-but-optional `software_version` does not fail
metadata; unknown dataset reference is indeterminate; no-registry-
supplied is indeterminate; dataset hash mismatch (via a tampered,
re-validated registry entry) fails artifact integrity; registered-but-
not-yet-validated is indeterminate; validated dataset passes artifact
integrity; invalid aggregation-convention value fails protocol
consistency; seed-metadata inconsistency (trials without seed) fails
protocol consistency; consistent protocol passes; dimensions 4-5 are
always indeterminate, including on an otherwise fully-passing record;
deterministic audit-report serialization (two independent `audit()`
calls on the same input produce identical dimension outcomes, modulo
timestamps); human-readable report renders without error.
