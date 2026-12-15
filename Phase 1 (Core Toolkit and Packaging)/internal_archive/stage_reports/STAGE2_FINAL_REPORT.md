# Stage 2 Final Report — Module 2: Prediction Import

## A. Summary

Module 2 (Prediction Import) was implemented per the "OpenUVS Stage 2
Implementation / Module 2: Prediction Import" authorization brief's 5
frozen decisions. A new, independent module
(`src/openuvs/prediction_import.py`), two small pure-stdlib additions
to `models.py` (`MethodSchema`, `NormalizedScores`), and one new CLI
subcommand (`openuvs import`) were added. All of Stage 1/1.1's
existing functionality, data models, CLI commands, and 55 tests remain
unmodified and passing.

**UPDATE (independently verified):** Nikhil independently ran the full
test suite on his own machine (native macOS/PyCharm, `h5py` 3.11.0
installed) and confirmed **71 of 72 tests pass**, with exactly 1
intentional, documented skip (`test_real_stage8d_oracle_comparison`) -
i.e. every one of Stage 2's 16 new non-oracle tests that this bridge
session could only write and compile-check (3 synthetic-schema + 13
invalid-input tests) now passes on real hardware with `h5py` actually
available. (Stage 2 added 17 tests in total: these 16 non-oracle
tests plus the 1 disclosed-blocked oracle test below.) See
`baseline_stage2/PYCHARM_INDEPENDENT_TEST_RUN.log`.
This resolves the h5py-unavailability limitation (section G, below).
One genuine, disclosed limitation remains and is not resolved by this
run: the brief's required real Stage 8D acceptance-oracle test (§7.3)
is still blocked by a real data-availability gap in Stage 8D's own
saved outputs, not a code defect, and not implemented or faked (see
section F). **Final status: IMPLEMENTED WITH LIMITATIONS** (the
real-oracle gap is unaffected by independent test execution - it is a
missing-artifact problem, not a could-it-run-here problem).

## B. Scope implemented

Exactly Module 2, and nothing beyond it:
- `import_predictions(h5_path, prediction_path, method_schema,
  video_id, *, dataset_reference=None) -> NormalizedScores`.
- Support for exactly 3 method schemas: DSNet, CA-SUM,
  VASNet-XAI-SUM (frozen decision #4).
- `PredictionFormatError` covering the full required invalid-input
  list (§4.5).
- `NormalizedScores` as an independent representation, never
  registered with `DatasetRegistry` (frozen decision #3).
- A single new CLI subcommand, `openuvs import`.
- Module 4 (Metric Engine) was explicitly NOT started, per frozen
  decision #5 and the brief's closing instruction. No PoR, PoH, F1,
  random baseline, or other evaluation metric was computed anywhere.

## C. Disclosed interpretations (not silent scope changes)

1. **`video_id` as an explicit 4th parameter.** The brief's §1 gives
   an "equivalent to" 3-argument signature. Since one HDF5 file holds
   many videos as groups keyed by `video_id` (confirmed by direct
   inspection of `score_experiment1.py`'s `hdf[video_id]` access
   pattern), a 3-argument signature cannot identify which video's
   group to read, nor construct the brief's own required "mismatched
   video identifier" test case. `video_id` was added as an explicit
   parameter, checked against both the HDF5 file's group keys and the
   prediction filename's naming convention. Documented in full in
   `PREDICTION_IMPORT_SPEC.md`.
2. **Port, not import, of Stage 8D's normalization functions.** The
   brief's §4.4 says to "wrap and reuse" `upsample_scores()`/
   `frame_scores_to_seg_scores()`. This project's own binding
   Stage 1 rule forbids any runtime import from `outputs/stage8a_*`
   through `outputs/stage8f_*` (where those functions live). Both
   instructions are honored by porting the functions verbatim (cited
   to their exact source) rather than importing them — documented in
   `ARCHITECTURE.md`'s Stage 2 section.

## D. Dependency and architecture compliance

- `models.py` remains stdlib-only (its own module docstring says so
  explicitly); `prediction_import.py` is the only file in the package
  with a third-party dependency (`h5py`, `numpy`), and `h5py` is
  imported lazily (inside function bodies), matching Stage 8D's own
  convention.
- No file under `src/openuvs/` imports from, or holds a runtime
  dependency on, any file under `outputs/stage8a_*`–`stage8f_*` —
  preserved exactly as the Stage 1 architecture requires.
- No existing Stage 1/1.1 class, method, dataclass field, or CLI
  argument was modified, renamed, or removed. All changes are purely
  additive (see `IMPLEMENTATION_CHANGELOG.md`'s Stage 2 section for
  the complete file-by-file list).

## E. Testing performed

- **Synthetic schema tests (3) and invalid-input tests (13)**
  (`tests/test_prediction_import.py`): written, `py_compile`-checked
  in this session; **NOT executed in this session** (see section G),
  but **independently executed and PASSING on Nikhil's own machine**
  (all 16 non-oracle tests show `... ok`) — see
  `baseline_stage2/PYCHARM_INDEPENDENT_TEST_RUN.log`.
- **Non-unittest self-check, performed and passing in this session**:
  the ported normalization math (`_upsample_scores`/
  `_frame_scores_to_seg_scores`) was verified against an independently
  hand-computed expectation (9 frames, 3 picks, 2 segments ->
  seg_scores `[100, 700]`); every non-HDF5 validation path in
  `_load_prediction_array` (valid DSNet .npz, valid CA-SUM .npy,
  missing npz key, wrong extension, empty array, non-finite values,
  unsupported schema) was exercised directly and behaved as designed.
  This is a supplementary confidence check, not a substitute for
  running the real test suite.
- **Full regression (existing 55 tests)**: re-run in this session —
  `Ran 55 tests ... OK (skipped=1)`, where the one skip is Stage 2's
  own new test module disclosing its h5py-unavailability via
  `setUpModule()`, not a Stage 1/1.1 regression. All 55 pre-existing
  tests show `... ok` individually.
- **CLI smoke test**: `openuvs --help` and `openuvs import --help`
  both confirm the new subcommand is correctly registered alongside
  the 3 unchanged existing subcommands.
- **Independent verification**: Nikhil independently re-ran the full
  suite on his own machine (native macOS/PyCharm, `h5py` 3.11.0) —
  **72 tests, 71 passing, 1 intentional skip** (the disclosed
  real-oracle test, section F) — confirming all 16 new non-oracle
  Stage 2 tests pass for real, mirroring the Stage 1.1 precedent. See
  `baseline_stage2/PYCHARM_INDEPENDENT_TEST_RUN.log`.

**Note on the two different test-count figures (55 vs 72):** both
environments *discover* the same 72 tests - this is not a different
test-discovery configuration. The native Mac environment has `h5py`
installed, so `setUpModule()` in `tests/test_prediction_import.py`
succeeds and all 17 tests in that file execute individually (giving
the 72-test, 71-passed, 1-skipped result above). This bridge session
lacks `h5py`, so `setUpModule()` raises `unittest.SkipTest`, which
causes Python's `unittest` to collapse that entire 17-test module into
a single synthetic module-level skip rather than running or
individually counting any of its tests - producing this session's
`Ran 55 tests ... OK (skipped=1)` result (55 = the other three test
files, all passing; the "1" is the synthetic module-level skip, not
an individual test). These are two different *execution populations*
caused by an environment difference, not a discrepancy in which tests
exist or how they are discovered.

## F. Real Stage 8D acceptance-oracle test — BLOCKED (disclosed)

Required by the brief's §7.3: compare `import_predictions()`'s output
against one real, already-validated Stage 8D normalized-scores
artifact. Direct inspection of `outputs/stage8d_experiment1/`
(`metrics/*.json` files, `PREDICTION_OUTPUT_INVENTORY.csv`, and the
`real_data_scoring.py`/`score_experiment1.py` pipeline source) found
that Stage 8D never saved a raw per-video `frame_scores` or
`seg_scores` array to disk — only downstream AGGREGATE per-video
metrics (`S`, `F`, `H`, `PoR`, `PoH`) exist, in
`outputs/stage8d_experiment1/metrics/{method}_{dataset}_
split{n}_metrics.json` (verified example: video_22, DSNet/SumMe/
split0, `S=0.4734111543450064`). Reconstructing an indirect oracle
from these aggregates would require re-implementing the F1/knapsack
metric-computation logic that this stage's brief explicitly excludes
(Module 4's territory). Per the brief's own explicit instruction —
"If the oracle's structure or provenance cannot be established, stop
and report the issue. Do not substitute a newly calculated result and
call it an existing oracle" — `test_real_stage8d_oracle_comparison`
is left as a documented `@unittest.skip`, not implemented with a
fabricated comparison. **This is the primary reason this report's
final status is not "COMPLETE AND VERIFIED."**

## G. h5py unavailability in this bridge session — disclosed

`python3 -c "import h5py"` raises `ModuleNotFoundError` in this
session's Python 3.10.12 interpreter. Package installation was out of
scope per the brief's environment-preservation requirement. `h5py` IS
part of Nikhil's real environment (confirmed via
`score_experiment1.py`'s own working `import h5py` usage during actual
Stage 8D execution). This means every HDF5-dependent test in
`tests/test_prediction_import.py` could be written and syntax-checked
here, but not executed here — `setUpModule()` discloses this via an
explicit skip message rather than a silent or confusing result.
**RESOLVED:** Nikhil ran `python3 -m unittest discover -s tests -t .
-v` on his own machine (`h5py` 3.11.0 confirmed installed) and
confirmed **72 tests run, 71 passing, 1 intentional skip** (the
disclosed real-oracle test from section F — not an h5py-availability
skip). This mirrors the Stage 1.1 precedent exactly (`baseline_1_1/
PYCHARM_INDEPENDENT_TEST_RUN.log`) and is saved verbatim at
`baseline_stage2/PYCHARM_INDEPENDENT_TEST_RUN.log`.

## H. Scientific-integrity preservation

No claim of scientific reproducibility is made anywhere in Stage 2's
code, tests, or documentation on the basis of a successful file
import. `NormalizedScores.validation_status`/`validation_detail`
describe only the internal structural consistency of the imported
data (segment/frame counts, presence of required fields) — never
whether the underlying experiment that produced the prediction was
itself reproducible. The 5-dimension distinction established in Stage
1 (metadata completeness / artifact integrity / protocol consistency /
execution reproducibility / scientific validity) is unchanged and
unaffected by Stage 2; `REproducibilityAuditor`/`audit()` were not
modified.

## I. Preservation verification

- All 7 protected Stage 8A–8F manifests re-verified before AND after
  Stage 2's changes: OK, 669 entries, 0 mismatches (unchanged).
- Pre-Stage-2 baseline captured: 23 SHA-256 hashes of Stage 1/1.1
  source/doc/test files (`baseline_stage2/
  PRE_STAGE2_SOURCE_BASELINE.txt`).
- No protected Stage 8A–8F output was read-write accessed, modified,
  or regenerated.
- No package was installed; no interpreter was changed.
- Manifests were regenerated ONLY at the established correct location
  (`IMPLEMENTATION_MANIFEST.json` here, `../SHA256_MANIFEST.txt` one
  level up) — the earlier Stage 1.1 stray-file mistake (a manifest
  written one directory level too high) was not repeated; `pwd` was
  verified before each manifest write in this stage.

## J. Implementation authorization checklist

- [x] Implements Module 2 (Prediction Import) only.
- [x] Does not begin Module 3, 4, 5, or 7.
- [x] All 5 frozen decisions honored (see section B).
- [x] All Stage 1/1.1 functionality, data models, and tests preserved
  unmodified.
- [x] No new package dependency installed; no interpreter changed.
- [x] Every interpretation of an underspecified requirement disclosed
  (section C), not silently resolved.
- [x] Every blocker/limitation disclosed (sections F, G), not silently
  worked around or hidden.
- [x] Full test suite independently executed and verified on
  Nikhil's own machine: 72 tests, 71 passing, 1 intentional skip
  (the real-oracle test, section F) — see
  `baseline_stage2/PYCHARM_INDEPENDENT_TEST_RUN.log`. The h5py-
  unavailability limitation (section G) is RESOLVED; the real-oracle
  data-availability gap (section F) remains open and is not something
  a test run can resolve.
- [x] Real-data normalization equivalence independently verified
  (section L): 3 real video/method examples (1 per schema), exact
  bit-for-bit match, 0.0 max absolute difference, SHA-256 provenance
  cross-checked. This is a narrower, separate claim from the section F
  oracle test and does not resolve it (see section L for the exact
  distinction).

## K. Final recommendation

**IMPLEMENTED WITH LIMITATIONS.**

Module 2's code, data model, CLI integration, and documentation are
complete and internally consistent with the Stage 2 brief's frozen
decisions. Independent verification HAS occurred: Nikhil ran the full
suite himself on his own machine (native macOS/PyCharm, `h5py` 3.11.0)
and confirmed 72 tests, 71 passing, with exactly the 1 expected,
intentional skip (see `baseline_stage2/
PYCHARM_INDEPENDENT_TEST_RUN.log`) — this resolves the
h5py-unavailability limitation (section G) exactly as Stage 1.1's own
independent-verification gap was resolved. One specific, disclosed
item remains open and is unaffected by this test run: the real Stage
8D oracle test (§7.3) is blocked by an actual data-availability gap in
Stage 8D's saved outputs (no raw normalized-scores artifact was ever
saved there), not a code defect, and not something re-running tests
can fix. Resolving it would require either a scope decision from
Nikhil (e.g., authorizing a narrowly-scoped, read-only re-derivation
path, or accepting the synthetic-only test suite as sufficient
acceptance evidence for Module 2) or locating/obtaining a raw-scores
artifact this inspection missed. This is a reporting/verification gap,
not an implementation gap, but it is not silently assumed away.

## L. Real-data normalization equivalence verification (additional, independent)

Separately from the Stage 1/1.1/2 test-suite verification above, a
dedicated three-part audit (read-only inspection, then a supplied
read-only comparison script, then Nikhil's own execution of that
script on his native macOS/PyCharm environment) verified that the
Stage 2 port of `upsample_scores()`/`frame_scores_to_seg_scores()` is
mathematically and operationally equivalent to the original Stage 8D
functions, using REAL prediction files and REAL paired HDF5 metadata
(not synthetic fixtures):

| Method | Video | Frame scores | Segment scores | Max absolute difference |
|---|---|---:|---:|---:|
| DSNet | video_3 | 3341, exact | 23, exact | 0.0 |
| CA-SUM | video_16 | 3065, exact | 21, exact | 0.0 |
| VASNet-XAI-SUM | video_16 | 3065, exact | 21, exact | 0.0 |

**Second round (additional confirmation, environment/code-path
equivalence).** A second, standalone, read-only verification script
(`verify_stage2_equivalence.py`) was supplied and run natively by
Nikhil on 3 more real video/method examples, using his real HDF5
`picks`/`n_frames`/`change_points` and real prediction files directly,
with exact array equality (shape, dtype, `np.array_equal`) checked —
not a tolerance-based comparison:

| Method | Video | Frame scores | Segment scores | Max absolute difference |
|---|---|---:|---:|---:|
| DSNet | video_1 | 4494, exact | 30, exact | 0.0 |
| CA-SUM | video_4 | 3064, exact | 21, exact | 0.0 |
| VASNet-XAI-SUM | video_4 | 3064, exact | 21, exact | 0.0 |

**Result: PASS for all three supported method schemas, in both
rounds.** Combined, 6 real video/method examples across 4 distinct
real videos have now been tested, all exact. Full native transcript:
`baseline_stage2/STAGE2_FINAL_EQUIVALENCE_VERIFICATION_NATIVE_RUN.log`.
This second round answers the narrower **environment-verification**
question — whether the currently-installed OpenUVS code and the
original Stage 8D code, run side by side today in Nikhil's real
environment, agree exactly on real inputs — and does not change the
scope statement or the section-F relationship stated below, which
still applies unchanged to both rounds together. The original
Stage 8D functions and OpenUVS's `import_predictions()` produced
bit-for-bit identical `frame_scores` and `seg_scores` arrays. No
numerical tolerance was required or applied anywhere. The SHA-256
hashes `import_predictions()` recorded internally
(`result.h5_file_sha256`, `result.prediction_file_sha256`) were
independently cross-checked against hashes computed separately for the
same source files and matched exactly, confirming the correct,
untampered real files were used throughout.

**Scope of this result (read precisely, do not over-extend):**
- Across both rounds, 6 real video/method examples were tested (2
  each for DSNet, CA-SUM, VASNet-XAI-SUM, covering 4 distinct real
  videos).
- All 6 achieved exact equality - this is strong evidence the ported
  normalization logic is correct, but it verifies equivalence only for
  these tested examples, not every video in SumMe/TVSum or every
  edge case a real dataset could contain.
- This does NOT validate model inference, scientific validity, or any
  metric computation (F1, knapsack, PoR, PoH) - none of those were
  touched, consistent with Module 2's scope.

**This is a DIFFERENT, narrower claim than section F's oracle test and
does not resolve it.** Section F concerns the brief's §7.3 requirement
to compare against a pre-saved Stage 8D METRIC-level artifact (a
normalized-scores array that would feed into F1/PoR/PoH computation);
that artifact still does not exist anywhere in Stage 8D's saved
outputs, and this verification did not create, reconstruct, or
substitute one. What section L establishes is narrower and purely
about NORMALIZATION correctness: that the ported math, run against
real inputs, matches the original math exactly. Section F's limitation
remains fully OPEN and is tracked separately in `KNOWN_LIMITATIONS.md`
item 10 - the two issues are not merged.
