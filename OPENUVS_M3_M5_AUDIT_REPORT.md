# OpenUVS Modules 3 & 5 — Implementation and Audit Report

Scope of this report: the user's explicit instruction to (1) build a
protocol coverage matrix and implement missing mandatory capabilities
— Protocol Configuration (MVP-register Module 3) and Sensitivity
Analysis (`bootstrap_por_uncertainty()`, `aggregation_sensitivity_
sweep()`, MVP-register Module 5); (2) independently reproduce
historical results wherever real data is available, under predefined
tolerances, investigating the Stage 2 normalized-score oracle gap and
never reconstructing missing raw arrays from aggregates; (3) implement
comprehensive tests distinguishing implementation correctness from
scientific validation; (4) preserve all protected Stage 8A-8F
artifacts unchanged and keep new work isolated; (5) update
documentation/limitations/tests/manifests with exact evidence-based
statuses, claiming neither complete protocol coverage nor historical
reproduction where evidence is unavailable.

## 1. Protocol coverage matrix

See `OPENUVS_PROTOCOL_COVERAGE_MATRIX.md` (new document, this stage).
Summary: of the 7 MVP-register modules, Modules 1/2/4/6 were already
implemented before this stage (prior windows); Module 7 is correctly
out of scope (not requested, zero existing credit, implementing it
would exceed the authorized research scope); **Modules 3 and 5 — the
two the user explicitly named — are now implemented**, closing the
only two modules that had zero prior code.

No standalone "UVS Protocol Field Codebook" document exists in this
project (reconfirmed, not newly discovered — a prior-stage audit
already established this). The coverage matrix is built from the
MVP-register documentation in its place; this substitution is
disclosed in the matrix document itself, not silently performed.

## 2. Implemented changes

### `src/openuvs/protocol_configuration.py` (new, MVP-register Module 3)

- `build_fingerprint(run_metadata: dict) -> ProtocolFingerprint` —
  maps known `ProtocolFingerprint` field names from an input dict;
  missing keys become `None` (never guessed); unknown input keys are
  silently ignored.
- `classify_compatibility(fp_a, fp_b) -> CompatibilityVerdict` —
  reproduces the project's own frozen 4-level compatibility scheme
  (`OPENUVS_COMPATIBILITY_RULES.md` / `OPENUVS_MVP_REQUIREMENT_
  FREEZE.md`, two label vocabularies for the same 4 levels, both
  carried in the result): missing required fields on either side ->
  Level 4; random-baseline algorithm or budget-rule mismatch -> Level
  4; differing split-set hash with dataset/metric-set/aggregation-
  convention all matching -> Level 3, otherwise Level 4; matching
  split-set hash with every field matching -> Level 1; matching
  split-set hash with only aggregation-convention and/or random-
  baseline-seed differing -> Level 2 (with a caveat citing the real
  +45.5% DSNet/SumMe aggregation-sensitivity finding when convention is
  the differing field); any other combination -> Level 4.
- Every returned `CompatibilityVerdict`, at all 4 levels, carries a
  fixed `scope_disclaimer` stating that a compatibility classification
  is not a claim of scientific equivalence (the binding constraint for
  this module).
- `models.py` extended additively: two new optional
  `ProtocolFingerprint` fields (`random_baseline_algorithm`,
  `random_baseline_budget_rule`, both default `None`); three new
  dataclasses (`CompatibilityVerdict`, `UncertaintyEstimate`,
  `AggregationSweepResult`). No existing field, method, or class was
  removed or changed in a way that breaks an existing caller.

### `src/openuvs/sensitivity_analysis.py` (new, MVP-register Module 5)

- `bootstrap_por_uncertainty(split_S, split_trial_f1s, n_resamples=
  10000, seed=None, ci=0.95) -> UncertaintyEstimate` — a verbatim port
  of `outputs/stage8b_por_poh/bootstrap.py`'s `nested_bootstrap_por()`.
- `aggregation_sensitivity_sweep(*, video_id, method, dataset,
  partition_family, split_index, pred_summary, reference_summaries, F,
  conventions=("avg","max"), **extra_record_fields) -> list[
  AggregationSweepResult]` — for each requested convention, recomputes
  both S (`aggregate_reference_f1`) and H
  (`compute_human_reference_upper_bound`), holds F fixed, and calls the
  existing `compute_video_metric()` to get PoR/PoH.
- No split-selection sweep is exposed — confirmed by
  `inspect.signature` in a dedicated test, not just a docstring claim
  (the binding restriction for this module).
- Disclosed signature deviation from `design/api/README.md`'s own
  proposed (but non-implementable) Module 5 signatures — documented in
  the module's own docstring and in `ARCHITECTURE.md`, following the
  same precedent as Module 4's own earlier disclosed naming
  correction. `design/api/README.md` itself is left unmodified, per
  its own stated nature as a historical, signatures-only record.

## 3. Test results (exact, as executed)

All new code was written and executed in Claude's own cloud sandbox
container — never on Nikhil's machine, per the explicit execution
constraint for this stage. Real historical data needed for genuine
reproduction was staged read-only from the device into that sandbox
(a copy operation, not execution on the user's machine), and all
computation ran locally in the sandbox.

- `tests/test_protocol_configuration.py`: **20 tests, 20 passed, 0
  skipped, 0 failed.**
- `tests/test_sensitivity_analysis.py`: **17 tests, 17 passed, 0
  skipped, 0 failed.**
- Full-suite regression in a scaffolded copy of the repository
  (Stage 1/1.1/2, Module 4, the blueprint M5/M6 addendum, plus these 37
  new tests): `python3 -m unittest discover -s tests -t . -v` ->
  **`Ran 216 tests ... OK (skipped=6)`**. The 37 new tests had zero
  skips among them. The 6 skips are from OTHER, pre-existing test
  files' real-data fixtures that this minimal scaffold did not carry
  (not an h5py-availability issue — h5py 3.16.0 is present in this
  sandbox; see `KNOWN_LIMITATIONS.md` item 29 for the exact file list).

**UPDATE — independently confirmed on Nikhil's own machine.** The
first native run surfaced a real bug: the two new test files imported
the new modules as `from openuvs.X import ...` instead of this
project's own established `from src.openuvs.X import ...` convention
(masked in Claude's own sandbox run because `PYTHONPATH=src` was set
there). Native run #1 (pre-fix): `Ran 195 tests in 2.977s / FAILED
(errors=2, skipped=1)` — both new test modules failed to import. The
import lines were corrected (5 lines total, `KNOWN_LIMITATIONS.md`
item 31). Native run #2 (post-fix), pasted in full by Nikhil:

```
python3 -m unittest discover -s tests -t . -v
-> Ran 230 tests in 3.329s
   OK (skipped=1)
```

230 = 193 (the prior native Stage 1/1.1/2/Module 4/blueprint-M5/M6
baseline) + 37 (the new Module 3/5 tests). All 37 ran and PASSED,
including both files' `TestRealDataCompatibility` classes and all 4
real-data `classify_compatibility()` acceptance-test cases. The 1 skip
is the same pre-existing, disclosed Stage 2 oracle skip. Zero
failures, zero errors, zero new or unexpected skips. Full transcript:
`baseline_m3m5/PYCHARM_NATIVE_M3_M5_TEST_RUN.log`. This resolves
`KNOWN_LIMITATIONS.md` item 29.

## 4. Historical reproduction performed and compared

| Target | Method | Result |
|---|---|---|
| `DSNET_POR_UNCERTAINTY.csv` (SumMe, TVSum rows) | `bootstrap_por_uncertainty()` against real per-video trial-level JSON caches + real `SEED_REGISTRY.csv` seed lookup | **Exact match** to the full double-precision digits printed in the CSV, for both datasets |
| `EXPERIMENT2_PER_SPLIT_RESULTS.csv`, H column (both conventions) | `compute_human_reference_upper_bound()` (pre-existing, already-validated) called for every real test video, every split, both datasets, both conventions | **20/20 exact matches** (2 datasets x 5 splits x 2 conventions), 1e-9 tolerance |
| `EXPERIMENT2_AGGREGATION_SENSITIVITY.csv`, S column (30-row table) | — | **NOT reproduced.** Constructing a real `pred_summary` from raw prediction scores requires composing Module 2's normalization with Module 6's knapsack selection — beyond `aggregation_sensitivity_sweep()`'s documented input boundary. Disclosed, not silently omitted (item 27). |
| `OPENUVS_MVP_ACCEPTANCE_TESTS.md` tests 8 and 9 | `classify_compatibility()` against real fingerprints built from `SPLIT_PROVENANCE_REGISTER.csv` split hashes and `SEED_REGISTRY.csv` seeds | **All 4 real test cases (Levels 1-4) classified exactly as specified** |

## 5. Stage 2 normalized-score oracle gap — investigated, still open

Per the explicit instruction to investigate this gap and never
reconstruct missing raw arrays from aggregates: an exhaustive search of
`outputs/stage8d_experiment1/` (`find . -iname "*frame_score*" -o
-iname "*seg_score*"`) returned zero results. Only raw method-output
`predictions/` directories and final aggregate `metrics/*.json` files
exist; no intermediate normalized frame/segment-score artifact was
ever saved. **This gap remains fully open, unchanged from its prior
disclosure (`KNOWN_LIMITATIONS.md` item 10).** No new oracle was
fabricated.

## 6. Documentation and manifest updates

- `ARCHITECTURE.md`: new "Modules 3 & 5 addendum" section (dependency
  graphs, naming disambiguation, port-not-import rationale).
- `KNOWN_LIMITATIONS.md`: 6 new items (26-31) under a new "Modules 3 &
  5" section — the missing codebook, the disclosed S-side reproduction
  gap, the reconfirmed-open Stage 2 oracle gap, the test-confirmation
  status (sandbox-only, then updated to native-RESOLVED), the
  additive-only `ProtocolFingerprint` extension, and the import-path
  bug the native run caught and its fix.
- `TEST_PLAN.md`: new "Modules 3 & 5 addition" section with full
  category breakdowns for both new test files, the sandbox regression
  accounting (216 tests, 37 new with zero skips, 6 pre-existing
  unrelated skips explained), and the native-confirmed result (230
  tests, `OK (skipped=1)`).
- `README.md`: new "Modules 3/5 addition" section; the previous
  "closes the OpenUVS MVP implementation scope" claim was corrected to
  clarify it referred only to the blueprint numbering, not the
  MVP-register numbering (which still had Modules 3 and 5 open at the
  time that claim was written).
- `IMPLEMENTATION_CHANGELOG.md`: new dated entry recording the user's
  instruction, the new/modified files, the reproductions performed,
  and the exact test counts.
- `IMPLEMENTATION_MANIFEST.json`: resynced — file_count 69, SHA-256
  recomputed for every new/modified file plus a two-pass self-hash of
  the manifest itself. Every untouched file's prior hash was carried
  forward unchanged, not recomputed from a copy absent from this
  sandbox.
- `OPENUVS_PROTOCOL_COVERAGE_MATRIX.md`: new document (Section 1
  above).

## 7. Protected artifacts — unchanged

No file under `outputs/stage8a_*` through `outputs/stage8f_*`, and no
historical CSV/JSON manifest cited in this report, was modified. All
such data was read-only staged into Claude's own sandbox for
reproduction; nothing was written back to any of those paths. The
"port, not import" rule was followed for both new modules, exactly as
for every prior module in this project — confirmed by direct
inspection of each new file's own import statements (stdlib + the
project's own already-existing sibling modules only).

## 8. What this report does NOT claim

- **Now resolved, no longer a caveat:** native test execution on
  Nikhil's own machine. All 37 Module 3/5 tests were independently run
  and passed there — 230 tests, 229 passed, 1 pre-existing disclosed
  skip, `OK (skipped=1)` (`KNOWN_LIMITATIONS.md` item 29, resolved;
  `baseline_m3m5/PYCHARM_NATIVE_M3_M5_TEST_RUN.log`). Combined with
  Modules 1/2/4/6 (confirmed natively in a prior window) and Module 7
  (correctly not implemented), every MVP-register module that exists
  in this project now has native test confirmation.
- Does not claim the Stage 2 oracle gap (item 10) is resolved — it is
  reconfirmed open.
- Does not claim the S-side of the 30-row Experiment 2 table was
  reproduced — only the H-side was.
- Does not claim a standalone "UVS Protocol Field Codebook" document
  was found — none exists; the MVP-register documentation was used in
  its place, disclosed as such throughout.
- Does not claim the import-path bug (item 31) reflects a defect in
  either new SOURCE module's own logic — it was confined to 5 import
  lines across the two new test files; `protocol_configuration.py` and
  `sensitivity_analysis.py` themselves were never affected.

## 9. Manual verification commands for Nikhil

Already run and confirmed (see Section 3 and `baseline_m3m5/
PYCHARM_NATIVE_M3_M5_TEST_RUN.log`). For any future re-verification:

```
# Run the new modules' own test files directly:
cd "outputs/stage8g_resolution/open_uvs_mvp"
python3 -m unittest tests.test_protocol_configuration -v
python3 -m unittest tests.test_sensitivity_analysis -v

# Run the full regression suite:
python3 -m unittest discover -s tests -t . -v
```

No `PYTHONPATH` is needed — both new test files import via this
project's own `src.openuvs.*` convention, matching every other test
file.
