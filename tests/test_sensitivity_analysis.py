"""Tests for src/openuvs/sensitivity_analysis.py (MVP-register Module 5).

Three layers, same convention as every other module's test file in
this package:
  1. Synthetic unit tests (bootstrap_por_uncertainty, aggregation_
     sensitivity_sweep correctness on hand-computable small examples) -
     no third-party dependency beyond numpy, always executable.
  2. A determinism/edge-case layer (same-seed reproducibility; invalid
     inputs raise SensitivityAnalysisError; binding split-selection-
     sweep restriction is honored).
  3. TestRealDataCompatibility - requires h5py, compares this module's
     output against this project's own already-published, already-
     verified historical results (DSNET_POR_UNCERTAINTY.csv;
     EXPERIMENT2_PER_SPLIT_RESULTS.csv's H columns). Skips with a
     clear, disclosed reason when h5py is unavailable (same precedent
     as test_prediction_import.py / test_human_reference_aggregation.py
     / test_random_baseline_engine.py).
"""
from __future__ import annotations

import csv
import json
import unittest
from pathlib import Path

from tests.fixtures import research_root

import numpy as np

from src.openuvs.sensitivity_analysis import (
    SensitivityAnalysisError,
    aggregation_sensitivity_sweep,
    bootstrap_por_uncertainty,
)
from src.openuvs.human_reference_aggregation import compute_human_reference_upper_bound


class TestBootstrapPorUncertaintySynthetic(unittest.TestCase):
    def test_point_estimate_matches_hand_computation(self):
        split_S = [0.5, 0.6]
        trials = [np.full(10, 0.4), np.full(10, 0.5)]
        est = bootstrap_por_uncertainty(split_S, trials, n_resamples=50, seed=1)
        expected_point = ((0.5 / 0.4 * 100.0) + (0.6 / 0.5 * 100.0)) / 2.0
        self.assertAlmostEqual(est.point_estimate, expected_point, places=9)

    def test_same_seed_is_bit_identical(self):
        split_S = [0.5, 0.6, 0.55]
        trials = [np.full(10, 0.4), np.full(10, 0.5), np.full(10, 0.45)]
        a = bootstrap_por_uncertainty(split_S, trials, n_resamples=500, seed=7)
        b = bootstrap_por_uncertainty(split_S, trials, n_resamples=500, seed=7)
        self.assertEqual(a.point_estimate, b.point_estimate)
        self.assertEqual(a.ci_low, b.ci_low)
        self.assertEqual(a.ci_high, b.ci_high)

    def test_different_seed_can_differ(self):
        split_S = [0.5, 0.6, 0.55, 0.4, 0.7]
        trials = [np.random.default_rng(i).uniform(0.1, 0.6, size=20) for i in range(5)]
        a = bootstrap_por_uncertainty(split_S, trials, n_resamples=500, seed=1)
        b = bootstrap_por_uncertainty(split_S, trials, n_resamples=500, seed=2)
        # point estimate is seed-independent (no resampling involved);
        # only the CI bounds may differ between replicate sets.
        self.assertEqual(a.point_estimate, b.point_estimate)

    def test_addresses_is_always_random_baseline_sampling_only(self):
        est = bootstrap_por_uncertainty([0.5], [np.full(10, 0.4)], n_resamples=10, seed=1)
        self.assertEqual(est.addresses, ["random_baseline_sampling"])
        self.assertNotIn("split_independence", est.addresses)

    def test_kind_and_method_fields(self):
        est = bootstrap_por_uncertainty([0.5], [np.full(10, 0.4)], n_resamples=10, seed=1)
        self.assertEqual(est.kind, "random_baseline_bootstrap")
        self.assertEqual(est.method, "nested_bootstrap")

    def test_mismatched_lengths_raise(self):
        with self.assertRaises(SensitivityAnalysisError):
            bootstrap_por_uncertainty([0.5, 0.6], [np.full(10, 0.4)], n_resamples=10, seed=1)

    def test_empty_split_s_raises(self):
        with self.assertRaises(SensitivityAnalysisError):
            bootstrap_por_uncertainty([], [], n_resamples=10, seed=1)

    def test_all_zero_trials_raises(self):
        with self.assertRaises(SensitivityAnalysisError):
            bootstrap_por_uncertainty([0.5], [np.zeros(10)], n_resamples=10, seed=1)


class TestAggregationSensitivitySweepSynthetic(unittest.TestCase):
    def setUp(self):
        self.pred = [1, 0, 1, 0]
        self.refs = [[1, 0, 1, 1], [1, 1, 1, 0], [0, 0, 1, 0]]

    def test_returns_one_result_per_convention(self):
        results = aggregation_sensitivity_sweep(
            video_id="v1", method="X", dataset="SumMe", partition_family="DSNet",
            split_index=0, pred_summary=self.pred, reference_summaries=self.refs, F=0.3,
        )
        self.assertEqual([r.convention for r in results], ["avg", "max"])

    def test_F_is_passed_through_unchanged_across_conventions(self):
        results = aggregation_sensitivity_sweep(
            video_id="v1", method="X", dataset="SumMe", partition_family="DSNet",
            split_index=0, pred_summary=self.pred, reference_summaries=self.refs, F=0.3,
        )
        self.assertEqual(results[0].F, 0.3)
        self.assertEqual(results[1].F, 0.3)

    def test_S_and_H_match_direct_primitive_calls(self):
        from src.openuvs.human_reference_aggregation import aggregate_reference_f1
        results = aggregation_sensitivity_sweep(
            video_id="v1", method="X", dataset="SumMe", partition_family="DSNet",
            split_index=0, pred_summary=self.pred, reference_summaries=self.refs, F=0.3,
        )
        for r in results:
            expected_S = aggregate_reference_f1(self.pred, self.refs, r.convention).aggregated_f1
            expected_H = compute_human_reference_upper_bound(self.refs, r.convention).H
            self.assertAlmostEqual(r.S, expected_S, places=12)
            self.assertAlmostEqual(r.H, expected_H, places=12)

    def test_PoR_PoH_match_metric_engine_formula(self):
        results = aggregation_sensitivity_sweep(
            video_id="v1", method="X", dataset="SumMe", partition_family="DSNet",
            split_index=0, pred_summary=self.pred, reference_summaries=self.refs, F=0.3,
        )
        for r in results:
            self.assertAlmostEqual(r.PoR, r.S / r.F * 100.0, places=9)
            self.assertAlmostEqual(r.PoH, r.S / r.H * 100.0, places=9)

    def test_unsupported_convention_raises(self):
        with self.assertRaises(SensitivityAnalysisError):
            aggregation_sensitivity_sweep(
                video_id="v1", method="X", dataset="SumMe", partition_family="DSNet",
                split_index=0, pred_summary=self.pred, reference_summaries=self.refs,
                F=0.3, conventions=("avg", "median"),
            )

    def test_single_convention_subset_supported(self):
        results = aggregation_sensitivity_sweep(
            video_id="v1", method="X", dataset="SumMe", partition_family="DSNet",
            split_index=0, pred_summary=self.pred, reference_summaries=self.refs,
            F=0.3, conventions=("max",),
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].convention, "max")

    def test_no_split_selection_dimension_is_exposed(self):
        # Binding restriction (OPENUVS_MODULE_STATUS_REGISTER.csv row 5 /
        # OPENUVS_MVP_REQUIREMENT_FREEZE.md Module 5 section): this
        # function's signature has no split-index-sweep parameter at
        # all - split_index is a single scalar identity field, not an
        # iterable dimension to sweep over.
        import inspect
        sig = inspect.signature(aggregation_sensitivity_sweep)
        self.assertNotIn("split_indices", sig.parameters)
        self.assertNotIn("splits", sig.parameters)
        self.assertIn("split_index", sig.parameters)


class TestRealDataCompatibility(unittest.TestCase):
    """Real-data compatibility check: reproduces this project's own
    already-published, already-verified historical results.

    (a) bootstrap_por_uncertainty() against DSNET_POR_UNCERTAINTY.csv's
        point estimates and 95% CI bounds (MVP3 acceptance test 7, per
        OPENUVS_MVP_ACCEPTANCE_TESTS.md), using the real per-video
        trial-F1 caches persisted in
        outputs/stage8e_strengthening/dsnet_completion/ and the
        approved nested_bootstrap seeds from SEED_REGISTRY.csv
        (verbatim lookup). Requires no h5py - these are already-
        computed JSON/CSV artifacts.

    (b) aggregation_sensitivity_sweep()'s convention-dependent H
        component (compute_human_reference_upper_bound, called at
        both conventions) against EXPERIMENT2_PER_SPLIT_RESULTS.csv's
        published H_avg/H_max values for CA-SUM/SumMe and CA-SUM/TVSum,
        across all 5 splits each, recomputed from the real HDF5
        user_summary arrays and the real XAI-SUM split definitions.
        Requires h5py.

    This does NOT reproduce the S-side (method F1) of the 30-row
    Experiment 2 table: constructing a real method's pred_summary from
    its raw prediction scores requires composing Module 2's
    normalization (upsample_scores/frame_scores_to_seg_scores) with
    Module 6's knapsack keyshot selection - a full end-to-end pipeline
    integration beyond aggregation_sensitivity_sweep()'s own documented
    input boundary (it takes pred_summary as an already-supplied
    input, matching real_data_scoring.py's own get_summ_f1score_real()
    boundary). The H-side check above exercises the SAME convention-
    dependent aggregation primitive (aggregate_reference_f1, via
    compute_human_reference_upper_bound) that the S-side also calls,
    so it is strong, genuine, but partial evidence - not a full
    30-row/1e-9 Experiment 2 table reproduction. See
    KNOWN_LIMITATIONS.md's Modules 3 & 5 entry for the full disclosure.
    """

    @classmethod
    def setUpClass(cls):
        try:
            import h5py  # noqa: F401
        except ImportError:
            cls._h5py_available = False
        else:
            cls._h5py_available = True
        repo_root = research_root()
        cls.repo_root = repo_root
        cls.dsnet_dir = (
            repo_root / "outputs" / "stage8e_strengthening" / "dsnet_completion"
        )
        cls.seed_registry_csv = (
            repo_root / "outputs" / "stage8b1_statistical_amendment" / "SEED_REGISTRY.csv"
        )
        cls.dsnet_por_uncertainty_csv = (
            repo_root / "outputs" / "stage8e_strengthening" / "DSNET_POR_UNCERTAINTY.csv"
        )
        if not cls.dsnet_dir.is_dir() or not cls.seed_registry_csv.is_file():
            raise unittest.SkipTest(
                "Required Stage 8E DSNet-completion artifacts are not "
                "reachable from this interpreter's working directory."
            )

    def _get_nested_bootstrap_seed(self, dataset):
        with open(self.seed_registry_csv, newline="") as f:
            rows = [
                r for r in csv.DictReader(f)
                if r["category"] == "nested_bootstrap"
                and r["dataset"] == dataset
                and r["partition_family"] == "DSNet"
                and r["methods_using_this_seed"] == "DSNet"
            ]
        self.assertEqual(len(rows), 1)
        return int(rows[0]["seed"])

    def test_bootstrap_por_uncertainty_matches_dsnet_por_uncertainty_csv(self):
        published = {}
        with open(self.dsnet_por_uncertainty_csv, newline="") as f:
            for r in csv.DictReader(f):
                published[r["dataset"]] = r

        for dataset in ("SumMe", "TVSum"):
            split_S = []
            split_trial_f1s = []
            for split in range(5):
                metrics_path = (
                    self.dsnet_dir / "metrics" / f"DSNet_{dataset}_split{split}_metrics.json"
                )
                cache_path = self.dsnet_dir / f"dsnet_algorithm1_{dataset}_split{split}.json"
                with open(metrics_path) as f:
                    m = json.load(f)
                with open(cache_path) as f:
                    cache = json.load(f)
                split_S.append(m["S"])
                trial_matrix = np.array(
                    list(cache["per_video_trial_f1s"].values()), dtype=np.float64
                )
                split_trial_f1s.append(trial_matrix.mean(axis=0))

            seed = self._get_nested_bootstrap_seed(dataset)
            est = bootstrap_por_uncertainty(
                split_S, split_trial_f1s, n_resamples=10000, ci=0.95, seed=seed
            )
            pub = published[dataset]
            self.assertAlmostEqual(
                est.point_estimate, float(pub["point_estimate_PoR"]), places=6
            )
            self.assertAlmostEqual(est.ci_low, float(pub["ci_lower_PoR"]), places=6)
            self.assertAlmostEqual(est.ci_high, float(pub["ci_upper_PoR"]), places=6)

    def test_aggregation_sweep_H_component_matches_experiment2_both_datasets(self):
        if not self._h5py_available:
            raise unittest.SkipTest(
                "h5py is not installed in this interpreter - the H-side "
                "real-data compatibility check for Module 5 requires it "
                "(same disclosed limitation as test_prediction_import.py's "
                "setUpModule). Run on an interpreter where h5py is "
                "installed instead."
            )
        import h5py

        per_split_csv = (
            self.repo_root / "outputs" / "stage8e_strengthening"
            / "EXPERIMENT2_PER_SPLIT_RESULTS.csv"
        )
        published = {}
        with open(per_split_csv, newline="") as f:
            for r in csv.DictReader(f):
                key = (r["method"], r["dataset"], int(r["split_index"]), r["aggregation"])
                published[key] = r

        dataset_files = {
            "SumMe": (
                self.repo_root / "5 Dataset" / "Datasets in h5 - SumMe, TVSum"
                / "eccv16_dataset_summe_google_pool5.h5",
                self.repo_root / "4 Repo" / "XAI-SUM-main" / "data" / "splits"
                / "summe_splits.json",
            ),
            "TVSum": (
                self.repo_root / "5 Dataset" / "Datasets in h5 - SumMe, TVSum"
                / "eccv16_dataset_tvsum_google_pool5.h5",
                self.repo_root / "4 Repo" / "XAI-SUM-main" / "data" / "splits"
                / "tvsum_splits.json",
            ),
        }
        for h5_path, split_path in dataset_files.values():
            if not h5_path.is_file() or not split_path.is_file():
                raise unittest.SkipTest(
                    f"Required real dataset file not reachable: {h5_path} / {split_path}"
                )

        n_checked = 0
        for dataset, (h5_path, split_path) in dataset_files.items():
            with open(split_path) as f:
                splits = json.load(f)
            with h5py.File(h5_path, "r") as f5:
                for split_idx in range(5):
                    test_keys = splits[split_idx]["test_keys"]
                    for convention in ("avg", "max"):
                        Hs = [
                            compute_human_reference_upper_bound(
                                np.array(f5[vid]["user_summary"]), convention
                            ).H
                            for vid in test_keys
                        ]
                        split_H = float(np.mean(Hs))
                        pub_row = published[("CA-SUM", dataset, split_idx, convention)]
                        pub_H = float(pub_row["H"])
                        self.assertAlmostEqual(split_H, pub_H, places=9)
                        n_checked += 1
        # 2 datasets x 5 splits x 2 conventions = 20 real-data comparisons.
        self.assertEqual(n_checked, 20)


if __name__ == "__main__":
    unittest.main()
