"""File-backed persistence for DatasetRegistry (Stage 1.1).

Standard-library only (json, os, tempfile, pathlib). This module owns
all I/O and on-disk schema concerns; registry.py's DatasetRegistry
class remains the in-memory logic (registration, validation) and
gains only two thin wrapper methods (save/load) that call into this
module - per this stage's instruction to extend, not duplicate, the
existing API.

STORAGE FORMAT (schema_version 1): a single JSON file:
{
  "schema_version": 1,
  "datasets": [
    {
      "dataset_name": ..., "dataset_version": ...,
      "manifest": {"dataset_name":..., "dataset_version":..., "files":[...], "notes":...},
      "status": "VALIDATED" | "REGISTERED" | "INVALID" | "UNAVAILABLE",
      "registered_at": "...", "last_validated_at": "..." | null,
      "last_validation_report": {...} | null
    },
    ...
  ]
}
Entries are sorted by (dataset_name, dataset_version); all dict keys
are sorted; indent=2 - identical determinism convention to
serialization.to_json (sorted keys, 2-space indent, Enum -> .value).

SAFETY MODEL: writes are atomic on POSIX via write-to-temp-in-same-
directory then os.replace(). This means a save() either fully
succeeds (the target path now holds the new, complete content) or
fully fails (the target path is left exactly as it was before the
call) - it does NOT mean the write is durable against every possible
power-loss or filesystem failure (os.replace is atomic with respect to
concurrent readers/writers of the path, not a guarantee against
hardware failure mid-fsync). This distinction is deliberate and must
not be overstated - see KNOWN_LIMITATIONS.md.

CORRUPTION MODEL: read_registry_snapshot() never silently repairs,
discards unknown fields, or guesses a default for a missing one. Any
structural problem (malformed JSON, wrong top-level keys, unsupported
schema_version, missing/unknown fields anywhere in the nested
structure, a duplicate dataset identity within the file, an invalid
enum value) raises RegistryStoreError. A missing file is the one
explicitly NOT-an-error case (returns an empty, fresh registry) - this
is the documented "safe handling of missing storage files" behavior.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Union

from .models import (
    DatasetManifest,
    FileCheckResult,
    FileEntry,
    FileStatus,
    RegistryRecord,
    RegistryStatus,
    ValidationReport,
)

SCHEMA_VERSION = 1

_TOP_LEVEL_KEYS = {"schema_version", "datasets"}
_RECORD_KEYS = {
    "dataset_name", "dataset_version", "manifest", "status",
    "registered_at", "last_validated_at", "last_validation_report",
}
_MANIFEST_KEYS = {"dataset_name", "dataset_version", "files", "notes"}
_FILE_ENTRY_KEYS = {"relative_path", "sha256", "size_bytes"}
_VALIDATION_REPORT_KEYS = {
    "dataset_name", "dataset_version", "status", "file_results", "generated_at",
}
_FILE_CHECK_RESULT_KEYS = {
    "relative_path", "status", "expected_sha256", "actual_sha256", "detail",
}

PathLike = Union[str, os.PathLike]


class RegistryStoreError(Exception):
    """Raised for any persistence-layer problem: malformed JSON, an
    unsupported schema version, an invalid/incomplete record
    structure, an unknown field anywhere in the stored structure, or a
    duplicate dataset identity within the store file itself.

    Never raised for a missing store file - see read_registry_snapshot.
    Never raised, and never silently swallowed, by attempting an
    automatic repair - the caller must decide what to do about a
    corrupted store (this project's own governance rule: do not
    silently repair corrupted records; do not overwrite a corrupted
    registry automatically).
    """


def _require_exact_keys(d: dict, expected: set, context: str) -> None:
    if not isinstance(d, dict):
        raise RegistryStoreError(f"{context}: expected a JSON object, got {type(d).__name__}.")
    actual = set(d.keys())
    unknown = actual - expected
    missing = expected - actual
    if unknown:
        raise RegistryStoreError(f"{context}: unknown field(s) {sorted(unknown)}.")
    if missing:
        raise RegistryStoreError(f"{context}: missing required field(s) {sorted(missing)}.")


def _file_entry_to_dict(f: FileEntry) -> dict:
    return {"relative_path": f.relative_path, "sha256": f.sha256, "size_bytes": f.size_bytes}


def _file_entry_from_dict(d: dict) -> FileEntry:
    _require_exact_keys(d, _FILE_ENTRY_KEYS, "file entry")
    return FileEntry(**d)


def _manifest_to_dict(m: DatasetManifest) -> dict:
    return {
        "dataset_name": m.dataset_name,
        "dataset_version": m.dataset_version,
        "files": [_file_entry_to_dict(f) for f in m.files],
        "notes": m.notes,
    }


def _manifest_from_dict(d: dict) -> DatasetManifest:
    _require_exact_keys(d, _MANIFEST_KEYS, "manifest")
    if not isinstance(d["files"], list):
        raise RegistryStoreError("manifest: 'files' is not a list.")
    return DatasetManifest(
        dataset_name=d["dataset_name"],
        dataset_version=d["dataset_version"],
        files=[_file_entry_from_dict(f) for f in d["files"]],
        notes=d["notes"],
    )


def _file_check_result_to_dict(r: FileCheckResult) -> dict:
    return {
        "relative_path": r.relative_path,
        "status": r.status.value,
        "expected_sha256": r.expected_sha256,
        "actual_sha256": r.actual_sha256,
        "detail": r.detail,
    }


def _file_check_result_from_dict(d: dict) -> FileCheckResult:
    _require_exact_keys(d, _FILE_CHECK_RESULT_KEYS, "file check result")
    try:
        status = FileStatus(d["status"])
    except ValueError as e:
        raise RegistryStoreError(f"file check result: invalid status {d['status']!r}.") from e
    return FileCheckResult(
        relative_path=d["relative_path"],
        status=status,
        expected_sha256=d["expected_sha256"],
        actual_sha256=d["actual_sha256"],
        detail=d["detail"],
    )


def _validation_report_to_dict(r: ValidationReport) -> dict:
    return {
        "dataset_name": r.dataset_name,
        "dataset_version": r.dataset_version,
        "status": r.status.value,
        "file_results": [_file_check_result_to_dict(fr) for fr in r.file_results],
        "generated_at": r.generated_at,
    }


def _validation_report_from_dict(d: dict) -> ValidationReport:
    _require_exact_keys(d, _VALIDATION_REPORT_KEYS, "validation report")
    try:
        status = RegistryStatus(d["status"])
    except ValueError as e:
        raise RegistryStoreError(f"validation report: invalid status {d['status']!r}.") from e
    if not isinstance(d["file_results"], list):
        raise RegistryStoreError("validation report: 'file_results' is not a list.")
    return ValidationReport(
        dataset_name=d["dataset_name"],
        dataset_version=d["dataset_version"],
        status=status,
        file_results=[_file_check_result_from_dict(r) for r in d["file_results"]],
        generated_at=d["generated_at"],
    )


def _record_to_dict(r: RegistryRecord) -> dict:
    return {
        "dataset_name": r.dataset_name,
        "dataset_version": r.dataset_version,
        "manifest": _manifest_to_dict(r.manifest),
        "status": r.status.value,
        "registered_at": r.registered_at,
        "last_validated_at": r.last_validated_at,
        "last_validation_report": (
            _validation_report_to_dict(r.last_validation_report)
            if r.last_validation_report is not None else None
        ),
    }


def _record_from_dict(d: dict) -> RegistryRecord:
    _require_exact_keys(d, _RECORD_KEYS, "registry record")
    try:
        status = RegistryStatus(d["status"])
    except ValueError as e:
        raise RegistryStoreError(f"registry record: invalid status {d['status']!r}.") from e
    manifest = _manifest_from_dict(d["manifest"])
    last_report = (
        _validation_report_from_dict(d["last_validation_report"])
        if d["last_validation_report"] is not None else None
    )
    return RegistryRecord(
        dataset_name=d["dataset_name"],
        dataset_version=d["dataset_version"],
        manifest=manifest,
        status=status,
        registered_at=d["registered_at"],
        last_validated_at=d["last_validated_at"],
        last_validation_report=last_report,
    )


def registry_to_payload(registry) -> dict:
    """Build the deterministic dict payload for `registry` (no disk I/O).

    Public so DatasetRegistry.export_snapshot() can reuse it for a
    pure in-memory "deterministic registry snapshot" (brief section 6)
    without requiring a file write.
    """
    records = sorted(registry.all_records(), key=lambda r: (r.dataset_name, r.dataset_version))
    return {
        "schema_version": SCHEMA_VERSION,
        "datasets": [_record_to_dict(r) for r in records],
    }


def write_registry_snapshot(registry, path: PathLike) -> None:
    """Atomically write `registry`'s full state to `path` as JSON.

    Writes to a temporary file created in the SAME directory as
    `path` (so the later os.replace is on the same filesystem and
    therefore atomic on POSIX), flushes and fsyncs it, then replaces
    `path` with it in one step. If anything raises before the
    replace - including the payload build itself - `path` is left
    exactly as it was; the temp file is removed on any failure.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = registry_to_payload(registry)
    text = json.dumps(payload, indent=2, sort_keys=True)

    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)  # atomic on POSIX: fully succeeds or path is untouched
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def read_registry_snapshot(path: PathLike):
    """Load a DatasetRegistry from `path`.

    Returns a fresh, empty DatasetRegistry if `path` does not exist
    (documented "safe handling of missing storage files" - e.g. first
    run; not an error). Raises RegistryStoreError for any structural
    problem in an existing file; never silently repairs or discards
    data, and never partially loads a corrupted file.
    """
    # Local import to avoid a circular import (registry.py will call
    # into this module too, for the save()/load() convenience methods).
    from .registry import DatasetRegistry

    path = Path(path)
    if not path.exists():
        return DatasetRegistry()

    raw_text = path.read_text()
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError as e:
        raise RegistryStoreError(f"Malformed JSON in registry store {path}: {e}") from e

    if not isinstance(payload, dict):
        raise RegistryStoreError(f"Registry store {path} does not contain a JSON object.")

    top_keys = set(payload.keys())
    if top_keys != _TOP_LEVEL_KEYS:
        raise RegistryStoreError(
            f"Registry store {path} has unexpected top-level keys: {sorted(top_keys)} "
            f"(expected exactly {sorted(_TOP_LEVEL_KEYS)})."
        )

    schema_version = payload["schema_version"]
    if schema_version != SCHEMA_VERSION:
        raise RegistryStoreError(
            f"Registry store {path} has unsupported schema_version {schema_version!r}; "
            f"this reader supports schema_version {SCHEMA_VERSION!r} only."
        )

    datasets = payload["datasets"]
    if not isinstance(datasets, list):
        raise RegistryStoreError(f"Registry store {path}: 'datasets' is not a list.")

    registry = DatasetRegistry()
    seen_keys: set[tuple[str, str]] = set()
    for entry in datasets:
        record = _record_from_dict(entry)
        key = (record.dataset_name, record.dataset_version)
        if key in seen_keys:
            raise RegistryStoreError(
                f"Registry store {path}: duplicate dataset identity {key} within the store."
            )
        seen_keys.add(key)
        registry.register(record.dataset_name, record.dataset_version, record.manifest)
        restored = registry.get(record.dataset_name, record.dataset_version)
        restored.status = record.status
        restored.registered_at = record.registered_at
        restored.last_validated_at = record.last_validated_at
        restored.last_validation_report = record.last_validation_report

    return registry
