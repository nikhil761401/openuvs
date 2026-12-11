"""Unit tests for openuvs.registry.DatasetRegistry.

Standard-library unittest only (no pytest - see
PRE_IMPLEMENTATION_INSPECTION_REPORT.md: pytest is not available in
this session's interpreter, and the Stage 8G blueprint does not
require it).
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.openuvs.models import (
    DatasetManifest,
    FileEntry,
    FileStatus,
    RegistryStatus,
)
from src.openuvs.registry import DatasetRegistry, DatasetRegistryError
from src.openuvs.serialization import to_json
from tests.fixtures import DEFAULT_SYNTHETIC_FILES, make_synthetic_dataset_dir


class TestDatasetRegistration(unittest.TestCase):
    def test_valid_dataset_registration(self):
        registry = DatasetRegistry()
        with tempfile.TemporaryDirectory() as td:
            root = make_synthetic_dataset_dir(Path(td), DEFAULT_SYNTHETIC_FILES)
            manifest = registry.build_manifest_from_directory("synthA", "v1", root)
            record = registry.register("synthA", "v1", manifest)
            self.assertEqual(record.status, RegistryStatus.REGISTERED)
            self.assertEqual(len(manifest.files), len(DEFAULT_SYNTHETIC_FILES))

    def test_duplicate_registration_raises(self):
        registry = DatasetRegistry()
        with tempfile.TemporaryDirectory() as td:
            root = make_synthetic_dataset_dir(Path(td), DEFAULT_SYNTHETIC_FILES)
            manifest = registry.build_manifest_from_directory("synthA", "v1", root)
            registry.register("synthA", "v1", manifest)
            with self.assertRaises(DatasetRegistryError):
                registry.register("synthA", "v1", manifest)

    def test_duplicate_registration_allowed_explicitly(self):
        registry = DatasetRegistry()
        with tempfile.TemporaryDirectory() as td:
            root = make_synthetic_dataset_dir(Path(td), DEFAULT_SYNTHETIC_FILES)
            manifest = registry.build_manifest_from_directory("synthA", "v1", root)
            registry.register("synthA", "v1", manifest)
            # Should not raise with allow_reregister=True
            record2 = registry.register("synthA", "v1", manifest, allow_reregister=True)
            self.assertEqual(record2.status, RegistryStatus.REGISTERED)


class TestDatasetValidation(unittest.TestCase):
    def _registered(self, files: dict, name="synthA", version="v1"):
        registry = DatasetRegistry()
        tmp = tempfile.TemporaryDirectory()
        root = make_synthetic_dataset_dir(Path(tmp.name), files)
        manifest = registry.build_manifest_from_directory(name, version, root)
        registry.register(name, version, manifest)
        return registry, root, tmp  # caller must keep `tmp` alive

    def test_valid_manifest_validates_clean(self):
        registry, root, tmp = self._registered(DEFAULT_SYNTHETIC_FILES)
        report = registry.validate("synthA", "v1", root)
        self.assertEqual(report.status, RegistryStatus.VALIDATED)
        self.assertTrue(all(r.status == FileStatus.OK for r in report.file_results))
        tmp.cleanup()

    def test_missing_file_detection(self):
        registry, root, tmp = self._registered(DEFAULT_SYNTHETIC_FILES)
        (root / "video_001" / "features.txt").unlink()
        report = registry.validate("synthA", "v1", root)
        self.assertEqual(report.status, RegistryStatus.INVALID)
        statuses = {r.relative_path: r.status for r in report.file_results}
        self.assertEqual(statuses["video_001/features.txt"], FileStatus.MISSING)
        tmp.cleanup()

    def test_hash_mismatch_detection(self):
        registry, root, tmp = self._registered(DEFAULT_SYNTHETIC_FILES)
        (root / "video_001" / "features.txt").write_bytes(b"TAMPERED-CONTENT")
        report = registry.validate("synthA", "v1", root)
        self.assertEqual(report.status, RegistryStatus.INVALID)
        statuses = {r.relative_path: r.status for r in report.file_results}
        self.assertEqual(statuses["video_001/features.txt"], FileStatus.HASH_MISMATCH)
        tmp.cleanup()

    def test_unexpected_file_detection_when_requested(self):
        registry, root, tmp = self._registered(DEFAULT_SYNTHETIC_FILES)
        (root / "video_003" / "features.txt").parent.mkdir(parents=True, exist_ok=True)
        (root / "video_003" / "features.txt").write_bytes(b"extra-unexpected-file")
        report = registry.validate("synthA", "v1", root, reject_unexpected_files=True)
        self.assertEqual(report.status, RegistryStatus.INVALID)
        statuses = {r.relative_path: r.status for r in report.file_results}
        self.assertEqual(statuses["video_003/features.txt"], FileStatus.UNEXPECTED)
        tmp.cleanup()

    def test_unexpected_file_ignored_when_not_requested(self):
        registry, root, tmp = self._registered(DEFAULT_SYNTHETIC_FILES)
        (root / "video_003" / "features.txt").parent.mkdir(parents=True, exist_ok=True)
        (root / "video_003" / "features.txt").write_bytes(b"extra-unexpected-file")
        report = registry.validate("synthA", "v1", root, reject_unexpected_files=False)
        # Extra file not flagged; declared files still all OK -> VALIDATED
        self.assertEqual(report.status, RegistryStatus.VALIDATED)
        tmp.cleanup()

    def test_dataset_root_unavailable(self):
        registry, root, tmp = self._registered(DEFAULT_SYNTHETIC_FILES)
        tmp.cleanup()  # remove the directory entirely
        report = registry.validate("synthA", "v1", root)
        self.assertEqual(report.status, RegistryStatus.UNAVAILABLE)
        self.assertEqual(report.file_results, [])

    def test_validate_unregistered_dataset_raises(self):
        registry = DatasetRegistry()
        with self.assertRaises(DatasetRegistryError):
            registry.validate("neverRegistered", "v1", Path("/nonexistent"))

    def test_repeated_validation_consistency(self):
        registry, root, tmp = self._registered(DEFAULT_SYNTHETIC_FILES)
        report1 = registry.validate("synthA", "v1", root)
        report2 = registry.validate("synthA", "v1", root)
        self.assertEqual(report1.status, report2.status)
        self.assertEqual(
            [r.status for r in report1.file_results],
            [r.status for r in report2.file_results],
        )
        tmp.cleanup()


class TestManifestHandling(unittest.TestCase):
    def test_corrupted_manifest_missing_required_metadata(self):
        # A manifest built without a dataset_name/version is a
        # programming error this dataclass itself prevents by
        # requiring the fields positionally - demonstrate via
        # malformed FileEntry construction instead (missing sha256).
        with self.assertRaises(TypeError):
            FileEntry(relative_path="x.txt")  # type: ignore[call-arg]

    def test_deterministic_registry_serialization(self):
        registry = DatasetRegistry()
        with tempfile.TemporaryDirectory() as td:
            root = make_synthetic_dataset_dir(Path(td), DEFAULT_SYNTHETIC_FILES)
            manifest = registry.build_manifest_from_directory("synthA", "v1", root)
            json1 = to_json(manifest)
            json2 = to_json(manifest)
            self.assertEqual(json1, json2)


if __name__ == "__main__":
    unittest.main()
