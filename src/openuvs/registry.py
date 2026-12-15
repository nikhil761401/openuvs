"""Dataset Registry module (Stage 1, Module A).

Responsibilities (per outputs/stage8g_resolution's authorization
brief and OPENUVS_MVP_REQUIREMENT_FREEZE.md): register dataset
versions, maintain manifests, validate a manifest against files on
disk, detect missing/unexpected/hash-mismatched files, and produce
both machine-readable (JSON, via serialization.py) and human-readable
validation reports.

A registry entry's VALIDATED status means only that the files named in
its manifest are present on disk with matching hashes. It is never a
claim that the dataset is scientifically valid, correctly annotated,
licensed for redistribution, or suitable for any particular
experiment - the registry represents only what file-level hash
evidence supports.

This module never reads the project's original SumMe/TVSum dataset
files. All registration/validation in this stage's own tests operates
on synthetic temporary fixtures created and destroyed within the test
run (see tests/).
"""
from __future__ import annotations

import datetime as _dt
from pathlib import Path
from typing import Optional

from .hashing import sha256_file
from .models import (
    DatasetManifest,
    FileCheckResult,
    FileEntry,
    FileStatus,
    RegistryRecord,
    RegistryStatus,
    ValidationReport,
)


class DatasetRegistryError(Exception):
    """Raised for registry-usage errors (e.g. duplicate registration)."""


class DatasetRegistry:
    """In-memory dataset registry, with optional file-backed persistence.

    The registry's core logic (register/get/all_records/validate) has
    no filesystem side effect beyond reading the dataset files it is
    asked to validate - this is unchanged from Stage 1.

    Stage 1.1 adds three thin persistence wrapper methods (`save`,
    `load`, `export_snapshot`) that delegate all on-disk format,
    atomicity and corruption-handling concerns to the `store` module.
    The registry class itself still does not know anything about JSON
    file layout or schema versions - that separation of concerns is
    deliberate and matches this project's existing architecture
    (see ARCHITECTURE.md).
    """

    def __init__(self) -> None:
        self._records: dict[tuple[str, str], RegistryRecord] = {}

    def register(
        self,
        dataset_name: str,
        dataset_version: str,
        manifest: DatasetManifest,
        *,
        allow_reregister: bool = False,
    ) -> RegistryRecord:
        """Register a dataset version with its declared manifest.

        Raises DatasetRegistryError on duplicate registration unless
        allow_reregister=True (explicit re-registration overwrites the
        existing entry and resets its validation status - this must be
        an explicit caller choice, never a silent default).
        """
        key = (dataset_name, dataset_version)
        if key in self._records and not allow_reregister:
            raise DatasetRegistryError(
                f"Dataset '{dataset_name}' version '{dataset_version}' "
                "is already registered. Pass allow_reregister=True to "
                "replace it explicitly."
            )
        record = RegistryRecord(
            dataset_name=dataset_name,
            dataset_version=dataset_version,
            manifest=manifest,
            status=RegistryStatus.REGISTERED,
            registered_at=_dt.datetime.now(_dt.timezone.utc).isoformat(),
        )
        self._records[key] = record
        return record

    def get(self, dataset_name: str, dataset_version: str) -> Optional[RegistryRecord]:
        return self._records.get((dataset_name, dataset_version))

    def all_records(self) -> list[RegistryRecord]:
        return list(self._records.values())

    def save(self, path) -> None:
        """Persist this registry's full state to `path` as JSON.

        Thin wrapper around store.write_registry_snapshot - see that
        function's docstring for the atomicity guarantee (and its
        limits). Does not change this registry's in-memory state.
        """
        from . import store as _store

        _store.write_registry_snapshot(self, path)

    @classmethod
    def load(cls, path) -> "DatasetRegistry":
        """Load a registry previously written by `save()` from `path`.

        Thin wrapper around store.read_registry_snapshot. Returns a
        fresh, empty DatasetRegistry if `path` does not exist (this is
        the documented, non-error "no store file yet" case - e.g. the
        very first run). Raises store.RegistryStoreError for any
        structural problem in an existing file (malformed JSON, wrong
        schema version, missing/unknown fields, a duplicate dataset
        identity within the file, an invalid enum value) rather than
        silently repairing or discarding data.
        """
        from . import store as _store

        return _store.read_registry_snapshot(path)

    def export_snapshot(self) -> dict:
        """Return this registry's full state as a deterministic dict.

        Same payload shape and determinism (datasets sorted by
        (dataset_name, dataset_version); every nested dict's keys are
        meaningful and complete) that `save()` writes to disk, but as
        an in-memory dict with no filesystem I/O - useful for
        inspection, logging, or embedding in another report without
        requiring a round trip through a file.
        """
        from . import store as _store

        return _store.registry_to_payload(self)

    @staticmethod
    def build_manifest_from_directory(
        dataset_name: str,
        dataset_version: str,
        root: Path,
        *,
        notes: str = "",
    ) -> DatasetManifest:
        """Build a DatasetManifest by hashing every file under `root`.

        This is a convenience for TEST FIXTURES and for a researcher
        wanting to generate a manifest from an already-organized
        directory of derived artifacts. It is never called in this
        stage's own tests against the project's original SumMe/TVSum
        data - only against synthetic temporary directories.
        """
        if not root.is_dir():
            raise DatasetRegistryError(f"Directory not found: {root}")
        files: list[FileEntry] = []
        for path in sorted(root.rglob("*")):
            if path.is_file():
                rel = str(path.relative_to(root))
                files.append(
                    FileEntry(
                        relative_path=rel,
                        sha256=sha256_file(path),
                        size_bytes=path.stat().st_size,
                    )
                )
        return DatasetManifest(
            dataset_name=dataset_name,
            dataset_version=dataset_version,
            files=files,
            notes=notes,
        )

    def validate(
        self,
        dataset_name: str,
        dataset_version: str,
        root: Path,
        *,
        reject_unexpected_files: bool = False,
    ) -> ValidationReport:
        """Validate a registered dataset's manifest against files on disk.

        For every file listed in the manifest: check it exists and its
        hash matches (FileStatus.OK / MISSING / HASH_MISMATCH).
        If reject_unexpected_files is True, also walk `root` and flag
        any file present on disk that the manifest does not list
        (FileStatus.UNEXPECTED) - per the spec, this check only runs
        where explicitly requested, since many legitimate datasets
        permit extra files (e.g. a README) a manifest need not list.

        If `root` does not exist at all, returns a report with
        RegistryStatus.UNAVAILABLE and no per-file results, rather
        than raising - absence of the dataset root is a registry
        outcome to report, not a caller error.
        """
        key = (dataset_name, dataset_version)
        record = self._records.get(key)
        if record is None:
            raise DatasetRegistryError(
                f"Dataset '{dataset_name}' version '{dataset_version}' is not registered."
            )

        if not root.exists():
            report = ValidationReport(
                dataset_name=dataset_name,
                dataset_version=dataset_version,
                status=RegistryStatus.UNAVAILABLE,
                file_results=[],
            )
            record.status = RegistryStatus.UNAVAILABLE
            record.last_validated_at = report.generated_at
            record.last_validation_report = report
            return report

        results: list[FileCheckResult] = []
        manifest_paths = {f.relative_path for f in record.manifest.files}

        for entry in record.manifest.files:
            full_path = root / entry.relative_path
            if not full_path.is_file():
                results.append(
                    FileCheckResult(
                        relative_path=entry.relative_path,
                        status=FileStatus.MISSING,
                        expected_sha256=entry.sha256,
                        actual_sha256=None,
                        detail="File listed in manifest not found on disk.",
                    )
                )
                continue
            actual = sha256_file(full_path)
            if actual != entry.sha256:
                results.append(
                    FileCheckResult(
                        relative_path=entry.relative_path,
                        status=FileStatus.HASH_MISMATCH,
                        expected_sha256=entry.sha256,
                        actual_sha256=actual,
                        detail="SHA-256 hash does not match the manifest's recorded hash.",
                    )
                )
            else:
                results.append(
                    FileCheckResult(
                        relative_path=entry.relative_path,
                        status=FileStatus.OK,
                        expected_sha256=entry.sha256,
                        actual_sha256=actual,
                        detail="",
                    )
                )

        if reject_unexpected_files:
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    rel = str(path.relative_to(root))
                    if rel not in manifest_paths:
                        results.append(
                            FileCheckResult(
                                relative_path=rel,
                                status=FileStatus.UNEXPECTED,
                                expected_sha256=None,
                                actual_sha256=sha256_file(path),
                                detail="File present on disk but not listed in the manifest.",
                            )
                        )

        has_problem = any(
            r.status in (FileStatus.MISSING, FileStatus.HASH_MISMATCH, FileStatus.UNEXPECTED)
            for r in results
        )
        overall_status = RegistryStatus.INVALID if has_problem else RegistryStatus.VALIDATED

        report = ValidationReport(
            dataset_name=dataset_name,
            dataset_version=dataset_version,
            status=overall_status,
            file_results=results,
        )
        record.status = overall_status
        record.last_validated_at = report.generated_at
        record.last_validation_report = report
        return report

    @staticmethod
    def human_readable_report(report: ValidationReport) -> str:
        """Render a ValidationReport as plain text for terminal/log output."""
        lines = [
            f"Dataset Registry Validation Report",
            f"  Dataset:  {report.dataset_name} (version {report.dataset_version})",
            f"  Status:   {report.status.value}",
            f"  Generated: {report.generated_at}",
            "",
        ]
        counts = report.summary_counts()
        lines.append(
            "  Summary: "
            + ", ".join(f"{k}={v}" for k, v in counts.items() if v)
            or "  Summary: (no files checked)"
        )
        lines.append("")
        problems = [r for r in report.file_results if r.status != FileStatus.OK]
        if problems:
            lines.append("  Issues:")
            for r in problems:
                lines.append(f"    [{r.status.value}] {r.relative_path} - {r.detail}")
        else:
            lines.append("  No issues found.")
        return "\n".join(lines)
