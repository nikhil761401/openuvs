# Known Limitations

> **Current-state summary (v1.0.0, 2026-12-15).** This document is a
> running log, added to at every development stage since Stage 1; most
> items below are historical and have since been resolved by a later
> stage (each resolution is noted inline where it occurred). For the
> headline, currently-open limitations, see the root `README.md`'s
> "Known limitations" section. The most significant still-open items are:
> public licensing of third-party-derived logic (`THIRD_PARTY_NOTICES.md`),
> dataset redistribution rights (not yet independently verified), and the
> historical Stage 8D normalized-score oracle gap (Item 10 below, still
> open). The rest of this document is kept in full for historical
> accuracy — read the inline resolution notes, not just an item's
> original heading, to know whether it's still open.

# Known Limitations — Stage 1

Distinguishing, as required: directly implemented functionality,
functionality verified by tests, functionality not yet implemented,
proposed future functionality, and known limitations.

## Directly implemented and test-verified

- Dataset Registry: registration, manifest building from a directory,
  validation (missing/mismatch/unexpected-file detection), status
  tracking, deterministic JSON serialization, human-readable reports.
- Reproducibility Auditor: 5-dimension audit with dimensions 1-3
  computed from real logic and dimensions 4-5 permanently fixed to
  INDETERMINATE by design.
- A minimal CLI wiring both modules together (`register-dataset`,
  `validate-dataset`, `audit` subcommands), smoke-tested end-to-end
  this stage (see `IMPLEMENTATION_CHANGELOG.md`).

## Not yet implemented (explicitly out of Stage 1's authorized scope)

- Modules 2, 3, 4, 5, 7 (Prediction import, Protocol-compatibility
  classifier, Metric engine, Sensitivity analysis, Report generator) —
  design-only, unchanged from Stage 8G Part H.
- ~~Registry/audit **persistence**~~ — **RESOLVED in Stage 1.1.**
  (Original Stage 1 text, left intact for the historical record: "this
  stage's `DatasetRegistry` is in-memory only within one Python
  process; the CLI writes individual manifest/report JSON files but
  does not maintain a cross-invocation registry database... a
  persistence layer is natural, low-risk future work.") Stage 1.1
  implemented exactly this: `DatasetRegistry.save()`/`.load()`/
  `.export_snapshot()` plus a `--store PATH` CLI flag. See
  `DATASET_REGISTRY_SPEC.md`'s "Stage 1.1 addition" section and
  `STAGE1_1_FINAL_REPORT.md` for the full design and verification.
  Audit-report persistence (a standing store of past `AuditReport`s)
  remains unaddressed — Stage 1.1's authorization was scoped to
  Dataset Registry persistence only, not audit-history persistence;
  that remains future work.
- `EnvironmentFingerprint` beyond `python_version` + `platform` — no
  installed-package enumeration, no hardware/CPU identification. This
  is disclosed in `models.py`'s own docstring as a deliberately minimal
  implementation, consistent with the Stage 8G requirement freeze's
  note that this sub-component was "NOT YET DESIGNED in detail."

## Proposed future functionality (not started)

- ~~A persistent, file-backed registry store (e.g. one JSON file per
  dataset under a `.openuvs/` directory), so `register` and `validate`
  calls made in separate CLI invocations share state without the
  caller manually passing manifest files around.~~ **IMPLEMENTED in
  Stage 1.1** — see the "RESOLVED in Stage 1.1" note above and
  `STAGE1_1_FINAL_REPORT.md`.
- An integration test that runs the Dataset Registry against the
  Reproducibility Auditor via the CLI end-to-end with a single shared,
  persisted registry (currently only exercised via the Python API in
  the same process - the CLI smoke test performed this stage used
  file-based manifest hand-off for the registry and a fresh,
  unregistered audit call for the auditor, not a connected two-step
  flow; see `IMPLEMENTATION_CHANGELOG.md`).

## Known limitations

1. **~~Interpreter identity not independently confirmed~~ — RESOLVED.**
   This session's `device_bash` shell exposes Python 3.10.12 at
   `/usr/bin/python3`, which could not be independently confirmed
   identical to Nikhil's actual PyCharm-configured interpreter.
   **Resolution:** Nikhil independently re-ran
   `python3 -m unittest discover -s tests -t . -v` on his own machine
   (native macOS, PyCharm-configured interpreter) and confirmed
   **28/28 tests pass, 0 failures, 0 errors** — an identical result to
   this session's own run. See
   `baseline/PYCHARM_INDEPENDENT_TEST_RUN.log` for the full terminal
   output. This limitation no longer applies; the standard-library-only
   design is now verified, not merely assumed, to behave identically
   on Nikhil's actual configured interpreter.
2. **No independent reviewer.** All code and all tests in this stage
   were written by the same process in the same session. No second,
   independent agent or human reviewed the implementation before this
   report. This is disclosed, not hidden, and is the reason "public
   release readiness" and "independent validation" are explicitly NOT
   claimed anywhere in this stage's documentation.
3. **Registry has no file-backed persistence** (see above) — a
   practical limitation for real multi-invocation CLI use, not a
   correctness defect in the two modules' core logic.
4. **`protocol_consistency` checks are a fixed, small rule set** (4
   checks) chosen to match exactly what this stage's test categories
   and the frozen `ProtocolFingerprint` fields support — it is not an
   exhaustive protocol-validity checker and was never designed to be
   one; expanding it is future work requiring its own test plan.
5. **The richer `ProtocolFingerprint` design** in
   `Phase 1 (Core Toolkit and Packaging)/design/data_model/README.md` (which includes a `split_index`
   field, an `UncertaintyEstimate`, a `ProvenanceRecord` with
   `dataset_split_hash`/`checkpoint_hash` separate fields, and a
   `CompatibilityVerdict` type) is NOT what Stage 1 implements. Stage
   1's `models.ProtocolFingerprint`/`ProvenanceRecord` are a smaller,
   stage-1-scoped representation built to satisfy this stage's two
   modules only. Reconciling the two schemas (or replacing Stage 1's
   with the fuller design-phase one) is explicitly future work for
   whichever stage implements Modules 2-5 and 7, which will need the
   richer fields.

## Stage 1.1 additions (new limitations introduced by this stage's own work)

6. **Atomic replacement is not durability.** `DatasetRegistry.save()`
   writes to a temp file in the same directory, flushes, calls
   `os.fsync()`, then calls `os.replace()` to atomically swap it into
   place. This guarantees the target path, after `save()` returns,
   either holds the complete new content or is unchanged from before
   the call — it does **not** guarantee the write survives an actual
   power loss or filesystem-level hardware failure occurring mid-write
   (e.g. between the `fsync()` and the `os.replace()`, or a failure of
   the underlying storage device itself). This distinction is stated
   explicitly here, per the Stage 1.1 brief's own instruction not to
   overclaim durability guarantees beyond what the implementation
   actually provides.
7. **No concurrent-writer protection.** `store.py` does not implement
   file locking. Two processes calling `.save()` on the same path at
   the same time could race (the last `os.replace()` to complete
   wins); this is not tested or guarded against, since Stage 1.1's
   authorized scope is single-process, sequential CLI/API use, matching
   how Stage 1's own registry was used. Multi-process concurrent
   access is out of scope and undocumented as supported.
8. **No migration path for a future schema version.** `store.py`
   defines `SCHEMA_VERSION = 1` and rejects any other value outright
   (`RegistryStoreError`), rather than attempting an upgrade. This is
   intentional for Stage 1.1 (there is only one schema version in
   existence), but means a future schema change will need its own,
   separately authorized migration logic — none exists yet.
9. **Audit-report history is still not persisted** (see the "RESOLVED
   in Stage 1.1" note above) — only Dataset Registry state persists.
   A `ProvenanceRecord`/`AuditReport` produced by one CLI `audit` call
   is still not stored anywhere for later retrieval; each `audit`
   invocation's report exists only as console output and/or the
   optional `--report-out` file for that single invocation.

## Housekeeping note (not a scientific or integrity limitation)

Running the test suite and CLI created standard Python bytecode cache
directories (`src/openuvs/__pycache__/`, `tests/__pycache__/`). An
attempt to delete them was refused by this connected folder's
permission settings ("Operation not permitted") — deleting files here
requires a separate, explicit grant this stage did not request, since
these files are harmless build artifacts, not a correctness or
integrity concern. They are excluded from `IMPLEMENTATION_MANIFEST.json`
and from `../SHA256_MANIFEST.txt` (both regenerated to skip any path
containing `__pycache__`). Nikhil can delete them locally at any time
(`find . -name "__pycache__" -type d -exec rm -rf {} +` from
`open_uvs_mvp/`) or simply leave them — Python regenerates them
automatically and git (if this directory is ever added to version
control) would normally `.gitignore` them.

## Stage 2 (Module 2: Prediction Import) limitations

10. **Real Stage 8D acceptance-oracle test BLOCKED (not silently
    worked around).** The Stage 2 brief's §7.3 required comparing
    `import_predictions()`'s output against one real, already-validated
    Stage 8D normalized-scores artifact. Direct inspection of
    `outputs/stage8d_experiment1/` (its `metrics/*.json` files,
    `PREDICTION_OUTPUT_INVENTORY.csv`, and the `real_data_scoring.py`/
    `score_experiment1.py` pipeline itself) found that Stage 8D never
    saved a raw per-video "normalized scores" array (`frame_scores` or
    `seg_scores`) to disk anywhere — only downstream AGGREGATE
    per-video metrics (`S`, `F`, `H`, `PoR`, `PoH`) were persisted, in
    `outputs/stage8d_experiment1/metrics/{method}_{dataset}_
    split{n}_metrics.json`. Reconstructing an indirect oracle from
    those aggregates would require re-implementing exactly the
    F1/knapsack metric-computation logic that this stage's brief
    explicitly excludes (Module 4's territory, not Module 2's). Per
    the brief's own explicit instruction — "If the oracle's structure
    or provenance cannot be established, stop and report the issue. Do
    not substitute a newly calculated result and call it an existing
    oracle" — `tests/test_prediction_import.py`'s
    `test_real_stage8d_oracle_comparison` is left as a documented
    `@unittest.skip`, not implemented with a fabricated comparison.
    This is the single largest reason Stage 2's overall status is
    "IMPLEMENTED WITH LIMITATIONS" rather than "COMPLETE AND VERIFIED"
    (see `STAGE2_FINAL_REPORT.md` section F/K).
11. **RESOLVED — h5py was unavailable in the bridge session that
    developed Stage 2; new Stage 2 tests could not be executed there.**
    `python3 -c "import h5py"` raised `ModuleNotFoundError` in the
    Python 3.10.12 interpreter used for bridge-session development.
    Package installation was out of scope per the Stage 2 brief's
    environment-preservation requirement, so every test in
    `tests/test_prediction_import.py`'s `TestSyntheticSchemas` (3
    tests) and `TestInvalidInputs` (13 tests) classes - 16 new
    non-oracle tests total, out of 17 new Stage 2 tests overall -
    could only be written and `py_compile`-checked there, not
    executed — `setUpModule()` discloses this via an explicit
    `unittest.SkipTest` message rather than a silent or confusing
    result. Because `setUpModule()` raises `SkipTest`, this bridge
    session's `unittest` run collapses all 17 tests in that module
    into one synthetic module-level skip, reporting `Ran 55 tests ...
    OK (skipped=1)` (the other 3 test files only) rather than 72 -
    this is an execution-population difference caused by missing
    `h5py`, not a different set of discovered tests. **Nikhil
    independently ran the full suite on his own machine** (native
    macOS/PyCharm, `h5py` 3.11.0 confirmed installed) and confirmed
    **72 tests, 71 passing, 1 intentional skip** (the real-oracle
    test, item 10 above — an individual, named test skip, not an
    h5py-availability skip): see
    `baseline_stage2/PYCHARM_INDEPENDENT_TEST_RUN.log`. This mirrors
    the Stage 1.1 precedent and resolves this limitation exactly as
    Stage 1.1's own independent-verification gap was resolved.
12. **`video_id` added as an explicit 4th parameter to
    `import_predictions()`.** The Stage 2 brief's §1 describes an
    "equivalent to" 3-argument signature. Since one HDF5 file holds
    many videos as top-level groups keyed by `video_id`, a 3-argument
    signature cannot by itself identify which video's group to read.
    This is a disclosed, documented interpretation (not a silent scope
    change) — see `PREDICTION_IMPORT_SPEC.md`'s dedicated section for
    the full reasoning.
13. **`NormalizedScores` is intentionally NOT persisted anywhere.**
    Per frozen decision #3, it is an independent, in-memory-only
    representation for this stage — `import_predictions()` returns a
    single `NormalizedScores` value per call; nothing is written to
    disk unless the CLI's optional `--output PATH` flag is given (a
    one-shot JSON dump of that single call's result, not a registry or
    index of multiple imports). No "prediction store" analogous to
    Stage 1.1's `DatasetRegistry` store exists, and none was
    authorized for Stage 2.
14. **RESOLVED — real-HDF5 normalization equivalence, independently
    verified.** A separate, dedicated audit (read-only source
    inspection, then a supplied read-only comparison script, then
    execution by Nikhil on his own native macOS/PyCharm environment)
    verified that the Stage 2 port of `upsample_scores()`/
    `frame_scores_to_seg_scores()` is equivalent to the original Stage
    8D functions using REAL prediction files and REAL paired HDF5
    metadata (not synthetic fixtures): 3 real video/method examples (1
    each for DSNet, CA-SUM, VASNet-XAI-SUM) all produced bit-for-bit
    identical `frame_scores`/`seg_scores` arrays, 0.0 max absolute
    difference, no tolerance applied. SHA-256 hashes recorded
    internally by `import_predictions()` were cross-checked against
    independently computed hashes of the same source files and
    matched exactly. See `STAGE2_FINAL_REPORT.md` section L for the
    full results table and scope statement (3 examples tested, not
    exhaustive across every video; normalization-only, not a claim
    about model inference, scientific validity, or metric
    computation). **This is a separate, narrower issue from item 10
    above (the pre-saved Stage 8D metric-oracle gap) and does NOT
    resolve item 10** — item 10 remains fully OPEN: no raw per-video
    `frame_scores`/`seg_scores` artifact exists anywhere in Stage 8D's
    saved outputs for ANY video, and this verification did not
    reconstruct, substitute, or otherwise address that gap. The two
    issues are tracked separately and must not be conflated.

    **SECOND ROUND — additional confirmation (environment/code-path
    equivalence), independently executed by Nikhil.** A dedicated,
    standalone, read-only verification script
    (`verify_stage2_equivalence.py`, project root) was supplied and
    then run natively by Nikhil (own machine; no execution performed
    by the assistant) to directly compare, side by side, OpenUVS
    Module 2's ported `_upsample_scores()`/`_frame_scores_to_seg_scores()`
    against the ORIGINAL Stage 8D `upsample_scores()`/
    `frame_scores_to_seg_scores()` functions (loaded by file path, not
    imported into `src/openuvs/`), on 3 MORE real video/method examples
    — DSNet/`video_1`, CA-SUM/`video_4`, VASNet-XAI-SUM/`video_4`
    (SumMe) — distinct from the 3 examples above. Result: **exact
    equality on both `frame_scores` and `seg_scores` — shape, dtype,
    and `np.array_equal` all matched, 0.0 max absolute difference, for
    all 3 methods** (the full public `import_predictions()` API was
    also checked end-to-end and matched). Native transcript:
    `baseline_stage2/STAGE2_FINAL_EQUIVALENCE_VERIFICATION_NATIVE_RUN.log`.
    Combined with the original 3 examples, this brings the total
    tested to **6 real video/method examples (2 per method, 4 distinct
    videos)** — still not exhaustive across every SumMe/TVSum video,
    but a broader, independently-confirmed basis than before. This
    second round closes the narrower **environment-verification**
    question (whether the currently-installed OpenUVS code and the
    original Stage 8D code, run today in Nikhil's real environment,
    agree exactly) — it does **not** touch, weaken, or close item 10,
    which remains fully OPEN for the reason stated above: no historical
    saved oracle artifact exists to compare a fresh computation
    against, and nothing about re-running the normalization functions
    today creates one.


15. **Module 4 (Metric Engine) scope boundary — blueprint M4 only,
    M5/M6 remain separate, unresolved dependencies.** This
    implementation covers exactly blueprint M4's territory: PoR/PoH
    computation and per-video/split-level result records from
    already-computed upstream S/F/H (see `src/openuvs/
    metric_engine.py`'s module docstring). It does NOT implement, and
    never silently absorbs: human-reference aggregation (blueprint
    M5 — leave-one-out construction, avg/max convention selection) or
    random-baseline generation (blueprint M6 — Algorithm-1 trial
    execution, keyshot/knapsack selection). Both remain this module's
    unimplemented dependencies; it only *consumes* their already-
    computed scalar outputs (H and F respectively). The genuine
    governance gap identified by the prior read-only Module 4 audit —
    that `outputs/stage8g_resolution/OPENUVS_MODULE_STATUS_REGISTER.csv`
    (a protected Stage 8G artifact, not modified by this
    implementation) has no MVP module ID cross-referencing blueprint
    M5 at all — is **not resolved** by this implementation; it remains
    an open question for a future, separately-authorized stage.

    **UPDATE (Modules 5 & 6 implementation):** blueprint M5
    (human-reference aggregation) and blueprint M6 (random-baseline
    generation) are now BOTH implemented, as
    `src/openuvs/human_reference_aggregation.py` and
    `src/openuvs/random_baseline_engine.py` respectively (see
    `ARCHITECTURE.md`'s Modules 5 & 6 addendum and `Phase 1 (Core Toolkit and Packaging)/design/api/
    README.md`'s disambiguation note). The MVP-register cross-
    reference gap itself is resolved NOT by editing the protected CSV,
    but by naming both new files for their blueprint identity only
    (never `module5.py`/`module6.py`, which would have collided with
    this project's own, entirely different, MVP-register Module 5
    [Sensitivity analysis] and Module 6 [Reproducibility auditor,
    already implemented as `audit.py`]) and documenting this
    disambiguation explicitly in both new files' module docstrings,
    in `ARCHITECTURE.md`, and in `Phase 1 (Core Toolkit and Packaging)/design/api/README.md`. Module 4
    still consumes M5/M6's scalar outputs (H and F) through its
    existing, unchanged contract; M5/M6 responsibilities were not
    moved into Module 4 (confirmed by `tests/
    test_integration_m5_m6_m4.py`'s no-circular-import checks).
16. **Module 4's PoR/PoH formulas are PORTED from, not imported from,
    `outputs/stage8b_por_poh/por_poh.py`.** This project's own binding
    architecture rule (`ARCHITECTURE.md`, "What is explicitly NOT in
    this architecture") forbids any file under `src/openuvs/` from
    holding a runtime dependency on `outputs/stage8a_*` through
    `outputs/stage8f_*`. The exact formula and zero-denominator-raises
    convention were ported verbatim (not redefined), the same strategy
    already used and disclosed for Stage 2's normalization functions —
    see `ARCHITECTURE.md`'s Module 4 addendum for the full disclosure.
17. **Module 4's zero-PoR/PoH-denominator handling degrades to an
    explicit `*_error` field, not a raised exception, at BOTH the
    per-video and split levels.** A zero F or H is a scientifically
    legitimate individual F1 value (0 and 1 are both valid F1 scores);
    only the derived ratio is undefined. Rather than aborting an
    entire computation because one video's random baseline or human
    reference happened to score exactly 0, `compute_video_metric()`
    and `aggregate_split()` both catch this one specific, internally-
    raised `MetricInputError` and report `PoR=None`/`PoH=None` plus a
    populated `PoR_error`/`PoH_error` string instead — mirroring
    `outputs/stage8d_experiment1/scripts/score_experiment1.py`'s own
    established try/except-around-`por()`/`poh()` precedent exactly
    (the one real precedent for this situation in this project). Every
    OTHER invalid input (bad identity, out-of-[0,1]-range S/F/H,
    NaN/Inf, malformed provenance) still raises immediately and
    unconditionally — this is the one documented exception, not a
    general softening of the "explicit, never silent" error
    convention.
18. **`aggregate_split()`'s invalid-record policy is reject-the-whole-
    aggregation; there is no partial-exclusion mode.** Per the
    authorizing brief's instruction not to silently discard invalid
    records, this implementation's one documented policy is: any
    genuinely invalid record, or any record belonging to a different
    (dataset, method, partition_family, split_index) population than
    the rest, aborts the ENTIRE aggregation call with an exception
    naming the offending video and reason. There is no mode that
    silently (or even explicitly) excludes just the bad video and
    proceeds with the rest — `included_video_ids` therefore always
    equals the full input population whenever `aggregate_split()`
    returns successfully. This is a narrower contract than
    `score_experiment1.py`'s own upstream `warnings.append(...)`-and-
    skip pattern (which happens before any record ever reaches Module
    4); a future stage could add a documented partial-exclusion mode
    if that is wanted, but none was authorized or built here.
19. **No CLI command was added for Module 4.** `cli.py`'s existing
    docstring already states "There is deliberately NO scoring/metric
    command — Module 4 (Metric Engine) is out of scope for Stage 2."
    That remains true: `cli.py` itself is completely unmodified by
    this implementation. Module 4 has no established, already-
    specified file-based input convention analogous to Module 2's
    (h5 + npz/npy), and the authorizing brief made a CLI subcommand
    conditional ("add only if genuinely useful"); adding one here
    would have meant inventing an unauthorized file format rather than
    reusing an existing one. `VideoMetricRecord`/`aggregate_split()`/
    `compute_video_metric()` remain callable directly as a library.
20. **Historical comparison performed: 30/30 real Stage 8D executions
    reproduce exactly — this does NOT close item 10.** Every one of
    the 30 real `outputs/stage8d_experiment1/metrics/*_metrics.json`
    files' own already-saved per-video S/F/H rows was fed into
    `aggregate_split()`; the resulting split-level S/F/H/PoR/PoH
    matched each file's own saved split-level values to within ~1e-14
    (floating-point noise) in all 30 cases. This confirms Module 4's
    aggregation arithmetic reproduces the historical convention
    exactly, given the SAME already-saved scalars — it does **not**
    reconstruct, substitute, or otherwise touch any raw per-video
    `frame_scores`/`seg_scores` array, and it is a different, narrower
    claim than item 10's gap (no such raw array exists anywhere in
    Stage 8D's saved outputs for any video). **Item 10 remains fully
    OPEN**, exactly as stated above — this new result must not be
    conflated with it.
21. **RESOLVED — native full-suite regression for Module 4
    independently confirmed by Nikhil, twice.** The device-bridge
    shell (`device_bash`) remains confirmed unable to reach an
    h5py-capable interpreter (see above) — this limitation itself is
    NOT resolved, only the verification gap it caused. Nikhil ran
    `python3 -m unittest discover -s tests -t . -v` natively on his own
    machine (macOS/PyCharm, `h5py` 3.11.0) and pasted the terminal
    transcript twice: both runs report exactly the predicted figure —
    **130 tests discovered, 129 passed, 1 skipped, `OK (skipped=1)`**
    (run 1: 0.290s; run 2, a re-run confirmation: 0.098s) — with the
    1 skip being the same disclosed, intentionally-blocked real-oracle
    test (item 10), not a new or unexpected skip. This is the
    independent native confirmation this item previously stated was
    still needed.

## Modules 5 & 6 (Human-Reference Aggregation & Random Baseline) limitations

22. **RESOLVED — Module 5/6 real-data compatibility tests
    independently confirmed PASSING on Nikhil's own h5py-capable
    machine.** `tests/test_human_reference_aggregation.py`'s
    `TestRealDataCompatibility.
    test_H_matches_stage8d_real_execution_per_video` and `tests/
    test_random_baseline_engine.py`'s `TestRealDataCompatibility.
    test_full_trial_sequences_match_all_10_real_caches` both skip
    cleanly in this bridge session (no `h5py`), but Nikhil ran
    `python3 -m unittest discover -s tests -t . -v` natively
    (macOS, `h5py` present, all required real data files accessible)
    and pasted the full transcript: both tests show `... ok`, and the
    full suite reports **193 tests, 192 passed, 1 skipped, `OK
    (skipped=1)`** — the 1 skip being the SAME pre-existing, disclosed
    Stage 2 real-oracle limitation (item 10), unrelated to Modules
    5/6 and unchanged by this stage. Zero failures, zero errors, zero
    new or unexpected skips. See `baseline_m5m6/
    PYCHARM_NATIVE_M5_M6_TEST_RUN.log`. This closes the one piece of
    Section 5's "real-data compatibility checks wherever the required
    files and dependencies are accessible" requirement that was still
    open, the same way item 21 (above) was closed by Module 4's own
    earlier native confirmation.
23. **`SeedRegistryReader` (in `random_baseline_engine.py`) omits the
    ported-from source's exactly-32-row hard-check.** The real
    `outputs/stage8d_experiment1/scripts/seed_registry.py`'s
    `SeedRegistry` class asserts its CSV has exactly 32 rows as a
    safety check against a truncated or corrupted registry file; this
    implementation's `SeedRegistryReader` reads the CSV via
    `csv.DictReader` and performs verbatim-lookup-never-recompute
    per-query validation (raising if a `(dataset, partition_family,
    split_index)` lookup does not match exactly one row), but does NOT
    independently re-assert the file-level 32-row invariant at load
    time. This is a deliberate simplification, not yet reconciled with
    the original's stricter file-level check — a future stage could
    add it back if wanted; the per-query verbatim-lookup guarantee
    (never inventing or silently defaulting a seed) is preserved
    either way.
24. **Module 5/6's strongest DETERMINISTIC-EQUIVALENCE result
    (`test_run_algorithm1_real_matches_full_sequence`) uses a
    synthetic, not a real, video — this remains true even though item
    22 is now resolved.** This test achieves full 100-trial-sequence
    exact matching (not just mean matching) between this module's
    `run_random_baseline()` and Stage 8D's own real
    `run_algorithm1_real()` — but it does so on a synthetic 6-segment
    video constructed for the test, not on real HDF5 data. The
    SEPARATE real-data compatibility test (item 22, now RESOLVED)
    covers the real-HDF5 case and has been independently confirmed
    passing natively. These remain two different, complementary
    checks — one proves algorithmic equivalence on controlled
    synthetic input, the other proves the full real pipeline
    (real HDF5, real splits, real seed registry) reproduces Stage 8D's
    own already-saved per-video trial results exactly — and both are
    now confirmed; do not conflate what each one specifically
    establishes.
25. **No CLI command was added for Modules 5 or 6**, for the same
    reason item 19 gives for Module 4: neither new module has an
    established, already-specified file-based CLI convention to reuse,
    and inventing one was not authorized. `aggregate_reference_f1()`,
    `compute_human_reference_upper_bound()`, and
    `run_random_baseline()` remain callable directly as a library.

## Modules 3 & 5 (Protocol Configuration & Sensitivity Analysis) limitations

26. **No standalone "UVS Protocol Field Codebook" document exists
    anywhere in this project.** A prior-stage audit
    (`outputs/stage8g_resolution/PREREGISTRATION_RECOVERY_REGISTER.csv`,
    source row S5) already searched exhaustively and found none. This
    stage's "protocol coverage matrix" deliverable is therefore built
    from `outputs/stage8g_resolution/OPENUVS_MODULE_STATUS_REGISTER.csv`
    and `OPENUVS_MVP_REQUIREMENT_FREEZE.md` (the project's actual
    per-module requirement/classification documents) rather than from a
    codebook that does not exist. This substitution is disclosed, not
    silent.
27. **`aggregation_sensitivity_sweep()`'s S-side (method F1) was NOT
    independently reproduced from raw predictions against the 30-row
    `EXPERIMENT2_AGGREGATION_SENSITIVITY.csv` table.** Constructing a
    real method's `pred_summary` from raw prediction scores requires
    composing Module 2's normalization
    (`prediction_import._upsample_scores()`/
    `_frame_scores_to_seg_scores()`) with Module 6's knapsack keyshot
    selection (`random_baseline_engine._knapsack_select()`) — a
    full end-to-end pipeline integration beyond
    `aggregation_sensitivity_sweep()`'s own documented input boundary
    (it takes `pred_summary` as an already-supplied input, matching
    `real_data_scoring.py`'s own `get_summ_f1score_real()` boundary).
    What WAS independently reproduced: (a) `bootstrap_por_uncertainty()`
    against `DSNET_POR_UNCERTAINTY.csv`'s published SumMe and TVSum
    point estimates and CI bounds, matching to the full double-precision
    digits printed there, using the real per-video trial-level JSON
    caches (`dsnet_algorithm1_*.json`) and the real
    `SEED_REGISTRY.csv` seed lookup; (b) the H-side (human
    leave-one-out upper bound) of the same 30-row table, for every
    real test video in every split of both datasets, under both
    conventions — 20/20 exact matches (2 datasets x 5 splits x 2
    conventions) to `EXPERIMENT2_PER_SPLIT_RESULTS.csv`, to
    1e-9 tolerance. The S-side gap is disclosed in
    `tests/test_sensitivity_analysis.py`'s own docstring, not silently
    omitted.
28. **Item 10's Stage 2 normalized-score oracle gap remains fully
    OPEN** — reconfirmed, not newly resolved, by this stage's own
    re-investigation. An exhaustive search of
    `outputs/stage8d_experiment1/` for any saved per-video normalized
    frame/segment-score array (`find . -iname "*frame_score*" -o
    -iname "*seg_score*"`) returned zero results; only raw
    method-output `predictions/` directories and final aggregate
    `metrics/*.json` files exist. Per this stage's own explicit
    instruction — "Never reconstruct missing raw arrays from aggregate
    metrics" — no new oracle was fabricated and item 10's status is
    unchanged.
29. **RESOLVED — independently confirmed on Nikhil's own machine.**
    All Modules 3 & 5 tests (37 total: 17 for
    `sensitivity_analysis.py`, 20 for `protocol_configuration.py`)
    were first run and confirmed passing only in Claude's own cloud
    sandbox. After the import-path fix in item 31 below, Nikhil ran
    `python3 -m unittest discover -s tests -t . -v` natively (macOS,
    `h5py` present) and pasted the full transcript: **230 tests, 229
    passed, 1 skipped, `OK (skipped=1)`** — exactly 193 (the prior
    native Stage 1/1.1/2/Module 4/blueprint-M5/M6 baseline) + 37 (the
    new Module 3/5 tests). All 37 new tests, including both files'
    `TestRealDataCompatibility` classes and the 4 real-data
    `classify_compatibility()` acceptance-test cases (Level 1 CA-SUM
    vs VASNet-XAI-SUM, Level 2 DSNet/SumMe avg vs max, Level 3 DSNet
    vs CA-SUM, Level 4 missing field), ran and PASSED natively — not
    skipped. The 1 skip is the same pre-existing, disclosed Stage 2
    oracle limitation (item 10), unchanged by this stage. Zero
    failures, zero errors, zero new or unexpected skips. See
    `baseline_m3m5/PYCHARM_NATIVE_M3_M5_TEST_RUN.log` for the full
    transcript.
30. **The two new optional `ProtocolFingerprint` fields
    (`random_baseline_algorithm`, `random_baseline_budget_rule`) are
    never populated by any EXISTING caller** (`audit.py`'s own
    fingerprint construction, unmodified this stage, does not set
    them). They are populated only when a caller explicitly constructs
    a fingerprint via `protocol_configuration.build_fingerprint()` with
    those keys present in its input `run_metadata` dict. This is a
    deliberate, additive-only extension — `audit.py`'s existing
    behavior and every existing `ProtocolFingerprint`-constructing test
    is unchanged.
31. **RESOLVED — real import-path bug, caught by Nikhil's own native
    test run, not by sandbox verification.** The two new test files
    (`tests/test_protocol_configuration.py`,
    `tests/test_sensitivity_analysis.py`) originally imported the new
    modules as `from openuvs.protocol_configuration import ...` /
    `from openuvs.sensitivity_analysis import ...` /
    `from openuvs.human_reference_aggregation import ...`. This is
    inconsistent with the convention every OTHER test file in this
    project actually uses — `from src.openuvs.<module> import ...`
    (confirmed by inspecting `test_dataset_registry.py`,
    `test_metric_engine.py`, `test_human_reference_aggregation.py`,
    `test_random_baseline_engine.py`, `test_integration_m5_m6_m4.py` —
    all five use `src.openuvs.*`, none uses a bare `openuvs.*` import,
    and there is no `src/__init__.py` or installed package making a
    bare `openuvs` import resolvable without an explicit `PYTHONPATH`).
    Claude's own sandbox verification did not catch this because the
    sandbox scaffold was run with `PYTHONPATH=src` explicitly set,
    which made the (wrong) `openuvs.*` import style resolve anyway —
    masking the defect. Nikhil's own native run, using the project's
    real, unmodified invocation (`python3 -m unittest discover -s
    tests -t . -v`, no `PYTHONPATH`), surfaced it immediately:
    `ModuleNotFoundError: No module named 'openuvs'` for both new test
    modules, reported as
    `tests.test_protocol_configuration (unittest.loader._FailedTest...)
    ... ERROR` and the same for `test_sensitivity_analysis`, with the
    overall result `Ran 195 tests in 2.977s / FAILED (errors=2,
    skipped=1)`. All 5 affected import lines (2 in
    `test_protocol_configuration.py`, 3 in
    `test_sensitivity_analysis.py`, including one deferred import
    inside a test method body) were corrected to `src.openuvs.*`. The
    two new SOURCE modules themselves
    (`src/openuvs/protocol_configuration.py`,
    `src/openuvs/sensitivity_analysis.py`) were never affected — this
    was a test-file import-path bug only, not a defect in the modules'
    own logic. Re-verified in a fresh sandbox scaffold run WITHOUT
    `PYTHONPATH` set (mirroring Nikhil's exact native invocation):
    `Ran 216 tests ... OK (skipped=6)`, zero import errors. This is a
    genuine example of native verification catching something sandbox
    verification missed — recorded here rather than omitted.

32. **No `--run-id`-based scoring workflow; `score` does not invoke the
    Reproducibility Auditor; item 10 remains OPEN, unchanged by this
    limitation.** The new `score` CLI subcommand (Phase 2 — Unified
    Evaluation CLI Integration) evaluates one video at a time from
    directly-supplied file-path flags
    (`--h5`/`--prediction`/`--method-schema`/`--video-id`), not the
    `--run-id <id>` invocation `Phase 1 (Core Toolkit and Packaging)/design/cli/README.md`'s own aspirational
    design sketches. That design assumes a persisted run produced by
    `register-dataset`+`import` that can later be looked up by id — no
    such run/prediction registry exists anywhere in this project (see
    item 13: `import`'s own `NormalizedScores` output is intentionally
    never persisted). Building one was out of this deliverable's
    authorized scope; `score` instead follows `import`'s own already-
    established direct-file-path convention. Separately, `score` does
    not invoke `audit.py`'s `audit()` function: that function audits a
    whole-run `ProvenanceRecord`/`ProtocolFingerprint`
    (`split_set_hash`, `checkpoint_hash`, `aggregation_convention`,
    `software_version`, etc.) — fields a single `evaluate_video()` call
    has no way to supply without inventing values. Whole-run
    provenance auditing remains the separate, unconnected `audit`
    subcommand. Neither limitation touches, narrows, or resolves item
    10 (the Stage 8D normalized-score acceptance-oracle gap) — **item
    10 remains OPEN, exactly as stated above, unchanged by this
    item.** `score` also claims compatibility with exactly the same
    three prediction schemas `import` already supports (DSNet, CA-SUM,
    VASNet-XAI-SUM) — no broader claim is made. See
    `PHASE2_CLI_SCORE_CHANGE_REPORT.md` for the full natively-verified
    evidence this item summarizes.


## Version 1.0.0 additions (ecosystem layer)

- Submission validation is structural. A `structurally_valid` submission is not evidence of provenance, correct training or reproducibility.
- Registered models and protocols are metadata records supplied by the user; OpenUVS does not check them against a source.
- The three comparability classes are author-designed rules, unit-tested but not externally validated. A class describes recorded metadata only and does not certify a fair comparison.
- Same-protocol evaluation (comparative evidence Level 2) does not guarantee identical training, supervision, features or checkpoint provenance. Level 3 (independent reproduction) is never established by OpenUVS.
- Custom adapters were tested with a synthetic adapter only; no third-party method beyond the three released checkpoints has been integrated.
- Experiment record hashes give tamper evidence, not tamper prevention.
- Workspaces are local JSON files. There is no hosted catalogue, user accounts, automatic model discovery or contributor review pipeline.
- Python adapters cannot be registered from the command line, by design: the CLI never imports or runs user code. Data-only declarative adapters can.
- The real-data check reuses the same scoring engine, so it shows the new layer adds no differences, not that the metrics are independently validated.

## Later additions to the ecosystem layer

- Split manifests list the expected videos but are user-supplied. A manifest built from a method's own results proves that run covered those videos, not that the split is the one the method's authors used.
- Without a split manifest a record is `coverage_unverified` and is never reported as complete.
- Records written in an older layout (from development builds) are refused; re-run `batch-run` to create new ones.
- Declarative adapters read plain arrays only and cannot rescale scores (a change of scale could alter the keyshot selection). `adapter-check` shows that files load and have the right length, not that the scores are meaningful.
- The comparability rules are author-designed and unit-tested, not externally validated, and remain statements about recorded metadata.
- Evidence is the author's own: the batch layer matches the existing scoring path exactly on 225 video evaluations, which is consistency with the same pipeline and not independent validation.
- One test is skipped on every platform: `tests.test_prediction_import.TestRealOracle.test_real_stage8d_oracle_comparison`, because no raw normalized-scores artifact from Stage 8D exists. It is a disclosed skip, not a pass. The other reference-equivalence and real-data tests need the author's research data (SumMe and TVSum HDF5 files, Stage 8B/8D/8E outputs, the split-provenance register) and skip when it is not found. Set `OPENUVS_RESEARCH_ROOT` to the folder that holds `outputs/` and `5 Dataset/`. One more test, `test_video_evaluation.TestRealOracle.test_matches_stage8d_oracle_video_22`, reads an absolute prediction path recorded in the oracle file and therefore skips on a machine where that path does not exist (it skipped on Linux, passed on the author's Mac).
- The full suite was last run on macOS (Python 3.12.0) and on Linux (Python 3.10.12). Other platforms are not claimed as validated; CI is configured for Python 3.9 to 3.12 and its results are not asserted here.
- Licensing questions still open: provenance of some ported evaluation logic, dataset redistribution rights, and the non-commercial terms of CA-SUM and XAI-SUM (see `THIRD_PARTY_NOTICES.md`).
