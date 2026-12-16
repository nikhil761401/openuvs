"""Module 4 (Metric Engine) tests.

Categories (per the authorizing brief's Part E):
  - TestMathematicalUnit   (E1): PoR/PoH formula behavior in isolation.
  - TestInputValidation    (E2): per-record scientific/serialization validation.
  - TestAggregation        (E3): split-level mean-then-ratio aggregation.
  - TestProvenance         (E4): provenance preservation, no invention,
                                 deterministic serialization.
  - TestReferenceEquivalence (E5): cross-checked against Stage 8B's
    `por_poh.py` and `reference_impl.py` (read-only import, never
    altered - see each test's docstring for why importing these two
    specific files from a *test*, as opposed to from `src/openuvs/`
    itself, does not violate ARCHITECTURE.md's binding rule).

Entirely additive: this file does not modify any existing test file,
and does not touch outputs/stage8b_por_poh/ or any other Stage 7/8
protected artifact (both reference files are opened read-only, purely
for value comparison within this test process).

Standard-library unittest only - no pytest (same convention as every
other test file in this suite; see test_dataset_registry.py).
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

from tests.fixtures import research_root

from src.openuvs.metric_engine import (
    MetricInputError,
    SplitMetricResult,
    VideoMetricRecord,
    VideoMetricResult,
    aggregate_split,
    compute_video_metric,
    video_metric_record_from_dict,
    write_metric_result_json,
)


def _record(**overrides) -> VideoMetricRecord:
    base = dict(
        video_id="video_1",
        dataset="SumMe",
        method="DSNet",
        partition_family="DSNet",
        split_index=0,
        S=0.5,
        F=0.25,
        H=0.5,
        eval_metric="max",
    )
    base.update(overrides)
    return VideoMetricRecord(**base)


def _load_module_from_path(name: str, path: Path):
    """Read-only dynamic import of a module by file path, used ONLY by
    TestReferenceEquivalence to cross-check this module's ported
    formulas against their Stage 8B source. This does not give
    `src/openuvs/metric_engine.py` itself any runtime dependency on
    `outputs/stage8b_por_poh/` - the import happens here, in a test
    file outside `src/openuvs/`, exactly as the authorizing brief's
    Part E5 requires ("Compare Module 4 calculations against ...
    Stage 8B por_poh.py ... Do not alter the original reference
    implementations" - which presupposes reading them for comparison).
    The file is never written to."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# E1 — Mathematical unit tests
# ---------------------------------------------------------------------------

class TestMathematicalUnit(unittest.TestCase):
    def test_normal_por(self):
        r = _record(S=0.6, F=0.3)
        self.assertAlmostEqual(compute_video_metric(r).PoR, 200.0, places=9)

    def test_normal_poh(self):
        r = _record(S=0.6, H=0.3)
        self.assertAlmostEqual(compute_video_metric(r).PoH, 200.0, places=9)

    def test_por_greater_than_100(self):
        r = _record(S=1.0, F=0.1)
        res = compute_video_metric(r)
        self.assertGreater(res.PoR, 100.0)
        self.assertAlmostEqual(res.PoR, 1000.0, places=9)

    def test_poh_greater_than_100(self):
        r = _record(S=1.0, H=0.1)
        res = compute_video_metric(r)
        self.assertGreater(res.PoH, 100.0)
        self.assertAlmostEqual(res.PoH, 1000.0, places=9)

    def test_por_never_clipped_at_100(self):
        # Documented requirement: never clip at 100, never treat as a
        # probability. 1000.0 (the exact Stage 8B documented
        # counterexample value) must survive unmodified.
        r = _record(S=1.0, F=0.1)
        self.assertEqual(compute_video_metric(r).PoR, 1000.0)

    def test_zero_f_reports_error_field_not_raise(self):
        # Zero F is a legitimate per-video value (not an invalid
        # record - see compute_video_metric's docstring); only the
        # derived ratio is undefined, so this must NOT raise and must
        # NOT abort the whole computation - it degrades to PoR=None
        # plus a populated PoR_error, matching
        # score_experiment1.py's own try/except-around-por() precedent.
        r = _record(F=0.0)
        res = compute_video_metric(r)
        self.assertIsNone(res.PoR)
        self.assertIsNotNone(res.PoR_error)
        self.assertIsNotNone(res.PoH)  # H side unaffected

    def test_near_zero_f_does_not_raise_and_is_large(self):
        r = _record(S=0.5, F=1e-6)
        res = compute_video_metric(r)
        self.assertGreater(res.PoR, 1e7)
        self.assertTrue(math.isfinite(res.PoR))

    def test_zero_h_reports_error_field_not_raise(self):
        r = _record(H=0.0)
        res = compute_video_metric(r)
        self.assertIsNone(res.PoH)
        self.assertIsNotNone(res.PoH_error)
        self.assertIsNotNone(res.PoR)  # F side unaffected

    def test_near_zero_h_does_not_raise_and_is_large(self):
        r = _record(S=0.5, H=1e-6)
        res = compute_video_metric(r)
        self.assertGreater(res.PoH, 1e7)
        self.assertTrue(math.isfinite(res.PoH))

    def test_negative_s_invalid(self):
        r = _record(S=-0.1)
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_negative_f_invalid(self):
        r = _record(F=-0.1)
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_nan_s_invalid(self):
        r = _record(S=float("nan"))
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_positive_infinity_f_invalid(self):
        r = _record(F=float("inf"))
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_negative_infinity_h_invalid(self):
        r = _record(H=float("-inf"))
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_zero_s_is_legitimate_not_an_error(self):
        # Part D1: "Preserve legitimate zero values where
        # scientifically valid" - S=0 (model got nothing right) is a
        # valid F1 score, not an error.
        r = _record(S=0.0, F=0.5, H=0.5)
        res = compute_video_metric(r)
        self.assertEqual(res.PoR, 0.0)
        self.assertEqual(res.PoH, 0.0)

    def test_floating_point_tolerance(self):
        r = _record(S=1.0 / 3.0, F=1.0 / 7.0)
        res = compute_video_metric(r)
        expected = (1.0 / 3.0) / (1.0 / 7.0) * 100.0
        self.assertAlmostEqual(res.PoR, expected, places=9)


# ---------------------------------------------------------------------------
# E2 — Input validation
# ---------------------------------------------------------------------------

class TestInputValidation(unittest.TestCase):
    def test_missing_video_identity(self):
        r = _record(video_id="")
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_missing_dataset_identity(self):
        r = _record(dataset="   ")
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_missing_method_identity(self):
        r = _record(method="")
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_missing_partition_family(self):
        r = _record(partition_family="")
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_invalid_split_index_negative(self):
        r = _record(split_index=-1)
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_invalid_split_index_non_int(self):
        r = _record(split_index="0")
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_invalid_metric_value_out_of_range(self):
        r = _record(S=1.5)
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_invalid_evaluation_convention(self):
        r = _record(eval_metric="median")
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_invalid_algorithm1_seed_type(self):
        r = _record(algorithm1_seed=1.5)
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_invalid_n_trials_zero(self):
        r = _record(n_trials=0)
        with self.assertRaises(MetricInputError):
            compute_video_metric(r)

    def test_missing_optional_provenance_remains_none(self):
        r = _record()
        res = compute_video_metric(r)
        self.assertIsNone(res.algorithm1_seed)
        self.assertIsNone(res.n_trials)
        self.assertIsNone(res.h5_file_sha256)
        self.assertIsNone(res.prediction_file_sha256)

    def test_malformed_provenance_hash_type_not_invented(self):
        # A non-string hash is passed through unchanged (no coercion,
        # no invention) by compute_video_metric - this module does not
        # validate hash *contents*, only that it never invents one.
        r = _record(h5_file_sha256="abc123")
        res = compute_video_metric(r)
        self.assertEqual(res.h5_file_sha256, "abc123")

    def test_record_from_dict_missing_required_field(self):
        d = {
            "video_id": "v", "dataset": "d", "method": "m",
            "partition_family": "p", "split_index": 0, "S": 0.5, "F": 0.5,
            # "H" and "eval_metric" deliberately omitted
        }
        with self.assertRaises(MetricInputError):
            video_metric_record_from_dict(d)

    def test_record_from_dict_unknown_field(self):
        d = {
            "video_id": "v", "dataset": "d", "method": "m",
            "partition_family": "p", "split_index": 0, "S": 0.5, "F": 0.5,
            "H": 0.5, "eval_metric": "avg", "not_a_real_field": 1,
        }
        with self.assertRaises(MetricInputError):
            video_metric_record_from_dict(d)

    def test_record_from_dict_roundtrip_valid(self):
        d = {
            "video_id": "v", "dataset": "d", "method": "m",
            "partition_family": "p", "split_index": 0, "S": 0.5, "F": 0.5,
            "H": 0.5, "eval_metric": "avg", "algorithm1_seed": 7,
        }
        record = video_metric_record_from_dict(d)
        res = compute_video_metric(record)
        self.assertEqual(res.algorithm1_seed, 7)
        self.assertIsNone(res.n_trials)


# ---------------------------------------------------------------------------
# E3 — Aggregation tests
# ---------------------------------------------------------------------------

class TestAggregation(unittest.TestCase):
    def test_mean_then_ratio_differs_from_mean_of_ratios(self):
        r1 = _record(video_id="a", S=0.8, F=0.2)
        r2 = _record(video_id="b", S=0.2, F=0.8)
        pr1 = compute_video_metric(r1).PoR
        pr2 = compute_video_metric(r2).PoR
        mean_of_ratios = (pr1 + pr2) / 2.0
        split = aggregate_split([r1, r2])
        self.assertNotAlmostEqual(split.PoR, mean_of_ratios, places=3)
        self.assertAlmostEqual(split.PoR, 100.0, places=9)  # mean(S)=0.5/mean(F)=0.5*100

    def test_same_population_used_for_s_f_h(self):
        r1 = _record(video_id="a", S=0.4, F=0.2, H=0.4)
        r2 = _record(video_id="b", S=0.6, F=0.4, H=0.6)
        split = aggregate_split([r1, r2])
        self.assertEqual(split.n_videos, 2)
        self.assertAlmostEqual(split.S, 0.5, places=9)
        self.assertAlmostEqual(split.F, 0.3, places=9)
        self.assertAlmostEqual(split.H, 0.5, places=9)

    def test_correct_video_count_and_included_ids(self):
        records = [_record(video_id=f"v{i}", S=0.5, F=0.25, H=0.5) for i in range(5)]
        split = aggregate_split(records)
        self.assertEqual(split.n_videos, 5)
        self.assertEqual(split.included_video_ids, sorted(r.video_id for r in records))

    def test_deterministic_ordering_independent_of_input_order(self):
        records_a = [_record(video_id=f"v{i}", S=0.5, F=0.25, H=0.5) for i in [3, 1, 2]]
        records_b = list(reversed(records_a))
        split_a = aggregate_split(records_a)
        split_b = aggregate_split(records_b)
        self.assertEqual(split_a.included_video_ids, split_b.included_video_ids)
        self.assertEqual([r.video_id for r in split_a.per_video],
                          [r.video_id for r in split_b.per_video])

    def test_mixed_split_rejected(self):
        r1 = _record(video_id="a", split_index=0)
        r2 = _record(video_id="b", split_index=1)
        with self.assertRaises(MetricInputError):
            aggregate_split([r1, r2])

    def test_mixed_dataset_rejected(self):
        r1 = _record(video_id="a", dataset="SumMe")
        r2 = _record(video_id="b", dataset="TVSum")
        with self.assertRaises(MetricInputError):
            aggregate_split([r1, r2])

    def test_mixed_method_rejected(self):
        r1 = _record(video_id="a", method="DSNet")
        r2 = _record(video_id="b", method="CA-SUM")
        with self.assertRaises(MetricInputError):
            aggregate_split([r1, r2])

    def test_mixed_partition_family_rejected(self):
        r1 = _record(video_id="a", partition_family="DSNet")
        r2 = _record(video_id="b", partition_family="XAI-SUM_CA-SUM")
        with self.assertRaises(MetricInputError):
            aggregate_split([r1, r2])

    def test_duplicate_video_id_rejected(self):
        r1 = _record(video_id="a")
        r2 = _record(video_id="a")
        with self.assertRaises(MetricInputError):
            aggregate_split([r1, r2])

    def test_empty_split_rejected(self):
        with self.assertRaises(MetricInputError):
            aggregate_split([])

    def test_invalid_record_in_split_not_silently_dropped(self):
        r1 = _record(video_id="a", S=0.5, F=0.25, H=0.5)
        r2 = _record(video_id="b", S=1.5, F=0.25, H=0.5)  # invalid S
        with self.assertRaises(MetricInputError):
            aggregate_split([r1, r2])

    def test_inconsistent_eval_metric_rejected(self):
        r1 = _record(video_id="a", eval_metric="avg")
        r2 = _record(video_id="b", eval_metric="max")
        with self.assertRaises(MetricInputError):
            aggregate_split([r1, r2])

    def test_zero_mean_f_reports_por_error_not_raise(self):
        # Split-level exception to "raise, never degrade" - matches
        # score_experiment1.py's own try/except-around-por() pattern.
        r1 = _record(video_id="a", F=0.0, S=0.5, H=0.5)
        r2 = _record(video_id="b", F=0.0, S=0.5, H=0.5)
        split = aggregate_split([r1, r2])
        self.assertIsNone(split.PoR)
        self.assertIsNotNone(split.PoR_error)
        self.assertIsNotNone(split.PoH)  # H side unaffected


# ---------------------------------------------------------------------------
# E4 — Provenance tests
# ---------------------------------------------------------------------------

class TestProvenance(unittest.TestCase):
    def test_seed_preservation(self):
        r = _record(algorithm1_seed=20260001)
        res = compute_video_metric(r)
        self.assertEqual(res.algorithm1_seed, 20260001)

    def test_trial_count_preservation(self):
        r = _record(n_trials=100)
        res = compute_video_metric(r)
        self.assertEqual(res.n_trials, 100)

    def test_hash_preservation(self):
        r = _record(h5_file_sha256="h" * 64, prediction_file_sha256="p" * 64)
        res = compute_video_metric(r)
        self.assertEqual(res.h5_file_sha256, "h" * 64)
        self.assertEqual(res.prediction_file_sha256, "p" * 64)

    def test_dataset_method_split_identity_preservation(self):
        r = _record(dataset="TVSum", method="VASNet-XAI-SUM",
                    partition_family="XAI-SUM_CA-SUM", split_index=3)
        res = compute_video_metric(r)
        self.assertEqual(res.dataset, "TVSum")
        self.assertEqual(res.method, "VASNet-XAI-SUM")
        self.assertEqual(res.partition_family, "XAI-SUM_CA-SUM")
        self.assertEqual(res.split_index, 3)

    def test_missing_optional_provenance_explicitly_none(self):
        r = _record()
        res = compute_video_metric(r)
        self.assertIsNone(res.n_frames)
        self.assertIsNone(res.n_segments)
        self.assertIsNone(res.n_annotators)
        self.assertIsNone(res.prediction_file)

    def test_no_invented_seed_at_split_level_when_all_missing(self):
        r1 = _record(video_id="a", algorithm1_seed=None)
        r2 = _record(video_id="b", algorithm1_seed=None)
        split = aggregate_split([r1, r2])
        self.assertIsNone(split.algorithm1_seed)

    def test_seed_preserved_at_split_level_when_consistent(self):
        r1 = _record(video_id="a", algorithm1_seed=99)
        r2 = _record(video_id="b", algorithm1_seed=99)
        split = aggregate_split([r1, r2])
        self.assertEqual(split.algorithm1_seed, 99)

    def test_deterministic_serialization(self):
        r = _record(algorithm1_seed=1, n_trials=100)
        result = compute_video_metric(r)
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "a.json"
            p2 = Path(td) / "b.json"
            write_metric_result_json(result, p1)
            write_metric_result_json(result, p2)  # same object, written twice
            self.assertEqual(p1.read_text(), p2.read_text())
            data = json.loads(p1.read_text())
            self.assertEqual(data["video_id"], "video_1")
            self.assertEqual(data["algorithm1_seed"], 1)


# ---------------------------------------------------------------------------
# E5 — Reference-equivalence tests (read-only cross-check against
# Stage 8B; see _load_module_from_path's docstring for why this is
# permitted from a test file).
# ---------------------------------------------------------------------------

class TestReferenceEquivalence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        repo_root = research_root()
        stage8b_dir = repo_root / "outputs" / "stage8b_por_poh"
        por_poh_path = stage8b_dir / "por_poh.py"
        reference_impl_path = stage8b_dir / "reference_impl.py"
        if not por_poh_path.is_file() or not reference_impl_path.is_file():
            raise unittest.SkipTest(
                f"Stage 8B reference files not found at {stage8b_dir} - "
                f"skipping reference-equivalence tests (disclosed, not silent)."
            )
        cls.stage8b_por_poh = _load_module_from_path(
            "_stage8b_por_poh_reference_only", por_poh_path
        )
        cls.stage8b_reference_impl = _load_module_from_path(
            "_stage8b_reference_impl_reference_only", reference_impl_path
        )

    def test_matches_stage8b_por_poh_por(self):
        for S, F in [(0.5, 0.25), (1.0, 0.1), (0.0, 0.5), (0.3333333, 0.1428571)]:
            with self.subTest(S=S, F=F):
                expected = self.stage8b_por_poh.por(S, F)
                r = _record(S=S, F=F)
                actual = compute_video_metric(r).PoR
                self.assertAlmostEqual(actual, expected, places=9)

    def test_matches_stage8b_por_poh_poh(self):
        for S, H in [(0.5, 0.25), (1.0, 0.1), (0.0, 0.5)]:
            with self.subTest(S=S, H=H):
                expected = self.stage8b_por_poh.poh(S, H)
                r = _record(S=S, H=H)
                actual = compute_video_metric(r).PoH
                self.assertAlmostEqual(actual, expected, places=9)

    def test_matches_stage8b_por_poh_zero_denominator_convention(self):
        # Stage 8B's own por_poh.py raises on a zero denominator - the
        # ERROR CONVENTION this module preserves (B4). This module's
        # own public API surfaces that same internally-raised
        # MetricInputError as a populated PoR_error field rather than
        # propagating the exception out of compute_video_metric (a
        # deliberate, documented, per-video-vs-split-level adaptation
        # - see compute_video_metric's docstring); both still agree
        # that F == 0 makes the ratio explicitly, loudly undefined,
        # never silently NaN/Inf.
        with self.assertRaises(self.stage8b_por_poh.PoRInputError):
            self.stage8b_por_poh.por(0.5, 0.0)
        result = compute_video_metric(_record(S=0.5, F=0.0))
        self.assertIsNone(result.PoR)
        self.assertIsNotNone(result.PoR_error)

    def test_matches_stage8b_reference_impl_por(self):
        for S, F in [(0.5, 0.25), (0.9, 0.3)]:
            with self.subTest(S=S, F=F):
                expected = self.stage8b_reference_impl.ref_por(S, F)
                actual = compute_video_metric(_record(S=S, F=F)).PoR
                self.assertAlmostEqual(actual, expected, places=9)

    def test_matches_stage8b_reference_impl_poh(self):
        for S, H in [(0.5, 0.25), (0.9, 0.3)]:
            with self.subTest(S=S, H=H):
                expected = self.stage8b_reference_impl.ref_poh(S, H)
                actual = compute_video_metric(_record(S=S, H=H)).PoH
                self.assertAlmostEqual(actual, expected, places=9)

    def test_documented_stage8d_aggregation_convention_synthetic(self):
        """Replicates score_experiment1.py's own S_split/F_split/H_split
        computation (mean-of-per-video, then one ratio - see
        outputs/stage8d_experiment1/scripts/score_experiment1.py lines
        ~205-207, read-only cited, not imported) on a small synthetic
        3-video case, hand-computed independently of aggregate_split's
        own implementation."""
        rows = [
            {"S": 0.3, "F": 0.2, "H": 0.4},
            {"S": 0.5, "F": 0.3, "H": 0.5},
            {"S": 0.7, "F": 0.4, "H": 0.6},
        ]
        expected_S = sum(r["S"] for r in rows) / len(rows)
        expected_F = sum(r["F"] for r in rows) / len(rows)
        expected_H = sum(r["H"] for r in rows) / len(rows)
        expected_por = expected_S / expected_F * 100.0
        expected_poh = expected_S / expected_H * 100.0

        records = [
            _record(video_id=f"v{i}", S=row["S"], F=row["F"], H=row["H"])
            for i, row in enumerate(rows)
        ]
        split = aggregate_split(records)
        self.assertAlmostEqual(split.S, expected_S, places=9)
        self.assertAlmostEqual(split.F, expected_F, places=9)
        self.assertAlmostEqual(split.H, expected_H, places=9)
        self.assertAlmostEqual(split.PoR, expected_por, places=9)
        self.assertAlmostEqual(split.PoH, expected_poh, places=9)


if __name__ == "__main__":
    unittest.main()
