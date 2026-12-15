# Dataset Registry — Implementation Specification (Stage 1)

Implements `design/api/README.md`'s Module 1 contract, expanded to the
fuller responsibility list in this stage's authorization brief.

## Implemented

- **Registering datasets and dataset versions**
  (`DatasetRegistry.register`). Keyed by `(dataset_name,
  dataset_version)`. Verified by test: duplicate registration.
- **Recording dataset identity and provenance** — every `FileEntry`
  records `relative_path`, `sha256`, `size_bytes`.
- **Maintaining dataset manifests** (`DatasetManifest` dataclass).
- **Recording file-level metadata and SHA-256 hashes**
  (`build_manifest_from_directory`, using `hashing.sha256_file`,
  which streams in 1 MiB chunks so it scales to large files without
  loading them fully into memory).
- **Validating manifest structure** — a malformed `FileEntry` (missing
  a required field) raises `TypeError` at construction time, since
  `FileEntry` is a `dataclass` with no default for any field; verified
  by `test_corrupted_manifest_missing_required_metadata`.
- **Detecting missing files** (`FileStatus.MISSING`).
- **Detecting unexpected files where the specification requires it**
  — gated behind `reject_unexpected_files=True`, per the brief's own
  qualifier "where applicable" (many legitimate datasets permit extra
  files a manifest need not list; this check runs only when the
  caller explicitly opts in).
- **Detecting file-content changes through hash comparison**
  (`FileStatus.HASH_MISMATCH`).
- **Recording validation outcomes** (`ValidationReport`, attached to
  the `RegistryRecord` as `last_validation_report`).
- **Distinguishing registered, validated, invalid and unavailable
  resources** (`RegistryStatus` enum: `REGISTERED`, `VALIDATED`,
  `INVALID`, `UNAVAILABLE`). `UNAVAILABLE` is returned, not raised,
  when the dataset root directory does not exist at all — this is a
  registry outcome to report, not a caller error.
- **Producing machine-readable registry records**
  (`serialization.to_json`, deterministic: sorted keys, stable
  indentation).
- **Producing human-readable validation reports**
  (`DatasetRegistry.human_readable_report`).

## Explicitly NOT implemented (per the brief's own constraint)

> "A registry entry must not automatically imply that a dataset is
> scientifically valid, correctly annotated, licensed for
> redistribution or suitable for a particular experiment."

This module makes no such claim anywhere - `RegistryStatus.VALIDATED`
is documented (in `models.py`'s own docstring) as meaning only that
file hashes matched, nothing more. No code path infers scientific
validity, annotation correctness, or license status from a VALIDATED
registry entry.

## Original dataset handling

Per the brief: "Do not modify or copy the original SumMe or TVSum
datasets into the new implementation directory... Never inspect
restricted or prohibited dataset files merely to populate metadata.
Use synthetic fixtures for testing." This module's own tests
(`tests/test_dataset_registry.py`) exclusively use
`tests/fixtures.make_synthetic_dataset_dir`, which writes small,
invented text files to a `tempfile.TemporaryDirectory` and is cleaned
up at the end of each test. **No test, and no code path in
`registry.py` itself, ever reads a path under `4 Repo/`, `5 Dataset/`,
or any `outputs/stage8*` directory.**

## Test coverage (13 tests, all passing)

See `TEST_PLAN.md` for the full matrix; summarized here:
valid registration; duplicate registration (raises, and explicit
override); valid manifest validates clean; missing-file detection;
hash-mismatch detection; unexpected-file detection (both gated on and
off); dataset-root-unavailable; validate-unregistered-dataset (raises);
repeated-validation consistency (identical result across two runs);
corrupted/malformed manifest construction (raises `TypeError`);
deterministic serialization (byte-identical JSON across two calls).


## Stage 1.1 addition: File-backed persistence

Stage 1's registry was in-memory only within one Python process (see
Stage 1's own "Not yet implemented" list, now updated accordingly).
Stage 1.1 adds **file-backed persistence** without changing any
existing method signature or the `models.py` data model:

- `DatasetRegistry.save(path)` — writes the full registry state to
  `path` as JSON, atomically (write-to-temp-in-same-directory then
  `os.replace`). A save either fully succeeds (the file now holds the
  complete new content) or fully fails (the file is left exactly as
  it was) — this is **atomic replacement**, not a guarantee of
  durability against power loss or filesystem failure at the hardware
  level. That distinction is deliberate; see `KNOWN_LIMITATIONS.md`.
- `DatasetRegistry.load(path)` (classmethod) — reads a registry
  previously written by `save()`. If `path` does not exist, returns a
  fresh, empty `DatasetRegistry` (not an error — the documented "first
  run, no store yet" case). If `path` exists but is structurally
  invalid in any way (malformed JSON, wrong top-level keys, an
  unsupported `schema_version`, a missing or unknown field anywhere in
  the nested structure, an invalid enum value, or a duplicate dataset
  identity within the file), raises `store.RegistryStoreError` — the
  corrupted file is never silently repaired, partially loaded, or
  overwritten.
- `DatasetRegistry.export_snapshot()` — returns the same deterministic
  dict payload that `save()` writes to disk, but in memory (no file
  I/O); useful for inspection or embedding in another report.

All persistence I/O and on-disk schema logic lives in a new,
standalone module, `src/openuvs/store.py` — `registry.py` itself still
has no knowledge of JSON file layout or schema versions (see
`ARCHITECTURE.md`'s Stage 1.1 addition for the dependency diagram).

**Storage format** (`schema_version: 1`): a single JSON file with keys
`schema_version` and `datasets` (a list of registry records, each
containing the full manifest, status, timestamps, and last validation
report — sufficient to reconstruct an identical in-memory
`RegistryRecord` on load). Datasets are sorted by
`(dataset_name, dataset_version)` and all JSON keys are sorted, for
byte-identical determinism across repeated saves of the same state
(verified by `test_deterministic_serialization_across_repeated_saves`).

**No schema evolution of `models.py`'s dataclasses was needed or
performed.** The persistence format is a serialization of the
existing, unchanged data model — not a change to it.

**CLI integration:** `register-dataset`, `validate-dataset`, and
`audit` each gained an optional `--store PATH` flag. When given, the
command loads the registry from `PATH` first (or starts empty if it
doesn't exist yet), performs its operation, and saves the registry
back to `PATH` before exiting — so repeated CLI invocations against
the same `--store` path now accumulate state across process restarts.
Omitting `--store` is unchanged from Stage 1's original, non-persisted
CLI behavior (a fresh, empty registry every invocation) — this flag is
purely additive.

See `tests/test_registry_persistence.py` (27 tests) for full coverage:
persistence round trips, corruption/schema handling, safe-write
failure behavior, and backward compatibility with Stage 1's original
API.
