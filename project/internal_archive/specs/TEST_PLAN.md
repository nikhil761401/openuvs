# Test Plan and Acceptance Matrix — Stage 1

28/28 tests pass. Full run log: `baseline/TEST_RUN_LOG.txt`. Run with:
`python3 -m unittest discover -s tests -t . -v` from this directory.

## Dataset Registry (13 tests, `tests/test_dataset_registry.py`)

| Test | Category (brief's required list) | Expected | Actual | Status |
|---|---|---|---|---|
| test_valid_dataset_registration | Valid dataset registration | REGISTERED, correct file count | Matches | PASS |
| test_duplicate_registration_raises | Duplicate registration handling | DatasetRegistryError raised | Matches | PASS |
| test_duplicate_registration_allowed_explicitly | Duplicate registration handling | No error with allow_reregister=True | Matches | PASS |
| test_valid_manifest_validates_clean | Valid manifest | VALIDATED, all files OK | Matches | PASS |
| test_missing_file_detection | Missing file detection | INVALID, MISSING on deleted file | Matches | PASS |
| test_hash_mismatch_detection | Hash mismatch detection | INVALID, HASH_MISMATCH on tampered file | Matches | PASS |
| test_unexpected_file_detection_when_requested | Unexpected file detection where applicable | INVALID, UNEXPECTED on extra file (opt-in) | Matches | PASS |
| test_unexpected_file_ignored_when_not_requested | (negative control for the above) | VALIDATED, extra file not flagged | Matches | PASS |
| test_dataset_root_unavailable | (registry status distinction) | UNAVAILABLE, no file results | Matches | PASS |
| test_validate_unregistered_dataset_raises | (registry usage error) | DatasetRegistryError raised | Matches | PASS |
| test_repeated_validation_consistency | Repeated validation consistency | Identical status/results across 2 runs | Matches | PASS |
| test_corrupted_manifest_missing_required_metadata | Corrupted or malformed manifest / Missing required metadata | TypeError raised on incomplete FileEntry | Matches | PASS |
| test_deterministic_registry_serialization | Deterministic registry serialization | Byte-identical JSON across 2 calls | Matches | PASS |

## Reproducibility Auditor (15 tests, `tests/test_reproducibility_auditor.py`)

| Test | Category (brief's required list) | Expected | Actual | Status |
|---|---|---|---|---|
| test_fully_populated_record_passes_metadata | Fully populated valid provenance record | metadata_completeness=PASS | Matches | PASS |
| test_missing_mandatory_field_fails_metadata | Missing mandatory field | metadata_completeness=FAIL, names the field | Matches | PASS |
| test_missing_optional_software_version_does_not_fail_metadata | (negative control — optional field) | metadata_completeness=PASS | Matches | PASS |
| test_unknown_dataset_reference_is_indeterminate | Unknown dataset reference | artifact_integrity=INDETERMINATE | Matches | PASS |
| test_no_registry_supplied_is_indeterminate | (registry-absence case) | artifact_integrity=INDETERMINATE | Matches | PASS |
| test_dataset_hash_mismatch_fails_artifact_integrity | Dataset hash mismatch | artifact_integrity=FAIL | Matches | PASS |
| test_registered_but_not_yet_validated_is_indeterminate | (registry-state case) | artifact_integrity=INDETERMINATE | Matches | PASS |
| test_validated_dataset_passes_artifact_integrity | Artifact integrity failure (positive control) | artifact_integrity=PASS | Matches | PASS |
| test_protocol_fingerprint_mismatch_invalid_convention_fails | Protocol fingerprint mismatch | protocol_consistency=FAIL | Matches | PASS |
| test_seed_metadata_inconsistency_fails | Seed metadata inconsistency | protocol_consistency=FAIL, mentions seed | Matches | PASS |
| test_consistent_protocol_passes | (positive control) | protocol_consistency=PASS | Matches | PASS |
| test_execution_reproducibility_and_scientific_validity_always_indeterminate | Correct distinction between FAIL and INDETERMINATE | Both dims=INDETERMINATE | Matches | PASS |
| test_pass_on_first_three_dimensions_never_implies_reproducible | (critical scientific rule) | Dims 1-3 PASS, dims 4-5 still INDETERMINATE | Matches | PASS |
| test_deterministic_audit_report_serialization | Deterministic audit report | Identical dimension outcomes across 2 runs | Matches | PASS |
| test_human_readable_report_runs_without_error | (human-readable report) | Renders run_id and INDETERMINATE text | Matches | PASS |

## Categories from the brief not applicable to this implementation

- **Split metadata inconsistency / software-version metadata missing**
  (listed as separate auditor test categories): split-metadata
  consistency is covered by `protocol_consistency`'s existing checks
  (no separate "split" field beyond `partition_family`/`split_set_hash`
  exists in Stage 1's fingerprint — a full split-index field is part
  of the richer design-only `ProtocolFingerprint` in
  `design/data_model/README.md`, not yet in the implemented
  `models.ProtocolFingerprint`); software-version absence is covered by
  `test_missing_optional_software_version_does_not_fail_metadata`,
  demonstrating it is optional, not mandatory.

No test was constructed with an invented pass/fail threshold merely to
make it pass; every expected outcome traces to a rule stated in
`REPRODUCIBILITY_AUDITOR_SPEC.md` or `DATASET_REGISTRY_SPEC.md`.


## Stage 1.1 addition: File-backed persistence tests (27 tests, all passing)

All 27 new tests live in `tests/test_registry_persistence.py`. Combined
with Stage 1's original 28, the full suite is 55 tests, all passing
(`python3 -m unittest discover -s tests -t . -v`).

### Category: Persistence (7 tests)

| Test | Expected | Status |
|---|---|---|
| test_save_then_load_round_trips_single_dataset | Loaded record's identity, status, timestamps, manifest, file hashes match the original | PASS |
| test_save_then_load_round_trips_validation_report | Loaded `last_validation_report` matches the original | PASS |
| test_multiple_datasets_round_trip | All registered dataset keys survive a save/load cycle | PASS |
| test_unregistered_dataset_still_round_trips | A registered-but-not-validated record (no validation report) round-trips correctly | PASS |
| test_deterministic_serialization_across_repeated_saves | 3 repeated saves of unchanged state produce byte-identical JSON | PASS |
| test_export_snapshot_matches_saved_file_payload | `export_snapshot()`'s dict equals the on-disk JSON payload | PASS |
| test_save_creates_parent_directories | `save()` creates missing parent directories of its target path | PASS |

### Category: Corruption / schema handling (13 tests)

| Test | Expected | Status |
|---|---|---|
| test_missing_store_file_returns_empty_registry | A nonexistent path returns a fresh empty registry, not an error | PASS |
| test_empty_but_well_formed_registry_round_trips | An empty registry saves/loads correctly | PASS |
| test_malformed_json_raises_registry_store_error | Malformed JSON raises `RegistryStoreError` | PASS |
| test_non_object_json_raises | A JSON array (not object) at the top level raises | PASS |
| test_unexpected_top_level_keys_raises | An extra, unrecognized top-level key raises | PASS |
| test_missing_top_level_key_raises | A missing required top-level key (`datasets`) raises | PASS |
| test_unsupported_schema_version_raises | `schema_version: 999` raises | PASS |
| test_datasets_not_a_list_raises | `datasets` as a non-list value raises | PASS |
| test_record_missing_mandatory_field_raises | A record missing a required field (e.g. `registered_at`) raises | PASS |
| test_record_unknown_field_raises | A record with an unrecognized extra field raises | PASS |
| test_invalid_enum_value_raises | An invalid `status` string (not a real `RegistryStatus` value) raises | PASS |
| test_duplicate_dataset_identity_within_file_raises | Two records sharing `(dataset_name, dataset_version)` within one file raises | PASS |
| test_corrupted_file_is_not_silently_overwritten_by_load | After a failed load, the corrupted file's bytes are unchanged (no silent repair) | PASS |
| test_manifest_with_wrong_field_set_raises | A nested `FileEntry` dict with an unexpected field raises | PASS |

### Category: Safe writes (3 tests)

| Test | Expected | Status |
|---|---|---|
| test_failed_save_leaves_existing_store_file_untouched | Simulated `os.replace` failure during save leaves the pre-existing store file byte-identical to before the attempt | PASS |
| test_failed_save_does_not_leave_stray_temp_file | After a failed save, no leftover `.{name}.*.tmp` file remains in the target directory | PASS |
| test_repeated_save_reload_cycles_remain_consistent | 5 consecutive save→load cycles preserve the registered dataset's status | PASS |

### Category: Backward compatibility (3 tests)

| Test | Expected | Status |
|---|---|---|
| test_register_get_all_records_unaffected_by_persistence_methods | `register`/`get`/`all_records` behave exactly as in Stage 1 | PASS |
| test_validate_unaffected_by_persistence_methods | `validate` behaves exactly as in Stage 1 | PASS |
| test_a_registry_never_saved_or_loaded_behaves_exactly_as_stage1 | A registry that never calls `save`/`load`/`export_snapshot` is unaffected by their existence | PASS |

**Re-confirmation:** all 28 of Stage 1's original tests (in
`test_dataset_registry.py` and `test_reproducibility_auditor.py`)
continue to pass, unmodified, alongside the 27 new tests — the full
suite run together is 55/55 passing.

## Stage 2 addition (Module 2: Prediction Import) — `tests/test_prediction_import.py`

**Environment limitation (disclosed):** every test below requires
`h5py` to construct a synthetic HDF5 fixture. `h5py` was NOT installed
in the bridge-session interpreter used to develop Stage 2, and package
installation was out of scope per the Stage 2 brief. The suite was
written and `python3 -m py_compile`-checked in that environment, but
its tests were NOT executed there — `setUpModule()` raises
`unittest.SkipTest` with an explicit message when `h5py` is absent, so
a run there reports `OK (skipped=1)` rather than a silent pass or a
confusing failure. Real execution requires Nikhil's own machine
(confirmed to already have a working `h5py`, used by Stage 8D itself)
— mirroring the Stage 1 interpreter-identity precedent exactly.

### Category: Synthetic schema tests (3 tests, §7.1)

| Test | Expected | Status |
|---|---|---|
| test_dsnet_valid_import | A valid synthetic DSNet (.npz) + HDF5 pair normalizes correctly; seg_scores match hand-derived expectation | NOT RUN HERE (needs h5py) |
| test_ca_sum_valid_import | A valid synthetic CA-SUM (.npy) + HDF5 pair normalizes correctly | NOT RUN HERE (needs h5py) |
| test_vasnet_xai_sum_valid_import | A valid synthetic VASNet-XAI-SUM (.npy) + HDF5 pair normalizes correctly | NOT RUN HERE (needs h5py) |

### Category: Invalid inputs (13 tests, §7.2 / §4.5)

| Test | Expected | Status |
|---|---|---|
| test_unsupported_method_schema | An unrecognized schema string raises PredictionFormatError | NOT RUN HERE (needs h5py) |
| test_missing_h5_file | A non-existent HDF5 path raises | NOT RUN HERE (needs h5py) |
| test_missing_prediction_file | A non-existent prediction path raises | NOT RUN HERE (needs h5py) |
| test_malformed_npz_missing_key | A .npz missing its required key raises | NOT RUN HERE (needs h5py) |
| test_wrong_extension_for_schema | A filename not matching the schema's naming convention raises | NOT RUN HERE (needs h5py) |
| test_missing_h5_group_for_video | A video_id with no matching HDF5 group raises | NOT RUN HERE (needs h5py) |
| test_missing_h5_dataset_in_group | An HDF5 group missing a required dataset raises | NOT RUN HERE (needs h5py) |
| test_empty_prediction_array | An empty prediction array raises | NOT RUN HERE (needs h5py) |
| test_non_finite_prediction_values | A prediction array containing NaN raises | NOT RUN HERE (needs h5py) |
| test_incompatible_score_and_dataset_dimensions | A prediction array length mismatched with `picks` raises | NOT RUN HERE (needs h5py) |
| test_mismatched_video_identifier | A prediction filename not matching the given video_id raises | NOT RUN HERE (needs h5py) |
| test_inconsistent_frame_segment_metadata | `n_frame_per_seg` inconsistent with `change_points` raises | NOT RUN HERE (needs h5py) |
| test_invalid_hdf5_file | A file that is not valid HDF5 raises | NOT RUN HERE (needs h5py) |

### Category: Real Stage 8D acceptance oracle (§7.3) — BLOCKED, disclosed

| Test | Expected | Status |
|---|---|---|
| test_real_stage8d_oracle_comparison | Compare import_predictions() output against a real, already-validated Stage 8D normalized-scores artifact | **BLOCKED**: no such artifact exists on disk (only downstream aggregate S/F/H metrics were saved by Stage 8D) — see KNOWN_LIMITATIONS.md and STAGE2_FINAL_REPORT.md section F. Left as a documented `@unittest.skip`, not fabricated. |

**Independent, non-unittest self-check performed in this session**
(since the suite above could not execute here): the ported
`_upsample_scores`/`_frame_scores_to_seg_scores` math was verified
against a hand-computed expectation (independent of Stage 8D's own
`test_real_data_scoring.py`), and every non-HDF5 validation path in
`_load_prediction_array` (valid DSNet .npz, valid CA-SUM .npy, missing
npz key, wrong extension, empty array, non-finite values, unsupported
schema) was exercised directly and passed. This is disclosed as a
supplementary confidence check, not a substitute for the real
`unittest` suite's execution on Nikhil's machine.

**Re-confirmation:** all 55 of Stage 1/1.1's existing tests continue
to pass, unmodified, in this bridge session
(`python3 -m unittest discover -s tests -t .` → `Ran 55 tests ...
OK (skipped=1)`, the one skip being the new Stage 2 module's
disclosed h5py-unavailability skip, not a Stage 1/1.1 regression).


## Module 4 addition (Metric Engine) — `tests/test_metric_engine.py` (58 tests)

Scope (blueprint M4 only — see `src/openuvs/metric_engine.py`'s module
docstring and `ARCHITECTURE.md`'s Module 4 addendum for the exact
boundary): PoR/PoH computation and per-video/split-level result
records from already-computed upstream S/F/H. Human-reference
aggregation (M5) and random-baseline generation (M6) are NOT
implemented here and are never silently absorbed into this module.

### Category: Mathematical unit tests (17 tests)

Normal/near-100/greater-than-100 PoR and PoH, zero and near-zero F/H
denominators, negative/NaN/±Inf inputs, legitimate S=0, floating-point
tolerance. All pass.

### Category: Input validation (16 tests)

Missing/empty identity fields, invalid split_index, out-of-range S/F/H,
invalid eval_metric, invalid algorithm1_seed/n_trials types, missing
optional provenance explicitly remains `None` (never invented),
malformed provenance is passed through unchanged (not coerced), and
`video_metric_record_from_dict`'s strict schema validation (missing
required / unknown field rejection, valid round-trip). All pass.

### Category: Aggregation tests (13 tests)

Mean-S/F/H-then-ratio differs from mean-of-per-video-ratios (proven
numerically, not merely asserted), same population used for S/F/H,
correct video count, deterministic ordering independent of input
order, mixed split/dataset/method/partition_family rejection,
duplicate video_id rejection, empty-split rejection, an invalid record
is never silently dropped from a split (aborts the whole aggregation
instead), inconsistent eval_metric rejection, zero-mean-F reports
`PoR_error` rather than raising. All pass.

### Category: Provenance tests (8 tests)

Seed/trial-count/hash/identity preservation, missing optional
provenance stays explicitly `None`, no invented seed at split level
when all inputs lack one, seed correctly preserved at split level when
consistent across videos, deterministic serialization (two writes of
the same object instance produce byte-identical JSON). All pass.

### Category: Reference-equivalence tests (6 tests)

Cross-checked, read-only, against `outputs/stage8b_por_poh/por_poh.py`
(`por()`/`poh()`, including its zero-denominator `PoRInputError`
convention) and `outputs/stage8b_por_poh/reference_impl.py`
(`ref_por()`/`ref_poh()`, a structurally independent brute-force
implementation) — both match to within 1e-9. A synthetic 3-video case
independently hand-computes the documented
`outputs/stage8d_experiment1/scripts/score_experiment1.py` aggregation
convention (mean-then-ratio) and confirms `aggregate_split()`
reproduces it exactly. Neither Stage 8B reference file nor
`score_experiment1.py` was altered by these tests — read-only
comparison only; see `_load_module_from_path`'s docstring in the test
file for why this read-only cross-import from a test (as opposed to
from `src/openuvs/`) does not conflict with `ARCHITECTURE.md`'s binding
import-boundary rule.

### Regression

All 55 of Stage 1/1.1/2's existing tests (28 Stage 1/1.1 + 3 synthetic
+ 13 invalid-input Stage 2, with the 1 disclosed-blocked oracle test
left as its documented skip) continue to pass unmodified alongside the
58 new Module 4 tests. In the bridge-session environment (`h5py`
unavailable there, as throughout this project):
`python3 -m unittest discover -s tests -t .` → `Ran 113 tests ... OK
(skipped=1)` (113 = 55 bridge-visible tests, reflecting the same
`setUpModule()` module-level collapse of Stage 2's 17-test file
described in `KNOWN_LIMITATIONS.md` item 11, + 58 new Module 4 tests).
Native full-suite verification on Nikhil's own machine (which has
`h5py` and therefore discovers and runs all 72 Stage 1/1.1/2 tests
individually, plus the 58 new Module 4 tests, for 130 discovered / 129
expected passing / 1 expected skip) was not independently obtained by
Claude this session — see `KNOWN_LIMITATIONS.md`'s new Module 4 item
for the exact command and the honest disclosure of why.

## Modules 5 & 6 addition (Human-Reference Aggregation & Random
Baseline) — `tests/test_human_reference_aggregation.py` (26 tests: 25 synthetic/reference-equivalence + 1 real-data),
`tests/test_random_baseline_engine.py` (31 tests: 30 synthetic/reference-equivalence + 1 real-data),
`tests/test_integration_m5_m6_m4.py` (6 tests)

Scope (blueprint M5/M6 only — see each new module's own docstring and
`ARCHITECTURE.md`'s Modules 5 & 6 addendum for the exact boundary and
the naming disambiguation against this project's own MVP-register
Module 5/Module 6, which are entirely different, already-specified-
or-implemented components). 63 new tests total.

### `test_human_reference_aggregation.py` — Category breakdown

- **Aggregation rules (5):** hand-computable average/maximum
  aggregation, leave-one-out identical-annotators → H=1.0,
  leave-one-out disjoint-annotators → H=0.0, max vs. avg can differ.
- **Edge cases (12):** one/multiple references, empty prediction/
  reference summaries → F1=0.0, zero references rejected, mismatched
  shapes rejected, non-2D references rejected, invalid eval_metric
  rejected, leave-one-out requires ≥2 annotators, zero-annotator and
  invalid-eval-metric leave-one-out rejected, unsupported dataset name
  rejected.
- **Dataset defaults (2):** SumMe=max, TVSum=avg, confirmed against
  `score_experiment1.py`'s own `eval_metric_for()`, never invented.
- **Non-mutation (2):** aggregation and leave-one-out construction
  never mutate their input arrays (`np.testing.assert_array_equal`
  against a pre-call `.copy()`).
- **Reference-equivalence (4):** cross-checked, read-only, against
  `outputs/stage8b_por_poh/random_baseline.py`'s `f1_score_binary` and
  `outputs/stage8d_experiment1/scripts/real_data_scoring.py`'s
  `get_summ_f1score_real()` (both avg and max) and
  `compute_human_upper_bound_f1()`.
- **Real-data compatibility (1, `TestRealDataCompatibility`):**
  compares `compute_human_reference_upper_bound()`'s H, computed from
  the real DSNet/SumMe split-0 HDF5 `user_summary` arrays, against the
  real, already-saved `outputs/stage8d_experiment1/metrics/
  DSNet_SumMe_split0_metrics.json`'s `saved_H_by_video` values to 6
  decimal places. Requires `h5py` — skips with a disclosed reason in
  this bridge session (same convention as `test_prediction_import.py`'s
  `setUpModule`); written, deployed, and confirmed to skip cleanly
  here, but NOT YET independently executed on Nikhil's own h5py-capable
  machine as of this writing (see `KNOWN_LIMITATIONS.md`'s new item for
  Modules 5 & 6).

### `test_random_baseline_engine.py` — Category breakdown

- **Knapsack equivalence (3):** matches a local brute-force reference
  implementation on 4 synthetic cases; zero-capacity and empty-items
  edge cases.
- **Budget boundary (7):** exact 15%, floor behavior, zero/negative
  `n_frames` rejected, `proportion` ≤0 or >1 rejected, `proportion=1.0`
  allowed.
- **Determinism (3):** same-seed/same-input exact reproduction,
  different-seed divergence, and a positive confirmation that trials
  advance a SINGLE Generator sequentially rather than reseeding per
  trial (a fresh 5-trial run does NOT match trials 5-9 of a 10-trial
  run from the same seed — proving sequential advancement, not simple
  per-trial determinism).
- **Trial count (4):** default 100, an explicit count honored exactly,
  zero/negative trial counts rejected.
- **Invalid input (10):** mismatched segment counts, non-pair change
  points, negative capacity, zero `n_frames`/zero segments rejected,
  empty-selection-gives-zero-F1-not-error (confirms the capacity-too-
  small case is a legitimate result, not an error), zero trials at the
  split-calling level rejected, seed-registry missing-row/verbatim-
  lookup/partition-family-specific-keying tests (hand-written CSV
  fixtures via `tempfile.TemporaryDirectory()`).
- **Budget never exceeded (1):** 200 random trials over a synthetic
  5-segment/100-frame video; every selected summary's frame count is
  asserted ≤ the computed capacity.
- **Reference-equivalence (2):** knapsack selection matches
  `outputs/stage8b_por_poh/random_baseline.py`'s `knapsack_select()`
  directly; and the single strongest check in the whole Module 5/6
  suite — `test_run_algorithm1_real_matches_full_sequence` — runs
  Stage 8D's own real `run_algorithm1_real()` AND this module's
  `run_random_baseline()` on an IDENTICAL synthetic 6-segment video
  with the SAME seed, and asserts the ENTIRE 100-trial F1 sequence
  matches element-by-element to 9 decimal places (not merely the
  mean).
- **Real-data compatibility (1, `TestRealDataCompatibility`):** for
  every one of the 10 real, already-saved
  `outputs/stage8d_experiment1/random_baseline/
  shared_algorithm1_{SumMe,TVSum}_split{0-4}_XAISUM.json` per-video
  trial-F1 caches, regenerates the FULL 100-trial sequence from the
  real HDF5 `change_points`/`n_frames`/`n_frame_per_seg`/
  `user_summary` arrays and the real, registry-confirmed seed, and
  compares it exactly (not just the mean) against the cache. Requires
  `h5py` — skips with a disclosed reason in this bridge session;
  written, deployed, and confirmed to skip cleanly here, but NOT YET
  independently executed on Nikhil's own h5py-capable machine as of
  this writing.

### `test_integration_m5_m6_m4.py` — Category breakdown

- **No circular imports (3):** confirms, from the actually-imported
  modules (not source inspection alone), that `metric_engine.py` holds
  no dependency on either new module and that
  `human_reference_aggregation.py` holds no dependency on
  `random_baseline_engine.py`.
- **End-to-end pipeline (3):** a full synthetic S/F/H →
  `VideoMetricRecord` → `compute_video_metric()` round trip using real
  M5/M6 outputs; M4's existing out-of-range-input rejection still
  applies to M5/M6-shaped upstream values; a deliberately too-small
  synthetic video (reproducing M6's own documented empty-selection
  non-bug behavior) confirms the resulting real F=0.0 is handled by
  M4's existing zero-denominator convention (`PoR=None` plus a
  populated `PoR_error`), not raised as an exception or silently
  dropped.

### Regression

All 168 of Stage 1/1.1/2/Module 4's existing tests continue to pass
unmodified alongside the 63 new Module 5/6/integration tests. In the
bridge-session environment (`h5py` unavailable there, as throughout
this project): `python3 -m unittest discover -s tests -t .` → `Ran 174
tests ... OK (skipped=3)` (the 3 skips are the 1 pre-existing disclosed
Stage 2 oracle skip plus the 2 new, disclosed Module 5/6 real-data-
compatibility skips — all h5py-availability skips, not failures).
**RESOLVED — independently confirmed.** Nikhil ran
`python3 -m unittest discover -s tests -t . -v` natively (macOS,
`h5py` present) and pasted the full transcript: **193 tests, 192
passed, 1 skipped, `OK (skipped=1)`** — exactly the predicted figure
(130 Stage 1/1.1/2/Module 4, since the native interpreter discovers
Stage 2's 17 tests individually rather than as one collapsed
module-level skip, + 55 Module 5/6 synthetic/reference-equivalence
tests + 2 Module 5/6 real-data-compatibility tests, which ACTUALLY RAN
and PASSED there, not skipped + 6 integration tests). The 1 skip is
the same pre-existing, disclosed Stage 2 oracle skip, unchanged from
before this stage. Zero failures, zero errors. See `baseline_m5m6/
PYCHARM_NATIVE_M5_M6_TEST_RUN.log` and `KNOWN_LIMITATIONS.md` item
22.

## Modules 3 & 5 addition (Protocol Configuration & Sensitivity
Analysis) — `tests/test_protocol_configuration.py` (20 tests),
`tests/test_sensitivity_analysis.py` (17 tests)

Scope (MVP-register Module 3/Module 5 only — see each new module's own
docstring and `ARCHITECTURE.md`'s Modules 3 & 5 addendum for the exact
boundary and the naming disambiguation against the blueprint-numbered
Module 5/Module 6 implemented in the previous section, which are
entirely different, already-implemented components). 37 new tests
total.

### `test_protocol_configuration.py` — Category breakdown

- **`build_fingerprint()` (4):** present fields recorded, missing
  fields left `None` (never guessed), unknown input keys silently
  ignored, empty metadata → an all-`None` fingerprint.
- **`classify_compatibility()` synthetic (12):** Level 1 (identical
  fingerprint), Level 2 (aggregation-convention-only differs, with an
  assertion that the caveat cites the real +45.5% DSNet/SumMe finding;
  seed-only differs), Level 3 (different partition family), Level 4
  (missing field; algorithm differs; budget_rule differs; split and
  dataset both differ; trial_count differs), `scope_disclaimer`
  populated and textually identical to the module's own
  `SCOPE_DISCLAIMER` constant across all 4 levels, disclaimer text
  contains "scientifically equivalent", and a symmetry check for
  Levels 1 and 4 (`classify_compatibility(a, b) ==
  classify_compatibility(b, a)` at the level/label granularity).
- **Real-data compatibility (4):** `setUpClass` reads the real
  `outputs/stage8d_experiment1/SPLIT_PROVENANCE_REGISTER.csv` (skips
  cleanly if unreachable) and builds fingerprints from its real
  `split_file_sha256` values —
  `test_acceptance_test_9_dsnet_vs_casum_is_level3_never_1_or_2` and
  `test_acceptance_test_9_holds_for_tvsum_too` (DSNet and CA-SUM/
  VASNet-XAI-SUM are confirmed, by the real register, to sit in
  genuinely distinct partition families for both datasets — this must
  classify Level 3, never Level 1 or 2),
  `test_acceptance_test_8_convention_differs_is_level2_with_caveat`
  (asserts the real +45.5% figure appears in the caveat),
  `test_casum_vs_vasnet_shared_partition_family_is_level1` (CA-SUM and
  VASNet-XAI-SUM are confirmed, by the same real register, to share
  one partition family). These reproduce `OPENUVS_MVP_ACCEPTANCE_
  TESTS.md`'s own tests 8 and 9 against real provenance data, not
  synthetic stand-ins.

### `test_sensitivity_analysis.py` — Category breakdown

- **`bootstrap_por_uncertainty()` synthetic (8):** hand-computation
  match, identical seed → bit-identical output, different seed →
  point-estimate invariant (resampling noise only affects the CI
  bounds), `addresses` field always exactly
  `["random_baseline_sampling"]`, `kind`/`method` field identity
  checks, mismatched split lengths / empty input / all-zero trial
  arrays each raise `SensitivityAnalysisError`.
- **`aggregation_sensitivity_sweep()` synthetic (7):** one result per
  requested convention, F passed through unchanged for every
  convention, S and H each match a direct call to the underlying
  primitive (`aggregate_reference_f1`/
  `compute_human_reference_upper_bound`), PoR/PoH match the
  `S/F*100`/`S/H*100` formula, an unsupported convention name raises
  `SensitivityAnalysisError`, a single-convention subset works,
  and `test_no_split_selection_dimension_is_exposed` confirms via
  `inspect.signature` (not just a docstring claim) that no
  `split_indices`/`splits` parameter exists anywhere in the function's
  signature — only the scalar `split_index`.
- **Real-data compatibility (2):**
  `test_bootstrap_por_uncertainty_matches_dsnet_por_uncertainty_csv`
  (no h5py needed — reads the real per-video trial-level JSON caches
  `dsnet_algorithm1_{SumMe,TVSum}_split{0-4}.json` and the real
  `SEED_REGISTRY.csv` seed lookup, reproduces both
  `DSNET_POR_UNCERTAINTY.csv` rows to 6 decimal places) and
  `test_aggregation_sweep_H_component_matches_experiment2_both_datasets`
  (h5py-gated with its own internal `unittest.SkipTest` if h5py is
  unavailable; computes H under both conventions for every real test
  video in every split of both real datasets via
  `compute_human_reference_upper_bound`, asserts exact match to
  `EXPERIMENT2_PER_SPLIT_RESULTS.csv` at 9 decimal places, and asserts
  exactly 20 comparisons were made — 2 datasets x 5 splits x 2
  conventions, not a smaller, silently-reduced check). The S-side of
  the same 30-row table was NOT reproduced this way — see
  `KNOWN_LIMITATIONS.md` item 27 for why and what boundary that
  reflects.

### Regression

This project's existing tests (Stage 1/1.1/2, Module 4, the blueprint
M5/M6 addendum, and their shared integration test) plus the 37 new
Module 3/5 tests were run together in a scaffolded copy of the
repository inside Claude's own cloud sandbox (confirmed `h5py` 3.16.0
present there — NOT the bridge session, where `h5py` remains
unavailable): `python3 -m unittest discover -s tests -t . -v` →
**`Ran 216 tests ... OK (skipped=6)`**. The 37 new Module 3/5 tests
specifically had ZERO skips (37/37 ran and passed, including both new
test files' own real-data classes). The 6 skips are from OTHER,
PRE-EXISTING test files' real-data fixtures
(`test_human_reference_aggregation.TestRealDataCompatibility`,
`test_human_reference_aggregation.TestReferenceEquivalence`,
`test_metric_engine.TestReferenceEquivalence`,
`test_prediction_import.TestRealOracle.
test_real_stage8d_oracle_comparison` — the genuine, permanent Stage 2
oracle gap, item 10 — `test_random_baseline_engine.
TestRealDataCompatibility`, `test_random_baseline_engine.
TestReferenceEquivalence`) whose specific historical-fixture files
this scaffold was not built to carry — NOT because `h5py` was absent
(it is present) and NOT a Module 3/5 result. This 216-test figure is
therefore an undercount of what the real repository's full suite would
report (the project's own prior native run already reported 193 tests
before this stage's 37 were added — a minimal scaffold cannot be
expected to reproduce that number exactly).

**RESOLVED — independently confirmed.** After fixing an import-path
bug the first native run surfaced (`KNOWN_LIMITATIONS.md` item 31:
the two new test files originally imported `from openuvs.X import
...` instead of this project's own `from src.openuvs.X import ...`
convention), Nikhil ran `python3 -m unittest discover -s tests -t .
-v` natively (macOS, `h5py` present) and pasted the full transcript:
**230 tests, 229 passed, 1 skipped, `OK (skipped=1)`** — exactly 193
(the prior native Stage 1/1.1/2/Module 4/blueprint-M5/M6 baseline) +
37 (the new Module 3/5 tests). All 37 new tests ran and PASSED,
including both new test files' own real-data classes, which ACTUALLY
RAN (not skipped) and PASSED. The 1 skip is the same pre-existing,
disclosed Stage 2 oracle skip, unchanged from before this stage. Zero
failures, zero errors. See `baseline_m3m5/
PYCHARM_NATIVE_M3_M5_TEST_RUN.log` and `KNOWN_LIMITATIONS.md` item 29.

## Phase 2 — Unified Evaluation CLI Integration (23 tests, `tests/test_cli.py`)

This project's first CLI test file — no `test_cli.py` existed before
this deliverable (an audit finding, not an oversight to correct
elsewhere). Every test mocks `cli.evaluate_video` directly rather than
exercising a real HDF5 file, so none of it needs `h5py` or is skipped
on that basis.

| Test | Category | Expected | Actual | Status |
|---|---|---|---|---|
| test_valid_invocation_direct_seed_and_auto_eval_metric | Valid evaluation invocation | Correct kwargs passed to evaluate_video(); eval_metric auto-derived "max" for SumMe; S/F/H/PoR/PoH + JSON printed | Matches | PASS |
| test_eval_metric_override_is_honored_over_auto_derivation | Correct argument-to-engine mapping | Explicit `--eval-metric` honored over the dataset's frozen convention | Matches | PASS |
| test_n_trials_and_proportion_overrides_are_passed_through | Correct argument-to-engine mapping | `--n-trials`/`--proportion` overrides passed through unchanged | Matches | PASS |
| test_seed_registry_lookup_path | Correct argument-to-engine mapping | Seed correctly resolved via SeedRegistryReader from a real CSV | Matches | PASS |
| test_seed_registry_lookup_failure_is_a_hard_error | Invalid protocol configuration | Missing seed-registry row -> exit 1, evaluate_video() never called | Matches | PASS |
| test_unresolvable_dataset_without_eval_metric_override_is_a_hard_error | Invalid protocol configuration | Unrecognized dataset with no override -> exit 1, never guessed | Matches | PASS |
| test_output_flag_writes_json_file | Successful result display | `--output PATH` writes the same JSON to disk | Matches | PASS |
| test_zero_denominator_por_poh_displayed_with_error_text_not_a_crash | Successful result display (edge case) | PoR/PoH=None with `*_error` text displayed, not a crash | Matches | PASS |
| test_missing_required_flag_is_rejected | Missing/invalid inputs | argparse exit code 2, evaluate_video() never called | Matches | PASS |
| test_unsupported_method_schema_is_rejected_by_argparse | Unsupported prediction schema | argparse exit code 2 | Matches | PASS |
| test_both_seed_flags_together_is_rejected_as_mutually_exclusive | Missing/invalid inputs | argparse exit code 2 | Matches | PASS |
| test_neither_seed_flag_is_rejected_as_required_group | Missing/invalid inputs | argparse exit code 2 | Matches | PASS |
| test_invalid_eval_metric_choice_is_rejected_by_argparse | Missing/invalid inputs | argparse exit code 2 | Matches | PASS |
| test_prediction_format_error | Evaluation-engine exceptions | Caught, exit 1, named in message | Matches | PASS |
| test_reference_data_error | Evaluation-engine exceptions | Caught, exit 1, named in message | Matches | PASS |
| test_random_baseline_error | Evaluation-engine exceptions | Caught, exit 1, named in message | Matches | PASS |
| test_human_reference_error | Evaluation-engine exceptions | Caught, exit 1, named in message | Matches | PASS |
| test_metric_input_error | Evaluation-engine exceptions | Caught, exit 1, named in message | Matches | PASS |
| test_register_dataset_still_dispatches | Preservation of existing CLI commands | `register-dataset` still reaches its own handler | Matches | PASS |
| test_validate_dataset_still_dispatches | Preservation of existing CLI commands | `validate-dataset` still reaches its own handler | Matches | PASS |
| test_audit_still_dispatches | Preservation of existing CLI commands | `audit` still reaches its own handler | Matches | PASS |
| test_import_still_dispatches | Preservation of existing CLI commands | `import` still reaches its own handler | Matches | PASS |
| test_score_still_dispatches | Preservation of existing CLI commands | `score` itself reaches its own handler | Matches | PASS |

### Regression and native verification

Bridge-side (shadow package, no `h5py`): `tests.test_cli` 23/23 passed;
full shadow regression 233 collected / 225 passed / 1 skipped / 7
errored, the 7 errors traced to a shadow-package directory-depth
artifact in 5 pre-existing `TestRealDataCompatibility`/
`TestReferenceEquivalence` classes, unrelated to this change (not a
code defect — explained in `PHASE2_CLI_SCORE_CHANGE_REPORT.md`).

**Native (Nikhil's own machine, Python 3.12.0, h5py 3.11.0),
independently confirmed:** `tests.test_cli` alone, run twice: `Ran 23
tests in 0.060s / OK` both times. Full suite: `Ran 297 tests in
3.594s / OK (skipped=1)` — exactly 274 (the prior native Phase 2
baseline) + 23 new. The 7 shadow-only errors did **not** recur on the
real, correctly-nested tree, confirming they were exactly the
shadow-depth artifact diagnosed. The 1 skip is the same pre-existing,
disclosed Stage 2 oracle skip (item 10), unchanged. Notably,
`test_matches_stage8d_oracle_video_22` (the real-HDF5 oracle
equivalence test inside `test_video_evaluation.py`) also shows `...
ok` in this same run.

**Real end-to-end evaluation via the CLI itself**, against the SumMe
`video_22` / Stage 8D oracle: `openuvs score --h5 ... --prediction ...
--method-schema DSNet --video-id video_22 --dataset SumMe
--partition-family DSNet --split-index 0 --algorithm1-seed 31270001`
produced `S=0.4734111543450064`, `F=0.37419848440343983`,
`H=0.46247478248467633` — an exact match, to full double-precision
digits, to the already-confirmed oracle; `h5_file_sha256` matched the
previously-confirmed hash exactly;
`prediction_file_sha256=99689a54e031a2b38dae339fa5743b7e73e4dbd26240
d9926ce5e69eec08188a` was computed and recorded (the historical oracle
does not contain a prediction-file hash to compare against — it was
never claimed to). All 4 pre-existing CLI commands were separately
exercised and confirmed still working: `register-dataset` printed
`Registered smoke v1: 1 files, status=REGISTERED`; `validate-dataset`
printed a `VALIDATED` report; `import` failed cleanly on a
deliberately-invalid smoke input (`Prediction import failed: Mismatched
video identifier: ...`, exit 1, not a crash — the expected failure
path, not a success claim); `audit` executed successfully and printed
its normal 5-dimension report, with `metadata_completeness=FAIL`
because this smoke invocation intentionally supplied only `--run-id`
and no other protocol fields, and the two execution-scope dimensions
remaining `INDETERMINATE` by design, as always — **this is not a
successful audit validation, it is confirmation that the `audit`
command still runs and reports correctly on minimal input,** exactly
as it did before this deliverable.
