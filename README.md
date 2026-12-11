# OpenUVS Lab MVP — Implementation Stage 1 (+ Stage 1.1 persistence)

**Status: PARTIALLY IMPLEMENTED.** Four of the seven MVP modules from
`OPENUVS_MVP_REQUIREMENT_FREEZE.md` are now implemented and tested:
**Dataset Registry** (Module 1, Stage 1), **Prediction Import**
(Module 2, Stage 2), **Metric Engine** (Module 4, this implementation
— blueprint M4 scope only, see below), and **Reproducibility Auditor**
(Module 6, Stage 1). Each was done under its own explicit, scoped
authorization. **The remaining three modules (Protocol configuration,
Sensitivity analysis, Report generator)**, and blueprint M5
(Human-Reference Aggregation) and M6 (Random-Baseline generation) as
Module 4's own separate, unimplemented dependencies, **remain DESIGN
ONLY**, unchanged from the Stage 8G Part H scaffold — see `design/`
for their specifications; no code exists for them.

**Stage 1.1 addition:** the Dataset Registry (Module 1) gained
file-backed persistence (`DatasetRegistry.save`/`.load`/
`.export_snapshot`, plus a CLI `--store PATH` flag), under a separate,
narrowly-scoped authorization ("Stage 1.1: File-Backed Dataset
Registry Persistence only"). This did not expand the module count —
still 2 of 7 implemented — and did not touch `models.py`'s data model.
See `DATASET_REGISTRY_SPEC.md` and `STAGE1_1_FINAL_REPORT.md` for
details.

This package depends only on the Python standard library (`hashlib`,
`json`, `pathlib`, `dataclasses`, `enum`, `argparse`, `unittest`,
`platform`, `sys`, `datetime`). No third-party package was installed,
upgraded, or removed to build or test it.

**Nothing in this implementation reads, writes, or modifies any file
under `outputs/stage8a_*` through `outputs/stage8f_*`, any original
dataset/annotation/split/checkpoint/prediction file, or any Stage 7
document.** All tests operate exclusively on synthetic temporary
fixtures created and destroyed within the test run — see
`tests/fixtures.py`. See `IMPLEMENTATION_MANIFEST.json` for every file
this stage created, and `../../open_uvs_mvp/PRE_IMPLEMENTATION_INSPECTION_REPORT.md`
and `IMPLEMENTATION_CHANGELOG.md` for the before/after protected-file
verification.

## What is implemented

| Module | Status | Source | Tests |
|---|---|---|---|
| 1. Dataset Registry | **IMPLEMENTED** | `src/openuvs/registry.py` | `tests/test_dataset_registry.py` (13 tests) |
| 2. Prediction import | **IMPLEMENTED** | `src/openuvs/prediction_import.py` | `tests/test_prediction_import.py` (17 tests: 16 non-oracle + 1 disclosed-blocked oracle) |
| 4. Metric engine | **IMPLEMENTED** (blueprint M4 scope only — PoR/PoH from supplied S/F/H; M5/M6 remain separate, unimplemented dependencies) | `src/openuvs/metric_engine.py` | `tests/test_metric_engine.py` (58 tests) |
| 6. Reproducibility Auditor | **IMPLEMENTED** | `src/openuvs/audit.py` | `tests/test_reproducibility_auditor.py` (15 tests) |
| 3. Protocol configuration (classifier) | DESIGN ONLY | `design/api/README.md` | — |
| 5. Sensitivity analysis | DESIGN ONLY | `design/api/README.md` | — |
| 7. Report generator | DESIGN ONLY | `design/reports/README.md` | — |

## Directory map

- `src/openuvs/` — implemented code: `models.py` (data model),
  `hashing.py` (SHA-256 utilities), `serialization.py` (deterministic
  JSON), `registry.py` (Dataset Registry), `audit.py` (Reproducibility
  Auditor), `prediction_import.py` (Prediction Import), `metric_engine.py`
  (Metric Engine — PoR/PoH from supplied S/F/H; see its own module
  docstring for the exact Module 4 boundary), `cli.py` (command-line
  entry point; unchanged by Module 4 — no scoring/metric subcommand
  was added, a disclosed design decision, see
  `IMPLEMENTATION_CHANGELOG.md`).
- `tests/` — standard-library `unittest` tests for both implemented
  modules, plus `fixtures.py` for synthetic test data generation.
- `design/` — unchanged Stage 8G Part H design scaffold for the 5
  modules not yet implemented (data model, API contracts, CLI
  workflow, report format, test specs spanning all 7 modules).
- `baseline/` — the pre-implementation protected-file verification log.
- `ARCHITECTURE.md`, `DATASET_REGISTRY_SPEC.md`,
  `REPRODUCIBILITY_AUDITOR_SPEC.md`, `TEST_PLAN.md`,
  `IMPLEMENTATION_CHANGELOG.md`, `KNOWN_LIMITATIONS.md`,
  `IMPLEMENTATION_MANIFEST.json`, `PRE_IMPLEMENTATION_INSPECTION_REPORT.md`
  — this stage's required documentation set.

## Running the tests

From this directory (`open_uvs_mvp/`):

```
python3 -m unittest discover -s tests -t . -v
```

55/55 tests pass as of Stage 1.1 (28 original Stage 1 tests, unchanged
and still passing, plus 27 new Stage 1.1 persistence tests — see
`TEST_PLAN.md` for the full acceptance-test matrix and
`IMPLEMENTATION_CHANGELOG.md` for the exact run log).

## What this stage does NOT claim

- Not claimed: production readiness.
- Independent validation: all 55 tests (28 original Stage 1 + 27 new
  Stage 1.1 persistence tests) were independently re-run by Nikhil on
  his own machine (native macOS, PyCharm-configured interpreter) —
  **55/55 pass**. See `baseline_1_1/PYCHARM_INDEPENDENT_TEST_RUN.log`.
- Not claimed: public release readiness.
- Not claimed: that a PASS on the Reproducibility Auditor's first
  three dimensions means an experiment is reproducible or
  scientifically valid — dimensions 4-5 are always INDETERMINATE by
  design (see `REPRODUCIBILITY_AUDITOR_SPEC.md`).

## Stage 2 addition (Module 2: Prediction Import)

- `src/openuvs/prediction_import.py` — `import_predictions()`,
  `PredictionFormatError`; the only file in this package with a
  third-party dependency (`h5py`, `numpy`), imported lazily.
- `PREDICTION_IMPORT_SPEC.md` — this stage's dedicated spec document.
- `tests/test_prediction_import.py` — synthetic (3 schemas,
  §7.1), invalid-input (12 cases, §7.2), and real-oracle (1, disclosed
  **BLOCKED** — see `KNOWN_LIMITATIONS.md`) tests.
- CLI: one new `openuvs import` subcommand. No scoring/metric command
  exists — Module 4 (Metric Engine) is a separate, later, not-yet-
  authorized stage.

### Running Stage 2's tests

From this directory, same command as before:

```
python3 -m unittest discover -s tests -t . -v
```

**Environment note:** Stage 2's own new tests require `h5py` (to build
synthetic HDF5 fixtures) and will report as skipped, with an explicit
message, on any interpreter lacking it — this was the case in the
bridge-session environment used to develop Stage 2, so those tests
were only written and compile-checked there (Stage 1/1.1's original 55
tests were re-confirmed passing there, same as always).
**Independent verification:** Nikhil ran the suite on his own machine
(native macOS/PyCharm, `h5py` 3.11.0) — 72 tests, 71 passing, 1
intentional skip (the disclosed real-oracle test — see
`KNOWN_LIMITATIONS.md` item 10). See `baseline_stage2/
PYCHARM_INDEPENDENT_TEST_RUN.log`.

## What Stage 2 does NOT claim

- Independent validation: Stage 2's new tests (3 synthetic-schema +
  13 invalid-input = 16 new non-oracle tests) were independently run
  by Nikhil on his own machine (native macOS/PyCharm, `h5py` 3.11.0)
  — **all 16 pass**, alongside the 1 intentional, documented skip
  (the real-oracle test — see below), for 17 new Stage 2 tests in
  total. See `baseline_stage2/
  PYCHARM_INDEPENDENT_TEST_RUN.log`.
- Real-data normalization equivalence: across two independent rounds,
  6 real video/method examples (2 each for DSNet, CA-SUM,
  VASNet-XAI-SUM) were compared against the original Stage 8D
  normalization functions using real prediction files and real paired
  HDF5 metadata — **exact bit-for-bit match, 0.0 max absolute
  difference, all 6 examples, all 3 schemas**. See
  `STAGE2_FINAL_REPORT.md` section L and `KNOWN_LIMITATIONS.md` item
  14. The second round's native transcript is `baseline_stage2/
  STAGE2_FINAL_EQUIVALENCE_VERIFICATION_NATIVE_RUN.log`. This verifies
  normalization correctness for these 6 tested examples; it is not
  exhaustive across every video, and it is separate from (does not
  resolve) the real-oracle limitation below.
- Not claimed: a real Stage 8D acceptance-oracle comparison was
  performed — it is blocked by a genuine data-availability gap (no
  raw normalized-scores artifact was ever saved by Stage 8D), not
  implemented, and not faked. See `KNOWN_LIMITATIONS.md` item 10.
- Not claimed: scientific reproducibility from a successful prediction
  import alone — importing and normalizing a prediction file says
  nothing about whether the experiment that produced it was itself
  reproducible (see the 5-dimension distinction in
  `REPRODUCIBILITY_AUDITOR_SPEC.md`, unchanged by Stage 2).
- Not claimed: any metric (PoR, PoH, F1) was computed — Module 4 is
  out of scope for this stage.

## Modules 4, 5 & 6 addition (Metric Engine; Human-Reference Aggregation; Random Baseline)

**Documentation note:** this section was added during the Module 5/6
synchronization pass and retroactively covers Module 4 as well, which
this README had not previously documented by name (a genuine
pre-existing gap identified and closed here, not a reinterpretation of
anything — Module 4's own implementation, tests, and other docs
`ARCHITECTURE.md`/`TEST_PLAN.md`/`KNOWN_LIMITATIONS.md` were already
in place and unaffected).

- `src/openuvs/metric_engine.py` — Module 4 (blueprint M4). PoR/PoH
  computation and per-video/split-level result records from
  already-computed upstream S/F/H, via `VideoMetricRecord`,
  `compute_video_metric()`, and `aggregate_split()`. Does not compute
  S, F, or H itself.
- `src/openuvs/human_reference_aggregation.py` — Module 5 (blueprint
  M5). Per-reference avg/max aggregation and leave-one-out
  human-reference upper-bound (H) construction.
- `src/openuvs/random_baseline_engine.py` — Module 6 (blueprint M6).
  Summary-budget calculation, knapsack-based keyshot selection, and
  the 100-trial random-baseline (F) procedure.
- **Naming note:** "Module 5" and "Module 6" above refer to the
  separate, blueprint-numbered IEEE-manuscript design — NOT this
  project's own MVP module register, whose IDs 5/6 refer to entirely
  different components (Sensitivity analysis; the already-implemented
  Reproducibility auditor). See `ARCHITECTURE.md`'s "Modules 5 & 6
  addendum" and `design/api/README.md`'s disambiguation note for the
  full disclosure.
- `tests/test_metric_engine.py` (58 tests),
  `tests/test_human_reference_aggregation.py` (26 tests: 25 synthetic/reference-equivalence + 1 real-data),
  `tests/test_random_baseline_engine.py` (31 tests: 30 synthetic/reference-equivalence + 1 real-data),
  `tests/test_integration_m5_m6_m4.py` (6 tests, confirming all three
  modules compose correctly with no circular dependency).
- CLI: unchanged — no scoring/metric subcommand exists for any of
  Modules 4, 5, or 6 (see `KNOWN_LIMITATIONS.md` items 19 and 25).

### Running these tests

Same command as always:
```
python3 -m unittest discover -s tests -t . -v
```
Bridge-session result (this session, `h5py` unavailable):
`Ran 174 tests ... OK (skipped=3)`. Native result (Nikhil's own
machine, full suite including Modules 5/6's real-data compatibility
tests, independently confirmed): `Ran 193 tests ... OK (skipped=1)`
— the 1 skip being the same pre-existing, disclosed Stage 2 oracle
test. See `baseline_m5m6/PYCHARM_NATIVE_M5_M6_TEST_RUN.log` and
`KNOWN_LIMITATIONS.md` item 22.

## What Modules 4/5/6 do NOT claim

- Not claimed: Module 4 computes S, F, or H — it only consumes
  already-supplied values via `VideoMetricRecord`.
- Confirmed (no longer merely claimed): Modules 5/6's real-data
  compatibility tests were independently run and passed on Nikhil's
  own h5py-capable machine — 193 tests, 192 passed, 1 pre-existing
  disclosed skip, `OK (skipped=1)` (`KNOWN_LIMITATIONS.md` item 22,
  resolved; see `baseline_m5m6/PYCHARM_NATIVE_M5_M6_TEST_RUN.log`).
- Not claimed: any CLI command exists for scoring, metrics, human-
  reference aggregation, or random-baseline generation.
- Not claimed: this closes `KNOWN_LIMITATIONS.md` item 10 (the
  separate, still-open real Stage 8D normalized-scores acceptance-
  oracle gap) — Modules 4/5/6 concern a different part of the
  pipeline (PoR/PoH/H/F) and do not touch that gap.
- **Superseded by the section below:** a later stage (Modules 3 & 5,
  MVP-register numbering — see below) added two further modules after
  this one. The claim above referred only to the blueprint-numbered
  8-module IEEE-manuscript design (M1-M8), not to this project's
  separate MVP-register numbering (1-7), which still had two
  unimplemented modules (3 and 5) at the time this section was
  written.

## Modules 3 & 5 addition (Protocol Configuration; Sensitivity Analysis)

**Naming note:** these are MVP-register module IDs 3 and 5
(`outputs/stage8g_resolution/OPENUVS_MODULE_STATUS_REGISTER.csv`) —
NOT the blueprint-numbered Module 5/Module 6 documented in the section
above, which are different, already-implemented components. See
`ARCHITECTURE.md`'s "Modules 3 & 5 addendum" for the full
disambiguation.

- `src/openuvs/protocol_configuration.py` — Module 3. Builds a
  `ProtocolFingerprint` from run metadata (`build_fingerprint()`) and
  classifies two fingerprints' compatibility into this project's
  existing frozen 4-level scheme (`classify_compatibility()`). Every
  returned `CompatibilityVerdict`, at all 4 levels, carries a fixed
  `scope_disclaimer` — "do not treat matching fingerprints as proof of
  scientific equivalence" is enforced structurally, not left to the
  caller to remember.
- `src/openuvs/sensitivity_analysis.py` — Module 5. Nested-bootstrap
  PoR uncertainty estimation (`bootstrap_por_uncertainty()`) and
  per-video aggregation-convention sensitivity sweeps
  (`aggregation_sensitivity_sweep()`), built on top of the already-
  existing, already-validated `human_reference_aggregation.py` and
  `metric_engine.py` — no new mathematical primitive duplicates
  anything those modules already compute. Does not expose a
  split-selection sweep (a binding restriction honored by
  construction, not a gap — see `KNOWN_LIMITATIONS.md` item 26 area).
- `tests/test_protocol_configuration.py` (20 tests),
  `tests/test_sensitivity_analysis.py` (17 tests) — 37 new tests
  total.
- No standalone "UVS Protocol Field Codebook" document exists in this
  project (confirmed by prior-stage audit); the protocol coverage
  matrix this stage produced (`OPENUVS_PROTOCOL_COVERAGE_MATRIX.md`)
  is built from the MVP-register documentation instead, with that
  substitution disclosed there and in `KNOWN_LIMITATIONS.md` item 26.
- CLI: unchanged — no new subcommand was added for either module.

### Running these tests

Same command as always:
```
python3 -m unittest discover -s tests -t . -v
```
Sandbox result (Claude's own cloud container, `h5py` 3.16.0 present,
run against a scaffolded copy of the repository): `Ran 216 tests ...
OK (skipped=6)` — the 37 new Module 3/5 tests had ZERO skips.

**RESOLVED — independently confirmed.** The first native run surfaced
an import-path bug (`KNOWN_LIMITATIONS.md` item 31: the two new test
files originally imported `from openuvs.X import ...` instead of this
project's own `from src.openuvs.X import ...` convention). After the
fix, Nikhil ran the same command natively (macOS, `h5py` present) and
pasted the full transcript: **230 tests, 229 passed, 1 skipped, `OK
(skipped=1)`** — exactly 193 (the prior native baseline) + 37 (the new
Module 3/5 tests, all passing, including both real-data classes). The
1 skip is the same pre-existing, disclosed Stage 2 oracle skip. See
`baseline_m3m5/PYCHARM_NATIVE_M3_M5_TEST_RUN.log` and
`KNOWN_LIMITATIONS.md` item 29.

## What Modules 3/5 do NOT claim

- Not claimed: `aggregation_sensitivity_sweep()`'s S-side (method F1)
  was reproduced against the real 30-row
  `EXPERIMENT2_AGGREGATION_SENSITIVITY.csv` table — only its H-side
  was (20/20 exact matches; see `KNOWN_LIMITATIONS.md` item 27).
- Not claimed: this closes `KNOWN_LIMITATIONS.md` item 10 — reconfirmed
  still fully open this stage, not newly resolved (item 28).
- Confirmed (no longer merely claimed): all 37 Module 3/5 tests were
  independently run and passed on Nikhil's own machine — 230 tests,
  229 passed, 1 pre-existing disclosed skip, `OK (skipped=1)`
  (`KNOWN_LIMITATIONS.md` item 29, resolved; see `baseline_m3m5/
  PYCHARM_NATIVE_M3_M5_TEST_RUN.log`).
- Not claimed: any new CLI command exists for either module.
- Not claimed: a standalone "UVS Protocol Field Codebook" document was
  found or used — none exists; the MVP-register documentation was
  used in its place, disclosed as such.

## Phase 2 addition: Unified Evaluation CLI Integration (`score` command)

**Documentation note:** this section documents two things together
because neither had been synced into this README before: the
`video_evaluation.py` orchestration module (`evaluate_video()` — built
and natively verified in an earlier Phase 2 deliverable, but never
previously named in this file), and the new `score` CLI subcommand
that wires it into `cli.py` (this deliverable). Neither is a new
module in the MVP-register or blueprint sense above — `evaluate_video()`
is additive orchestration over Modules 2/4/5/6, already implemented;
`score` is the CLI's first command that calls it.

- `src/openuvs/video_evaluation.py` — `evaluate_video()`: one function
  that runs the full per-video pipeline (prediction import → reference
  read → S → F → H → PoR/PoH) and returns a `VideoMetricResult`.
  Introduces no new scientific logic of its own — pure orchestration
  over the already-implemented, already-validated Modules 2 (Prediction
  Import), 4 (Metric Engine), 5 (Human-Reference Aggregation), and 6
  (Random Baseline).
- `src/openuvs/cli.py` — one new subcommand, `score`, the CLI's first
  evaluation/scoring command:

  ```bash
  openuvs score \
    --h5 PATH --prediction PATH \
    --method-schema {DSNet,CA-SUM,VASNet-XAI-SUM} \
    --video-id ID --dataset NAME --partition-family NAME --split-index N \
    (--algorithm1-seed INT | --seed-registry PATH) \
    [--eval-metric {avg,max}] [--n-trials N] [--proportion P] \
    [--dataset-reference LABEL] [--output PATH]
  ```

  - **Direct file-path evaluation**: `--h5`/`--prediction` name the
    files directly, the same established pattern the existing `import`
    subcommand already uses — not a `--run-id` lookup against a
    persisted registry (see "What `score` does NOT claim" below).
  - **Supported prediction schemas**: exactly the three
    `import`/`prediction_import.py` already support — `DSNet`,
    `CA-SUM`, `VASNet-XAI-SUM`. No others.
  - **Seed**: required, supplied one of two mutually exclusive ways —
    `--algorithm1-seed INT` directly, or `--seed-registry PATH` to look
    it up via `random_baseline_engine.SeedRegistryReader` (a verbatim
    CSV row lookup on dataset/partition_family/split_index — never
    regenerated or guessed). Omitting both, or giving both, is a hard
    argparse error before any evaluation logic runs.
  - **Evaluation-metric convention**: `--eval-metric {avg,max}` is an
    optional override; omitted, it is auto-derived from `--dataset` via
    the existing, frozen `human_reference_aggregation.
    eval_metric_for_dataset()` table (SumMe→"max", TVSum→"avg"). An
    unrecognized dataset with no override is a hard error, never a
    guess.
  - **Defaults**: `--n-trials` defaults to 100, `--proportion` defaults
    to 0.15 — both are `evaluate_video()`'s own existing frozen
    defaults, exposed as overridable flags rather than hardcoded
    invisibly.
  - **Output**: a human-readable summary (S, F, H, eval_metric, PoR/PoH
    or the engine's own `*_error` text for the documented
    zero-denominator case, seed, n_trials, proportion, n_frames,
    n_segments, n_annotators, both file hashes), followed by the full
    `VideoMetricResult` as JSON via the existing `serialization.
    to_json()` — the same dual-output pattern `import` already uses —
    and optionally written to `--output PATH`.
  - **Error handling**: every exception `evaluate_video()` can raise
    (`PredictionFormatError`, `ReferenceDataError`,
    `RandomBaselineError`, `HumanReferenceError`, `MetricInputError`) is
    caught individually and reported as a clean, named error message
    with exit code 1 — never an uncaught traceback.

- `tests/test_cli.py` — new file (this project had no CLI test file
  before this deliverable), 23 tests: valid invocation and
  argument-to-engine mapping, argument validation, every one of
  `evaluate_video()`'s five exception types, and a dispatch-
  preservation check for all 4 pre-existing subcommands.

### Running these tests

Same command as always:
```
python3 -m unittest discover -s tests -t . -v
```

**Native result (Nikhil's own machine, Python 3.12.0, h5py 3.11.0),
independently confirmed:** `tests.test_cli` alone: `Ran 23 tests ...
OK` (run twice, identical). Full suite: `Ran 297 tests in 3.594s / OK
(skipped=1)` — exactly 274 (the prior native Phase 2 baseline) + 23
(the new `test_cli.py`); the 1 skip is the same pre-existing, disclosed
`test_real_stage8d_oracle_comparison` limitation (`KNOWN_LIMITATIONS.md`
item 10), unrelated to this change, unchanged.

**Real end-to-end evaluation, via the CLI itself, against the Stage
8D oracle:** `openuvs score` was run natively against the real SumMe
`video_22` HDF5 file and its real DSNet prediction file, with
`--algorithm1-seed 31270001`. Result: `S=0.4734111543450064`,
`F=0.37419848440343983`, `H=0.46247478248467633` — an exact match, to
full double-precision digits, to the already-confirmed Stage 8D oracle
for `video_22`; `h5_file_sha256` also matched the previously-confirmed
hash exactly; `eval_metric` correctly auto-derived to `"max"` for
SumMe with no explicit override given. All 4 pre-existing CLI commands
(`register-dataset`, `validate-dataset`, `audit`, `import`) were
smoke-checked and confirmed to still dispatch and behave correctly.

## What `score` does NOT claim

- Not claimed: a `--run-id`-based scoring workflow, as sketched in
  `design/cli/README.md`'s aspirational design (`openuvs score
  --run-id <id> --baseline-trials 100 --seed <seed>`). That design
  assumes a persisted "run" produced by `register-dataset`+`import`
  that can later be looked up by id — no such run/prediction registry
  exists anywhere in this project (`import`'s own `NormalizedScores`
  output is intentionally never persisted; see
  `KNOWN_LIMITATIONS.md` item 13). Building one was out of this
  deliverable's authorized scope, so `score` takes direct file-path
  flags instead, matching `import`'s own established convention. See
  `design/cli/README.md`'s own added note and `KNOWN_LIMITATIONS.md`
  item 32.
- Not claimed: `score` invokes the Reproducibility Auditor
  (`audit.py`'s `audit()`). That function audits a whole-run
  `ProvenanceRecord`/`ProtocolFingerprint` — fields a single
  `evaluate_video()` call has no way to supply without inventing
  values. `score` displays only the provenance fields
  `VideoMetricResult` already carries (both file hashes, seed,
  n_trials, eval_metric). Whole-run provenance auditing remains a
  separate, unconnected command (`audit`).
- Not claimed: this closes `KNOWN_LIMITATIONS.md` item 10 (the Stage 8D
  normalized-score acceptance-oracle gap) — unrelated, still fully
  OPEN, unchanged by this deliverable.
- Not claimed: compatibility with any prediction schema beyond the
  three already supported by `import`/`prediction_import.py` (DSNet,
  CA-SUM, VASNet-XAI-SUM).
- Not claimed: a separate Report Generator (blueprint Module 7) system.
  For this release, `score --output PATH`'s existing JSON output (the
  full `VideoMetricResult` — S/F/H/PoR/PoH plus provenance) is a
  deliberate, scope-frozen decision to serve as the standardized,
  machine-readable evaluation report, rather than building a new
  report-generation system on top of it.
- Not claimed: that this closes the full Section 7 integration-
  connectivity requirement (registry ↔ import ↔ protocol config ↔
  evaluation ↔ metric aggregation ↔ reproducibility audit, all
  connected end-to-end) — `score` connects prediction import through
  to PoR/PoH for one video given directly-supplied files; it does not
  read from or write to the Dataset Registry, and it does not invoke
  the Reproducibility Auditor, for the reasons stated above.

## Quickstart (one real, natively-verified example)

The researcher-facing workflow is a single CLI command, `score`. This
is not a sketch — it is the exact invocation already natively run and
verified on real data (see "Phase 2 addition" above and the Phase 2
sections of `IMPLEMENTATION_CHANGELOG.md`/`TEST_PLAN.md` for the full
pasted output).

1. **Install OpenUVS** (see "## Installation" below for full detail):
   ```bash
   pip install .
   ```
2. **Prepare a supported prediction file** — one of the three
   supported schemas: `DSNet`, `CA-SUM`, `VASNet-XAI-SUM`.
3. **Select the dataset and evaluation configuration** — the dataset
   name, partition family, and split index identify which seed-registry
   row (or direct seed) and evaluation-metric convention apply.
4. **Run `score`:**
   ```bash
   openuvs score \
     --h5 /path/to/eccv16_dataset_summe_google_pool5.h5 \
     --prediction /path/to/video_22_raw_pred.npz \
     --method-schema DSNet \
     --video-id video_22 \
     --dataset SumMe \
     --partition-family DSNet \
     --split-index 0 \
     --algorithm1-seed 31270001 \
     --output result.json
   ```
5. **Read the metrics and the JSON report:** `score` prints a
   human-readable summary (S, F, H, eval_metric, PoR/PoH, seed,
   n_trials, proportion, n_frames/n_segments/n_annotators, both file
   hashes) to the terminal, followed by the full result as JSON; with
   `--output PATH` it also writes that same JSON to disk. That JSON
   file **is** this release's standardized, machine-readable evaluation
   report — no separate report-generation step exists or is needed for
   this release (see "What `score` does NOT claim" above).

## Installation

OpenUVS can be installed as a Python package from this source tree. The
package currently implements the dataset registry, prediction import,
protocol configuration, metric engine, sensitivity analysis, and
reproducibility-auditing components to the extent documented in the
module status register.

### Install in an isolated environment

    python3 -m venv .venv
    source .venv/bin/activate
    pip install .

This installs the package with its required runtime dependencies,
`numpy` and `h5py` — `h5py` is required (not optional) as of this
release, since HDF5-based evaluation (`score`, and prediction import
against DSNet/CA-SUM/VASNet-XAI-SUM's HDF5-backed reference data) is
part of the core, researcher-facing workflow, not an optional add-on.

### Verify the installation

    python3 -c "import openuvs; print(openuvs.__version__)"
    openuvs --help

### Using the package

    from openuvs.metric_engine import compute_video_metric, VideoMetricRecord
    from openuvs.prediction_import import import_predictions
    from openuvs.registry import DatasetRegistry

### Command-line interface

The installed `openuvs` command exposes five subcommands:

- `register-dataset`
- `validate-dataset`
- `audit`
- `import`
- `score` — evaluate one video's prediction against its HDF5 reference
  data and report S/F/H/PoR/PoH (see "Phase 2 addition" above for the
  full flag reference and example).

Run `openuvs <command> --help` for command-specific options.

### Current limitations

- Prediction import and evaluation (`score`) support exactly three
  validated schemas: DSNet, CA-SUM, and VASNet-XAI-SUM.
- `score` evaluates one video at a time from directly-supplied files;
  there is no `--run-id`-based workflow against a persisted run/
  prediction registry, and no CLI command connects the Dataset
  Registry, prediction import, protocol configuration, evaluation, and
  the Reproducibility Auditor into one end-to-end invocation (see
  "What `score` does NOT claim" above).
- The blueprint Module 7 ("Report Generator") as a separate
  report-generation system is not implemented and is not planned for
  this release — `score --output PATH`'s existing JSON output is this
  release's standardized, machine-readable evaluation report (see
  "What `score` does NOT claim" above).
- There is no GUI or web platform; the researcher-facing interface for
  this release is the `score` CLI command (see "## Quickstart" above).
- Public licensing and third-party redistribution review remain pending.
- Dataset redistribution rights have not yet been verified.
- The historical normalized-score oracle limitation remains open
  (see `KNOWN_LIMITATIONS.md`, Item 10).
