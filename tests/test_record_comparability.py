"""Phase B: comparability assessed from stored experiment records, not only declared profiles."""
from __future__ import annotations

import unittest
from dataclasses import replace

from src.openuvs.comparison import build_report
from src.openuvs.compatibility import FULL, NOT, PARTIAL, assess, assess_experiments
from src.openuvs.model_registry import ModelRegistry
from src.openuvs.protocol_registry import ProtocolRegistry
from tests.test_ecosystem_registries import SHA_A, SHA_B, make_record, model, proto

ROW = {"prediction_sha256": SHA_A, "S": 0.5, "F": 0.3, "H": 0.6, "PoR": 0.4, "PoH": 0.8, "error": None}


def rows(*ids):
    return tuple({**ROW, "video_id": v} for v in ids)


def pair(**over_b):
    """Two records under the same declared protocol; b may differ in what was actually run."""
    a = make_record("m1", rows=rows("v1", "v2"))
    b = make_record("m2", rows=over_b.pop("rows", rows("v1", "v2")), **over_b)
    return a, b


def models():
    return model(), model(model_id="m2")


def run(a, b, pa=None, pb=None):
    ma, mb = models()
    return assess_experiments(a, b, ma, mb, pa or proto(), pb or proto())


class TestRecordComparability(unittest.TestCase):
    def test_identical_evidence_is_fully_comparable(self):
        r = run(*pair())
        self.assertEqual(r.classification, FULL, r.reasons)

    def test_matching_protocol_ids_do_not_imply_full(self):
        # Declared profiles are identical (base assess says FULL) but the records show different reference files.
        a, b = pair(h5_sha256=SHA_A)
        ma, mb = models()
        self.assertEqual(assess(ma, proto(), mb, proto()).classification, FULL)
        r = run(a, b)
        self.assertEqual(r.classification, NOT)
        self.assertTrue(any("reference_file_sha256" in x for x in r.reasons))

    def test_different_manifest_is_not_comparable(self):
        r = run(*pair(split_manifest_sha256=SHA_B))
        self.assertEqual(r.classification, NOT)

    def test_different_evaluated_videos_is_not_comparable(self):
        r = run(*pair(rows=rows("v1", "v3")))
        self.assertEqual(r.classification, NOT)
        self.assertTrue(any("evaluated_video_ids" in x for x in r.reasons))

    def test_failed_videos_are_not_counted_as_evaluated(self):
        bad = rows("v1", "v2")
        bad = (bad[0], {**bad[1], "error": "ValueError: x", "S": None})
        r = run(*pair(rows=bad, n_videos_ok=1, n_videos_failed=1, completion_status="incomplete_failures",
                      complete=False))
        self.assertEqual(r.classification, NOT)

    def test_missing_manifest_is_unknown_not_full(self):
        a, b = pair(split_manifest_id=None, split_manifest_sha256=None, completion_status="coverage_unverified",
                    complete=False)
        r = run(a, b)
        self.assertEqual(r.classification, PARTIAL)
        by = {f.factor: f.status for f in r.factors}
        self.assertEqual(by["split_manifest_sha256"], "unknown")
        self.assertEqual(by["completeness"], "unknown")
        self.assertIsNotNone(r.comparative_evidence_level)  # protocol level 1 still holds

    def test_partial_coverage_is_partial(self):
        r = run(*pair(completion_status="partial", complete=False))
        self.assertEqual(r.classification, PARTIAL)

    def test_scoring_or_adapter_version_difference_is_disclosed(self):
        self.assertEqual(run(*pair(openuvs_version="1.5.0")).classification, PARTIAL)
        self.assertEqual(run(*pair(adapter_version="2")).classification, PARTIAL)

    def test_record_settings_override_declared_profile(self):
        # Same declared protocol, but the record actually ran with another seed / trial count / aggregation.
        self.assertEqual(run(*pair(random_baseline_seed=99)).classification, PARTIAL)
        self.assertEqual(run(*pair(n_trials=10)).classification, PARTIAL)
        self.assertEqual(run(*pair(eval_metric="avg")).classification, PARTIAL)

    def test_split_index_difference_disclosed(self):
        r = run(*pair(split_index=3))
        self.assertEqual(r.classification, PARTIAL)

    def test_tampered_record_is_not_comparable(self):
        a, b = pair()
        r = run(a, replace(b, aggregates={**b.aggregates, "mean_S": 0.99}))
        self.assertEqual(r.classification, NOT)
        self.assertTrue(any("record_integrity" in x for x in r.reasons))

    def test_profile_level_hard_difference_still_not_comparable(self):
        r = run(*pair(), pb=proto(summary_budget=0.2))
        self.assertEqual(r.classification, NOT)

    def test_model_side_gaps_still_cap_at_partial(self):
        ma, mb = model(), model(model_id="m2", checkpoint_sha256=None)
        a, b = pair()
        self.assertEqual(assess_experiments(a, b, ma, mb, proto(), proto()).classification, PARTIAL)

    def test_every_mismatch_is_explained(self):
        r = run(*pair(h5_sha256=SHA_A, rows=rows("v9")))
        text = " ".join(r.reasons)
        self.assertIn("reference_file_sha256", text)
        self.assertIn("evaluated_video_ids", text)

    def test_report_uses_record_level_assessment(self):
        ms, ps = ModelRegistry(), ProtocolRegistry()
        ms.register(model())
        ms.register(model(model_id="m2"))
        ps.register(proto())
        a, b = pair(h5_sha256=SHA_A)
        report = build_report([a, b], ms, ps)
        self.assertEqual(report["pairs"][0]["classification"], NOT)
        names = {f["factor"] for f in report["pairs"][0]["factors"]}
        self.assertTrue({"reference_file_sha256", "split_manifest_sha256", "evaluated_video_ids", "completeness"} <= names)
        self.assertIn("coverage_pct", report["experiments"][0])


if __name__ == "__main__":
    unittest.main()
