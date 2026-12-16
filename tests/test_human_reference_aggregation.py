"""Blueprint M5 (Human-Reference Aggregation) tests.

Categories (per the authorizing brief's Part 2 "Validation"):
  - TestAggregationRules      : unit tests for Average and Maximum
                                 aggregation, hand-computable.
  - TestEdgeCases             : one reference, multiple references,
                                 empty summaries, mismatched shapes,
                                 invalid values, unsupported formats.
  - TestDatasetDefaults       : SumMe=Maximum / TVSum=Average frozen
                                 convention lookup.
  - TestNonMutation           : changing the aggregation rule never
                                 mutates the underlying predictions or
                                 annotations.
  - TestReferenceEquivalence  : cross-checked against Stage 8B's
    random_baseline.f1_score_binary() and Stage 8D's
    real_data_scoring.get_summ_f1score_real() /
    compute_human_upper_bound_f1() (read-only import from a *test*,
    same precedent already established by test_metric_engine.py's
    TestReferenceEquivalence - see that class's docstring for why this
    does not violate ARCHITECTURE.md's binding rule, which applies only
    to src/openuvs/ itself).

Entirely additive; does not modify any existing test file or touch any
Stage 7/8 protected artifact (opened read-only for value comparison).
Standard-library unittest only, matching every other test file in this
suite.
"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from tests.fixtures import research_root

import numpy as np

from src.openuvs.human_reference_aggregation import (
    HumanReferenceError,
    aggregate_reference_f1,
    compute_human_reference_upper_bound,
    eval_metric_for_dataset,
)


def _load_module_from_path(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestAggregationRules(unittest.TestCase):
    def test_average_aggregation_hand_computable(self):
        pred = [1, 1, 0, 0]
        refs = [[1, 1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 1]]
        # per-ref F1: 1.0, 2*(1/2)*(1/1)/(1/2+1/1)=0.666..., 0.0
        r = aggregate_reference_f1(pred, refs, "avg", return_per_reference=True)
        self.assertAlmostEqual(r.per_reference_f1[0], 1.0)
        self.assertAlmostEqual(r.per_reference_f1[1], 2 / 3)
        self.assertAlmostEqual(r.per_reference_f1[2], 0.0)
        self.assertAlmostEqual(r.aggregated_f1, (1.0 + 2 / 3 + 0.0) / 3)
        self.assertEqual(r.eval_metric, "avg")
        self.assertEqual(r.n_references, 3)

    def test_maximum_aggregation_hand_computable(self):
        pred = [1, 1, 0, 0]
        refs = [[1, 1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 1]]
        r = aggregate_reference_f1(pred, refs, "max", return_per_reference=True)
        self.assertAlmostEqual(r.aggregated_f1, 1.0)
        self.assertEqual(r.eval_metric, "max")

    def test_leave_one_out_identical_annotators_gives_H_one(self):
        users = [[1, 1, 0, 0]] * 4
        h = compute_human_reference_upper_bound(users, "avg", return_per_reference=True)
        self.assertAlmostEqual(h.H, 1.0)
        self.assertEqual(h.n_annotators, 4)
        for f1 in h.per_annotator_f1:
            self.assertAlmostEqual(f1, 1.0)

    def test_leave_one_out_disjoint_annotators_gives_H_zero(self):
        users = [[1, 1, 0, 0], [0, 0, 1, 1]]
        h = compute_human_reference_upper_bound(users, "avg")
        self.assertAlmostEqual(h.H, 0.0)

    def test_leave_one_out_max_vs_avg_can_differ(self):
        users = [[1, 1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 1]]
        h_avg = compute_human_reference_upper_bound(users, "avg")
        h_max = compute_human_reference_upper_bound(users, "max")
        self.assertNotAlmostEqual(h_avg.H, h_max.H)


class TestEdgeCases(unittest.TestCase):
    def test_one_reference(self):
        r = aggregate_reference_f1([1, 1, 0], [[1, 1, 0]], "avg")
        self.assertAlmostEqual(r.aggregated_f1, 1.0)
        self.assertEqual(r.n_references, 1)

    def test_multiple_references(self):
        r = aggregate_reference_f1([1, 1, 0], [[1, 1, 0], [0, 1, 0], [1, 1, 1]], "avg")
        self.assertEqual(r.n_references, 3)

    def test_empty_prediction_summary_gives_zero_f1(self):
        r = aggregate_reference_f1([0, 0, 0], [[1, 1, 0]], "avg")
        self.assertEqual(r.per_reference_f1, None)
        r2 = aggregate_reference_f1([0, 0, 0], [[1, 1, 0]], "avg", return_per_reference=True)
        self.assertAlmostEqual(r2.per_reference_f1[0], 0.0)

    def test_empty_reference_summary_gives_zero_f1(self):
        r = aggregate_reference_f1([1, 1, 0], [[0, 0, 0]], "avg", return_per_reference=True)
        self.assertAlmostEqual(r.per_reference_f1[0], 0.0)

    def test_zero_references_rejected(self):
        with self.assertRaises(HumanReferenceError):
            aggregate_reference_f1([1, 0], np.zeros((0, 2), dtype=bool), "avg")

    def test_mismatched_shapes_rejected(self):
        with self.assertRaises(HumanReferenceError):
            aggregate_reference_f1([1, 1, 0], [[1, 1]], "avg")

    def test_non_2d_references_rejected(self):
        with self.assertRaises(HumanReferenceError):
            aggregate_reference_f1([1, 1, 0], [1, 1, 0], "avg")

    def test_invalid_eval_metric_rejected(self):
        with self.assertRaises(HumanReferenceError):
            aggregate_reference_f1([1, 0], [[1, 0]], "median")

    def test_leave_one_out_requires_at_least_two_annotators(self):
        with self.assertRaises(HumanReferenceError):
            compute_human_reference_upper_bound([[1, 1, 0]], "avg")

    def test_leave_one_out_zero_annotators_rejected(self):
        with self.assertRaises(HumanReferenceError):
            compute_human_reference_upper_bound(np.zeros((0, 3), dtype=bool), "avg")

    def test_leave_one_out_invalid_eval_metric_rejected(self):
        with self.assertRaises(HumanReferenceError):
            compute_human_reference_upper_bound([[1, 0], [0, 1]], "weighted")

    def test_unsupported_dataset_name_rejected(self):
        with self.assertRaises(HumanReferenceError):
            eval_metric_for_dataset("NotARealDataset")


class TestDatasetDefaults(unittest.TestCase):
    def test_summe_is_maximum(self):
        self.assertEqual(eval_metric_for_dataset("SumMe"), "max")

    def test_tvsum_is_average(self):
        self.assertEqual(eval_metric_for_dataset("TVSum"), "avg")


class TestNonMutation(unittest.TestCase):
    def test_changing_eval_metric_does_not_mutate_inputs(self):
        pred = np.array([1, 1, 0, 0], dtype=bool)
        refs = np.array([[1, 1, 0, 0], [1, 0, 0, 0]], dtype=bool)
        pred_copy = pred.copy()
        refs_copy = refs.copy()
        aggregate_reference_f1(pred, refs, "avg")
        aggregate_reference_f1(pred, refs, "max")
        np.testing.assert_array_equal(pred, pred_copy)
        np.testing.assert_array_equal(refs, refs_copy)

    def test_leave_one_out_does_not_mutate_user_summary(self):
        users = np.array([[1, 1, 0], [1, 0, 0], [0, 0, 1]], dtype=bool)
        users_copy = users.copy()
        compute_human_reference_upper_bound(users, "avg")
        compute_human_reference_upper_bound(users, "max")
        np.testing.assert_array_equal(users, users_copy)


class TestReferenceEquivalence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        repo_root = research_root()
        stage8b_dir = repo_root / "outputs" / "stage8b_por_poh"
        stage8d_scripts_dir = repo_root / "outputs" / "stage8d_experiment1" / "scripts"
        random_baseline_path = stage8b_dir / "random_baseline.py"
        real_data_scoring_path = stage8d_scripts_dir / "real_data_scoring.py"
        if not random_baseline_path.is_file() or not real_data_scoring_path.is_file():
            raise unittest.SkipTest(
                f"Stage 8B/8D reference files not found - skipping "
                f"reference-equivalence tests (disclosed, not silent)."
            )
        cls.stage8b_random_baseline = _load_module_from_path(
            "_stage8b_random_baseline_reference_only", random_baseline_path
        )
        cls.stage8d_real_data_scoring = _load_module_from_path(
            "_stage8d_real_data_scoring_reference_only", real_data_scoring_path
        )

    def test_matches_stage8b_f1_score_binary(self):
        cases = [
            ([1, 1, 0, 0], [1, 1, 0, 0]),
            ([1, 1, 0, 0], [1, 0, 0, 0]),
            ([0, 0, 0, 0], [1, 1, 0, 0]),
            ([1, 1, 1, 1], [0, 0, 0, 0]),
        ]
        for pred, truth in cases:
            with self.subTest(pred=pred, truth=truth):
                expected = self.stage8b_random_baseline.f1_score_binary(pred, truth)
                r = aggregate_reference_f1(pred, [truth], "avg", return_per_reference=True)
                self.assertAlmostEqual(r.per_reference_f1[0], expected, places=9)

    def test_matches_stage8d_get_summ_f1score_real_avg(self):
        pred = np.array([1, 1, 0, 0], dtype=bool)
        refs = np.array([[1, 1, 0, 0], [1, 0, 0, 0], [0, 1, 1, 0]], dtype=bool)
        expected = self.stage8d_real_data_scoring.get_summ_f1score_real(
            pred, refs, self.stage8b_random_baseline.f1_score_binary, "avg"
        )
        actual = aggregate_reference_f1(pred, refs, "avg").aggregated_f1
        self.assertAlmostEqual(actual, expected, places=9)

    def test_matches_stage8d_get_summ_f1score_real_max(self):
        pred = np.array([1, 1, 0, 0], dtype=bool)
        refs = np.array([[1, 1, 0, 0], [1, 0, 0, 0], [0, 1, 1, 0]], dtype=bool)
        expected = self.stage8d_real_data_scoring.get_summ_f1score_real(
            pred, refs, self.stage8b_random_baseline.f1_score_binary, "max"
        )
        actual = aggregate_reference_f1(pred, refs, "max").aggregated_f1
        self.assertAlmostEqual(actual, expected, places=9)

    def test_matches_stage8d_compute_human_upper_bound_f1(self):
        rng = np.random.default_rng(7)
        users = (rng.random((5, 20)) > 0.6)
        for eval_metric in ("avg", "max"):
            with self.subTest(eval_metric=eval_metric):
                expected = self.stage8d_real_data_scoring.compute_human_upper_bound_f1(
                    users, eval_metric, self.stage8b_random_baseline.f1_score_binary
                )
                actual = compute_human_reference_upper_bound(users, eval_metric).H
                self.assertAlmostEqual(actual, expected, places=9)


class TestRealDataCompatibility(unittest.TestCase):
    """Real-data compatibility check (Part 1 step 3 / testing layer 9):
    compares this module's H against Stage 8D's own already-saved
    per-video H values in outputs/stage8d_experiment1/metrics/
    DSNet_SumMe_split0_metrics.json, using the SAME real HDF5
    user_summary arrays Stage 8D itself scored.

    Requires h5py (unavailable in this bridge-environment interpreter
    at the time this suite was written - see
    test_prediction_import.py's setUpModule for the identical,
    already-disclosed limitation). Skips with a clear, disclosed
    reason rather than silently reporting nothing; run on the native
    macOS/PyCharm interpreter (h5py 3.16.0 confirmed present - see
    IMPLEMENTATION_CHANGELOG.md) to actually execute this check.

    This compares REAL per-video H against this module's own
    recomputation from the REAL user_summary array for every test-set
    video of one real execution - a genuine real-data equivalence
    check (distinct from, and stronger than, the synthetic
    TestReferenceEquivalence checks above), but it does not
    reconstruct any oracle Stage 8D did not already save, and it does
    not resolve the Stage 8D metric-oracle limitation
    (KNOWN_LIMITATIONS.md item 10), which covers the separate,
    still-missing raw per-video frame/segment SCORE arrays, not H.
    """

    @classmethod
    def setUpClass(cls):
        try:
            import h5py  # noqa: F401
        except ImportError:
            raise unittest.SkipTest(
                "h5py is not installed in this interpreter - real-data "
                "compatibility checks for Module 5 require it (same "
                "disclosed limitation as test_prediction_import.py's "
                "setUpModule). Run on the native macOS/PyCharm "
                "interpreter instead."
            )
        repo_root = research_root()
        cls.repo_root = repo_root
        cls.h5_path = repo_root / "5 Dataset" / "Datasets in h5 - SumMe, TVSum" / "eccv16_dataset_summe_google_pool5.h5"
        cls.split_file = repo_root / "4 Repo" / "DSNet-master" / "splits" / "summe.yml"
        cls.metrics_file = (
            repo_root / "outputs" / "stage8d_experiment1" / "metrics"
            / "DSNet_SumMe_split0_metrics.json"
        )
        for p in (cls.h5_path, cls.split_file, cls.metrics_file):
            if not p.is_file():
                raise unittest.SkipTest(
                    f"Required real-data file not found at {p} - "
                    f"skipping Module 5 real-data compatibility check "
                    f"(disclosed, not silent)."
                )

    def test_H_matches_stage8d_real_execution_per_video(self):
        import h5py
        import json as _json
        import yaml

        with open(self.metrics_file) as f:
            report = _json.load(f)
        saved_H_by_video = {r["video_id"]: r["H"] for r in report["per_video"]}
        eval_metric = report["eval_metric"]
        self.assertEqual(eval_metric, "max")  # SumMe convention

        with open(self.split_file) as f:
            splits = yaml.safe_load(f)
        test_keys = [Path(k).name for k in splits[0]["test_keys"]]

        hdf = h5py.File(str(self.h5_path), "r")
        try:
            checked = 0
            for video_id in test_keys:
                if video_id not in hdf or video_id not in saved_H_by_video:
                    continue
                user_summary = hdf[video_id]["user_summary"][...]
                result = compute_human_reference_upper_bound(user_summary, eval_metric)
                self.assertAlmostEqual(result.H, saved_H_by_video[video_id], places=6)
                checked += 1
            self.assertGreater(checked, 0, "no videos were actually compared")
        finally:
            hdf.close()
