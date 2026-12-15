# Implementation Changelog — Stage 1

## New files created this stage

```
open_uvs_mvp/
  src/openuvs/__init__.py
  src/openuvs/models.py
  src/openuvs/hashing.py
  src/openuvs/serialization.py
  src/openuvs/registry.py
  src/openuvs/audit.py
  src/openuvs/cli.py
  tests/__init__.py
  tests/fixtures.py
  tests/test_dataset_registry.py
  tests/test_reproducibility_auditor.py
  baseline/PRE_IMPLEMENTATION_PROTECTED_FILE_VERIFICATION.log
  baseline/POST_IMPLEMENTATION_PROTECTED_FILE_VERIFICATION.log
  baseline/TEST_RUN_LOG.txt
  PRE_IMPLEMENTATION_INSPECTION_REPORT.md
  ARCHITECTURE.md
  DATASET_REGISTRY_SPEC.md
  REPRODUCIBILITY_AUDITOR_SPEC.md
  TEST_PLAN.md
  IMPLEMENTATION_CHANGELOG.md      (this file)
  KNOWN_LIMITATIONS.md
  IMPLEMENTATION_MANIFEST.json      (written after this file)
```

## Pre-existing files modified this stage

- `open_uvs_mvp/README.md` — rewritten from its Stage 8G Part H
  "DESIGN ONLY" state to reflect Stage 1's actual status (2 of 7
  modules now implemented and tested; 5 remain design-only). This is
  the one and only pre-existing file this stage modified, and it is
  part of the OpenUVS scaffold itself (not a protected upstream
  research artifact) — modifying it was the explicit purpose of this
  stage, per the authorization brief's own instruction to document
  what was implemented.

## Pre-existing files NOT modified (verified)

Every file under `outputs/stage8a_preflight/` through
`outputs/stage8f_manuscript/` (677 manifested entries across 8
manifests), plus every pre-existing file under
`outputs/stage8g_resolution/` other than `open_uvs_mvp/README.md`
(30 of the 31 entries in the pre-Stage-1 manifest). See
`baseline/PRE_IMPLEMENTATION_PROTECTED_FILE_VERIFICATION.log` and
`baseline/POST_IMPLEMENTATION_PROTECTED_FILE_VERIFICATION.log` for the
full before/after hash comparison — **0 mismatches across all 8A-8F
manifests, both before and after this stage's implementation work.**

## Commands actually run this stage (for audit trail)

```
# Compilation checks (no side effects)
python3 -m py_compile src/openuvs/models.py
python3 -m py_compile src/openuvs/hashing.py src/openuvs/serialization.py
python3 -m py_compile src/openuvs/registry.py
python3 -m py_compile src/openuvs/audit.py
python3 -m py_compile src/openuvs/cli.py

# Test suite
python3 -m unittest discover -s tests -t . -v
# -> Ran 28 tests in 0.009-0.010s, OK (0 failures, 0 errors)

# CLI smoke test (against a /tmp synthetic fixture, cleaned up after)
python3 -m src.openuvs.cli register-dataset --name cliTest --version v1 \
  --root /tmp/openuvs_cli_smoke/data --manifest-out /tmp/openuvs_cli_smoke/manifest.json
python3 -m src.openuvs.cli validate-dataset --name cliTest --version v1 \
  --root /tmp/openuvs_cli_smoke/data --manifest-in /tmp/openuvs_cli_smoke/manifest.json
python3 -m src.openuvs.cli audit --run-id cli-run-1 \
  --dataset-name cliTest --dataset-version v1 --partition-family fam1 \
  --split-set-hash abc123 --aggregation-convention max \
  --random-baseline-trials 100 --random-baseline-seed 42 \
  --metric-set F1,PoR,PoH --checkpoint-hash deadbeef
rm -rf /tmp/openuvs_cli_smoke
```

No package was installed. No interpreter was changed. No file outside
`outputs/stage8g_resolution/open_uvs_mvp/` and `/tmp/openuvs_cli_smoke`
(a throwaway path outside the project, deleted immediately after use)
was written to.


---

# Stage 1.1 addendum: File-Backed Dataset Registry Persistence

(This section is additive to the Stage 1 changelog above, which is
left unmodified as the historical record of Stage 1's own work.)

## New files created this stage

```
open_uvs_mvp/
  src/openuvs/store.py                           (new persistence module)
  tests/test_registry_persistence.py             (27 new tests)
  STAGE1_1_INSPECTION_REPORT.md
  STAGE1_1_FINAL_REPORT.md
  baseline_1_1/PRE_STAGE1_1_SOURCE_BASELINE.txt
  baseline_1_1/PRE_STAGE1_1_RESEARCH_OUTPUT_VERIFICATION.log
  baseline_1_1/POST_STAGE1_1_RESEARCH_OUTPUT_VERIFICATION.log
```

## Pre-existing files modified this stage (both additive, no signature changes)

- `src/openuvs/registry.py` — added three new methods to the
  `DatasetRegistry` class: `save(path)`, `load(path)` (classmethod),
  `export_snapshot()`. No existing method's signature, behavior, or
  return type changed. The class docstring was updated to describe
  the new persistence capability (previously it explicitly stated
  persistence was "intentionally out of this class's responsibility"
  — that statement no longer holds and was corrected, not left stale).
- `src/openuvs/cli.py` — added an optional `--store PATH` argument to
  `register-dataset`, `validate-dataset`, and `audit`. Every existing
  argument's meaning is unchanged; omitting `--store` reproduces
  Stage 1's exact original CLI behavior (verified by
  `IMPLEMENTATION_CHANGELOG.md`'s own smoke test transcript below).
- `DATASET_REGISTRY_SPEC.md`, `ARCHITECTURE.md`, `TEST_PLAN.md`,
  `KNOWN_LIMITATIONS.md` — each received an additive "Stage 1.1" section
  appended to its existing content (no existing section rewritten or
  removed).

## Pre-existing files NOT modified (verified)

All 11 other Stage 1 source/test/doc files (`models.py`, `hashing.py`,
`serialization.py`, `audit.py`, `__init__.py`, `tests/__init__.py`,
`tests/fixtures.py`, `tests/test_dataset_registry.py`,
`tests/test_reproducibility_auditor.py`, `STAGE1_FINAL_REPORT.md`,
`IMPLEMENTATION_MANIFEST.json`) were confirmed byte-identical to their
`baseline_1_1/PRE_STAGE1_1_SOURCE_BASELINE.txt` hashes immediately
before this stage's documentation pass (`IMPLEMENTATION_MANIFEST.json`
is regenerated once more at the very end of this stage to include the
new files, which is why it alone is expected to change at that final
step — not because its prior content was altered).

All 669 manifested entries across the 7 protected Stage 8A-8F research
output manifests were re-verified with 0 mismatches both before
(`baseline_1_1/PRE_STAGE1_1_RESEARCH_OUTPUT_VERIFICATION.log`) and
after (`baseline_1_1/POST_STAGE1_1_RESEARCH_OUTPUT_VERIFICATION.log`)
this stage's implementation work.

## Commands actually run this stage (for audit trail)

```
# Compilation checks
python3 -m py_compile src/openuvs/store.py
python3 -m py_compile src/openuvs/registry.py
python3 -m py_compile src/openuvs/cli.py
python3 -m py_compile tests/test_registry_persistence.py

# Full test suite (original 28 + new 27 = 55)
python3 -m unittest discover -s tests -t . -v
# -> Ran 55 tests in 0.012-0.055s, OK (0 failures, 0 errors)

# Manual persistence smoke test (interactive, in a /tmp dir, cleaned up)
# - save/load round trip, missing-file load, determinism, export_snapshot,
#   malformed JSON, bad schema version, duplicate identity: all behaved as designed

# CLI --store smoke test (in a /tmp dir, cleaned up)
python3 -m src.openuvs.cli register-dataset --name demo --version v1 \
  --root <tmp>/dataset --store <tmp>/registry_store.json
python3 -m src.openuvs.cli register-dataset --name demo --version v1 \
  --root <tmp>/dataset --store <tmp>/registry_store.json   # re-register against persisted store
python3 -m src.openuvs.cli validate-dataset --name demo --version v1 \
  --root <tmp>/dataset --manifest-in <tmp>/manifest.json --store <tmp>/registry_store.json
python3 -m src.openuvs.cli audit --run-id run1 --dataset-name demo --dataset-version v1 \
  --partition-family dsnet_own --split-set-hash abc --aggregation-convention avg \
  --random-baseline-trials 100 --random-baseline-seed 20260001 \
  --metric-set F1,PoR --checkpoint-hash deadbeef --store <tmp>/registry_store.json
python3 -m src.openuvs.cli register-dataset --name demo2 --version v1 \
  --root <tmp>/dataset   # no --store: confirms Stage 1's original behavior is unchanged
```

No package was installed. No interpreter was changed. No modification
was made to `models.py`'s dataclasses or enums (no schema evolution of
the existing data model). No file outside
`outputs/stage8g_resolution/open_uvs_mvp/` and a throwaway `/tmp`
directory (deleted immediately after use) was written to.

## Stage 2 (Module 2: Prediction Import)

```
# Pre-Stage-2 baseline (captured before any Stage 2 change)
# - 23 SHA-256 hashes of all Stage 1/1.1 source/doc/test files
#   (baseline_stage2/PRE_STAGE2_SOURCE_BASELINE.txt)
# - Re-verification of all 7 protected Stage 8A-8F manifests: OK,
#   669 entries, 0 mismatches
#   (baseline_stage2/PRE_STAGE2_RESEARCH_OUTPUT_VERIFICATION.log)
# - Pre-Stage-2 regression: 55/55 existing tests pass

# New files written
src/openuvs/prediction_import.py   # import_predictions(), PredictionFormatError,
                                     # ported upsample_scores/frame_scores_to_seg_scores
tests/test_prediction_import.py    # synthetic (3 schemas) + invalid-input (12) +
                                     # real-oracle (1, disclosed BLOCKED) tests
PREDICTION_IMPORT_SPEC.md          # new Stage 2 spec document

# Additive changes to existing files
src/openuvs/models.py   # + MethodSchema enum, + NormalizedScores dataclass
                         #   (docstring updated to mention Stage 2; nothing
                         #   existing removed or changed)
src/openuvs/cli.py      # + "import" subcommand only (3 existing subcommands
                         #   and their --store behavior untouched)
ARCHITECTURE.md, TEST_PLAN.md, IMPLEMENTATION_CHANGELOG.md (this file),
KNOWN_LIMITATIONS.md, README.md   # additive Stage 2 sections

# Compile checks (this bridge session; h5py unavailable here - see below)
python3 -m py_compile src/openuvs/models.py
python3 -m py_compile src/openuvs/prediction_import.py
python3 -m py_compile src/openuvs/cli.py
python3 -m py_compile tests/test_prediction_import.py
# -> all compile OK

# Non-h5py self-check (ad hoc, in this session; NOT a substitute for the
# real unittest suite - see TEST_PLAN.md's Stage 2 section)
# - _upsample_scores / _frame_scores_to_seg_scores verified against a
#   hand-computed expectation: seg_scores == [100, 700] for a 9-frame,
#   3-pick, 2-segment synthetic case
# - _load_prediction_array's non-HDF5 validation paths (valid DSNet .npz,
#   valid CA-SUM .npy, missing npz key, wrong extension, empty array,
#   non-finite values, unsupported schema) all behaved as designed

# Full regression, this session (confirms no Stage 1/1.1 regression)
python3 -m unittest discover -s tests -t . -v
# -> Ran 55 tests ... OK (skipped=1)
#    (the 1 skip is test_prediction_import.py's own disclosed
#    setUpModule() skip - h5py is not installed in this interpreter -
#    not a Stage 1/1.1 regression; all 55 previously-existing tests
#    show "... ok" individually)

# CLI smoke test, this session
python3 -m src.openuvs.cli --help          # shows new "import" subcommand
python3 -m src.openuvs.cli import --help   # shows the 6 import flags

# Post-Stage-2 verification
# - All 7 protected Stage 8A-8F manifests re-verified: OK, 669 entries,
#   0 mismatches (unchanged from pre-Stage-2 baseline)
# - Final manifests regenerated at the established correct location only
#   (outputs/stage8g_resolution/open_uvs_mvp/IMPLEMENTATION_MANIFEST.json,
#   outputs/stage8g_resolution/SHA256_MANIFEST.txt)
```

No package was installed. No interpreter was changed. No existing
Stage 1/1.1 class, method, dataclass field, or CLI argument was
modified, renamed, or removed. Module 2's own `h5py`-dependent test
execution is disclosed as blocked in this session (see
KNOWN_LIMITATIONS.md and STAGE2_FINAL_REPORT.md section F), pending
Nikhil's own machine — the same disclosed-limitation pattern used for
Stage 1's own interpreter-identity gap.

## Stage 2 — independent verification (post-documentation)

Nikhil independently re-ran the full test suite on his own machine
(native macOS/PyCharm, `h5py` 3.11.0 confirmed installed):

```
python3 -m unittest discover -s tests -t . -v
# -> Ran 72 tests in 0.471s
#    OK (skipped=1)
#    (the 1 skip is test_real_stage8d_oracle_comparison - the
#    disclosed, intentionally-blocked real-oracle test, not an
#    h5py-availability skip; all 16 new non-oracle Stage 2 tests - 3
#    synthetic schema + 13 invalid-input - show "... ok"; 17 new
#    Stage 2 tests in total including the 1 disclosed-blocked oracle
#    test above)
#    (note: this bridge session's own regression instead reports
#    "Ran 55 tests ... OK (skipped=1)" because setUpModule() raises
#    SkipTest here when h5py is absent, collapsing all 17
#    test_prediction_import.py tests into one synthetic module-level
#    skip rather than running them - an execution-population
#    difference, not a different set of discovered tests)

python3 -c "import h5py; print('h5py:', h5py.__version__)"
# -> h5py: 3.11.0
```

Saved verbatim to `baseline_stage2/PYCHARM_INDEPENDENT_TEST_RUN.log`.
This resolves the h5py-unavailability limitation (previously item 11
in KNOWN_LIMITATIONS.md, now marked RESOLVED) exactly as Stage 1.1's
own independent-verification gap was resolved via
`baseline_1_1/PYCHARM_INDEPENDENT_TEST_RUN.log`. The real Stage 8D
oracle-artifact gap (item 10) is unaffected by this run — it remains
a genuine data-availability limitation, not a could-it-run-here
problem — and is still disclosed as open in `STAGE2_FINAL_REPORT.md`.

`STAGE2_FINAL_REPORT.md`, `KNOWN_LIMITATIONS.md`, and `README.md` were
updated additively to reflect this independent verification. Manifests
were regenerated afterward at the established correct location only
(see below).

## Stage 2 — real-data normalization equivalence verification (2026-12-10)

Date: 2026-12-10. Scope: 3 real video/method examples (1 each for
DSNet, CA-SUM, VASNet-XAI-SUM), verifying that Stage 2's ported
`_upsample_scores`/`_frame_scores_to_seg_scores` match the original
Stage 8D `upsample_scores`/`frame_scores_to_seg_scores` exactly when
run against real prediction files and real paired HDF5 metadata.

```
# Read-only static audit (this bridge session): AST-level structural
# comparison of the ported vs original functions (docstrings/type
# annotations stripped) - structurally IDENTICAL. Empirical synthetic
# cross-execution across 6 edge cases (basic, single-pick/single-seg,
# negative+large values, ragged picks, single-frame segments, 10,000-
# frame stress test) - exact match, 0.0 max abs diff, in every case.

# Read-only real-file loader check (this bridge session, no h5py
# needed): compared score_experiment1.load_prediction() output
# against prediction_import._load_prediction_array() output for one
# real file per method - exact match, 0.0 max abs diff, for all 3.

# Real end-to-end check (Nikhil's own machine, native macOS/PyCharm,
# h5py 3.11.0 - h5py unavailable in this bridge session, confirmed
# again before handing off): a read-only script (verified field-for-
# field against the actual import_predictions()/NormalizedScores/
# load_prediction() interfaces before being run) executed the
# original Stage 8D functions and OpenUVS's import_predictions() on
# the SAME real (h5, prediction) pairs and compared outputs:

#   DSNet / video_3:           frame_scores (3341,) exact, seg_scores (23,) exact, max_abs_diff=0.0
#   CA-SUM / video_16:         frame_scores (3065,) exact, seg_scores (21,) exact, max_abs_diff=0.0
#   VASNet-XAI-SUM / video_16: frame_scores (3065,) exact, seg_scores (21,) exact, max_abs_diff=0.0
#   FINAL: PASS (all 3 methods)

# SHA-256 cross-check: hashes import_predictions() recorded internally
# (result.h5_file_sha256, result.prediction_file_sha256) matched
# independently-computed hashes of the same 4 source files exactly:
#   h5 (shared):              db3816d2504f322c1107fd5e4d8d612380b1f3ca9cb1e5ce06a113f6515ab278
#   DSNet .npz:                98425ece32016a22750a91313537d6df47e397da721f5870d8b753be7577414b
#   CA-SUM .npy:               dc515d8c100644bfa81c8911b86b4d425f4b7fdf4ab82bdee68140aab28ec11e
#   VASNet-XAI-SUM .npy:       4c071592e95c9a7b1b9464d1e670d89c0ad6807abb9e9ac5af23d8b4d52bd1cc
```

**Scope qualification:** 3 real video/method examples, not exhaustive
across every video in SumMe/TVSum. Normalization-only - no model
inference, scientific-validity claim, or metric computation (F1,
knapsack, PoR, PoH) was involved. See `STAGE2_FINAL_REPORT.md` section
L and `KNOWN_LIMITATIONS.md` item 14 for the full write-up, including
the explicit statement that this is separate from, and does not
resolve, item 10's Stage 8D metric-oracle data-availability gap.

No source file, test file, Stage 8A-8F output, or protected manifest
was modified by this verification or by recording it here. Only
`STAGE2_FINAL_REPORT.md`, `KNOWN_LIMITATIONS.md`, `README.md`, and
this changelog were additively updated. Project manifests regenerated
afterward at the established correct location only (see below).

## Module 4 (Metric Engine) — implementation

**Files created:**
- `src/openuvs/metric_engine.py` — `VideoMetricRecord`, `compute_video_metric()`,
  `VideoMetricResult`, `aggregate_split()`, `SplitMetricResult`,
  `write_metric_result_json()`, `video_metric_record_from_dict()`,
  `MetricInputError`. PoR/PoH formulas (`_por()`/`_poh()`) are ported, not
  imported, from `outputs/stage8b_por_poh/por_poh.py` — ARCHITECTURE.md's
  binding rule forbids any `src/openuvs/` runtime import from
  `outputs/stage8a_*`-`stage8f_*`; this follows the same precedent already
  used by `prediction_import.py` for Stage 8D's upsampling functions.
  Split aggregation uses the frozen mean(S)/mean(F)/mean(H)-then-ratio
  convention (never mean of per-video ratios), reproducing
  `score_experiment1.py`'s own aggregation order (lines ~205-207).
  Imports only `.serialization` from within the package — nothing from
  `models.py`, `registry.py`, `store.py`, `audit.py`, `prediction_import.py`,
  or `cli.py`.
- `tests/test_metric_engine.py` — 58 new tests: `TestMathematicalUnit` (17),
  `TestInputValidation` (16), `TestAggregation` (13), `TestProvenance` (8),
  `TestReferenceEquivalence` (6, dynamically loading `por_poh.py` and
  `reference_impl.py` from Stage 8B read-only for comparison).

**Files modified (additive only):**
- `src/openuvs/__init__.py` — version/docstring updated to list Module 4
  (metric engine, blueprint M4 scope only) alongside Modules 1, 2, 6 as
  implemented; M5/M6 noted as separate, unimplemented dependencies.
- `README.md` — banner and module-status table updated to reflect Module 2
  and Module 4 as implemented (Module 2 was already implemented from a
  prior window but the table had not been updated until now); directory map
  updated.
- `TEST_PLAN.md` — stale test-count header corrected; new "Module 4
  addition" section describing all 5 test categories and the regression
  result.
- `KNOWN_LIMITATIONS.md` — items 15-21 appended (M4-only scope boundary;
  ported-not-imported disclosure; the zero-denominator *_error-field design;
  aggregate_split()'s reject-whole-aggregation policy; no CLI command added;
  the 30/30 historical comparison result; the native-regression-unreachable
  limitation).
- `ARCHITECTURE.md` — "Module 4 addendum" section appended: dependency
  graph, port-not-import rationale, the one documented adaptation
  (scalar-only vs. `por_poh.py`'s array/broadcast machinery).
- `design/api/README.md` — additive "Implemented interface (Module 4,
  completed)" subsection appended under the original signature-only
  proposal (left unedited for history), correcting the two previously
  flagged inaccuracies (nonexistent `compute_por()`/`compute_poh()` names;
  mislocated `compute_human_upper_bound_f1()`) and documenting the actual
  deployed API.

**Design correction made during implementation (test-driven, not
user-reported):** `compute_video_metric()` originally raised
`MetricInputError` unconditionally on a per-video F==0 or H==0
(mirroring `por_poh.py`'s own always-raise behavior). Running the test
suite surfaced that this crashed before `aggregate_split()`'s own
split-level zero-mean-F/H handling could ever run, because
`aggregate_split()` calls `compute_video_metric()` per video first. Root
cause: F=0/H=0 is a legitimate per-video F1-like value (already allowed by
scientific validation) — only the derived ratio is undefined. Fixed by
making `VideoMetricResult.PoR`/`PoH` `Optional[float]` with new
`PoR_error`/`PoH_error: Optional[str] = None` fields, and wrapping the
`_por()`/`_poh()` calls inside `compute_video_metric()` in the same
try/except pattern already used at the split level (and in
`score_experiment1.py`'s own precedent) — both levels now consistently
degrade to an error field rather than raising, for this one documented
exception only. Every other invalid input still raises unconditionally.
Documented in `KNOWN_LIMITATIONS.md` item 17.

**Test results:** 58/58 new Module 4 tests pass. Bridge-environment full
suite (h5py unavailable here): 113 discovered, 112 passed, 1 skip (the
disclosed `test_prediction_import.py` module-level skip, unrelated to
Module 4). Native Mac/PyCharm interpreter (h5py 3.11.0) could not be
reached from this bridge session (`/usr/bin/python3` 3.10.12 lacks h5py,
and no alternative interpreter with h5py was found on the device) — per
instruction, this is disclosed as a limitation rather than claimed as a
native pass. Expected native result: 130 discovered (72 pre-existing +
58 new), 129 passed, 1 skip — not yet independently confirmed.

**Historical comparison (Stage 8D):** every one of the 30 real
`outputs/stage8d_experiment1/metrics/*_metrics.json` files' own saved
per-video S/F/H rows were fed through `aggregate_split()` and compared
against each file's own saved split-level S/F/H/PoR/PoH. Result: 30/30
PASS, max abs diff ≈ 1.1e-16 (S/H), 5.5e-17 (F), 5.7e-14 (PoR), 2.8e-14
(PoH) — floating-point noise. This does not reconstruct the missing raw
per-video normalized-score arrays and does not close
`KNOWN_LIMITATIONS.md` item 10, which remains explicitly OPEN.

No Stage 1, Stage 1.1, Stage 2, Stage 7 or Stage 8 protected research
artifact, source file or test was modified. Manifest synchronization
follows in the next step.

## Modules 5 & 6 (Human-Reference Aggregation & Random Baseline) — implementation

# Authorizing brief: "OpenUVS - Final Implementation and Closure
# Mandate (Modules 5-6)" - verbatim, pasted in full by Nikhil.
# This is the FINAL authorized implementation phase; no Module 7/8
# or further numbered modules are to be introduced per the brief's
# own explicit instruction.

## New files created this stage

- src/openuvs/human_reference_aggregation.py (blueprint M5)
- src/openuvs/random_baseline_engine.py (blueprint M6)
- tests/test_human_reference_aggregation.py (26 tests: 25 synthetic/reference-equivalence + 1 real-data)
- tests/test_random_baseline_engine.py (31 tests: 30 synthetic/reference-equivalence + 1 real-data)
- tests/test_integration_m5_m6_m4.py (6 tests)

## Pre-existing files modified this stage (all additive)

- ARCHITECTURE.md: new "Modules 5 & 6 addendum" section
- TEST_PLAN.md: new "Modules 5 & 6 addition" section
- KNOWN_LIMITATIONS.md: item 15 updated with resolution note; item 21
  updated to RESOLVED (native regression independently confirmed);
  4 new items (22-25) added
- README.md: new consolidated Modules 4/5/6 section (retroactively
  documents Module 4, which this project's README had not yet
  covered - a genuine pre-existing documentation gap identified and
  closed during this synchronization pass, not a reinterpretation of
  anything)
- design/api/README.md: disambiguation note added distinguishing
  blueprint M5/M6 (this stage) from this document's own MVP-register
  Module 5 (Sensitivity analysis) / Module 6 (Reproducibility auditor,
  already implemented as audit.py)

## Pre-existing files NOT modified (verified)

- src/openuvs/metric_engine.py, models.py, registry.py, store.py,
  audit.py, prediction_import.py, hashing.py, serialization.py,
  cli.py - all byte-unchanged; confirmed by this stage's own
  pre/post protected-file verification (see below)
- outputs/stage8g_resolution/OPENUVS_MODULE_STATUS_REGISTER.csv -
  the protected Stage 8G artifact whose MVP module IDs 5/6 refer to
  entirely different components - NOT touched; disambiguation
  achieved entirely through file naming and documentation instead
  (see KNOWN_LIMITATIONS.md item 15's update)

## Commands actually run this stage (for audit trail)

# Compilation checks (local build dir, then bridge session)
python3 -m py_compile human_reference_aggregation.py random_baseline_engine.py \
  test_human_reference_aggregation.py test_random_baseline_engine.py \
  test_integration_m5_m6_m4.py
# -> all compile OK

# New Module 5/6 tests only, this bridge session
/usr/bin/python3 -m unittest tests.test_human_reference_aggregation \
  tests.test_random_baseline_engine -v
# -> Ran 55 tests ... OK (skipped=0)   [before real-data classes added]
# -> Ran 55 tests ... OK (skipped=2)   [after real-data classes added;
#    both new skips disclosed, h5py-availability only]

# Integration tests, this bridge session
/usr/bin/python3 -m unittest tests.test_integration_m5_m6_m4 -v
# -> Ran 6 tests ... OK

# Full regression, this bridge session (confirms zero regression in
# Stage 1/1.1/2/Module 4)
/usr/bin/python3 -m unittest discover -s tests -t . -v
# -> Ran 168 tests ... OK (skipped=1)   [before real-data classes +
#    integration test added]
# -> Ran 174 tests ... OK (skipped=3)  [final state: 113 Stage
#    1/1.1/2/Module 4 (bridge-collapsed count) + 55 Module 5/6 + 6
#    integration = 174; skips = 1 pre-existing disclosed Stage 2
#    oracle skip + 2 new disclosed Module 5/6 real-data skips]

# Native full-suite regression, independently confirmed by Nikhil
# (see KNOWN_LIMITATIONS.md item 21's resolution) - this covers
# Module 4 only; Modules 5/6's own native confirmation (parallel to
# this) is the one piece of this stage still awaiting independent
# confirmation - see KNOWN_LIMITATIONS.md item 22
# python3 -m unittest discover -s tests -t . -v  (PyCharm)
# -> Ran 130 tests ... OK (skipped=1)  [run 1, 0.290s]
# -> Ran 130 tests ... OK (skipped=1)  [run 2 re-confirmation, 0.098s]

## Modules 5 & 6 — manifest synchronization and final integrity verification

# IMPLEMENTATION_MANIFEST.json regenerated (two-pass self-hash, same
# convention as every prior stage): file_count 57 -> 63.
# Diff against pre-M5/M6 manifest:
#   ADDED (5): src/openuvs/human_reference_aggregation.py,
#     src/openuvs/random_baseline_engine.py,
#     tests/test_human_reference_aggregation.py,
#     tests/test_random_baseline_engine.py,
#     tests/test_integration_m5_m6_m4.py
#   ADDED (1, this verification record itself):
#     baseline_m5m6/POST_M5M6_RESEARCH_OUTPUT_VERIFICATION.log
#   CHANGED (6, all intentional, additive documentation):
#     ARCHITECTURE.md, TEST_PLAN.md, KNOWN_LIMITATIONS.md, README.md,
#     IMPLEMENTATION_CHANGELOG.md, design/api/README.md
#   REMOVED: none
#   UNCHANGED: 50 (all Stage 1/1.1/2/Module 4 source, test, and
#     doc files, byte-identical)
# Every manifest entry re-verified against current file content:
# 62/63 exact; the 1 "mismatch" is IMPLEMENTATION_MANIFEST.json's own
# self-referential entry (the recorded hash necessarily reflects the
# file's state just before that value was substituted in during the
# second pass) - an inherent property of any self-hashing manifest,
# identical in every prior stage's manifest, not a real integrity
# defect.

# All 7 protected Stage 8A-8F manifests re-verified:
# outputs/stage8a_preflight: OK (8), stage8b1_statistical_amendment:
# OK (8), stage8b_por_poh: OK (9), stage8c_inference_pilot: OK (74),
# stage8d_experiment1: OK (386), stage8e_strengthening: OK (156),
# stage8f_manuscript: OK (28) -> TOTAL 669 entries, 0 mismatches -
# identical total to every prior stage's verification. See
# baseline_m5m6/POST_M5M6_RESEARCH_OUTPUT_VERIFICATION.log.

# Final full regression, this bridge session:
# /usr/bin/python3 -m unittest discover -s tests -t . -v
# -> Ran 174 tests ... OK (skipped=3)

## Modules 5 & 6 — native full-suite verification (independently obtained)

# Nikhil ran this natively (macOS, h5py present, all required real
# data files accessible) and pasted the full transcript:
# python3 -m unittest discover -s tests -t . -v
# -> Ran 193 tests in 2.651s
#    OK (skipped=1)
#
# Both new Module 5/6 real-data compatibility tests ACTUALLY RAN
# (not skipped) and PASSED:
#   test_H_matches_stage8d_real_execution_per_video ... ok
#   test_full_trial_sequences_match_all_10_real_caches ... ok
# The 1 skip is the SAME pre-existing, disclosed Stage 2 real-oracle
# limitation (item 10) - unrelated to Modules 5/6, unchanged by this
# stage. Zero failures, zero errors, zero new or unexpected skips.
# This exactly matches TEST_PLAN.md's own stated projection (193
# discovered / 192 expected passing / 1 expected skip) made before
# this transcript was obtained.
#
# Transcript recorded in full: baseline_m5m6/
# PYCHARM_NATIVE_M5_M6_TEST_RUN.log
#
# This resolves KNOWN_LIMITATIONS.md item 22 (now RESOLVED) and
# strengthens item 24's framing (both the synthetic and the real-data
# equivalence checks for Modules 5/6 are now confirmed).

## Modules 3 & 5 (Protocol Configuration; Sensitivity Analysis) — MVP-register numbering

# User instruction (verbatim intent): execute a comprehensive,
# evidence-driven completion of OpenUVS against the MVP module
# register and historical Stage 8A-8F experiments, including
# implementing Protocol Configuration (M3, MVP-register numbering) and
# Sensitivity Analysis (bootstrap_por_uncertainty(),
# aggregation_sensitivity_sweep()), with reproduction of historical
# results wherever real data is available, comprehensive tests, and
# full evidence-based documentation. No standalone "UVS Protocol Field
# Codebook" document was found (prior-stage audit reconfirmed); the
# MVP-register documentation was substituted and this substitution is
# disclosed in README.md/KNOWN_LIMITATIONS.md item 26.
#
# New files:
#   src/openuvs/protocol_configuration.py   (MVP-register Module 3)
#   src/openuvs/sensitivity_analysis.py     (MVP-register Module 5)
#   tests/test_protocol_configuration.py    (20 tests)
#   tests/test_sensitivity_analysis.py      (17 tests)
# Modified file (additive only):
#   src/openuvs/models.py — two new optional ProtocolFingerprint
#     fields (random_baseline_algorithm, random_baseline_budget_rule,
#     both default None, no existing caller affected) + three new
#     dataclasses (CompatibilityVerdict, UncertaintyEstimate,
#     AggregationSweepResult).
#
# Genuine real-data reproductions performed (Claude's own cloud
# sandbox, h5py 3.16.0 confirmed present there):
#   - bootstrap_por_uncertainty() reproduced DSNET_POR_UNCERTAINTY.csv's
#     published SumMe/TVSum point estimates and CI bounds to the full
#     double-precision digits printed, using real per-video trial-level
#     JSON caches and the real SEED_REGISTRY.csv seed lookup.
#   - The H-side of EXPERIMENT2_PER_SPLIT_RESULTS.csv's 30-row table
#     was reproduced exactly for every real test video, every split,
#     both datasets, both conventions: 20/20 exact matches (1e-9
#     tolerance). The S-side was NOT reproduced (disclosed boundary —
#     see KNOWN_LIMITATIONS.md item 27).
#   - classify_compatibility() was verified against all 4 real
#     acceptance-test cases (OPENUVS_MVP_ACCEPTANCE_TESTS.md tests 8
#     and 9) using real split hashes from SPLIT_PROVENANCE_REGISTER.csv
#     and real seeds from SEED_REGISTRY.csv — all 4 classified exactly
#     as the project's own acceptance tests specify.
#
# Sandbox test run (scaffolded copy of the repository,
# Claude's own cloud container, PYTHONPATH=src):
#   python3 -m unittest discover -s tests -t . -v
#   -> Ran 216 tests ... OK (skipped=6)
# The 37 new Module 3/5 tests had ZERO skips (37/37 passed). The 6
# skips are OTHER pre-existing test files' real-data fixtures not
# staged into this minimal scaffold (not an h5py-availability issue —
# h5py is present; see KNOWN_LIMITATIONS.md item 29 for the exact
# breakdown), not a Module 3/5 result.
#
# This has NOT yet been independently confirmed on Nikhil's own
# machine. Per the explicit execution constraint for this stage ("Do
# not execute commands on my machine... or claim that local tests
# passed without my execution evidence"), no command was run on
# Nikhil's machine, and no claim of native passing is made here. See
# OPENUVS_M3_M5_AUDIT_REPORT.md for the exact manual verification
# command.
#
# Stage 2's oracle gap (item 10) was reconfirmed still fully open — an
# exhaustive search of outputs/stage8d_experiment1/ for any saved
# per-video normalized frame/segment-score array found none. No new
# oracle was fabricated from aggregate metrics, per the explicit
# instruction against doing so.
#
# KNOWN_LIMITATIONS.md: items 26-30 added. ARCHITECTURE.md: "Modules 3
# & 5 addendum" added. TEST_PLAN.md: "Modules 3 & 5 addition" section
# added. README.md: "Modules 3/5 addition" section added, and the
# prior "closes the OpenUVS MVP implementation scope" claim corrected
# to clarify it referred only to the blueprint numbering, not the
# MVP-register numbering. IMPLEMENTATION_MANIFEST.json resynced.

## Modules 3 & 5 — import-path bug fix (caught by Nikhil's native run)

# Nikhil ran the exact command from TEST_PLAN.md/README.md natively:
#   python3 -m unittest discover -s tests -t . -v
# and pasted the transcript. Result:
#   Ran 195 tests in 2.977s
#   FAILED (errors=2, skipped=1)
# Two errors:
#   ERROR: tests.test_protocol_configuration (...) ModuleNotFoundError: No module named 'openuvs'
#   ERROR: tests.test_sensitivity_analysis (...) ModuleNotFoundError: No module named 'openuvs'
#
# Root cause: the two new test files imported the new modules as
# `from openuvs.X import ...`, which only resolves with PYTHONPATH=src
# explicitly set. Every OTHER test file in this project imports as
# `from src.openuvs.X import ...` instead (confirmed by inspecting all
# 5 other test files) - there is no src/__init__.py or installed
# package, so a bare `openuvs` import is not resolvable under the
# project's actual native invocation (no PYTHONPATH set). Claude's own
# sandbox verification had PYTHONPATH=src set, which masked this bug -
# a genuine case of native verification catching something sandbox
# verification missed.
#
# Fix: corrected 5 import lines (2 in test_protocol_configuration.py,
# 3 in test_sensitivity_analysis.py) from `openuvs.*` to `src.openuvs.*`.
# No change to the new source modules themselves
# (protocol_configuration.py, sensitivity_analysis.py) - this was a
# test-file-only defect.
#
# Re-verified in a sandbox scaffold run WITHOUT PYTHONPATH set
# (mirroring Nikhil's exact native command):
#   Ran 216 tests ... OK (skipped=6)
#
# IMPLEMENTATION_MANIFEST.json resynced again (hashes for both test
# files updated). KNOWN_LIMITATIONS.md item 31 added recording this
# bug and its fix in full, including the exact native transcript
# that surfaced it.
#
# Nikhil should re-run the same command to confirm this specific fix;
# the exact expected improvement is: the same 195+ tests that passed
# before, PLUS the 37 Module 3/5 tests now also running and passing
# (not erroring on import), for a total at or above 216 (minus the
# same 1 pre-existing disclosed Stage 2 oracle skip), with zero
# ModuleNotFoundError entries.

## Modules 3 & 5 — native full-suite verification (independently obtained)

# Nikhil ran this natively (macOS, h5py present, all required real
# data files accessible) after the import-path fix above, and pasted
# the full transcript:
# python3 -m unittest discover -s tests -t . -v
# -> Ran 230 tests in 3.329s
#    OK (skipped=1)
#
# 230 = 193 (the prior native Stage 1/1.1/2/Module 4/blueprint-M5/M6
# baseline) + 37 (the new Module 3/5 tests). All 37 new tests ACTUALLY
# RAN (not skipped) and PASSED, including both new test files' own
# TestRealDataCompatibility classes and all 4 real-data
# classify_compatibility() acceptance-test cases. The 1 skip is the
# SAME pre-existing, disclosed Stage 2 real-oracle limitation (item
# 10) - unrelated to Modules 3/5, unchanged by this stage. Zero
# failures, zero errors, zero new or unexpected skips.
#
# Transcript recorded in full: baseline_m3m5/
# PYCHARM_NATIVE_M3_M5_TEST_RUN.log
#
# This resolves KNOWN_LIMITATIONS.md item 29 (now RESOLVED).

## Phase 2 — Unified Evaluation CLI Integration (`score` command)

# New files:
#   tests/test_cli.py   (23 tests - this project's first CLI test file)
# Modified file (additive only):
#   src/openuvs/cli.py  - one new subcommand, `score`, plus the 4 new
#     imports it needs (.video_evaluation.evaluate_video/
#     ReferenceDataError, .random_baseline_engine.SeedRegistryReader/
#     RandomBaselineError, .human_reference_aggregation.
#     eval_metric_for_dataset/HumanReferenceError,
#     .metric_engine.MetricInputError). The 4 pre-existing subcommands
#     (register-dataset, validate-dataset, audit, import) and their own
#     logic are byte-for-byte unchanged.
#
# Mandatory read-only audit performed first, per the authorizing
# brief's explicit gate ("Start with the read-only audit. Do not
# modify any file until the audit and proposed implementation plan are
# presented."). Findings, presented to and approved by Nikhil before
# any file was touched:
#   - cli.py is stdlib argparse; `python -m openuvs` does not work (no
#     __main__.py); only `python -m openuvs.cli` or the installed
#     `openuvs` console script invoke main(). No evaluation/scoring
#     command existed - confirmed both by cli.py's own docstring and by
#     KNOWN_LIMITATIONS.md items 19/25 and ARCHITECTURE.md.
#   - No tests/test_cli.py existed at all before this deliverable.
#   - design/cli/README.md's own `openuvs score --run-id <id> ...`
#     sketch assumes a persisted run/prediction registry that does not
#     exist anywhere in this project (KNOWN_LIMITATIONS.md item 13) -
#     building one was out of scope, so `score` takes direct file-path
#     flags instead, matching `import`'s own established convention.
#   - The "frozen evaluation protocol" `score` needs resolves to two
#     independent, already-implemented pieces, not one loadable file:
#     eval_metric_for_dataset() (human_reference_aggregation.py) and
#     SeedRegistryReader (random_baseline_engine.py).
#   - audit.py's audit() operates on a whole-run ProvenanceRecord with
#     fields a single evaluate_video() call cannot supply without
#     inventing values - `score` was deliberately not wired to it; this
#     scope boundary was presented to and confirmed by Nikhil before
#     implementation.
#
# Decisions made (per Nikhil's "go for the implementation" instruction,
# using the defaults proposed in the audit):
#   1. Command name: `score` (matches design/cli/README.md's own
#      proposed name).
#   2. Seed input: both --algorithm1-seed INT and --seed-registry PATH,
#      mutually exclusive, exactly one required.
#   3. No audit.py wiring (see above).
#
# Bridge-side verification (shadow package, built from the real
# sibling src/openuvs/*.py files copied in read-only, plus the new
# cli.py substituted in - h5py unavailable on the bridge, so every
# test mocks cli.evaluate_video directly instead of exercising a real
# HDF5 file):
#   python3 -m unittest tests.test_cli -v
#   -> Ran 23 tests in 0.022s, OK (23/23)
#   python3 -m unittest discover -s tests -t .
#   -> Ran 233 tests ... FAILED (errors=7, skipped=1)
#   All 7 errors are IndexErrors in setUpClass from
#   Path(__file__).resolve().parents[4] in 5 PRE-EXISTING
#   TestRealDataCompatibility/TestReferenceEquivalence classes, caused
#   by this scratch shadow package's shallower directory nesting than
#   the real tracked project - not a code defect, and not touched by
#   this deliverable. Diagnosed and disclosed, not silently ignored.
#
# Native verification (independently obtained): Nikhil ran the exact
# commands provided (after I corrected my own path-depth mistake in
# the verification-commands document - the original relative paths
# from open_uvs_mvp up to the Stage 8D oracle JSON and the HDF5 file
# were off by one directory level each; corrected and confirmed
# against the real tree before giving Nikhil the fix) and pasted the
# full transcript:
#   python3 -m unittest tests.test_cli -v
#   -> Ran 23 tests in 0.060s, OK (run twice, identical)
#   python3 -m unittest discover -s tests -t . -v
#   -> Ran 297 tests in 3.594s, OK (skipped=1)
#   297 = 274 (the prior native Phase 2 video-evaluation baseline) + 23
#   new. The 7 shadow-only errors above did NOT recur. The 1 skip is
#   the same pre-existing, disclosed Stage 2 oracle skip (item 10),
#   unchanged. test_matches_stage8d_oracle_video_22 (the real-HDF5
#   oracle equivalence test in test_video_evaluation.py) also shows
#   "... ok" in this same run.
#
#   A real end-to-end evaluation was then run via the CLI itself
#   against the real SumMe video_22 HDF5 file and its real DSNet
#   prediction file:
#     openuvs score --h5 ... --prediction ... --method-schema DSNet
#       --video-id video_22 --dataset SumMe --partition-family DSNet
#       --split-index 0 --algorithm1-seed 31270001
#   -> S=0.4734111543450064 F=0.37419848440343983 H=0.46247478248467633
#      eval_metric=max (auto-derived, no override given)
#      h5_file_sha256=db3816d2504f322c1107fd5e4d8d612380b1f3ca9cb1e5ce06a113f6515ab278
#      prediction_file_sha256=99689a54e031a2b38dae339fa5743b7e73e4dbd26240d9926ce5e69eec08188a
#   S/F/H match the already-confirmed Stage 8D oracle for video_22 to
#   full double-precision digits; the HDF5 hash matches the
#   previously-confirmed hash exactly. The prediction-file hash was
#   computed and recorded; the historical oracle never contained a
#   prediction hash to compare it against (not a gap - it was never
#   claimed to).
#
#   All 4 pre-existing CLI commands were separately smoke-exercised and
#   confirmed still dispatching and behaving correctly:
#   register-dataset printed "Registered smoke v1: 1 files,
#   status=REGISTERED"; validate-dataset printed a VALIDATED report;
#   audit executed successfully and printed its normal 5-dimension
#   report (metadata_completeness=FAIL because this smoke invocation
#   intentionally supplied only --run-id and no other protocol fields;
#   the two execution-scope dimensions remained INDETERMINATE by
#   design, as always - this is NOT described as a successful audit
#   validation, only as confirmation the command still runs correctly);
#   import failed cleanly on a deliberately-invalid smoke input
#   ("Prediction import failed: Mismatched video identifier: ...",
#   exit 1, not a crash - the expected failure path was what was being
#   checked, not a success claim).
#
# README.md: "Phase 2 addition: Unified Evaluation CLI Integration"
# section added (also documents video_evaluation.py, which had never
# been named in README.md before this - a genuine pre-existing gap,
# closed here); "Command-line interface"/"Current limitations"
# sections updated additively. ARCHITECTURE.md: "Phase 2 addendum"
# added. TEST_PLAN.md: "Phase 2 — Unified Evaluation CLI Integration"
# section added with the full 23-test table and native verification
# transcript. KNOWN_LIMITATIONS.md: item 32 added (no --run-id
# workflow; no audit() wiring; Item 10 explicitly reconfirmed OPEN,
# unchanged, not touched). design/cli/README.md: one additive
# implementation note added distinguishing the implemented `score`
# interface from the document's own aspirational `--run-id` sketch,
# which is left unmodified above it.
#
# Not modified: src/ code other than cli.py's additive change above;
# any test file other than the new tests/test_cli.py; scientific
# formulas or metric calculations anywhere; prediction_import.py;
# video_evaluation.py; outputs/training; any Stage 8A-8F historical
# evidence; any preregistration or frozen protocol decision;
# KNOWN_LIMITATIONS.md item 10's own existing text (only a new,
# separate item was added). No package was installed or upgraded. No
# new module, command, or numbered phase was introduced beyond the one
# additive `score` subcommand this section documents.
#
# Phase 2 (overall) is not declared complete by this documentation
# pass - this entry covers only syncing documentation to the already
# implemented and already natively-verified CLI integration work.
