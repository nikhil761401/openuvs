"""Unit tests for openuvs.audit.audit(). Standard-library unittest only."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.openuvs.audit import audit, current_environment_fingerprint, human_readable_report
from src.openuvs.models import AuditStatus, ProtocolFingerprint, ProvenanceRecord
from src.openuvs.registry import DatasetRegistry
from src.openuvs.serialization import to_json
from tests.fixtures import DEFAULT_SYNTHETIC_FILES, make_synthetic_dataset_dir


def _complete_fingerprint(**overrides) -> ProtocolFingerprint:
    base = dict(
        dataset_name="synthA",
        dataset_version="v1",
        partition_family="family_x",
        split_set_hash="deadbeef" * 8,
        aggregation_convention="max",
        random_baseline_trials=100,
        random_baseline_seed=20260001,
        metric_set=["F1", "PoR", "PoH"],
        checkpoint_hash="cafebabe" * 8,
        software_version="python3.10.12",
    )
    base.update(overrides)
    return ProtocolFingerprint(**base)


class TestMetadataCompleteness(unittest.TestCase):
    def test_fully_populated_record_passes_metadata(self):
        record = ProvenanceRecord(run_id="run1", protocol_fingerprint=_complete_fingerprint())
        report = audit(record, registry=None)
        self.assertEqual(report.metadata_completeness.status, AuditStatus.PASS)

    def test_missing_mandatory_field_fails_metadata(self):
        fp = _complete_fingerprint(checkpoint_hash=None)
        record = ProvenanceRecord(run_id="run2", protocol_fingerprint=fp)
        report = audit(record, registry=None)
        self.assertEqual(report.metadata_completeness.status, AuditStatus.FAIL)
        self.assertIn("checkpoint_hash", report.metadata_completeness.detail)

    def test_missing_optional_software_version_does_not_fail_metadata(self):
        # software_version is NOT in REQUIRED_FINGERPRINT_FIELDS
        fp = _complete_fingerprint(software_version=None)
        record = ProvenanceRecord(run_id="run3", protocol_fingerprint=fp)
        report = audit(record, registry=None)
        self.assertEqual(report.metadata_completeness.status, AuditStatus.PASS)


class TestArtifactIntegrity(unittest.TestCase):
    def test_unknown_dataset_reference_is_indeterminate(self):
        registry = DatasetRegistry()  # empty - nothing registered
        fp = _complete_fingerprint()
        record = ProvenanceRecord(run_id="run4", protocol_fingerprint=fp)
        report = audit(record, registry=registry)
        self.assertEqual(report.artifact_integrity.status, AuditStatus.INDETERMINATE)

    def test_no_registry_supplied_is_indeterminate(self):
        fp = _complete_fingerprint()
        record = ProvenanceRecord(run_id="run5", protocol_fingerprint=fp)
        report = audit(record, registry=None)
        self.assertEqual(report.artifact_integrity.status, AuditStatus.INDETERMINATE)

    def test_dataset_hash_mismatch_fails_artifact_integrity(self):
        registry = DatasetRegistry()
        with tempfile.TemporaryDirectory() as td:
            root = make_synthetic_dataset_dir(Path(td), DEFAULT_SYNTHETIC_FILES)
            manifest = registry.build_manifest_from_directory("synthA", "v1", root)
            registry.register("synthA", "v1", manifest)
            # Tamper with a file so validation finds a mismatch -> INVALID
            (root / "video_001" / "features.txt").write_bytes(b"TAMPERED")
            registry.validate("synthA", "v1", root)

            fp = _complete_fingerprint()
            record = ProvenanceRecord(run_id="run6", protocol_fingerprint=fp)
            report = audit(record, registry=registry)
            self.assertEqual(report.artifact_integrity.status, AuditStatus.FAIL)

    def test_registered_but_not_yet_validated_is_indeterminate(self):
        registry = DatasetRegistry()
        with tempfile.TemporaryDirectory() as td:
            root = make_synthetic_dataset_dir(Path(td), DEFAULT_SYNTHETIC_FILES)
            manifest = registry.build_manifest_from_directory("synthA", "v1", root)
            registry.register("synthA", "v1", manifest)
            # No .validate() call yet - status stays REGISTERED
            fp = _complete_fingerprint()
            record = ProvenanceRecord(run_id="run7", protocol_fingerprint=fp)
            report = audit(record, registry=registry)
            self.assertEqual(report.artifact_integrity.status, AuditStatus.INDETERMINATE)

    def test_validated_dataset_passes_artifact_integrity(self):
        registry = DatasetRegistry()
        with tempfile.TemporaryDirectory() as td:
            root = make_synthetic_dataset_dir(Path(td), DEFAULT_SYNTHETIC_FILES)
            manifest = registry.build_manifest_from_directory("synthA", "v1", root)
            registry.register("synthA", "v1", manifest)
            registry.validate("synthA", "v1", root)
            fp = _complete_fingerprint()
            record = ProvenanceRecord(run_id="run8", protocol_fingerprint=fp)
            report = audit(record, registry=registry)
            self.assertEqual(report.artifact_integrity.status, AuditStatus.PASS)


class TestProtocolConsistency(unittest.TestCase):
    def test_protocol_fingerprint_mismatch_invalid_convention_fails(self):
        fp = _complete_fingerprint(aggregation_convention="median")  # not avg/max
        record = ProvenanceRecord(run_id="run9", protocol_fingerprint=fp)
        report = audit(record, registry=None)
        self.assertEqual(report.protocol_consistency.status, AuditStatus.FAIL)

    def test_seed_metadata_inconsistency_fails(self):
        fp = _complete_fingerprint(random_baseline_trials=100, random_baseline_seed=None)
        record = ProvenanceRecord(run_id="run10", protocol_fingerprint=fp)
        report = audit(record, registry=None)
        self.assertEqual(report.protocol_consistency.status, AuditStatus.FAIL)
        self.assertIn("seed", report.protocol_consistency.detail)

    def test_consistent_protocol_passes(self):
        fp = _complete_fingerprint()
        record = ProvenanceRecord(run_id="run11", protocol_fingerprint=fp)
        report = audit(record, registry=None)
        self.assertEqual(report.protocol_consistency.status, AuditStatus.PASS)


class TestOutOfScopeDimensionsAlwaysIndeterminate(unittest.TestCase):
    def test_execution_reproducibility_and_scientific_validity_always_indeterminate(self):
        fp = _complete_fingerprint()
        record = ProvenanceRecord(run_id="run12", protocol_fingerprint=fp)
        report = audit(record, registry=None)
        self.assertEqual(report.execution_reproducibility.status, AuditStatus.INDETERMINATE)
        self.assertEqual(report.scientific_validity.status, AuditStatus.INDETERMINATE)

    def test_pass_on_first_three_dimensions_never_implies_reproducible(self):
        registry = DatasetRegistry()
        with tempfile.TemporaryDirectory() as td:
            root = make_synthetic_dataset_dir(Path(td), DEFAULT_SYNTHETIC_FILES)
            manifest = registry.build_manifest_from_directory("synthA", "v1", root)
            registry.register("synthA", "v1", manifest)
            registry.validate("synthA", "v1", root)
            fp = _complete_fingerprint()
            record = ProvenanceRecord(run_id="run13", protocol_fingerprint=fp)
            report = audit(record, registry=registry)
            self.assertEqual(report.metadata_completeness.status, AuditStatus.PASS)
            self.assertEqual(report.artifact_integrity.status, AuditStatus.PASS)
            self.assertEqual(report.protocol_consistency.status, AuditStatus.PASS)
            # Dimensions 4 and 5 are NEVER upgraded to PASS by this auditor,
            # regardless of how clean dimensions 1-3 are.
            self.assertEqual(report.execution_reproducibility.status, AuditStatus.INDETERMINATE)
            self.assertEqual(report.scientific_validity.status, AuditStatus.INDETERMINATE)


class TestDeterminism(unittest.TestCase):
    def test_deterministic_audit_report_serialization(self):
        fp = _complete_fingerprint()
        record = ProvenanceRecord(
            run_id="run14",
            protocol_fingerprint=fp,
            environment_fingerprint=current_environment_fingerprint(),
        )
        report = audit(record, registry=None)
        json1 = to_json(report)
        # Re-run audit (not re-serialize the same object) to confirm
        # repeated invocation produces identical dimension outcomes.
        report2 = audit(record, registry=None)
        json2 = to_json(report2)
        # generated_at timestamps will differ; compare everything else.
        import json as _json
        d1 = _json.loads(json1)
        d2 = _json.loads(json2)
        del d1["generated_at"], d2["generated_at"]
        self.assertEqual(d1, d2)

    def test_human_readable_report_runs_without_error(self):
        fp = _complete_fingerprint()
        record = ProvenanceRecord(run_id="run15", protocol_fingerprint=fp)
        report = audit(record, registry=None)
        text = human_readable_report(report)
        self.assertIn("run15", text)
        self.assertIn("INDETERMINATE", text)


if __name__ == "__main__":
    unittest.main()
