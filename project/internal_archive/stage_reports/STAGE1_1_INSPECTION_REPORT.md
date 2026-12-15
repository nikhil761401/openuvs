# Stage 1.1 Pre-Implementation Inspection Report

## A. Documents read

`STAGE1_FINAL_REPORT.md`, `KNOWN_LIMITATIONS.md`, `ARCHITECTURE.md`,
`DATASET_REGISTRY_SPEC.md`, `REPRODUCIBILITY_AUDITOR_SPEC.md`,
`TEST_PLAN.md`, `IMPLEMENTATION_CHANGELOG.md`, all of
`src/openuvs/*.py`, both existing test files, `IMPLEMENTATION_MANIFEST.json`.

## B. Existing Dataset Registry API (from `registry.py`)

`DatasetRegistry.__init__()`, `.register(name, version, manifest,
*, allow_reregister=False)`, `.get(name, version)`, `.all_records()`,
`.build_manifest_from_directory(name, version, root, *, notes="")`
(staticmethod), `.validate(name, version, root, *,
reject_unexpected_files=False)`, `.human_readable_report(report)`
(staticmethod). Internal state: `self._records: dict[tuple[str,str],
RegistryRecord]` — purely in-memory, no file I/O anywhere in this
class today. `DatasetRegistryError` is the existing exception type
for usage errors (duplicate registration, validating an unregistered
dataset).

## C. Dataset record schema (from `models.py`)

`RegistryRecord(dataset_name, dataset_version, manifest:
DatasetManifest, status: RegistryStatus, registered_at,
last_validated_at: Optional[str], last_validation_report:
Optional[ValidationReport])`. `DatasetManifest(dataset_name,
dataset_version, files: list[FileEntry], notes)`.
`FileEntry(relative_path, sha256, size_bytes)`.
`ValidationReport(dataset_name, dataset_version, status: RegistryStatus,
file_results: list[FileCheckResult], generated_at)`.
`FileCheckResult(relative_path, status: FileStatus, expected_sha256,
actual_sha256, detail)`. `RegistryStatus` enum:
REGISTERED/VALIDATED/INVALID/UNAVAILABLE. `FileStatus` enum:
OK/MISSING/HASH_MISMATCH/UNEXPECTED. All are `str, Enum` subclasses,
so `.value` gives the JSON-safe string form already used throughout.

## D. Serialization format (from `serialization.py`)

`to_json(obj, *, indent=2)` — converts a dataclass via
`dataclasses.asdict`, serializes Enum members via their `.value`,
`json.dumps(..., sort_keys=True)` for determinism. This exact
convention (sorted keys, 2-space indent, Enum → value) is reused by
Stage 1.1's new persistence format rather than inventing a second one.

## E. Hashing conventions (from `hashing.py`)

`sha256_file(path)` streams in 1 MiB chunks; `sha256_bytes(data)`.
Both standard-library `hashlib` only. Reused unchanged — Stage 1.1
adds no new hashing logic of its own (it persists hashes already
computed by the existing registry/validation flow).

## F. Duplicate-registration behavior

`register()` raises `DatasetRegistryError` on a `(name, version)`
already present unless `allow_reregister=True` is passed explicitly.
Stage 1.1's store-level duplicate detection (two entries with the same
identity *inside one persisted file*) is a distinct, new check — it
protects against a corrupted or hand-edited store file, not against
normal in-process re-registration, which is already handled.

## G. Validation behavior

`validate()` requires prior registration (raises
`DatasetRegistryError` otherwise), returns `UNAVAILABLE` (not an
exception) when the dataset root directory itself does not exist, and
otherwise returns `VALIDATED` or `INVALID` after checking every
manifest file plus, optionally, unexpected files on disk. Unchanged
by Stage 1.1 — persistence saves/restores validation results, it does
not alter how they are computed.

## H. Existing CLI interface (from `cli.py`)

Three subcommands: `register-dataset` (hash a directory, register,
optionally write a manifest JSON file), `validate-dataset` (load a
manifest JSON, re-register, validate against a directory), `audit`
(build a `ProtocolFingerprint` from flags, run the 5-dimension audit).
**No persistence exists today** — each CLI invocation starts a fresh,
empty `DatasetRegistry()`; a manifest file is the only thing handed
between invocations, and it round-trips only a bare
`DatasetManifest`, not a full `RegistryRecord` (status, timestamps,
validation history are all lost between CLI calls today). This is
exactly the gap Stage 1.1 closes.

## I. Existing persistence-related design decisions

None exist in code. `KNOWN_LIMITATIONS.md` (Stage 1) explicitly named
this gap ("Registry has no file-backed persistence... a practical
limitation for real multi-invocation CLI use") and proposed, as future
work, "a persistent, file-backed registry store (e.g. one JSON file
per dataset under a `.openuvs/` directory)." Stage 1.1 implements a
close variant: **one JSON file per registry snapshot** (not one file
per dataset) containing all registered datasets' full state, which is
simpler, still fully deterministic, and sufficient for this stage's
scope (file-backed persistence for the registry as a whole, not a
multi-dataset sharded store — sharding remains available as later
work if ever needed).

## Decision: proceeding to implementation

The existing architecture is unambiguous and well-suited to extension:
new persistence logic goes in a new `src/openuvs/store.py` module
(keeping I/O/schema concerns separate from `registry.py`'s validation
logic, consistent with the existing `ARCHITECTURE.md`'s separation-
of-concerns design), with two new thin wrapper methods added to
`DatasetRegistry` (`save`, `load` as a classmethod, `export_snapshot`)
so the public class gains persistence without any existing method's
signature changing. No schema evolution of the existing dataclasses in
`models.py` is needed — Stage 1.1's new JSON schema is a *persistence
format* for those unchanged dataclasses, not a change to them.
