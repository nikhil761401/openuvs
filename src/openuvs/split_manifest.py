"""Explicit split manifests and test-set coverage accounting.

A split manifest names exactly which videos belong to one split of one dataset
partition: the expected test videos (required) and, optionally, train and
validation videos. It binds that list to the dataset, dataset version, optional
reference-file SHA-256, partition family, split index and a manifest version,
and carries its own SHA-256 over all of that content.

The manifest hash proves only that the listed content has not changed since the
hash was computed. It does not prove that the list matches the split used by
the original authors of any method unless the list was derived from their split
file by the person who created the manifest.

Coverage accounting compares the identifiers a submission supplied with the
identifiers the manifest expects. A subset is never reported as a complete
evaluation, and nothing is dropped silently.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from .ecosystem_common import (
    EcosystemError, check_identifier, check_sha256, content_sha256, read_json, write_json_atomic,
)

SCHEMA = "openuvs.split_manifest/1"

COMPLETE = "complete"
PARTIAL = "partial"
FAILED_VIDEOS = "incomplete_failures"
NO_MANIFEST = "coverage_unverified"
INVALID = "invalid"


class SplitManifestError(EcosystemError):
    pass


def _ids(values, label: str, *, required: bool) -> tuple:
    if values is None:
        if required:
            raise SplitManifestError(f"{label} must be given.")
        return ()
    out = tuple(values)
    if required and not out:
        raise SplitManifestError(f"{label} must not be empty.")
    for v in out:
        if not isinstance(v, str) or not v.strip():
            raise SplitManifestError(f"{label} contains an invalid video identifier: {v!r}.")
    dup = sorted({v for v in out if out.count(v) > 1})
    if dup:
        raise SplitManifestError(f"{label} lists duplicate video identifiers: {dup}.")
    return out


@dataclass(frozen=True)
class SplitManifest:
    dataset_name: str
    dataset_version: str
    partition_family: str
    split_index: int
    test_video_ids: tuple
    train_video_ids: tuple = ()
    val_video_ids: tuple = ()
    reference_sha256: Optional[str] = None
    manifest_version: str = "1"
    notes: Optional[str] = None

    def validate(self) -> None:
        for label in ("dataset_name", "dataset_version", "partition_family"):
            if not getattr(self, label):
                raise SplitManifestError(f"{label} must be non-empty.")
        try:
            check_identifier(self.manifest_version, "manifest_version")
            check_sha256(self.reference_sha256, "reference_sha256")
        except SplitManifestError:
            raise
        except EcosystemError as e:
            raise SplitManifestError(str(e)) from e
        if not isinstance(self.split_index, int) or isinstance(self.split_index, bool) or self.split_index < 0:
            raise SplitManifestError("split_index must be a non-negative integer.")
        _ids(self.test_video_ids, "test_video_ids", required=True)
        _ids(self.train_video_ids, "train_video_ids", required=False)
        _ids(self.val_video_ids, "val_video_ids", required=False)
        groups = {"test": set(self.test_video_ids), "train": set(self.train_video_ids),
                  "val": set(self.val_video_ids)}
        for a, b in (("test", "train"), ("test", "val"), ("train", "val")):
            both = sorted(groups[a] & groups[b])
            if both:
                raise SplitManifestError(f"Videos appear in both {a} and {b}: {both}.")

    def _semantic(self) -> dict:
        return {
            "dataset_name": self.dataset_name, "dataset_version": self.dataset_version,
            "partition_family": self.partition_family, "split_index": self.split_index,
            "test_video_ids": sorted(self.test_video_ids), "train_video_ids": sorted(self.train_video_ids),
            "val_video_ids": sorted(self.val_video_ids), "reference_sha256": self.reference_sha256,
            "manifest_version": self.manifest_version,
        }

    def sha256(self) -> str:
        """SHA-256 of the identity-defining content (notes excluded, id order ignored)."""
        return content_sha256(self._semantic())

    def manifest_id(self) -> str:
        return "split-" + self.sha256()[:12]

    def to_dict(self) -> dict:
        d = self._semantic()
        d.update(schema=SCHEMA, notes=self.notes, manifest_id=self.manifest_id(), manifest_sha256=self.sha256())
        return d

    def save(self, path) -> None:
        self.validate()
        write_json_atomic(path, self.to_dict())

    @classmethod
    def load(cls, path) -> "SplitManifest":
        data = read_json(path, SCHEMA)
        recorded = data.get("manifest_sha256")
        try:
            m = cls(
                dataset_name=data["dataset_name"], dataset_version=data["dataset_version"],
                partition_family=data["partition_family"], split_index=data["split_index"],
                test_video_ids=tuple(data["test_video_ids"]),
                train_video_ids=tuple(data.get("train_video_ids", ())),
                val_video_ids=tuple(data.get("val_video_ids", ())),
                reference_sha256=data.get("reference_sha256"),
                manifest_version=data.get("manifest_version", "1"), notes=data.get("notes"),
            )
        except (KeyError, TypeError) as e:
            raise SplitManifestError(f"Malformed split manifest: {type(e).__name__}: {e}") from e
        m.validate()
        if recorded is None:
            raise SplitManifestError("Split manifest has no manifest_sha256; refusing to use an unsealed manifest.")
        if recorded != m.sha256():
            raise SplitManifestError(
                "Split manifest content does not match its recorded manifest_sha256 "
                "(the file was edited after it was created)."
            )
        return m


@dataclass(frozen=True)
class CoverageReport:
    status: str
    expected: tuple
    submitted: tuple
    evaluated: tuple
    missing: tuple
    unexpected: tuple
    duplicates: tuple
    failed: tuple
    coverage_pct: Optional[float]
    manifest_id: Optional[str]
    manifest_sha256: Optional[str]
    partial_declared: bool = False

    @property
    def complete(self) -> bool:
        return self.status == COMPLETE

    def to_dict(self) -> dict:
        return {
            "status": self.status, "manifest_id": self.manifest_id, "manifest_sha256": self.manifest_sha256,
            "n_expected": len(self.expected), "n_submitted": len(self.submitted),
            "n_evaluated": len(self.evaluated), "n_failed": len(self.failed),
            "missing": list(self.missing), "unexpected": list(self.unexpected),
            "duplicates": list(self.duplicates), "failed": list(self.failed),
            "expected": list(self.expected), "evaluated": list(self.evaluated),
            "coverage_pct": self.coverage_pct, "partial_declared": self.partial_declared,
        }


def assess_coverage(
    manifest: Optional[SplitManifest], submitted: Iterable[str], failed: Iterable[str] = (),
    *, allow_partial: bool = False,
) -> CoverageReport:
    """Compare submitted (and successfully evaluated) video IDs with the manifest's expected set.

    `submitted` may contain repeated identifiers; they are reported, not merged away.
    Evaluated = submitted, unique, expected, and not failed.
    """
    submitted = tuple(submitted)
    failed = tuple(sorted(set(failed)))
    dup = tuple(sorted({v for v in submitted if submitted.count(v) > 1}))
    uniq = tuple(sorted(set(submitted)))
    if manifest is None:
        ev = tuple(v for v in uniq if v not in set(failed))
        return CoverageReport(NO_MANIFEST, (), uniq, ev, (), (), dup, failed, None, None, None, allow_partial)
    expected = tuple(sorted(manifest.test_video_ids))
    exp_set = set(expected)
    missing = tuple(v for v in expected if v not in set(uniq))
    unexpected = tuple(v for v in uniq if v not in exp_set)
    evaluated = tuple(v for v in uniq if v in exp_set and v not in set(failed))
    pct = round(100.0 * len(evaluated) / len(expected), 4)
    if dup or unexpected:
        status = INVALID
    elif failed:
        status = FAILED_VIDEOS
    elif missing:
        status = PARTIAL
    else:
        status = COMPLETE
    return CoverageReport(status, expected, uniq, evaluated, missing, unexpected, dup, failed, pct,
                          manifest.manifest_id(), manifest.sha256(), allow_partial and status == PARTIAL)
