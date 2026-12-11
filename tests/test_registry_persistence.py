"""Stage 1.1 tests: file-backed Dataset Registry persistence.

Categories (per the Stage 1.1 authorization brief):
  - TestPersistence: save/reload round trips, multiple datasets,
    deterministic serialization.
  - TestCorruptionAndSchemaHandling: missing file, empty registry,
    malformed JSON, invalid structure, missing fields, duplicate
    identities, unsupported schema version, unknown fields - a
    corrupted store is never auto-overwritten or silently repaired.
  - TestSafeWrites: a simulated write failure must leave the existing
    store file untouched, and must not leave a stray temp file behind.
  - TestBackwardCompatibility: the original Stage 1 API (register,
    get, all_records, validate) is unchanged by adding persistence.

All fixtures are synthetic and created in a temporary directory (via
tempfile, through the `tmp_root` helper below) - no original project
dataset file is ever touched here, consistent with Stage 1's existing
fixtures.py convention.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from src.openuvs import store as store_mod
from src.openuvs.models import DatasetManifest, FileEntry, RegistryStatus
from src.openuvs.registry import DatasetRegistry
from tests.fixtures import DEFAULT_SYNTHETIC_FILES, make_synthetic_dataset_dir


def _tmp_root() -> Path:
    return Path(tempfile.mkdtemp(prefix="openuvs_stage1_1_test_"))


def _build_registered_registry(root: Path, name="synthA", version="v1") -> tuple[DatasetRegistry, Path]:
    """A registry with one dataset registered AND validated."""
    dataset_dir = root / "dataset"
    make_synthetic_dataset_dir(dataset_dir, DEFAULT_SYNTHETIC_FILES)
    registry = DatasetRegistry()
    manifest = DatasetRegistry.build_manifest_from_directory(name, version, dataset_dir)
    registry.register(name, version, manifest)
    registry.validate(name, version, dataset_dir)
    return registry, dataset_dir


class TestPersistence(unittest.TestCase):
    def test_save_then_load_round_trips_single_dataset(self):
        root = _tmp_root()
        registry, _ = _build_registered_registry(root)
        store_path = root / "registry.json"

        registry.save(store_path)
        loaded = DatasetRegistry.load(store_path)

        original = registry.get("synthA", "v1")
        restored = loaded.get("synthA", "v1")
        self.assertIsNotNone(restored)
        self.assertEqual(restored.dataset_name, original.dataset_name)
        self.assertEqual(restored.dataset_version, original.dataset_version)
        self.assertEqual(restored.status, original.status)
        self.assertEqual(restored.registered_at, original.registered_at)
        self.assertEqual(restored.last_validated_at, original.last_validated_at)
        self.assertEqual(
            [f.relative_path for f in restored.manifest.files],
            [f.relative_path for f in original.manifest.files],
        )
        self.assertEqual(
            [f.sha256 for f in restored.manifest.files],
            [f.sha256 for f in original.manifest.files],
        )

    def test_save_then_load_round_trips_validation_report(self):
        root = _tmp_root()
        registry, _ = _build_registered_registry(root)
        store_path = root / "registry.json"

        registry.save(store_path)
        loaded = DatasetRegistry.load(store_path)

        original_report = registry.get("synthA", "v1").last_validation_report
        restored_report = loaded.get("synthA", "v1").last_validation_report
        self.assertIsNotNone(restored_report)
        self.assertEqual(restored_report.status, original_report.status)
        self.assertEqual(len(restored_report.file_results), len(original_report.file_results))

    def test_multiple_datasets_round_trip(self):
        root = _tmp_root()
        registry = DatasetRegistry()
        for i in range(3):
            name, version = f"synth{i}", "v1"
            dataset_dir = root / f"dataset_{i}"
            make_synthetic_dataset_dir(dataset_dir, DEFAULT_SYNTHETIC_FILES)
            manifest = DatasetRegistry.build_manifest_from_directory(name, version, dataset_dir)
            registry.register(name, version, manifest)

        store_path = root / "registry.json"
        registry.save(store_path)
        loaded = DatasetRegistry.load(store_path)

        original_keys = {(r.dataset_name, r.dataset_version) for r in registry.all_records()}
        loaded_keys = {(r.dataset_name, r.dataset_version) for r in loaded.all_records()}
        self.assertEqual(original_keys, loaded_keys)

    def test_unregistered_dataset_still_round_trips(self):
        """A dataset registered but never validated (no validation report)."""
        root = _tmp_root()
        dataset_dir = root / "dataset"
        make_synthetic_dataset_dir(dataset_dir, DEFAULT_SYNTHETIC_FILES)
        registry = DatasetRegistry()
        manifest = DatasetRegistry.build_manifest_from_directory("synthB", "v1", dataset_dir)
        registry.register("synthB", "v1", manifest)

        store_path = root / "registry.json"
        registry.save(store_path)
        loaded = DatasetRegistry.load(store_path)

        restored = loaded.get("synthB", "v1")
        self.assertIsNotNone(restored)
        self.assertIsNone(restored.last_validation_report)
        self.assertIsNone(restored.last_validated_at)
        self.assertEqual(restored.status, RegistryStatus.REGISTERED)

    def test_deterministic_serialization_across_repeated_saves(self):
        root = _tmp_root()
        registry, _ = _build_registered_registry(root)
        store_path = root / "registry.json"

        registry.save(store_path)
        text1 = store_path.read_text()
        registry.save(store_path)
        text2 = store_path.read_text()
        registry.save(store_path)
        text3 = store_path.read_text()

        self.assertEqual(text1, text2)
        self.assertEqual(text2, text3)

    def test_export_snapshot_matches_saved_file_payload(self):
        root = _tmp_root()
        registry, _ = _build_registered_registry(root)
        store_path = root / "registry.json"

        registry.save(store_path)
        on_disk_payload = json.loads(store_path.read_text())
        in_memory_payload = registry.export_snapshot()

        self.assertEqual(on_disk_payload, in_memory_payload)

    def test_save_creates_parent_directories(self):
        root = _tmp_root()
        registry, _ = _build_registered_registry(root)
        nested_path = root / "nested" / "dirs" / "registry.json"

        registry.save(nested_path)
        self.assertTrue(nested_path.exists())
        loaded = DatasetRegistry.load(nested_path)
        self.assertIsNotNone(loaded.get("synthA", "v1"))


class TestCorruptionAndSchemaHandling(unittest.TestCase):
    def test_missing_store_file_returns_empty_registry(self):
        root = _tmp_root()
        loaded = DatasetRegistry.load(root / "does_not_exist.json")
        self.assertEqual(loaded.all_records(), [])

    def test_empty_but_well_formed_registry_round_trips(self):
        root = _tmp_root()
        registry = DatasetRegistry()
        store_path = root / "registry.json"
        registry.save(store_path)

        loaded = DatasetRegistry.load(store_path)
        self.assertEqual(loaded.all_records(), [])

        payload = json.loads(store_path.read_text())
        self.assertEqual(payload, {"schema_version": 1, "datasets": []})

    def test_malformed_json_raises_registry_store_error(self):
        root = _tmp_root()
        bad_path = root / "bad.json"
        bad_path.write_text("{this is not valid json,,,")

        with self.assertRaises(store_mod.RegistryStoreError):
            DatasetRegistry.load(bad_path)

    def test_non_object_json_raises(self):
        root = _tmp_root()
        bad_path = root / "bad.json"
        bad_path.write_text(json.dumps([1, 2, 3]))

        with self.assertRaises(store_mod.RegistryStoreError):
            DatasetRegistry.load(bad_path)

    def test_unexpected_top_level_keys_raises(self):
        root = _tmp_root()
        bad_path = root / "bad.json"
        bad_path.write_text(json.dumps({"schema_version": 1, "datasets": [], "extra": True}))

        with self.assertRaises(store_mod.RegistryStoreError):
            DatasetRegistry.load(bad_path)

    def test_missing_top_level_key_raises(self):
        root = _tmp_root()
        bad_path = root / "bad.json"
        bad_path.write_text(json.dumps({"schema_version": 1}))

        with self.assertRaises(store_mod.RegistryStoreError):
            DatasetRegistry.load(bad_path)

    def test_unsupported_schema_version_raises(self):
        root = _tmp_root()
        bad_path = root / "bad.json"
        bad_path.write_text(json.dumps({"schema_version": 999, "datasets": []}))

        with self.assertRaises(store_mod.RegistryStoreError):
            DatasetRegistry.load(bad_path)

    def test_datasets_not_a_list_raises(self):
        root = _tmp_root()
        bad_path = root / "bad.json"
        bad_path.write_text(json.dumps({"schema_version": 1, "datasets": {"a": 1}}))

        with self.assertRaises(store_mod.RegistryStoreError):
            DatasetRegistry.load(bad_path)

    def test_record_missing_mandatory_field_raises(self):
        root = _tmp_root()
        registry, _ = _build_registered_registry(root)
        payload = registry.export_snapshot()
        del payload["datasets"][0]["registered_at"]
        bad_path = root / "bad.json"
        bad_path.write_text(json.dumps(payload))

        with self.assertRaises(store_mod.RegistryStoreError):
            DatasetRegistry.load(bad_path)

    def test_record_unknown_field_raises(self):
        root = _tmp_root()
        registry, _ = _build_registered_registry(root)
        payload = registry.export_snapshot()
        payload["datasets"][0]["totally_unknown_field"] = "x"
        bad_path = root / "bad.json"
        bad_path.write_text(json.dumps(payload))

        with self.assertRaises(store_mod.RegistryStoreError):
            DatasetRegistry.load(bad_path)

    def test_invalid_enum_value_raises(self):
        root = _tmp_root()
        registry, _ = _build_registered_registry(root)
        payload = registry.export_snapshot()
        payload["datasets"][0]["status"] = "NOT_A_REAL_STATUS"
        bad_path = root / "bad.json"
        bad_path.write_text(json.dumps(payload))

        with self.assertRaises(store_mod.RegistryStoreError):
            DatasetRegistry.load(bad_path)

    def test_duplicate_dataset_identity_within_file_raises(self):
        root = _tmp_root()
        registry, _ = _build_registered_registry(root)
        payload = registry.export_snapshot()
        payload["datasets"].append(payload["datasets"][0])  # duplicate identity
        bad_path = root / "bad.json"
        bad_path.write_text(json.dumps(payload))

        with self.assertRaises(store_mod.RegistryStoreError):
            DatasetRegistry.load(bad_path)

    def test_corrupted_file_is_not_silently_overwritten_by_load(self):
        """Loading a corrupted file must raise, not repair-and-rewrite it."""
        root = _tmp_root()
        bad_path = root / "bad.json"
        original_bad_text = "{not json at all"
        bad_path.write_text(original_bad_text)

        with self.assertRaises(store_mod.RegistryStoreError):
            DatasetRegistry.load(bad_path)

        self.assertEqual(bad_path.read_text(), original_bad_text)

    def test_manifest_with_wrong_field_set_raises(self):
        root = _tmp_root()
        registry, _ = _build_registered_registry(root)
        payload = registry.export_snapshot()
        payload["datasets"][0]["manifest"]["files"][0]["unexpected"] = 1
        bad_path = root / "bad.json"
        bad_path.write_text(json.dumps(payload))

        with self.assertRaises(store_mod.RegistryStoreError):
            DatasetRegistry.load(bad_path)


class TestSafeWrites(unittest.TestCase):
    def test_failed_save_leaves_existing_store_file_untouched(self):
        root = _tmp_root()
        registry, _ = _build_registered_registry(root)
        store_path = root / "registry.json"
        registry.save(store_path)
        original_text = store_path.read_text()

        # Force the atomic-replace step to fail by making the parent
        # directory read-only after the temp file would be created in
        # it; instead, simulate failure by monkeypatching os.replace.
        real_replace = os.replace

        def failing_replace(*args, **kwargs):
            raise OSError("simulated write failure")

        os.replace = failing_replace
        try:
            with self.assertRaises(OSError):
                registry.save(store_path)
        finally:
            os.replace = real_replace

        # Existing store file must be completely unchanged.
        self.assertEqual(store_path.read_text(), original_text)

    def test_failed_save_does_not_leave_stray_temp_file(self):
        root = _tmp_root()
        registry, _ = _build_registered_registry(root)
        store_path = root / "registry.json"

        real_replace = os.replace

        def failing_replace(*args, **kwargs):
            raise OSError("simulated write failure")

        os.replace = failing_replace
        try:
            with self.assertRaises(OSError):
                registry.save(store_path)
        finally:
            os.replace = real_replace

        leftover = [p for p in root.iterdir() if p.name.startswith(f".{store_path.name}.")]
        self.assertEqual(leftover, [])

    def test_repeated_save_reload_cycles_remain_consistent(self):
        root = _tmp_root()
        registry, dataset_dir = _build_registered_registry(root)
        store_path = root / "registry.json"

        current = registry
        for _ in range(5):
            current.save(store_path)
            current = DatasetRegistry.load(store_path)

        restored = current.get("synthA", "v1")
        self.assertIsNotNone(restored)
        self.assertEqual(restored.status, RegistryStatus.VALIDATED)


class TestBackwardCompatibility(unittest.TestCase):
    """Confirms the original Stage 1 public API is unchanged."""

    def test_register_get_all_records_unaffected_by_persistence_methods(self):
        root = _tmp_root()
        dataset_dir = root / "dataset"
        make_synthetic_dataset_dir(dataset_dir, DEFAULT_SYNTHETIC_FILES)
        registry = DatasetRegistry()
        manifest = DatasetRegistry.build_manifest_from_directory("synthA", "v1", dataset_dir)

        record = registry.register("synthA", "v1", manifest)
        self.assertEqual(record.dataset_name, "synthA")
        self.assertEqual(registry.get("synthA", "v1"), record)
        self.assertEqual(registry.all_records(), [record])

    def test_validate_unaffected_by_persistence_methods(self):
        root = _tmp_root()
        registry, dataset_dir = _build_registered_registry(root)
        report = registry.validate("synthA", "v1", dataset_dir)
        self.assertEqual(report.status, RegistryStatus.VALIDATED)

    def test_a_registry_never_saved_or_loaded_behaves_exactly_as_stage1(self):
        """A DatasetRegistry that never touches save/load/export_snapshot
        must behave identically to Stage 1's own registry - i.e. these
        new methods are purely additive."""
        root = _tmp_root()
        dataset_dir = root / "dataset"
        make_synthetic_dataset_dir(dataset_dir, DEFAULT_SYNTHETIC_FILES)
        registry = DatasetRegistry()
        manifest = DatasetRegistry.build_manifest_from_directory("synthA", "v1", dataset_dir)
        registry.register("synthA", "v1", manifest)
        report = registry.validate("synthA", "v1", dataset_dir)
        self.assertEqual(report.status, RegistryStatus.VALIDATED)
        self.assertEqual(len(registry.all_records()), 1)


if __name__ == "__main__":
    unittest.main()
