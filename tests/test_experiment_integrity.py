"""Phase A: experiment identity (A1) versus full-record integrity (A2).

Pure metadata tests; no h5py or real data needed.
"""
from __future__ import annotations

import json
import unittest
from dataclasses import replace

from src.openuvs.ecosystem_common import EcosystemError
from src.openuvs.experiment_registry import ExperimentRegistryError, ExperimentStore, LEGACY_SCHEMA
from tests.test_ecosystem_registries import SHA_A, SHA_B, make_record, proto, tmpdir

ROW = {"video_id": "v1", "S": 0.5, "F": 0.3, "H": 0.6, "PoR": 0.4, "PoH": 0.8,
       "prediction_sha256": SHA_A, "error": None}


class TestIdentityAndIntegrity(unittest.TestCase):
    def test_unchanged_record_verifies(self):
        rec = make_record()
        self.assertTrue(rec.verify())
        self.assertEqual(rec.experiment_id, "exp-" + rec.identity_sha256[:12])
        self.assertNotEqual(rec.identity_sha256, rec.record_sha256)

    def test_changed_result_field_fails_integrity_but_not_identity(self):
        rec = make_record()
        for bad in (
            replace(rec, aggregates={**rec.aggregates, "mean_S": 0.99}),
            replace(rec, rows=({**ROW, "S": 0.51},)),
            replace(rec, n_videos_ok=7),
            replace(rec, complete=False),
        ):
            d = bad.verify_detail()
            self.assertFalse(bad.verify())
            self.assertFalse(d["record_matches"])
            self.assertTrue(d["identity_matches"])

    def test_changed_provenance_fails(self):
        rec = make_record()
        for bad in (replace(rec, openuvs_version="9.9.9"), replace(rec, adapter_version="2"),
                    replace(rec, submission_id="sub-other"), replace(rec, protocol_fingerprint_sha256="c" * 64),
                    replace(rec, split_manifest_sha256="d" * 64)):
            self.assertFalse(bad.verify())

    def test_changed_environment_fails_integrity_only(self):
        rec = make_record()
        for bad in (replace(rec, python_version="2.7"), replace(rec, platform="other"),
                    replace(rec, numpy_version="0.1")):
            d = bad.verify_detail()
            self.assertFalse(bad.verify())
            self.assertTrue(d["identity_matches"] and not d["record_matches"])

    def test_changed_timestamp_fails_integrity(self):
        rec = make_record()
        bad = replace(rec, created_utc="2030-01-01T00:00:00+00:00")
        self.assertFalse(bad.verify())
        self.assertTrue(bad.verify_detail()["identity_matches"])

    def test_corrupted_serialized_record_is_refused_on_load(self):
        store = ExperimentStore()
        rec = store.add(make_record())
        d = tmpdir()
        store.save(d / "e.json")
        data = json.loads((d / "e.json").read_text())
        data["experiments"][0]["created_utc"] = "2031-01-01T00:00:00+00:00"
        (d / "bad.json").write_text(json.dumps(data))
        with self.assertRaises(ExperimentRegistryError):
            ExperimentStore.load(d / "bad.json")
        data["experiments"][0].pop("record_sha256")
        (d / "bad2.json").write_text(json.dumps(data))
        with self.assertRaises(ExperimentRegistryError):
            ExperimentStore.load(d / "bad2.json")
        self.assertEqual(ExperimentStore.load(d / "e.json").get(rec.experiment_id), rec)

    def test_identical_rerun_has_same_identity_but_distinct_record_hash(self):
        a = make_record()
        b = make_record(created_utc="2026-02-02T00:00:00+00:00", platform="elsewhere", python_version="3.12")
        self.assertEqual((a.experiment_id, a.identity_sha256), (b.experiment_id, b.identity_sha256))
        self.assertNotEqual(a.record_sha256, b.record_sha256)
        store = ExperimentStore()
        store.add(a)
        self.assertIs(store.add(b), a)  # same identity, same results: the first record is kept
        self.assertEqual(len(store.all()), 1)

    def test_same_identity_different_results_is_a_conflict(self):
        store = ExperimentStore()
        store.add(make_record())
        with self.assertRaises(ExperimentRegistryError):
            store.add(make_record(aggregates={"mean_S": 0.123}))

    def test_meaningful_changes_give_distinct_identities(self):
        base = make_record()
        variants = [
            make_record(random_baseline_seed=8), make_record(n_trials=50), make_record(h5_sha256=SHA_A),
            make_record(split_index=1), make_record(adapter_version="2"), make_record(model_id="m9"),
            make_record(split_manifest_sha256=SHA_B), make_record(protocol=proto(aggregation_convention="avg")),
            make_record(rows=({**ROW, "prediction_sha256": SHA_B},)),
        ]
        ids = {v.experiment_id for v in variants} | {base.experiment_id}
        self.assertEqual(len(ids), len(variants) + 1)

    def test_results_do_not_define_identity(self):
        a, b = make_record(), make_record(aggregates={"mean_S": 0.1}, rows=({**ROW, "S": 0.1},))
        self.assertEqual(a.identity_sha256, b.identity_sha256)

    def test_legacy_schema_is_refused_with_clear_message(self):
        d = tmpdir()
        (d / "old.json").write_text(json.dumps({"schema": LEGACY_SCHEMA, "experiments": []}))
        with self.assertRaises(ExperimentRegistryError) as ctx:
            ExperimentStore.load(d / "old.json")
        self.assertIn("re-run", str(ctx.exception))

    def test_wrong_schema_is_an_ecosystem_error(self):
        d = tmpdir()
        (d / "x.json").write_text(json.dumps({"schema": "something-else"}))
        with self.assertRaises(EcosystemError):
            ExperimentStore.load(d / "x.json")


if __name__ == "__main__":
    unittest.main()
