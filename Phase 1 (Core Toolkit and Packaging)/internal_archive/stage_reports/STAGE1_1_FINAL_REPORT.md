# Stage 1.1 Final Report — File-Backed Dataset Registry Persistence

**Authorization scope:** "Stage 1.1: File-Backed Dataset Registry
Persistence only" — explicitly limited to adding persistence to the
existing Dataset Registry. No Prediction Import, Metric Engine, model
inference/training/evaluation, or expansion into any other OpenUVS
module was performed, per the brief's own constraints.

**Final status: COMPLETE** — including independent re-verification
of all 55 tests (28 original + 27 new) on Nikhil's actual
PyCharm-configured machine.

---

## A. Inspection findings

Full detail in `STAGE1_1_INSPECTION_REPORT.md` (written before any
Stage 1.1 code was written). Summary:

- Stage 1's `DatasetRegistry` was confirmed in-memory only: every CLI
  invocation started a fresh, empty registry; no status, timestamp, or
  validation-history data survived between process invocations. Only a
  bare `DatasetManifest` round-tripped, via manually-passed manifest
  JSON files (`--manifest-out`/`--manifest-in`), and even that carried
  none of the richer `RegistryRecord` state (status, timestamps, last
  validation report).
- Stage 1's existing serialization convention (`dataclasses.asdict()`
  + Enum-aware `default=` handler + `sort_keys=True`, from
  `serialization.py`) and hashing convention (`hashing.sha256_file`,
  1 MiB chunked reads) were confirmed reusable without modification.
- `KNOWN_LIMITATIONS.md` had already identified this exact gap as
  Stage 1's own proposed future work: "a persistent, file-backed
  registry store (e.g. one JSON file per dataset under a `.openuvs/`
  directory)."
- Decision reached: a new, standalone `store.py` module (kept separate
  from `registry.py`'s in-memory logic, per the existing
  separation-of-concerns architecture), plus three thin wrapper
  methods added to `DatasetRegistry` itself. No schema evolution of
  `models.py`'s dataclasses was needed — Stage 1.1's JSON schema is a
  persistence format for the unchanged data model, not a change to it.

## B. Persistence architecture

- **New module:** `src/openuvs/store.py`. Depends only on `models.py`
  and the standard library (`json`, `os`, `tempfile`, `pathlib`).
- **Storage format** (`SCHEMA_VERSION = 1`): a single JSON file,
  top-level keys exactly `{"schema_version", "datasets"}`. Each
  dataset entry carries the full `RegistryRecord` state: identity,
  manifest (with every `FileEntry`'s path/hash/size), status,
  `registered_at`, `last_validated_at`, and the full
  `last_validation_report` if one exists. Datasets are sorted by
  `(dataset_name, dataset_version)`; all dict keys are sorted
  (`sort_keys=True`); 2-space indent — identical determinism
  convention to Stage 1's own `serialization.to_json`.
- **Public API added to `DatasetRegistry`** (all three are thin
  wrappers delegating to `store.py`; no existing method's signature
  changed):
  - `save(path)` — write the full registry state to `path`.
  - `load(path)` (classmethod) — read a registry from `path`; returns
    a fresh empty registry if `path` doesn't exist.
  - `export_snapshot()` — the same deterministic dict `save()` would
    write, but in memory, no file I/O.
- **Public functions in `store.py`:** `write_registry_snapshot(registry,
  path)`, `read_registry_snapshot(path)`, `registry_to_payload(registry)`.
- **Exception type:** `store.RegistryStoreError` — distinct from the
  existing `registry.DatasetRegistryError`, raised for any structural
  problem reading a store file (never for a missing one — that is the
  documented non-error case).

## C. API changes

No existing public method's signature changed. Three new methods were
added to `DatasetRegistry` (`save`, `load`, `export_snapshot`, detailed
in section B). `cli.py` gained one new optional argument,
`--store PATH`, on three existing subcommands
(`register-dataset`, `validate-dataset`, `audit`); every existing CLI
argument's meaning is unchanged, and omitting `--store` reproduces
Stage 1's exact original CLI behavior.

## D. Test results

**Original Stage 1 tests:** all 28 re-run, unmodified, and all still
pass (`tests/test_dataset_registry.py` — 13 tests;
`tests/test_reproducibility_auditor.py` — 15 tests).

**New Stage 1.1 tests:** 27 new tests in
`tests/test_registry_persistence.py`, across four categories:

| Category | Count | Result |
|---|---|---|
| Persistence (round trips, multiple datasets, determinism) | 7 | 7/7 PASS |
| Corruption / schema handling | 13 | 13/13 PASS |
| Safe writes (simulated failure, temp-file cleanup) | 3 | 3/3 PASS |
| Backward compatibility | 3 | 3/3 PASS |
| **Total new** | **27** | **27/27 PASS** |

**Combined full suite:** `python3 -m unittest discover -s tests -t . -v`
→ **Ran 55 tests, OK, 0 failures, 0 errors** (this session's
`device_bash` interpreter).

**Independently confirmed by Nikhil on his own machine:** Nikhil
re-ran the identical command on his native macOS, PyCharm-configured
interpreter and obtained the same result — **Ran 55 tests in 1.960s,
OK**. See `baseline_1_1/PYCHARM_INDEPENDENT_TEST_RUN.log` for the
verbatim terminal output.

Full per-test matrix in `TEST_PLAN.md`'s "Stage 1.1 addition" section.

## E. CLI verification (exact commands/outputs)

Run against a synthetic `/tmp` fixture (two small invented text
files), cleaned up immediately after:

```
$ python3 -m src.openuvs.cli register-dataset --name demo --version v1 \
    --root <tmp>/dataset --store <tmp>/registry_store.json
Registered demo vv1: 2 files, status=REGISTERED
Registry store updated: <tmp>/registry_store.json

$ python3 -m src.openuvs.cli register-dataset --name demo --version v1 \
    --root <tmp>/dataset --store <tmp>/registry_store.json
Registered demo vv1: 2 files, status=REGISTERED
Registry store updated: <tmp>/registry_store.json
# (re-registration against the persisted store succeeded, confirming
#  the store round-trips correctly across process invocations)

$ python3 -m src.openuvs.cli validate-dataset --name demo --version v1 \
    --root <tmp>/dataset --manifest-in <tmp>/manifest.json --store <tmp>/registry_store.json
Dataset Registry Validation Report
  Dataset:  demo (version v1)
  Status:   VALIDATED
  Generated: 2026-12-09T20:26:14.973766+00:00
  Summary: OK=2
  No issues found.
Registry store updated: <tmp>/registry_store.json

$ python3 -m src.openuvs.cli audit --run-id run1 --dataset-name demo --dataset-version v1 \
    --partition-family dsnet_own --split-set-hash abc --aggregation-convention avg \
    --random-baseline-trials 100 --random-baseline-seed 20260001 \
    --metric-set F1,PoR --checkpoint-hash deadbeef --store <tmp>/registry_store.json
[PASS] metadata_completeness / [PASS] artifact_integrity / [PASS] protocol_consistency
[INDETERMINATE] execution_reproducibility / [INDETERMINATE] scientific_validity
# (artifact_integrity now resolves against the real, persisted registry
#  record instead of being INDETERMINATE for "no registry supplied")

$ python3 -m src.openuvs.cli register-dataset --name demo2 --version v1 --root <tmp>/dataset
Registered demo2 vv1: 2 files, status=REGISTERED
# (no --store given: Stage 1's exact original, non-persisted behavior,
#  confirmed unchanged)
```

## F. Integrity verification

**Stage 1 source/test files** (compared against
`baseline_1_1/PRE_STAGE1_1_SOURCE_BASELINE.txt`, taken immediately
before any Stage 1.1 code was written):

| File | Result |
|---|---|
| `src/openuvs/models.py` | UNCHANGED (byte-identical) |
| `src/openuvs/hashing.py` | UNCHANGED |
| `src/openuvs/serialization.py` | UNCHANGED |
| `src/openuvs/audit.py` | UNCHANGED |
| `src/openuvs/__init__.py` | UNCHANGED |
| `tests/__init__.py` | UNCHANGED |
| `tests/fixtures.py` | UNCHANGED |
| `tests/test_dataset_registry.py` | UNCHANGED |
| `tests/test_reproducibility_auditor.py` | UNCHANGED |
| `src/openuvs/registry.py` | **CHANGED (expected — 3 new methods added)** |
| `src/openuvs/cli.py` | **CHANGED (expected — `--store` flag added)** |

Exactly the two files this stage intended to change changed, and
nothing else did. **`models.py` — the shared data model — is
byte-for-byte unchanged**, confirming no schema evolution occurred.

**Stage 7/8 protected research outputs:** all 7 manifests under
`outputs/stage8a_preflight/` through `outputs/stage8f_manuscript/`
(669 entries total) re-verified via `sha256sum -c --quiet` both before
(`baseline_1_1/PRE_STAGE1_1_RESEARCH_OUTPUT_VERIFICATION.log`) and
after (`baseline_1_1/POST_STAGE1_1_RESEARCH_OUTPUT_VERIFICATION.log`)
this stage's implementation work — **0 mismatches in either
verification pass.**

## G. Limitations

See `KNOWN_LIMITATIONS.md`'s new "Stage 1.1 additions" section for the
full list; summarized here:

1. Atomic replacement (via `tempfile` + `os.fsync` + `os.replace`) is
   not a guarantee of durability against power loss or hardware
   failure — only that a save either fully succeeds or leaves the
   prior file untouched.
2. No concurrent-writer protection (no file locking) — out of scope
   for this stage's single-process, sequential use case.
3. No schema-migration path — only `SCHEMA_VERSION = 1` exists or is
   accepted; a future version bump needs its own, separately
   authorized migration logic.
4. Audit-report history is still not persisted — only Dataset
   Registry state gained persistence this stage, per its explicit
   scope.
5. ~~The 27 new tests have not yet been independently re-run on
   Nikhil's own machine...~~ — **RESOLVED.** Nikhil independently
   re-ran `python3 -m unittest discover -s tests -t . -v` on his own
   machine (native macOS, PyCharm-configured interpreter) and
   confirmed **55/55 tests pass, 0 failures, 0 errors** — covering
   both the original 28 Stage 1 tests and all 27 new Stage 1.1
   persistence tests in a single run. See
   `baseline_1_1/PYCHARM_INDEPENDENT_TEST_RUN.log` for the full
   terminal output.

## H. Final status

**COMPLETE.** All 12 acceptance-criteria items from the authorization
brief are satisfied:

- [x] File-backed persistence added to Dataset Registry only.
- [x] No schema evolution of `models.py` (byte-identical, verified).
- [x] No expansion into Prediction Import, Metric Engine, or any other
      module.
- [x] Atomic, safe writes (temp file + fsync + os.replace); durability
      caveat explicitly documented, not overclaimed.
- [x] Missing store file handled safely (returns empty registry, not
      an error).
- [x] Malformed/corrupted store file raises, never silently repairs or
      auto-overwrites.
- [x] Duplicate dataset identity within a store file detected and
      rejected.
- [x] All 28 original Stage 1 tests continue to pass, unmodified.
- [x] 27 new tests covering persistence, corruption, safe writes, and
      backward compatibility — all passing.
- [x] CLI integration via an optional `--store` flag, omittable for
      exact Stage 1 behavior.
- [x] Documentation updated additively (5 named files + this report);
      no existing section rewritten or removed.
- [x] Before/after protected-file verification performed; 0
      discrepancies found or needing to be reported.

## I. Next-stage recommendation

Dataset Registry (Module 1) is now feature-complete for the MVP1
phase gate as far as persistence is concerned. The next natural,
narrowly-scopable piece of work — if and when separately authorized —
would be one of:

- **Audit-report persistence**, extending the same `store.py` pattern
  to a standing history of `AuditReport`s (currently each `audit` CLI
  call's report is ephemeral unless redirected to `--report-out`).
- **Module 2 (Prediction Import)**, the next module in
  `OPENUVS_MVP_REQUIREMENT_FREEZE.md`'s dependency order, which the
  existing architecture notes as having no dependency on Modules 3-5
  or 7.

Neither is begun here; both require their own separate authorization,
per the governance pattern this project has followed since Stage 8G.
