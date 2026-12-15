"""Tests for the ecosystem registries and the comparability assessment.

None of these tests needs h5py or any real dataset: they exercise metadata
registration, immutability, persistence, fingerprinting and classification.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from src.openuvs.adapters import Adapter, AdapterError, AdapterRegistry
from src.openuvs.compatibility import FULL, NOT, PARTIAL, assess
from src.openuvs.comparison import ComparisonError, build_report, render_markdown
from src.openuvs.ecosystem_common import EcosystemError
from src.openuvs.experiment_registry import (
    ExperimentRecord, ExperimentRegistryError, ExperimentStore, seal_record,
)
from src.openuvs.model_registry import ModelRecord, ModelRegistry, ModelRegistryError
from src.openuvs.protocol_registry import (
    ProtocolProfile, ProtocolRegistry, ProtocolRegistryError, diff_profiles,
)

SHA_A = "a" * 64
SHA_B = "b" * 64


def tmpdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="openuvs_eco_test_"))


def model(**kw):
    base = dict(model_id="m1", version="1", display_name="Model One", adapter_name="DSNet",
                supervision="unsupervised", feature_backbone="GoogLeNet-pool5",
                training_conditions="canonical split, 5 folds", checkpoint_sha256=SHA_A)
    base.update(kw)
    return ModelRecord(**base)


def proto(**kw):
    base = dict(protocol_id="p", version="1", dataset_name="SumMe", dataset_version="eccv16",
                partition_family="DSNet", split_set_hash="split-1", aggregation_convention="max",
                random_baseline_seed=7)
    base.update(kw)
    return ProtocolProfile(**base)


class TestAdapters(unittest.TestCase):
    def test_builtin_adapters_present(self):
        self.assertEqual(AdapterRegistry().names(), ["CA-SUM", "DSNet", "VASNet-XAI-SUM"])
        self.assertEqual(AdapterRegistry().get("DSNet").filename_for("v1"), "v1_raw_pred.npz")
        self.assertEqual(AdapterRegistry().get("CA-SUM").filename_for("v1"), "v1_importance_scores.npy")

    def test_duplicate_name_rejected(self):
        reg = AdapterRegistry()
        a = Adapter("X", "1", "d", lambda p: np.ones(3), lambda v: v + ".txt")
        reg.register(a)
        with self.assertRaises(AdapterError):
            reg.register(a)

    def test_unknown_adapter(self):
        with self.assertRaises(AdapterError):
            AdapterRegistry().get("nope")

    def test_load_validates_array(self):
        reg = AdapterRegistry()
        reg.register(Adapter("two_d", "1", "d", lambda p: np.ones((2, 2)), lambda v: v))
        reg.register(Adapter("nan", "1", "d", lambda p: np.array([1.0, np.nan]), lambda v: v))
        reg.register(Adapter("boom", "1", "d", lambda p: 1 / 0, lambda v: v))
        reg.register(Adapter("ok", "1", "d", lambda p: np.arange(4), lambda v: v))
        for name in ("two_d", "nan", "boom"):
            with self.assertRaises(AdapterError):
                reg.load(name, "x")
        self.assertEqual(len(reg.load("ok", "x")), 4)


class TestModelRegistry(unittest.TestCase):
    def test_register_idempotent_and_conflict(self):
        reg = ModelRegistry()
        reg.register(model())
        reg.register(model())
        self.assertEqual(len(reg.all_records()), 1)
        with self.assertRaises(ModelRegistryError):
            reg.register(model(supervision="supervised"))
        reg.register(model(version="2", supervision="supervised"))
        self.assertEqual(len(reg.all_records()), 2)

    def test_status_is_registered_only(self):
        self.assertEqual(model().status, "registered")

    def test_validation(self):
        for bad in (dict(supervision="semi"), dict(checkpoint_sha256="xyz"),
                    dict(display_name=" "), dict(model_id="bad id")):
            with self.assertRaises(EcosystemError):
                ModelRegistry().register(model(**bad))

    def test_unknown_adapter_rejected(self):
        with self.assertRaises(ModelRegistryError):
            ModelRegistry().register(model(adapter_name="ghost"), AdapterRegistry())

    def test_save_load_roundtrip_deterministic(self):
        reg = ModelRegistry()
        reg.register(model(contributors=("A", "B")))
        reg.register(model(model_id="m0"))
        d = tmpdir()
        reg.save(d / "a.json")
        loaded = ModelRegistry.load(d / "a.json")
        loaded.save(d / "b.json")
        self.assertEqual((d / "a.json").read_bytes(), (d / "b.json").read_bytes())
        self.assertEqual(loaded.get("m1", "1"), reg.get("m1", "1"))

    def test_load_wrong_schema(self):
        d = tmpdir()
        (d / "x.json").write_text(json.dumps({"schema": "other"}))
        with self.assertRaises(EcosystemError):
            ModelRegistry.load(d / "x.json")


class TestProtocolRegistry(unittest.TestCase):
    def test_fingerprint_ignores_notes_but_not_content(self):
        self.assertEqual(proto().fingerprint_hash(), proto(notes="x").fingerprint_hash())
        self.assertNotEqual(proto().fingerprint_hash(), proto(aggregation_convention="avg").fingerprint_hash())
        self.assertNotEqual(proto().fingerprint_hash(), proto(random_baseline_seed=8).fingerprint_hash())

    def test_immutable_versions(self):
        reg = ProtocolRegistry()
        reg.register(proto())
        reg.register(proto())
        with self.assertRaises(ProtocolRegistryError):
            reg.register(proto(summary_budget=0.2))
        reg.register(proto(version="2", summary_budget=0.2))
        self.assertEqual(reg.versions("p"), ["1", "2"])

    def test_conflict_message_when_only_one_profile_pins_a_manifest(self):
        reg = ProtocolRegistry()
        reg.register(proto(split_manifest_sha256=SHA_A))
        with self.assertRaises(ProtocolRegistryError) as ctx:
            reg.register(proto())
        self.assertIn("split_manifest_sha256", str(ctx.exception))
        self.assertEqual(diff_profiles(proto(), proto(split_manifest_sha256=SHA_A)),
                         {"split_manifest_sha256": (None, SHA_A)})

    def test_avg_and_max_are_explicit_alternatives(self):
        base = proto()
        alt = base.with_aggregation("avg", "1-avg")
        self.assertEqual(diff_profiles(base, alt), {"aggregation_convention": ("max", "avg")})

    def test_validation(self):
        for bad in (dict(aggregation_convention="mean"), dict(summary_budget=0), dict(summary_budget=1.5),
                    dict(random_baseline_trials=0), dict(metric_set=()), dict(dataset_name="")):
            with self.assertRaises(ProtocolRegistryError):
                ProtocolRegistry().register(proto(**bad))

    def test_persistence_detects_tampering(self):
        reg = ProtocolRegistry()
        reg.register(proto())
        d = tmpdir()
        reg.save(d / "p.json")
        again = ProtocolRegistry.load(d / "p.json")
        self.assertEqual(again.get("p", "1").fingerprint_hash(), proto().fingerprint_hash())
        data = json.loads((d / "p.json").read_text())
        data["protocols"][0]["random_baseline_seed"] = 99
        (d / "p.json").write_text(json.dumps(data))
        with self.assertRaises(ProtocolRegistryError):
            ProtocolRegistry.load(d / "p.json")

    def test_to_protocol_fingerprint(self):
        fp = proto().to_protocol_fingerprint()
        self.assertEqual(fp.dataset_name, "SumMe")
        self.assertEqual(fp.aggregation_convention, "max")


class TestCompatibility(unittest.TestCase):
    def test_identical_complete_is_fully_comparable(self):
        r = assess(model(), proto(), model(model_id="m2"), proto(version="2"))
        self.assertEqual(r.classification, FULL)
        self.assertEqual(r.comparative_evidence_level, 2)
        self.assertIn("Level 3", r.evidence_note)

    def test_supervision_difference_is_partial(self):
        r = assess(model(), proto(), model(model_id="m2", supervision="supervised"), proto())
        self.assertEqual(r.classification, PARTIAL)
        self.assertTrue(any("supervision" in x for x in r.reasons))

    def test_missing_backbone_is_partial_not_full(self):
        r = assess(model(), proto(), model(model_id="m2", feature_backbone=None), proto())
        self.assertEqual(r.classification, PARTIAL)

    def test_missing_checkpoint_hash_is_partial(self):
        r = assess(model(), proto(), model(model_id="m2", checkpoint_sha256=None), proto())
        self.assertEqual(r.classification, PARTIAL)

    def test_missing_model_record_is_partial(self):
        self.assertEqual(assess(None, proto(), model(), proto()).classification, PARTIAL)

    def test_different_split_is_partial_with_no_same_protocol_claim(self):
        r = assess(model(), proto(), model(model_id="m2"), proto(split_set_hash="split-2"))
        self.assertEqual(r.classification, PARTIAL)
        self.assertEqual(r.protocol_level, 3)
        self.assertIsNone(r.comparative_evidence_level)

    def test_aggregation_difference_is_partial(self):
        r = assess(model(), proto(), model(model_id="m2"), proto(aggregation_convention="avg"))
        self.assertEqual(r.classification, PARTIAL)

    def test_result_defining_differences_are_not_comparable(self):
        for change in (dict(dataset_name="TVSum"), dict(summary_budget=0.2),
                       dict(segmentation="other"), dict(metric_set=("S", "F"))):
            r = assess(model(), proto(), model(model_id="m2"), proto(**change))
            self.assertEqual(r.classification, NOT, change)
            self.assertIsNone(r.comparative_evidence_level)


def make_record(model_id="m1", protocol=None, rows=None, **over):
    protocol = protocol or proto()
    rows = tuple(rows or [{"video_id": "v1", "S": 0.5, "F": 0.3, "H": 0.6, "PoR": 0.4, "PoH": 0.8,
                           "prediction_sha256": SHA_A, "error": None}])
    aggregates = {"mean_S": 0.5, "mean_F": 0.3, "mean_H": 0.6, "mean_PoR": 0.4, "mean_PoH": 0.8}
    aggregates.update(over.pop("aggregates", {}))
    vals = dict(
        model_id=model_id, model_version="1", submission_id="sub-x", adapter_name="DSNet", adapter_version="1.0.0",
        protocol_id=protocol.protocol_id, protocol_version=protocol.version,
        protocol_fingerprint_sha256=protocol.fingerprint_hash(), dataset_name=protocol.dataset_name,
        h5_sha256=SHA_B, split_index=0, split_manifest_id="split-aaaaaaaaaaaa", split_manifest_sha256=SHA_A,
        n_trials=100, random_baseline_seed=7, eval_metric=protocol.aggregation_convention, rows=rows,
        aggregates=aggregates,
        coverage={"status": "complete", "n_expected": 1, "n_evaluated": 1, "coverage_pct": 100.0, "missing": [],
                  "unexpected": [], "duplicates": [], "failed": []},
        completion_status="complete", n_videos_ok=1, n_videos_failed=0, complete=True,
        openuvs_version="1.1.1", python_version="3", platform="p", numpy_version="2",
        created_utc="2026-01-01T00:00:00+00:00",
    )
    vals.update(over)
    return seal_record(**vals)


class TestExperimentStoreAndComparison(unittest.TestCase):
    def test_verify_and_tamper_detection(self):
        rec = make_record()
        self.assertTrue(rec.verify())
        from dataclasses import replace
        tampered = replace(rec, aggregates={**rec.aggregates, "mean_S": 0.99})
        self.assertFalse(tampered.verify())
        with self.assertRaises(ExperimentRegistryError):
            ExperimentStore().add(tampered)

    def test_store_roundtrip_and_query(self):
        store = ExperimentStore()
        store.add(make_record("m1"))
        store.add(make_record("m2"))
        store.add(make_record("m1"))
        self.assertEqual(len(store.all()), 2)
        self.assertEqual(len(store.query(model_id="m2")), 1)
        d = tmpdir()
        store.save(d / "e.json")
        again = ExperimentStore.load(d / "e.json")
        self.assertEqual([r.experiment_id for r in again.all()], [r.experiment_id for r in store.all()])
        again.save(d / "f.json")
        self.assertEqual((d / "e.json").read_bytes(), (d / "f.json").read_bytes())

    def _registries(self):
        models, protos = ModelRegistry(), ProtocolRegistry()
        models.register(model())
        models.register(model(model_id="m2", supervision="supervised"))
        protos.register(proto())
        return models, protos

    def test_report_has_no_ranking_and_classifies_pairs(self):
        models, protos = self._registries()
        report = build_report([make_record("m1"), make_record("m2")], models, protos)
        self.assertEqual(len(report["pairs"]), 1)
        self.assertEqual(report["pairs"][0]["classification"], PARTIAL)
        keys = set(report) | {k for e in report["experiments"] for k in e} | {k for p in report["pairs"] for k in p}
        self.assertFalse({"rank", "ranking", "winner", "best"} & keys)
        text = render_markdown(report)
        self.assertIn("No ranking is produced", text)
        self.assertIn("PoH value above 100 percent", text)

    def test_report_needs_two_and_known_protocol(self):
        models, protos = self._registries()
        with self.assertRaises(ComparisonError):
            build_report([make_record()], models, protos)
        other = proto(protocol_id="unknown")
        with self.assertRaises(ComparisonError):
            build_report([make_record("m1"), make_record("m2", protocol=other)], models, protos)


if __name__ == "__main__":
    unittest.main()
