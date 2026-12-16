# Architecture — OpenUVS

> **Current-state summary (v1.0.0, 2026-12-15).** All modules described in
> the root `README.md`'s "What OpenUVS does" section are implemented:
> Dataset Registry, Prediction Import, Human-Reference Aggregation,
> Random-Baseline generation, Metric Engine, Protocol Configuration,
> Sensitivity Analysis, Reproducibility Auditor, and the `video_evaluation`
> / `score` CLI orchestration. The directory layout below also predates
> this release's reorganization — historical reports now live under
> `Phase 1 (Core Toolkit and Packaging)/internal_archive/`, Phase 4 evidence under `Phase 4 (Validation and Release Evidence)/reports/phase4/`, and dev
> scripts under `project/scripts/`; see the root README's "Directory map" for the
> current layout. The rest of this document is the stage-by-stage
> architectural record as each module was added, kept for historical
> accuracy — it is not a description of only "Stage 1".

# Architecture — OpenUVS Implementation Stage 1

## Directory tree (implemented + design, Stage 1 state)

```
open_uvs_mvp/
  README.md                        <- updated this stage
  ARCHITECTURE.md                  <- this file
  DATASET_REGISTRY_SPEC.md
  REPRODUCIBILITY_AUDITOR_SPEC.md
  TEST_PLAN.md
  IMPLEMENTATION_CHANGELOG.md
  KNOWN_LIMITATIONS.md
  IMPLEMENTATION_MANIFEST.json
  PRE_IMPLEMENTATION_INSPECTION_REPORT.md
  baseline/
    PRE_IMPLEMENTATION_PROTECTED_FILE_VERIFICATION.log
    POST_IMPLEMENTATION_PROTECTED_FILE_VERIFICATION.log   <- written at stage close
    PYCHARM_INDEPENDENT_TEST_RUN.log
  baseline_1_1/                                            <- Stage 1.1
    PRE_STAGE1_1_SOURCE_BASELINE.txt
    PRE_STAGE1_1_RESEARCH_OUTPUT_VERIFICATION.log
    POST_STAGE1_1_RESEARCH_OUTPUT_VERIFICATION.log
  STAGE1_1_INSPECTION_REPORT.md                            <- Stage 1.1
  STAGE1_1_FINAL_REPORT.md                                 <- Stage 1.1
  src/
    openuvs/
      __init__.py
      models.py            # dataclasses + enums: shared data model
      hashing.py            # sha256_file(), sha256_bytes()
      serialization.py      # to_json() - deterministic dataclass -> JSON
      registry.py           # DatasetRegistry, DatasetRegistryError
      audit.py               # audit(), current_environment_fingerprint()
      store.py               # Stage 1.1: write_registry_snapshot()/read_registry_snapshot(), RegistryStoreError
      cli.py                 # argparse entry point (register-dataset / validate-dataset / audit; --store added Stage 1.1)
  tests/
    __init__.py
    fixtures.py              # synthetic dataset-directory builders
    test_dataset_registry.py        (13 tests)
    test_reproducibility_auditor.py (15 tests)
    test_registry_persistence.py    (27 tests, Stage 1.1)
  Phase 1 (Core Toolkit and Packaging)/design/                     <- UNCHANGED from Stage 8G Part H (5 un-implemented modules)
    data_model/README.md
    api/README.md
    cli/README.md
    Phase 4 (Validation and Release Evidence)/reports/README.md
    tests/README.md
```

## Module interactions (implemented modules only)

```
models.py  <-- (no dependencies; pure data definitions)
   ^  ^
   |  |
hashing.py |
   ^       |
   |       |
registry.py    audit.py
   ^              ^
   |              |
   +------ cli.py-+
```

- `models.py` has no dependency on any other module in this package -
  every other file imports data structures from it.
- `hashing.py` depends only on the standard library (`hashlib`,
  `pathlib`).
- `registry.py` depends on `models.py` and `hashing.py`.
- `audit.py` depends on `models.py` and, optionally at call time, on a
  `DatasetRegistry` instance from `registry.py` (passed in by the
  caller, not imported/instantiated internally - this keeps `audit.py`
  testable without a registry at all, which is exercised directly by
  `test_no_registry_supplied_is_indeterminate`).
- `serialization.py` depends only on the standard library
  (`dataclasses`, `json`, `enum`) and is used by both `registry.py`'s
  and `audit.py`'s callers (not imported by `registry.py`/`audit.py`
  themselves - kept as a separate concern per the brief's
  "separate... report generation" architecture requirement).
- `cli.py` is the only file that imports both `registry.py` and
  `audit.py` together, plus `serialization.py` for file output. No
  circular dependency exists anywhere in this graph.

This matches the one-direction dependency rule stated in
`OPENUVS_IMPLEMENTATION_READINESS.md`'s original 7-module design
(registry and import have no dependencies; audit depends on registry
and import), scoped down to the two modules actually implemented this
stage.

## What is explicitly NOT in this architecture

- No database server, web server, or GUI (per the brief's
  constraint — a lightweight local implementation was sufficient for
  both modules).
- No network access anywhere in `src/openuvs/`.
- No hard-coded personal machine paths anywhere in `src/openuvs/` —
  all paths are supplied by the caller (CLI arguments or test
  fixtures), never hard-coded.
- No import from, or reference to, any file in
  `outputs/stage8a_*` through `outputs/stage8f_*` or any original
  dataset/checkpoint file. Those are cited only in documentation
  (prose, file paths in comments) as the correctness target this
  stage's design was grounded in — never as a runtime dependency.


## Stage 1.1 addition: persistence module and its dependencies

```
models.py  <-- (unchanged; still no dependencies)
   ^  ^  ^
   |  |  |
hashing.py |  |
   ^       |  |
   |       |  |
registry.py    audit.py
   ^  |
   |  +--(lazy import, avoids circular dep)-->  store.py --> models.py
   |
   +------ cli.py (now also passes --store through to registry.save/load)
```

- `store.py` is new and standalone: it depends only on `models.py`
  (for the dataclasses/enums it serializes) and the standard library
  (`json`, `os`, `tempfile`, `pathlib`). It does **not** import
  `registry.py` at module load time — `read_registry_snapshot()`
  imports `DatasetRegistry` from `.registry` lazily, inside the
  function body, specifically to avoid a circular import (`registry.py`
  imports `store.py` for its `save`/`load` wrapper methods; `store.py`
  needs to construct a `DatasetRegistry` when loading). This keeps the
  existing one-direction dependency rule intact: `store.py` is a leaf
  module with respect to `models.py`, and the one edge back to
  `registry.py` is resolved at call time, not at import time.
- `registry.py`'s three new methods (`save`, `load`, `export_snapshot`)
  are thin wrappers that delegate immediately to `store.py` — all
  format/schema/atomicity/corruption-handling logic lives in
  `store.py`, not in `registry.py`. This preserves the stage 1
  separation-of-concerns principle: `registry.py` owns in-memory
  registration/validation logic; it still has no knowledge of JSON
  file layout.
- `cli.py`'s only change is a new, optional `--store PATH` argument on
  three existing subcommands, each of which now calls
  `DatasetRegistry.load`/`.save` around its existing logic when
  `--store` is given. No new subcommand was added; no existing
  argument changed meaning.

No circular dependency exists anywhere in this graph: the one edge
that would otherwise be circular (`store.py` needing `DatasetRegistry`
to build a return value) is broken by deferring that import to inside
the function that needs it.

## Stage 2 addition (Module 2: Prediction Import)

A new, independent module was added: `src/openuvs/prediction_import.py`
(public API `import_predictions()`, exception `PredictionFormatError`)
plus two small additions to `models.py` (`MethodSchema` enum,
`NormalizedScores` dataclass — both pure stdlib, no third-party
dependency). Nothing in Stage 1/1.1's existing classes, methods, or
signatures (`DatasetRegistry`, `AuditReport`, `store.py`, `hashing.py`,
`serialization.py`, the `register-dataset`/`validate-dataset`/`audit`
CLI commands) was modified.

```
models.py (stdlib only; now also defines MethodSchema, NormalizedScores)
   ^  ^  ^                                    ^
   |  |  |                                    |
hashing.py |  |                     prediction_import.py --(lazy h5py import,
   ^       |  |                           |                 inside function
   |       |  |                           |                 bodies only)
registry.py    audit.py                   |
   ^  |                                    |
   |  +--(lazy import)--> store.py         |
   |                                       |
   +------ cli.py <-----------------------+ (new "import" subcommand only)
```

- `prediction_import.py` is the ONLY file in this package with a
  third-party dependency (`h5py`, `numpy`) — both already present in
  this project's own environment (`outputs/stage8d_experiment1/
  project/scripts/score_experiment1.py` imports both during real Stage 8D
  execution). `h5py` is imported lazily, inside function bodies, not
  at module top level — importing `prediction_import.py` itself never
  requires `h5py` to be installed; only calling `import_predictions()`
  (or the internal `_read_h5_video_group`) does. This mirrors Stage
  8D's own `score_experiment1.py` convention (imports `h5py` inside
  `main()`, not at module top).
- `prediction_import.py` imports `hashing.sha256_file` (for
  provenance) and `models.MethodSchema`/`NormalizedScores`. It does
  **not** import `registry.py`, `store.py`, `audit.py`, or `cli.py`,
  and none of those import it back — `NormalizedScores` is never
  registered with or derived from `DatasetRegistry` (frozen decision
  #3 of the Stage 2 authorization).
- **Why a port, not an import, of Stage 8D's normalization functions**:
  this project's binding rule (below, unchanged since Stage 1) is that
  no file under `src/openuvs/` may import from, or hold a runtime
  dependency on, any file under `outputs/stage8a_*` through
  `outputs/stage8f_*`. `real_data_scoring.py`'s
  `upsample_scores()`/`frame_scores_to_seg_scores()` live inside that
  protected area. `prediction_import.py` therefore PORTS these two
  functions verbatim (byte-for-byte identical logic, cited to their
  exact source) as private functions `_upsample_scores()`/
  `_frame_scores_to_seg_scores()`, rather than importing them — the
  same strategy Stage 1 used for hashing (its own `hashing.py`, never
  an ad hoc import from an `outputs/` script).
- `cli.py`'s only change is one new subcommand (`import`), independent
  of the three existing registry-backed subcommands and their
  `--store` machinery. No scoring/metric command was added.

No circular dependency was introduced. No existing module's dependency
edges were changed — only new edges were added (`cli.py` ->
`prediction_import.py`; `prediction_import.py` -> `hashing.py`,
`models.py`).

## What is explicitly NOT in this architecture (Stage 2 addendum)

The binding rule stated in Stage 1 — **no file under `src/openuvs/`
imports from, or references at runtime, any file under
`outputs/stage8a_*` through `outputs/stage8f_*`** — is unchanged and
was the deciding constraint behind the port-not-import design above.
It continues to apply to every future module (3 through 7).


## Module 4 addendum (Metric Engine)

`src/openuvs/metric_engine.py` is a new, additive module. Its
dependency graph:

```
metric_engine.py (stdlib + numpy only)
   ^
   +-- imports .serialization (to_json) — the project's existing
   |   generic, deterministic dataclass serializer. No new
   |   serialization format was introduced.
   |
   +-- imports NOTHING from models.py, registry.py, store.py,
       audit.py, prediction_import.py, or cli.py — Module 4 has no
       runtime dependency on any other openuvs module's data types.
       `VideoMetricRecord` is its own, independent input type (per
       the authorizing brief's Part B3: Module 4 must not require
       `NormalizedScores` as its sole input, since `NormalizedScores`
       cannot supply S/F/H).
```

`cli.py` is **unmodified** — no scoring/metric subcommand was added
(a disclosed design decision; see `KNOWN_LIMITATIONS.md` item 19).

**Why PoR/PoH are PORTED, not imported, from `outputs/stage8b_por_poh/
por_poh.py`:** the binding rule stated below (unchanged since Stage 1)
— no file under `src/openuvs/` may import from, or hold a runtime
dependency on, any file under `outputs/stage8a_*` through
`outputs/stage8f_*` — applies to `por_poh.py` exactly as it applied to
Stage 2's normalization functions. `metric_engine.py` therefore PORTS
`por()`/`poh()` (private functions `_por()`/`_poh()`), preserving the
exact formula and the exact zero-denominator-raises convention,
cited to their precise source — the identical strategy
`prediction_import.py` already uses and discloses for its own ported
Stage 8D normalization functions (see this document's Stage 2
section, "Why a port, not an import", above). This single strategy is
now used twice in this project for the same underlying reason; a
third such case should follow the identical pattern.

One documented adaptation from the ported source: `por_poh.py`'s
`por()`/`poh()` accept scalar OR broadcastable array-like S/F/H and
validate NaN/Inf/range inline on every call. `metric_engine.py`'s
`_por()`/`_poh()` operate on scalars only, because Module 4's own
input model (`VideoMetricRecord` + `_validate_record()`) already
performs that exact range/finiteness validation once, before either
function is ever called — the array/broadcast machinery of the
original is therefore not needed here. This is a documented, justified
adaptation per the authorizing brief's Part B2 ("Do not blindly copy
... if the existing architecture has a more appropriate equivalent"),
not an independent redefinition of the formula itself.

No existing module's dependency edges were changed. No circular
dependency was introduced.

## Modules 5 & 6 addendum (Human-Reference Aggregation & Random Baseline)

**Naming note — read this before anything else in this section.** This
project's own MVP module register (`outputs/stage8g_resolution/
OPENUVS_MODULE_STATUS_REGISTER.csv`, protected, unmodified) and this
document's own `Phase 1 (Core Toolkit and Packaging)/design/api/README.md` assign MVP module IDs 5 and 6 to
**Sensitivity analysis** (`bootstrap_por_uncertainty()`,
`aggregation_sensitivity_sweep()`) and the **Reproducibility auditor**
(`audit_reproducibility()` — already implemented since Stage 1 as
`src/openuvs/audit.py`), respectively. The "Module 5" and "Module 6"
implemented by this addendum are a COMPLETELY DIFFERENT pair of
components, named instead for their position in the separate,
blueprint-numbered 8-module IEEE-manuscript design (the same blueprint
numbering Module 4's own docstring and `KNOWN_LIMITATIONS.md` item 15
already referenced as "blueprint M5"/"blueprint M6"). To avoid
colliding with the MVP register's own IDs 5/6, the two new source
files below are named by blueprint identity only —
`human_reference_aggregation.py` and `random_baseline_engine.py` —
never `module5.py`/`module6.py`. See `Phase 1 (Core Toolkit and Packaging)/design/api/README.md`'s own
disambiguation note (added alongside this one) for the second half of
this documentation requirement. This naming choice, not a change to
the protected CSV, is how the authorizing brief's "resolve the M5
ownership/cross-reference gap explicitly in the documentation, do not
silently reinterpret existing specifications" instruction is satisfied.

### `src/openuvs/human_reference_aggregation.py` (blueprint M5)

```
human_reference_aggregation.py (stdlib + numpy only)
   ^
   +-- imports NOTHING from models.py, registry.py, store.py, audit.py,
       prediction_import.py, metric_engine.py, or cli.py. A leaf
       module with no intra-package dependency of its own.
```

Owns: per-reference avg/max aggregation (general primitive, usable to
score ANY prediction against a reference set) and leave-one-out
human-reference upper-bound (H) construction. Does NOT own keyshot
selection, the knapsack, random-baseline generation, or PoR/PoH.

**Why PORTED, not imported**, from `outputs/stage8d_experiment1/
project/scripts/real_data_scoring.py`'s `get_summ_f1score_real()` and
`compute_human_upper_bound_f1()`: the same binding import-boundary
rule cited above for Module 4 and Stage 2 applies identically. The
frozen SumMe=Maximum / TVSum=Average convention (confirmed, not
invented, by direct inspection of `outputs/stage8d_experiment1/
project/scripts/score_experiment1.py`'s `eval_metric_for()`) is recorded as a
fixed lookup table, never re-derived from first principles.

### `src/openuvs/random_baseline_engine.py` (blueprint M6)

```
random_baseline_engine.py (stdlib + numpy only)
   ^
   +-- imports .human_reference_aggregation (aggregate_reference_f1) —
   |   the ONLY intra-package dependency of either new module, chosen
   |   to avoid a duplicate re-implementation of per-reference F1
   |   scoring (the authorizing brief's explicit instruction against
   |   "duplicate implementations of existing mathematical functions
   |   without documented justification").
   |
   +-- imports NOTHING from models.py, registry.py, store.py, audit.py,
       prediction_import.py, metric_engine.py, or cli.py.
```

Owns: summary-budget calculation (15% frozen proportion), knapsack-
based keyshot selection (reusable for both random and real summaries),
and the random-trial Algorithm-1 procedure (single-Generator-seeded-
once, 100 sequential trials). Does NOT own PoR/PoH, human-reference
aggregation/leave-one-out, or model inference/score normalization.

**Why PORTED, not imported**, from `outputs/stage8b_por_poh/
random_baseline.py`'s `knapsack_select()` (verbatim DP-solver port)
and `outputs/stage8d_experiment1/scripts/real_data_scoring.py`'s real-
pipeline trial mechanics (`capacity = int(n_frames * proportion)`, the
inline `(1000 * rng.random(n_segments)).astype(int64)` random-score
draw, and the real `run_algorithm1_real()`'s never-reseed-per-trial
loop): same binding rule as above. One documented adaptation:
`compute_summary_budget()` uses the REAL pipeline's
`int(n_frames * proportion)` capacity convention, not Stage 8B's
separate synthetic-only segment-length-sum convention — the two were
never the same function, and this module follows the convention that
matches the real, already-executed pipeline it is meant to extend.

### Integration confirmed (no circular dependency)

`tests/test_integration_m5_m6_m4.py` builds one synthetic video's full
S/F/H → `VideoMetricRecord` → `compute_video_metric()` pipeline, using
real M5/M6 outputs as M4's input, and separately confirms by direct
module inspection that `metric_engine.py` holds no dependency on
either new module, that `human_reference_aggregation.py` holds no
dependency on `random_baseline_engine.py`, and that
`random_baseline_engine.py`'s only intra-package dependency is the one
documented above. No existing module's dependency edges were changed.

## Modules 3 & 5 addendum (Protocol Configuration & Sensitivity Analysis)

**Naming note — read this before anything else in this section.**
These are **MVP-register module IDs 3 and 5**
(`outputs/stage8g_resolution/OPENUVS_MODULE_STATUS_REGISTER.csv`,
protected, unmodified), the SAME numbering scheme that assigns IDs 5/6
to the components the previous addendum (above) implements under
their blueprint names. To avoid any further collision between the
MVP-register numbering and the blueprint numbering, the two new source
files below are named by function only — `protocol_configuration.py`
and `sensitivity_analysis.py` — never `module3.py`/`module5.py`. No
standalone "UVS Protocol Field Codebook" document exists anywhere in
this project (confirmed by `outputs/stage8g_resolution/
PREREGISTRATION_RECOVERY_REGISTER.csv`'s own source row S5, an
exhaustive prior search); the per-field requirements these two modules
satisfy are instead drawn from `OPENUVS_MVP_REQUIREMENT_FREEZE.md`
(Modules 3 and 5 sections), `Phase 1 (Core Toolkit and Packaging)/design/api/README.md`'s Module 3/Module 5
signature proposals, and `OPENUVS_COMPATIBILITY_RULES.md`/
`OPENUVS_PROTOCOL_FINGERPRINT_SCHEMA.json`/`OPENUVS_DATA_MODEL.md` —
all pre-existing, protected documents, unmodified by this addendum.

### `src/openuvs/protocol_configuration.py` (MVP-register Module 3)

```
protocol_configuration.py (stdlib only)
   ^
   +-- imports models.ProtocolFingerprint (ADDITIVELY extended, not
       replaced — see below) and the new models.CompatibilityVerdict.
       Imports NOTHING from registry.py, store.py, audit.py,
       prediction_import.py, metric_engine.py,
       human_reference_aggregation.py, random_baseline_engine.py, or
       cli.py.
```

Owns: building a `ProtocolFingerprint` from a run's metadata
(`build_fingerprint()`) and classifying two fingerprints' compatibility
into the project's existing frozen 4-level scheme
(`classify_compatibility()`). Does NOT own run execution, metric
computation, or any claim that matching fingerprints imply scientific
equivalence — the binding constraint "do not treat matching
fingerprints as proof of scientific equivalence"
(`OPENUVS_MVP_REQUIREMENT_FREEZE.md`, Module 3) is enforced by
attaching a fixed `scope_disclaimer` string to every `CompatibilityVerdict`
this module ever returns, at all 4 levels, with no code path that
omits it.

**Why the existing `ProtocolFingerprint` dataclass (Stage 1) is
reused, not replaced**: `models.py` already defined
`ProtocolFingerprint`/`REQUIRED_FINGERPRINT_FIELDS` for Stage 1's
Reproducibility Auditor. Rather than inventing a second, parallel
fingerprint type for Module 3 (which `classify_compatibility()` would
then have to reconcile with the first), this addendum extends the
existing dataclass additively: two new optional fields,
`random_baseline_algorithm: Optional[str] = None` and
`random_baseline_budget_rule: Optional[str] = None`, both defaulting to
`None` so every existing caller of `ProtocolFingerprint` (`audit.py`,
its tests) continues to construct it exactly as before, unmodified.
These two fields exist because `classify_compatibility()`'s Level 4
rule (fixed, random-baseline-algorithm or budget-rule mismatch forces
"NOT COMPARABLE") needs them and Stage 1's original fingerprint, built
only for the Reproducibility Auditor's narrower purpose, never carried
them.

### `src/openuvs/sensitivity_analysis.py` (MVP-register Module 5)

```
sensitivity_analysis.py (stdlib + numpy only)
   ^
   +-- imports .human_reference_aggregation (aggregate_reference_f1,
   |   compute_human_reference_upper_bound) and .metric_engine
   |   (VideoMetricRecord, compute_video_metric) — both ALREADY
   |   EXISTING, ALREADY-VALIDATED modules from the blueprint M5/M6
   |   addendum above. No new mathematical primitive duplicates
   |   anything either of those already computes.
   |
   +-- imports NOTHING from models.py, registry.py, store.py,
       audit.py, prediction_import.py, protocol_configuration.py, or
       cli.py.
```

Owns: nested-bootstrap PoR uncertainty estimation
(`bootstrap_por_uncertainty()`) and per-video aggregation-convention
sensitivity sweeps (`aggregation_sensitivity_sweep()`). Does NOT own a
split-selection sweep — `OPENUVS_MVP_REQUIREMENT_FREEZE.md`'s binding
restriction for this module ("Must not expand to a split-selection
sweep") is honored by construction: `aggregation_sensitivity_sweep()`'s
signature has no split-index-list or split-set parameter, only a
single scalar `split_index` passed through for provenance, confirmed
by `test_no_split_selection_dimension_is_exposed`
(`inspect.signature`-based, not just a docstring claim).

**Why PORTED, not imported**, from `outputs/stage8b_por_poh/
bootstrap.py`'s `nested_bootstrap_por()`: the same binding
import-boundary rule cited throughout this document (no file under
`src/openuvs/` may import from, or hold a runtime dependency on, any
file under `outputs/stage8a_*` through `outputs/stage8f_*`) applies
here identically. `_nested_bootstrap_por()` is a verbatim port of the
original's resampling logic, confirmed to reproduce
`outputs/stage8e_strengthening/DSNET_POR_UNCERTAINTY.csv`'s published
point estimates and CI bounds to the full double-precision digits
printed there (see `KNOWN_LIMITATIONS.md`, Modules 3 & 5 section).

**Why `aggregation_sensitivity_sweep()` recomputes BOTH S and H per
convention**: direct inspection of `outputs/stage8e_strengthening/
EXPERIMENT2_AGGREGATION_SENSITIVITY.csv` shows the method's own score
(S), not only the human upper bound (H), changes between the
avg/max columns — both the predicted-summary score and the
leave-one-out human upper bound use the SAME per-reference aggregation
convention. `aggregation_sensitivity_sweep()` therefore calls
`aggregate_reference_f1()` for S and
`compute_human_reference_upper_bound()` for H on every convention
requested, while F (the random-baseline denominator) is
convention-independent and held fixed — exactly mirroring
`compute_dsnet_nested_bootstrap.py`'s and
`real_data_scoring.py`'s own real-pipeline construction, not an
independently invented design.

**Disclosed signature deviation from `Phase 1 (Core Toolkit and Packaging)/design/api/README.md`'s Module 5
proposal**: that document's own proposed signatures
(`bootstrap_por_uncertainty(video_scores: list[float], ...)` and
`aggregation_sensitivity_sweep(run: RunRecord, conventions: list[str])
-> list[MetricResult]`) do not carry enough information to perform the
documented computation — a single flat `video_scores` list cannot
supply nested-bootstrap's required per-split S values AND per-split-
per-trial F1 arrays, and `RunRecord`/`MetricResult` are undefined
anywhere in this project. This implementation's actual signatures
(`bootstrap_por_uncertainty(split_S, split_trial_f1s, ...)` and
`aggregation_sensitivity_sweep(*, video_id, method, dataset,
partition_family, split_index, pred_summary, reference_summaries, F,
conventions, **extra_record_fields)`) are the minimal concrete ones
that can actually be computed and tested. `Phase 1 (Core Toolkit and Packaging)/design/api/README.md`
itself is left unmodified (per its own stated nature, "Signatures
Only — No Implementation", a historical record) — the deviation is
disclosed in this document and in the module's own docstring, not
silently reconciled by editing the original spec, following the exact
precedent Module 4 already established for its own disclosed
`compute_por()`/`compute_human_upper_bound_f1()` naming correction.

### Integration confirmed (no circular dependency)

`protocol_configuration.py` and `sensitivity_analysis.py` import from
each other's sibling modules in only one direction each (as diagrammed
above) and from no file outside `src/openuvs/`. Neither imports the
other. No existing module's dependency edges (Stage 1/1.1/2, Module 4,
or the blueprint M5/M6 addendum) were changed by adding these two
files.

## Phase 2 addendum (Unified Evaluation CLI Integration — `score` command)

**Documentation note:** `src/openuvs/video_evaluation.py`
(`evaluate_video()`) was implemented and natively verified in an
earlier Phase 2 deliverable but was never added to this document — a
genuine pre-existing documentation gap, closed here alongside the new
CLI work, not a reinterpretation of anything about that module's own
scope or verification status.

```
video_evaluation.py (stdlib + numpy only)
   ^
   +-- imports .prediction_import (import_predictions), .human_reference_aggregation
   |   (aggregate_reference_f1, compute_human_reference_upper_bound,
   |   eval_metric_for_dataset), .random_baseline_engine
   |   (run_random_baseline, compute_summary_budget,
   |   select_keyshot_summary), .metric_engine (VideoMetricRecord,
   |   compute_video_metric) — every existing, already-validated
   |   Module 2/4/5/6 primitive it needs. Introduces no new scientific
   |   logic of its own; pure orchestration.
   |
   +-- imports NOTHING from models.py, registry.py, store.py, audit.py,
       protocol_configuration.py, sensitivity_analysis.py, or cli.py.

cli.py (Phase 2: one new subcommand, `score`)
   ^
   +-- NEW edge: imports .video_evaluation (evaluate_video,
   |   ReferenceDataError), .random_baseline_engine
   |   (SeedRegistryReader, RandomBaselineError), .human_reference_aggregation
   |   (eval_metric_for_dataset, HumanReferenceError), .metric_engine
   |   (MetricInputError) — all four new to cli.py; previously cli.py
   |   depended only on models.py, registry.py, audit.py,
   |   serialization.py, and prediction_import.py.
   |
   +-- the 4 pre-existing subcommands and their own imports are
       unchanged.
```

`score`'s `_cmd_score()` resolves two "frozen protocol" inputs before
calling `evaluate_video()` once: `algorithm1_seed`, either directly
from a flag or looked up via `random_baseline_engine.
SeedRegistryReader.get_algorithm1_seed()` (verbatim CSV row lookup,
never regenerated or guessed); and `eval_metric`, either an explicit
override or auto-derived from `--dataset` via
`human_reference_aggregation.eval_metric_for_dataset()`'s existing
frozen table. Neither resolution duplicates any existing module's
logic — both call directly into the functions that already own that
decision.

**Why `score` takes direct file-path flags, not the `--run-id`
workflow `Phase 1 (Core Toolkit and Packaging)/design/cli/README.md` sketches**: that design assumes a
persisted run produced by `register-dataset`+`import` that can later
be looked up by id. No such run/prediction registry exists anywhere in
this project — `import`'s own `NormalizedScores` output is
intentionally never persisted (`KNOWN_LIMITATIONS.md` item 13: "No
'prediction store' analogous to Stage 1.1's `DatasetRegistry` store
exists"). Building one was out of this deliverable's authorized scope
(it would be a new, unrelated persistence module). `score` therefore
takes the same direct file-path flags `import` already established
(`--h5`/`--prediction`/`--method-schema`/`--video-id`), plus the
additional identity/protocol flags `evaluate_video()` itself requires.
This is a disclosed, documented deviation from the design sketch, not
a silent reinterpretation — the same kind of disclosed deviation
Module 5's addendum above already established a precedent for.

**Why `score` does not call `audit.py`'s `audit()`**: that function
audits a whole-run `ProvenanceRecord`/`ProtocolFingerprint`
(`split_set_hash`, `checkpoint_hash`, `aggregation_convention`,
`software_version`, etc.) — fields a single `evaluate_video()` call has
no way to supply without inventing values, which this deliverable's
governing instructions explicitly forbid. `score` instead displays the
provenance fields `VideoMetricResult` already carries (both file
hashes, seed, n_trials, eval_metric). Whole-run provenance auditing
remains the separate, unconnected `audit` subcommand, unchanged.

No existing module's dependency edges were changed by this addendum —
only new edges were added (`cli.py` -> `video_evaluation.py`,
`random_baseline_engine.py`, `human_reference_aggregation.py`,
`metric_engine.py`). No circular dependency was introduced.
files.


## Version 1.0.0 addendum (ecosystem layer)

Added without changing any earlier module (except a two-line hook in `cli.py`):

```
ecosystem_common.py     identifiers, canonical JSON, SHA-256, atomic writes
adapters.py             adapter registry (three built in)
model_registry.py       model metadata records
submissions.py          structural validation of prediction sets
protocol_registry.py    immutable versioned protocol profiles
compatibility.py        fully / partially / not comparable
batch.py                per-video evaluation over a submission
experiment_registry.py  hash-verified experiment records
comparison.py           comparison reports, no ranking
ecosystem_cli.py        seven new commands
```

Data flow: model + adapter -> submission -> (protocol) -> batch run (uses the existing engine) -> experiment record -> comparison report. See `Phase 3 (Models, Protocols and Experiments)/ECOSYSTEM.md`.
