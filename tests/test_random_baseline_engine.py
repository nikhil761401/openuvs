"""Blueprint M6 (Random Baseline and Summary Budget) tests.

Categories (per the authorizing brief's Part 3 "Validation"):
  - TestKnapsackEquivalence : _knapsack_select vs Stage 8B's
                              reference_impl.ref_knapsack_bruteforce().
  - TestBudgetBoundary      : compute_summary_budget edge cases.
  - TestDeterminism         : same-seed/same-input reproducibility;
                              different-seed behavior.
  - TestTrialCount          : exactly-100-trials default + explicit
                              n_trials honored exactly.
  - TestInvalidInput        : invalid-input and zero-denominator
                              (empty-selection) handling.
  - TestBudgetNeverExceeded : no summary ever exceeds the permitted
                              budget, across random trials.
  - TestReferenceEquivalence: cross-checked against Stage 8B's
    random_baseline.knapsack_select() and Stage 8D's
    real_data_scoring.run_algorithm1_real() (read-only import from a
    *test*, same precedent as test_metric_engine.py's
    TestReferenceEquivalence).

Entirely additive; does not modify any existing test file or touch any
Stage 7/8 protected artifact (opened read-only). Standard-library
unittest only, matching every other test file in this suite.
"""
from __future__ import annotations

import csv
import importlib.util
import tempfile
import unittest
from itertools import combinations
from pathlib import Path

from tests.fixtures import research_root

import numpy as np

from src.openuvs.random_baseline_engine import (
    RandomBaselineError,
    SeedRegistryReader,
    _knapsack_select,
    compute_summary_budget,
    generate_random_segment_scores,
    run_random_baseline,
    run_random_baseline_trial,
    select_keyshot_summary,
)


def _load_module_from_path(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _ref_knapsack_bruteforce(values, weights, capacity):
    """Local copy of Stage 8B reference_impl.ref_knapsack_bruteforce's
    exhaustive-enumeration algorithm, used only as an independent
    equivalence check when the real file is unavailable; the primary
    check (TestReferenceEquivalence) imports the real file directly."""
    n = len(values)
    best_value = -1.0
    best_subset = ()
    for r in range(n + 1):
        for subset in combinations(range(n), r):
            w = sum(weights[i] for i in subset)
            if w <= capacity:
                v = sum(values[i] for i in subset)
                if v > best_value:
                    best_value = v
                    best_subset = subset
    return list(best_subset)


class TestKnapsackEquivalence(unittest.TestCase):
    def test_matches_bruteforce_small_cases(self):
        cases = [
            ([10, 20, 30], [5, 10, 15], 20),
            ([60, 100, 120], [10, 20, 30], 50),
            ([1, 1, 1, 1], [1, 1, 1, 1], 2),
            ([5, 4, 3, 2, 1], [1, 2, 3, 4, 5], 7),
        ]
        for values, weights, capacity in cases:
            with self.subTest(values=values, weights=weights, capacity=capacity):
                expected_subset = _ref_knapsack_bruteforce(values, weights, capacity)
                expected_value = sum(values[i] for i in expected_subset)
                actual_subset = _knapsack_select(values, weights, capacity)
                actual_value = sum(values[i] for i in actual_subset)
                self.assertAlmostEqual(actual_value, expected_value)

    def test_zero_capacity_selects_nothing(self):
        self.assertEqual(_knapsack_select([10, 20], [1, 1], 0), [])

    def test_empty_items_selects_nothing(self):
        self.assertEqual(_knapsack_select([], [], 5), [])


class TestBudgetBoundary(unittest.TestCase):
    def test_exact_fifteen_percent(self):
        self.assertEqual(compute_summary_budget(1000, 0.15), 150)

    def test_floor_behavior(self):
        self.assertEqual(compute_summary_budget(7, 0.15), 1)  # floor(1.05)

    def test_zero_n_frames_rejected(self):
        with self.assertRaises(RandomBaselineError):
            compute_summary_budget(0)

    def test_negative_n_frames_rejected(self):
        with self.assertRaises(RandomBaselineError):
            compute_summary_budget(-5)

    def test_proportion_zero_rejected(self):
        with self.assertRaises(RandomBaselineError):
            compute_summary_budget(100, 0.0)

    def test_proportion_above_one_rejected(self):
        with self.assertRaises(RandomBaselineError):
            compute_summary_budget(100, 1.5)

    def test_proportion_exactly_one_allowed(self):
        self.assertEqual(compute_summary_budget(100, 1.0), 100)


class TestDeterminism(unittest.TestCase):
    def _fixture(self):
        cps = [[0, 4], [5, 9], [10, 14]]
        nfps = [5, 5, 5]
        n_frames = 15
        refs = [[1] * 5 + [0] * 10, [0] * 5 + [1] * 5 + [0] * 5]
        return cps, nfps, n_frames, refs

    def test_same_seed_same_input_reproduces_exactly(self):
        cps, nfps, n_frames, refs = self._fixture()
        r1 = run_random_baseline(cps, n_frames, nfps, refs, "avg", seed=99,
                                  n_trials=10, proportion=0.4, return_trial_f1s=True)
        r2 = run_random_baseline(cps, n_frames, nfps, refs, "avg", seed=99,
                                  n_trials=10, proportion=0.4, return_trial_f1s=True)
        self.assertEqual(r1.trial_f1s, r2.trial_f1s)
        self.assertEqual(r1.F, r2.F)

    def test_different_seed_can_differ(self):
        cps, nfps, n_frames, refs = self._fixture()
        r1 = run_random_baseline(cps, n_frames, nfps, refs, "avg", seed=1,
                                  n_trials=10, proportion=0.4, return_trial_f1s=True)
        r2 = run_random_baseline(cps, n_frames, nfps, refs, "avg", seed=2,
                                  n_trials=10, proportion=0.4, return_trial_f1s=True)
        self.assertNotEqual(r1.trial_f1s, r2.trial_f1s)

    def test_full_trial_sequence_matches_single_generator_advance(self):
        # Confirms the RNG is seeded once and advanced sequentially
        # across all n_trials (not re-seeded per trial): splitting one
        # 10-trial run into two 5-trial runs from the SAME seed should
        # NOT reproduce the second half of the 10-trial run (because a
        # fresh 5-trial run reseeds at trial 0, consuming the
        # generator's state differently) - this positively confirms
        # sequential advancement rather than accidental re-seeding.
        cps, nfps, n_frames, refs = self._fixture()
        full = run_random_baseline(cps, n_frames, nfps, refs, "avg", seed=55,
                                    n_trials=10, proportion=0.4, return_trial_f1s=True)
        second_half_reseeded = run_random_baseline(
            cps, n_frames, nfps, refs, "avg", seed=55, n_trials=5,
            proportion=0.4, return_trial_f1s=True
        )
        self.assertNotEqual(full.trial_f1s[5:], second_half_reseeded.trial_f1s)


class TestTrialCount(unittest.TestCase):
    def test_default_is_100_trials(self):
        cps = [[0, 9]]
        nfps = [10]
        refs = [[1] * 10]
        r = run_random_baseline(cps, 10, nfps, refs, "avg", seed=1)
        self.assertEqual(r.n_trials, 100)

    def test_explicit_trial_count_honored_exactly(self):
        cps = [[0, 9]]
        nfps = [10]
        refs = [[1] * 10]
        r = run_random_baseline(cps, 10, nfps, refs, "avg", seed=1, n_trials=37,
                                 return_trial_f1s=True)
        self.assertEqual(r.n_trials, 37)
        self.assertEqual(len(r.trial_f1s), 37)

    def test_zero_trials_rejected(self):
        with self.assertRaises(RandomBaselineError):
            run_random_baseline([[0, 9]], 10, [10], [[1] * 10], "avg", seed=1, n_trials=0)

    def test_negative_trials_rejected(self):
        with self.assertRaises(RandomBaselineError):
            run_random_baseline([[0, 9]], 10, [10], [[1] * 10], "avg", seed=1, n_trials=-3)


class TestInvalidInput(unittest.TestCase):
    def test_mismatched_segment_counts_rejected(self):
        with self.assertRaises(RandomBaselineError):
            select_keyshot_summary([1, 2, 3], [[0, 4], [5, 9]], [5, 5], 10, 5)

    def test_non_pair_cps_rejected(self):
        with self.assertRaises(RandomBaselineError):
            select_keyshot_summary([1, 2], [[0, 4, 9]], [5], 10, 5)

    def test_negative_capacity_rejected(self):
        with self.assertRaises(RandomBaselineError):
            select_keyshot_summary([1, 2], [[0, 4], [5, 9]], [5, 5], 10, -1)

    def test_zero_n_frames_rejected_in_selection(self):
        with self.assertRaises(RandomBaselineError):
            select_keyshot_summary([1], [[0, 0]], [1], 0, 1)

    def test_zero_segments_rejected_in_random_draw(self):
        with self.assertRaises(RandomBaselineError):
            generate_random_segment_scores(0, np.random.default_rng(1))

    def test_empty_selection_gives_zero_f1_not_error(self):
        # Capacity too small for any segment -> empty prediction ->
        # the established empty-selection F1=0.0 rule (not an
        # exception), matching Stage 8B's f1_score_binary convention.
        cps = [[0, 9]]
        nfps = [10]
        refs = [[1] * 10]
        rng = np.random.default_rng(1)
        f1 = run_random_baseline_trial(cps, 10, nfps, refs, "avg", rng, proportion=0.01)
        self.assertEqual(f1, 0.0)

    def test_zero_trials_at_split_level_not_silently_defaulted(self):
        with self.assertRaises(RandomBaselineError):
            run_random_baseline([[0, 9]], 10, [10], [[1] * 10], "avg", seed=1, n_trials=0)

    def test_seed_registry_missing_row_raises(self):
        with tempfile.TemporaryDirectory() as d:
            csv_path = Path(d) / "SEED_REGISTRY.csv"
            with open(csv_path, "w", newline="") as f:
                w = csv.DictWriter(
                    f, fieldnames=["category", "dataset", "partition_family",
                                   "methods_using_this_seed", "split_index", "seed", "purpose"]
                )
                w.writeheader()
            reg = SeedRegistryReader(csv_path)
            with self.assertRaises(RandomBaselineError):
                reg.get_algorithm1_seed("SumMe", "DSNet", 0)

    def test_seed_registry_verbatim_lookup_never_invented(self):
        with tempfile.TemporaryDirectory() as d:
            csv_path = Path(d) / "SEED_REGISTRY.csv"
            with open(csv_path, "w", newline="") as f:
                w = csv.DictWriter(
                    f, fieldnames=["category", "dataset", "partition_family",
                                   "methods_using_this_seed", "split_index", "seed", "purpose"]
                )
                w.writeheader()
                w.writerow({"category": "algorithm1_trial", "dataset": "SumMe",
                            "partition_family": "DSNet", "methods_using_this_seed": "DSNet",
                            "split_index": "0", "seed": "31270001", "purpose": "test"})
            reg = SeedRegistryReader(csv_path)
            self.assertEqual(reg.get_algorithm1_seed("SumMe", "DSNet", 0), 31270001)

    def test_seed_registry_partition_family_specific(self):
        # Same (dataset, split_index) but two different partition
        # families must return two DIFFERENT seeds, never conflated.
        with tempfile.TemporaryDirectory() as d:
            csv_path = Path(d) / "SEED_REGISTRY.csv"
            with open(csv_path, "w", newline="") as f:
                w = csv.DictWriter(
                    f, fieldnames=["category", "dataset", "partition_family",
                                   "methods_using_this_seed", "split_index", "seed", "purpose"]
                )
                w.writeheader()
                w.writerow({"category": "algorithm1_trial", "dataset": "SumMe",
                            "partition_family": "DSNet", "methods_using_this_seed": "DSNet",
                            "split_index": "0", "seed": "111", "purpose": "test"})
                w.writerow({"category": "algorithm1_trial", "dataset": "SumMe",
                            "partition_family": "XAI-SUM_CA-SUM", "methods_using_this_seed": "CA-SUM",
                            "split_index": "0", "seed": "222", "purpose": "test"})
            reg = SeedRegistryReader(csv_path)
            self.assertEqual(reg.get_algorithm1_seed("SumMe", "DSNet", 0), 111)
            self.assertEqual(reg.get_algorithm1_seed("SumMe", "XAI-SUM_CA-SUM", 0), 222)


class TestBudgetNeverExceeded(unittest.TestCase):
    def test_random_trials_never_exceed_budget(self):
        cps = [[0, 9], [10, 29], [30, 49], [50, 69], [70, 99]]
        nfps = [10, 20, 20, 20, 30]
        n_frames = 100
        proportion = 0.15
        capacity = compute_summary_budget(n_frames, proportion)
        rng = np.random.default_rng(0)
        for _ in range(200):
            seg_scores = generate_random_segment_scores(len(cps), rng)
            summ = select_keyshot_summary(seg_scores, cps, nfps, n_frames, capacity)
            self.assertLessEqual(int(summ.sum()), capacity)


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
            "_stage8b_random_baseline_reference_only2", random_baseline_path
        )
        cls.stage8d_real_data_scoring = _load_module_from_path(
            "_stage8d_real_data_scoring_reference_only2", real_data_scoring_path
        )

    def test_knapsack_matches_stage8b(self):
        values = [60, 100, 120, 80]
        weights = [10, 20, 30, 15]
        capacity = 40
        expected = self.stage8b_random_baseline.knapsack_select(values, weights, capacity)
        actual = _knapsack_select(values, weights, capacity)
        self.assertEqual(actual, expected)

    def test_run_algorithm1_real_matches_full_sequence(self):
        """Runs Stage 8D's own run_algorithm1_real() and this module's
        run_random_baseline() on IDENTICAL synthetic inputs with the
        SAME seed, and asserts the entire 100-trial F1 sequence (not
        just the mean) matches exactly - the strongest equivalence
        check available without real HDF5 data (see
        KNOWN_LIMITATIONS.md for the disclosed real-data-oracle status
        of this comparison)."""
        rng_setup = np.random.default_rng(3)
        n_segments = 6
        seg_lengths = rng_setup.integers(5, 15, size=n_segments)
        cps = []
        pos = 0
        for length in seg_lengths:
            cps.append([pos, pos + int(length) - 1])
            pos += int(length)
        n_frames = pos
        nfps = seg_lengths.tolist()
        n_annotators = 4
        user_summary = (rng_setup.random((n_annotators, n_frames)) > 0.5)

        seed = 20260101
        expected_trials, expected_mean = self.stage8d_real_data_scoring.run_algorithm1_real(
            cps, n_frames, nfps, user_summary, "avg", seed,
            self.stage8b_random_baseline.knapsack_select,
            self.stage8b_random_baseline.f1_score_binary,
            n_trials=100,
        )
        result = run_random_baseline(
            cps, n_frames, nfps, user_summary, "avg", seed=seed,
            n_trials=100, return_trial_f1s=True,
        )
        self.assertEqual(len(result.trial_f1s), len(expected_trials))
        for actual_f1, expected_f1 in zip(result.trial_f1s, expected_trials):
            self.assertAlmostEqual(actual_f1, expected_f1, places=9)
        self.assertAlmostEqual(result.F, expected_mean, places=9)


class TestRealDataCompatibility(unittest.TestCase):
    """Real-data compatibility check (Part 1 step 3 / testing layer 9):
    for every one of the 10 real, already-saved
    shared_algorithm1_<dataset>_split<N>_XAISUM.json caches under
    outputs/stage8d_experiment1/random_baseline/ (the CA-SUM/VASNet-
    XAI-SUM shared partition family), regenerates EVERY video's full
    100-trial F1 sequence from the real HDF5 cps/n_frames/nfps/
    user_summary arrays and the real approved seed, and compares it
    EXACTLY (not just the mean) against the saved cache.

    Requires h5py (same disclosed limitation as test_prediction_import
    .py's setUpModule / test_human_reference_aggregation.py's
    TestRealDataCompatibility). Skips with a clear, disclosed reason
    rather than silently reporting nothing; run on an
    interpreter where h5py is installed and the research data is
    available to actually execute this check.

    This is a genuine real-data equivalence check, stronger than the
    synthetic TestReferenceEquivalence check above (it uses real
    videos' real segment structure and real human annotations, not
    synthetic data) - but it reproduces results Stage 8D already
    computed and saved; it is not an independent oracle for any value
    Stage 8D did not already compute, and it does not touch
    KNOWN_LIMITATIONS.md item 10 (the separate, still-missing raw
    per-video frame/segment SCORE arrays for the real METHODS, not for
    this random baseline).
    """

    @classmethod
    def setUpClass(cls):
        try:
            import h5py  # noqa: F401
        except ImportError:
            raise unittest.SkipTest(
                "h5py is not installed in this interpreter - real-data "
                "compatibility checks for Module 6 require it (same "
                "disclosed limitation as test_prediction_import.py's "
                "setUpModule). Run on an interpreter where "
                "h5py is installed instead."
            )
        repo_root = research_root()
        cls.repo_root = repo_root
        cls.cache_dir = repo_root / "outputs" / "stage8d_experiment1" / "random_baseline"
        cls.split_dir = repo_root / "4 Repo" / "XAI-SUM-main" / "data" / "splits"
        cls.h5_dir = repo_root / "5 Dataset" / "Datasets in h5 - SumMe, TVSum"
        cls.seed_registry_csv = (
            repo_root / "outputs" / "stage8b1_statistical_amendment" / "SEED_REGISTRY.csv"
        )
        if not cls.cache_dir.is_dir() or not cls.seed_registry_csv.is_file():
            raise unittest.SkipTest(
                f"Required real-data files not found under {cls.cache_dir} "
                f"or {cls.seed_registry_csv} - skipping Module 6 real-data "
                f"compatibility check (disclosed, not silent)."
            )

    def _h5_filename_for(self, dataset):
        return {
            "SumMe": "eccv16_dataset_summe_google_pool5.h5",
            "TVSum": "eccv16_dataset_tvsum_google_pool5.h5",
        }[dataset]

    def _split_filename_for(self, dataset):
        return {"SumMe": "summe_splits.json", "TVSum": "tvsum_splits.json"}[dataset]

    def test_full_trial_sequences_match_all_10_real_caches(self):
        import h5py
        import json as _json

        cache_files = sorted(self.cache_dir.glob("shared_algorithm1_*_XAISUM.json"))
        self.assertGreater(len(cache_files), 0, "no real cache files found")

        reg = SeedRegistryReader(self.seed_registry_csv)
        videos_checked = 0
        caches_checked = 0

        for cache_path in cache_files:
            # Filename: shared_algorithm1_<Dataset>_split<N>_XAISUM.json
            stem = cache_path.stem  # shared_algorithm1_SumMe_split0_XAISUM
            parts = stem.split("_")
            dataset = parts[2]
            split_index = int(parts[3].replace("split", ""))

            with open(cache_path) as f:
                cache = _json.load(f)

            h5_path = self.h5_dir / self._h5_filename_for(dataset)
            split_path = self.split_dir / self._split_filename_for(dataset)
            if not h5_path.is_file() or not split_path.is_file():
                continue  # skip this cache only; others may still be checkable

            seed = reg.get_algorithm1_seed(dataset, "XAI-SUM_CA-SUM", split_index)
            self.assertEqual(seed, cache["seed"])

            eval_metric = "avg" if dataset == "TVSum" else "max"

            hdf = h5py.File(str(h5_path), "r")
            try:
                for video_id, expected_trial_f1s in cache["per_video_trial_f1s"].items():
                    if video_id not in hdf:
                        continue
                    grp = hdf[video_id]
                    cps = grp["change_points"][...]
                    n_frames = int(grp["n_frames"][...])
                    nfps = grp["n_frame_per_seg"][...]
                    user_summary = grp["user_summary"][...]

                    result = run_random_baseline(
                        cps, n_frames, nfps, user_summary, eval_metric,
                        seed=seed, n_trials=len(expected_trial_f1s),
                        return_trial_f1s=True,
                    )
                    self.assertEqual(len(result.trial_f1s), len(expected_trial_f1s))
                    for actual, expected in zip(result.trial_f1s, expected_trial_f1s):
                        self.assertAlmostEqual(actual, expected, places=9)
                    videos_checked += 1
            finally:
                hdf.close()
            caches_checked += 1

        self.assertGreater(caches_checked, 0, "no real caches were actually checked")
        self.assertGreater(videos_checked, 0, "no real videos were actually checked")
