"""Phase C: split manifests, coverage accounting and batch behaviour."""
from __future__ import annotations

import dataclasses
import json
import unittest

from src.openuvs.batch import BatchError, run_batch
from src.openuvs.split_manifest import (
    COMPLETE, FAILED_VIDEOS, NO_MANIFEST, PARTIAL, SplitManifest, SplitManifestError, assess_coverage,
)
from tests.test_ecosystem_batch import Fixture, _setup
from tests.test_ecosystem_registries import SHA_A, tmpdir

import numpy as np


def manifest(ids=("video_1", "video_2"), **kw):
    base = dict(dataset_name="SumMe", dataset_version="v", partition_family="DSNet", split_index=0,
                test_video_ids=tuple(ids))
    base.update(kw)
    return SplitManifest(**base)


class TestManifest(unittest.TestCase):
    def test_roundtrip_and_hash(self):
        m = manifest(train_video_ids=("t1",), reference_sha256=SHA_A)
        d = tmpdir()
        m.save(d / "m.json")
        again = SplitManifest.load(d / "m.json")
        self.assertEqual(again.sha256(), m.sha256())
        self.assertEqual(manifest(ids=("video_2", "video_1")).sha256(), manifest().sha256())  # order ignored
        self.assertNotEqual(manifest(ids=("video_1",)).sha256(), manifest().sha256())
        self.assertNotEqual(manifest(split_index=1).sha256(), manifest().sha256())

    def test_edited_manifest_is_refused(self):
        d = tmpdir()
        manifest().save(d / "m.json")
        data = json.loads((d / "m.json").read_text())
        data["test_video_ids"].append("video_3")
        (d / "bad.json").write_text(json.dumps(data))
        with self.assertRaises(SplitManifestError):
            SplitManifest.load(d / "bad.json")
        data.pop("manifest_sha256")
        (d / "unsealed.json").write_text(json.dumps(data))
        with self.assertRaises(SplitManifestError):
            SplitManifest.load(d / "unsealed.json")

    def test_invalid_splits(self):
        for bad in (
            dict(ids=()), dict(ids=("a", "a")), dict(ids=("a",), train_video_ids=("a",)),
            dict(ids=("a",), val_video_ids=("b", "b")), dict(ids=("a",), split_index=-1),
            dict(ids=("a",), dataset_name=""), dict(ids=("a",), reference_sha256="xyz"),
            dict(ids=("a",), train_video_ids=("b",), val_video_ids=("b",)), dict(ids=("",)),
        ):
            with self.assertRaises(SplitManifestError, msg=bad):
                manifest(**bad).validate()

    def test_coverage_cases(self):
        m = manifest(ids=("a", "b", "c"))
        exact = assess_coverage(m, ["a", "b", "c"])
        self.assertEqual((exact.status, exact.coverage_pct), (COMPLETE, 100.0))
        miss = assess_coverage(m, ["a", "b"])
        self.assertEqual((miss.status, miss.missing), (PARTIAL, ("c",)))
        self.assertFalse(miss.complete)
        self.assertEqual(round(miss.coverage_pct, 2), 66.67)
        self.assertEqual(assess_coverage(m, ["a", "b", "z", "c"]).unexpected, ("z",))
        self.assertEqual(assess_coverage(m, ["a", "a", "b", "c"]).duplicates, ("a",))
        failed = assess_coverage(m, ["a", "b", "c"], failed=["b"])
        self.assertEqual((failed.status, failed.failed, failed.coverage_pct), (FAILED_VIDEOS, ("b",), 66.6667))
        self.assertTrue(assess_coverage(m, ["a"], allow_partial=True).partial_declared)
        none = assess_coverage(None, ["a", "b"])
        self.assertEqual((none.status, none.coverage_pct), (NO_MANIFEST, None))


class TestBatchCoverage(unittest.TestCase):
    def setUp(self):
        _setup()

    def _run(self, fx, sub=None, protocol=None, **kw):
        return run_batch(models=fx.models, adapters=fx.adapters, submission=sub or fx.submit(),
                         protocol=protocol or fx.protocol, h5_path=fx.h5, **kw)

    def test_exact_coverage_is_complete(self):
        fx = Fixture()
        rec = self._run(fx, manifest=manifest())
        self.assertTrue(rec.complete)
        self.assertEqual(rec.completion_status, COMPLETE)
        self.assertEqual((rec.coverage["n_expected"], rec.coverage["n_evaluated"]), (2, 2))
        self.assertEqual(rec.split_manifest_sha256, manifest().sha256())
        self.assertTrue(rec.verify())

    def test_missing_video_stops_unless_partial_is_explicit(self):
        fx = Fixture(video_ids=("video_1", "video_2", "video_3"))
        sub = fx.submit(prediction_files={k: v for k, v in fx.files.items() if k != "video_3"})
        m = manifest(ids=("video_1", "video_2", "video_3"))
        with self.assertRaises(BatchError) as ctx:
            self._run(fx, sub=sub, manifest=m)
        self.assertIn("video_3", str(ctx.exception))
        rec = self._run(fx, sub=sub, manifest=m, allow_partial=True)
        self.assertEqual(rec.completion_status, PARTIAL)
        self.assertFalse(rec.complete)
        self.assertEqual(rec.coverage["missing"], ["video_3"])
        self.assertAlmostEqual(rec.coverage["coverage_pct"], 66.6667, places=3)
        self.assertTrue(rec.coverage["partial_declared"])

    def test_unexpected_video_stops(self):
        fx = Fixture()
        with self.assertRaises(BatchError) as ctx:
            self._run(fx, manifest=manifest(ids=("video_1",)))
        self.assertIn("video_2", str(ctx.exception))

    def test_duplicate_submitted_id_stops(self):
        fx = Fixture()
        sub = fx.submit()
        dup = dataclasses.replace(sub, files=sub.files + (sub.files[0],))
        with self.assertRaises(BatchError) as ctx:
            self._run(fx, sub=dup, manifest=manifest())
        self.assertIn("duplicated", str(ctx.exception))

    def test_wrong_dataset_version_family_split_and_reference(self):
        fx = Fixture()
        for bad in (dict(dataset_name="TVSum"), dict(dataset_version="other"), dict(partition_family="XAI-SUM_CA-SUM"),
                    dict(reference_sha256="e" * 64)):
            with self.assertRaises(BatchError, msg=bad):
                self._run(fx, manifest=manifest(**bad))
        with self.assertRaises(BatchError):
            self._run(fx, manifest=manifest(split_index=2), split_index=0)

    def test_mismatched_manifest_hash_pinned_in_protocol(self):
        fx = Fixture()
        pinned = dataclasses.replace(fx.protocol, split_manifest_sha256=manifest().sha256())
        self.assertTrue(self._run(fx, protocol=pinned, manifest=manifest()).complete)
        with self.assertRaises(BatchError) as ctx:
            self._run(fx, protocol=pinned, manifest=manifest(ids=("video_1", "video_2"), manifest_version="2"))
        self.assertIn("pinned", str(ctx.exception))

    def test_failed_video_is_not_complete(self):
        fx = Fixture()
        sub = fx.submit()
        np.savez(fx.files["video_2"], derived_frame_importance_scores=np.ones(3))
        rec = self._run(fx, sub=sub, manifest=manifest())
        self.assertEqual(rec.completion_status, FAILED_VIDEOS)
        self.assertFalse(rec.complete)
        self.assertEqual(rec.coverage["failed"], ["video_2"])

    def test_no_manifest_never_complete(self):
        fx = Fixture()
        rec = self._run(fx)
        self.assertEqual(rec.completion_status, NO_MANIFEST)
        self.assertFalse(rec.complete)
        self.assertIsNone(rec.split_manifest_sha256)

    def test_manifest_does_not_change_scores(self):
        fx = Fixture()
        a, b = self._run(fx), self._run(fx, manifest=manifest())
        self.assertEqual(a.rows, b.rows)
        self.assertEqual(a.aggregates, b.aggregates)

    def test_old_protocol_fingerprints_unchanged_without_manifest(self):
        fx = Fixture()
        self.assertNotIn("split_manifest_sha256", fx.protocol._semantic())
        self.assertIn("split_manifest_sha256",
                      dataclasses.replace(fx.protocol, split_manifest_sha256=SHA_A)._semantic())


if __name__ == "__main__":
    unittest.main()
