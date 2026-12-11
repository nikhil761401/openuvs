# OpenUVS Protocol Coverage Matrix

## Disclosure before anything else

No standalone "UVS Protocol Field Codebook" document exists anywhere
in this project. A prior-stage audit
(`outputs/stage8g_resolution/PREREGISTRATION_RECOVERY_REGISTER.csv`,
source row S5) already searched exhaustively and found none — the
project's actual "codebook" in the literature-review sense is an
unrelated eight-dimension reporting-completeness codebook (REP/PART/
NR/NA/UNK) used to code 119 reviewed papers, not a protocol-field spec
for OpenUVS itself. This matrix is therefore built from this project's
own MVP-register coverage documentation instead:
`outputs/stage8g_resolution/OPENUVS_MODULE_STATUS_REGISTER.csv` (the
authoritative module-status table), `OPENUVS_MVP_REQUIREMENT_FREEZE.md`
(the authoritative per-module requirement/classification document),
`outputs/stage8g_resolution/open_uvs_mvp/design/api/README.md`
(signature-only specs), `OPENUVS_COMPATIBILITY_RULES.md`,
`OPENUVS_PROTOCOL_FINGERPRINT_SCHEMA.json`, `OPENUVS_DATA_MODEL.md`,
and `OPENUVS_MVP_ACCEPTANCE_TESTS.md`. This substitution is disclosed
here, in `README.md`, and in `KNOWN_LIMITATIONS.md` item 26 — it is
not a silent reinterpretation of the user's request.

## Three numbering schemes, reconciled

| Scheme | Source | Scope |
|---|---|---|
| IEEE-manuscript blueprint M1-M8 | `outputs/stage8f_manuscript/05_openuvs_blueprint/OPENUVS_MODULE_SPECIFICATION.md` | 8-module design for the manuscript |
| MVP-register 1-7 | `OPENUVS_MODULE_STATUS_REGISTER.csv` | 7-module MVP implementation scope — the matrix below |
| Stage-N implementation numbering | `src/openuvs/` code comments | Unrelated internal stage history |

The table below uses MVP-register numbering throughout, since that is
the scheme the user's "Protocol Configuration (M3)" and "Sensitivity
Analysis" requests refer to (confirmed by finding
`bootstrap_por_uncertainty`/`aggregation_sensitivity_sweep` only inside
`design/api/README.md`'s own Module 5 section, which is MVP-register
numbered).

## Coverage matrix

| MVP # | Module name | Blueprint cross-ref | Required capability | Status before this stage | Status after this stage | Implementation | Verification evidence |
|---|---|---|---|---|---|---|---|
| 1 | Dataset registry | M1 | Register datasets, split definitions, per-split provenance hash | PARTIAL — core computation existed, not packaged | **UNCHANGED this stage** (out of this stage's requested scope) | `src/openuvs/registry.py` (pre-existing) | Pre-existing: `tests/test_dataset_registry.py` (13 tests), `tests/test_registry_persistence.py` (27 tests) |
| 2 | Prediction import | M2 | Normalize raw per-video method output (frame/segment scores) to a common representation | PARTIAL — mature for DSNet/CA-SUM/VASNet-XAI-SUM h5 schema only | **UNCHANGED this stage** (out of scope) | `src/openuvs/prediction_import.py` (pre-existing) | Pre-existing: `tests/test_prediction_import.py` (17 tests, 1 disclosed skip — item 10) |
| **3** | **Protocol configuration** | M1+M6 fingerprint concept (new classifier) | Record a run's full protocol fingerprint; classify two fingerprints' compatibility into 4 levels; never imply matching fingerprints = scientific equivalence | **PARTIAL — schema existed (`ProtocolFingerprint`), classifier did not exist (zero code, zero tests)** | **IMPLEMENTED this stage** | `src/openuvs/protocol_configuration.py` (new): `build_fingerprint()`, `classify_compatibility()`; `models.py` additively extended (2 new optional fields) | 20 new tests, all passing, independently confirmed on Nikhil's own machine (230 tests, 229 passed, 1 pre-existing disclosed skip, `OK (skipped=1)`; see `baseline_m3m5/PYCHARM_NATIVE_M3_M5_TEST_RUN.log`); all 4 real acceptance-test cases (Level 1-4) verified against real `SPLIT_PROVENANCE_REGISTER.csv`/`SEED_REGISTRY.csv` data. |
| 4 | Metric engine | M4 | Compute F1/PoR/PoH from normalized predictions, random baseline, human reference | MOST MATURE — implementation + tests existed | **UNCHANGED this stage** (already complete, implemented in a prior window) | `src/openuvs/metric_engine.py` (pre-existing) | Pre-existing: `tests/test_metric_engine.py` (58 tests) |
| **5** | **Sensitivity analysis** | M6+M7 | Vary one protocol dimension (aggregation convention; random-baseline seed) and report score shift; nested-bootstrap PoR uncertainty; must NOT expand to a split-selection sweep | **PARTIAL — two dimensions proven ad hoc (Stage 8E scripts), no general reusable interface (zero code as an importable module)** | **IMPLEMENTED this stage** | `src/openuvs/sensitivity_analysis.py` (new): `bootstrap_por_uncertainty()`, `aggregation_sensitivity_sweep()` | 17 new tests, all passing, independently confirmed on Nikhil's own machine (same 230-test native run; see `baseline_m3m5/PYCHARM_NATIVE_M3_M5_TEST_RUN.log`). 2 genuine real-data reproductions: bootstrap exact match to `DSNET_POR_UNCERTAINTY.csv`'s full printed digits; H-side 20/20 exact match to `EXPERIMENT2_PER_SPLIT_RESULTS.csv`. **S-side of the 30-row table explicitly NOT reproduced (disclosed boundary, item 27).** |
| 6 | Reproducibility auditor | M3+M8 | Verify matching provenance hashes (dataset split, checkpoint, software environment) across two runs | PARTIAL — component pieces existed, no integration | **UNCHANGED this stage** (already complete, implemented in Stage 1) | `src/openuvs/audit.py` (pre-existing) | Pre-existing: `tests/test_reproducibility_auditor.py` (15 tests) |
| 7 | Report generator | Not in blueprint's 8-module list | Produce a human-readable report from a run's metrics, fingerprint, and audit result | LEAST MATURE — zero existing implementation | **NOT IMPLEMENTED — correctly out of scope.** Not requested by the user this stage; implementing it would have meant "introducing arbitrary modules or expanding beyond the existing research scope," which the user's execution constraints explicitly forbid. | None | None |

## What "implemented" means here, precisely

For Modules 3 and 5, "implemented" means: the code exists, compiles,
and all of its own new tests pass. All implementation and test-writing
was done in Claude's own cloud sandbox (never executed on Nikhil's
machine during development, per this stage's execution constraint),
using real project data staged read-only from the device. The 37 new
tests were subsequently run natively by Nikhil on his own machine and
confirmed passing — `230 tests, 229 passed, 1 skipped, OK
(skipped=1)` — after an import-path bug the native run itself caught
was fixed (`KNOWN_LIMITATIONS.md` item 31). See `baseline_m3m5/
PYCHARM_NATIVE_M3_M5_TEST_RUN.log` for the full transcript.

## Binding constraints honored (not gaps)

- Module 3: "Do not treat matching fingerprints as proof of scientific
  equivalence" — every `CompatibilityVerdict` returned by
  `classify_compatibility()`, at all 4 levels, carries a fixed,
  non-optional `scope_disclaimer` field stating this.
- Module 5: "Must not expand to a split-selection sweep" —
  `aggregation_sensitivity_sweep()`'s signature has no
  split-index-list parameter; confirmed by
  `test_no_split_selection_dimension_is_exposed`
  (`inspect.signature`-based, not a docstring-only claim).

## Protected artifacts

Nothing under `outputs/stage8a_*` through `outputs/stage8f_*`, and no
historical CSV/JSON/manifest cited above, was modified by this stage.
All historical data was read-only staged into Claude's own sandbox for
reproduction purposes; the binding "port, not import" rule (no file
under `src/openuvs/` imports from, or holds a runtime dependency on,
any file under `outputs/stage8a_*`-`outputs/stage8f_*`) was followed
for both new modules, exactly as it was for every prior module in this
project.
