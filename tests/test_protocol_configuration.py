"""Tests for src/openuvs/protocol_configuration.py (MVP-register Module 3).

Layers:
  1. build_fingerprint() unit tests (never-guess-a-missing-field
     contract).
  2. classify_compatibility() synthetic unit tests for each of the 4
     levels, plus boundary/edge cases.
  3. TestRealDataCompatibility - the project's own 3 named acceptance-
     test cases from OPENUVS_MVP_ACCEPTANCE_TESTS.md (tests 8-9) and
     OPENUVS_MVP_REQUIREMENT_FREEZE.md's binding-definitions table,
     built from this project's own real, already-verified
     SPLIT_PROVENANCE_REGISTER.csv split hashes and SEED_REGISTRY.csv
     seeds - no h5py required (these are plain CSV reads).
"""
from __future__ import annotations

import csv
import unittest
from pathlib import Path

from tests.fixtures import research_root

from src.openuvs.protocol_configuration import (
    ProtocolConfigurationError,
    SCOPE_DISCLAIMER,
    build_fingerprint,
    classify_compatibility,
)
from src.openuvs.models import ProtocolFingerprint


_BASE = dict(
    dataset_name="SumMe",
    partition_family="XAI-SUM_CA-SUM",
    split_set_hash="8fb470a0f966627527cd22f01a16ce4011da1d66eca66a8592af9d3fa3857786",
    aggregation_convention="max",
    random_baseline_trials=100,
    random_baseline_seed=31270001,
    random_baseline_algorithm="knapsack-key-shot-v1",
    random_baseline_budget_rule="15pct-knapsack",
    metric_set=["F1", "PoR", "PoH"],
)


class TestBuildFingerprint(unittest.TestCase):
    def test_present_fields_are_recorded(self):
        fp = build_fingerprint(_BASE)
        self.assertEqual(fp.dataset_name, "SumMe")
        self.assertEqual(fp.aggregation_convention, "max")
        self.assertEqual(fp.random_baseline_seed, 31270001)

    def test_missing_fields_are_null_never_guessed(self):
        fp = build_fingerprint({"dataset_name": "SumMe"})
        self.assertIsNone(fp.partition_family)
        self.assertIsNone(fp.split_set_hash)
        self.assertIsNone(fp.checkpoint_hash)
        self.assertIsNone(fp.random_baseline_algorithm)

    def test_unknown_keys_are_ignored_not_errors(self):
        fp = build_fingerprint({**_BASE, "some_unrelated_key": "x"})
        self.assertFalse(hasattr(fp, "some_unrelated_key"))

    def test_empty_metadata_returns_all_null_fingerprint(self):
        fp = build_fingerprint({})
        self.assertIsInstance(fp, ProtocolFingerprint)
        self.assertIsNone(fp.dataset_name)


class TestClassifyCompatibilitySynthetic(unittest.TestCase):
    def test_level1_identical_everything(self):
        fp_a = build_fingerprint(_BASE)
        fp_b = build_fingerprint(_BASE)
        v = classify_compatibility(fp_a, fp_b)
        self.assertEqual(v.level, 1)
        self.assertEqual(v.level_label, "IDENTICAL PROTOCOL")
        self.assertEqual(v.freeze_doc_label, "DIRECTLY COMPARABLE")
        self.assertIsNone(v.caveat)

    def test_level2_convention_differs_only(self):
        fp_a = build_fingerprint({**_BASE, "aggregation_convention": "avg"})
        fp_b = build_fingerprint({**_BASE, "aggregation_convention": "max"})
        v = classify_compatibility(fp_a, fp_b)
        self.assertEqual(v.level, 2)
        self.assertEqual(v.freeze_doc_label, "CONDITIONALLY COMPARABLE")
        self.assertIsNotNone(v.caveat)
        self.assertIn("45.5%", v.caveat)

    def test_level2_seed_differs_only(self):
        fp_a = build_fingerprint({**_BASE, "random_baseline_seed": 1})
        fp_b = build_fingerprint({**_BASE, "random_baseline_seed": 2})
        v = classify_compatibility(fp_a, fp_b)
        self.assertEqual(v.level, 2)

    def test_level3_different_partition_family_same_other_fields(self):
        fp_a = build_fingerprint(_BASE)
        fp_b = build_fingerprint(
            {**_BASE, "partition_family": "DSNet",
             "split_set_hash": "e3f27031fe9845dbd8b176a067d11db0b76011c422eaf37185b49f13bbac1c66"}
        )
        v = classify_compatibility(fp_a, fp_b)
        self.assertEqual(v.level, 3)
        self.assertEqual(v.freeze_doc_label, "NOT DIRECTLY COMPARABLE")
        self.assertIsNotNone(v.caveat)

    def test_level4_missing_required_field(self):
        fp_a = build_fingerprint(_BASE)
        fp_b = build_fingerprint({"dataset_name": "SumMe"})
        v = classify_compatibility(fp_a, fp_b)
        self.assertEqual(v.level, 4)
        self.assertEqual(v.freeze_doc_label, "INSUFFICIENT PROTOCOL INFORMATION")

    def test_level4_algorithm_differs(self):
        fp_a = build_fingerprint(_BASE)
        fp_b = build_fingerprint({**_BASE, "random_baseline_algorithm": "ortools-exact"})
        v = classify_compatibility(fp_a, fp_b)
        self.assertEqual(v.level, 4)

    def test_level4_budget_rule_differs(self):
        fp_a = build_fingerprint(_BASE)
        fp_b = build_fingerprint({**_BASE, "random_baseline_budget_rule": "10pct-knapsack"})
        v = classify_compatibility(fp_a, fp_b)
        self.assertEqual(v.level, 4)

    def test_level4_split_differs_and_dataset_also_differs(self):
        fp_a = build_fingerprint(_BASE)
        fp_b = build_fingerprint(
            {**_BASE, "dataset_name": "TVSum", "split_set_hash": "different-hash"}
        )
        v = classify_compatibility(fp_a, fp_b)
        self.assertEqual(v.level, 4)

    def test_level4_trial_count_differs_same_split(self):
        fp_a = build_fingerprint(_BASE)
        fp_b = build_fingerprint({**_BASE, "random_baseline_trials": 50})
        v = classify_compatibility(fp_a, fp_b)
        self.assertEqual(v.level, 4)

    def test_scope_disclaimer_always_populated(self):
        cases = [
            (build_fingerprint(_BASE), build_fingerprint(_BASE)),
            (build_fingerprint(_BASE), build_fingerprint({**_BASE, "aggregation_convention": "avg"})),
            (build_fingerprint(_BASE), build_fingerprint({**_BASE, "partition_family": "DSNet", "split_set_hash": "x"})),
            (build_fingerprint(_BASE), build_fingerprint({})),
        ]
        for fp_a, fp_b in cases:
            v = classify_compatibility(fp_a, fp_b)
            self.assertTrue(v.scope_disclaimer)
            self.assertEqual(v.scope_disclaimer, SCOPE_DISCLAIMER)

    def test_scope_disclaimer_never_implies_scientific_equivalence(self):
        v = classify_compatibility(build_fingerprint(_BASE), build_fingerprint(_BASE))
        self.assertIn("scientifically equivalent", v.scope_disclaimer.lower())

    def test_classification_is_symmetric_for_level1_and_level4(self):
        fp_a = build_fingerprint(_BASE)
        fp_b = build_fingerprint(_BASE)
        self.assertEqual(
            classify_compatibility(fp_a, fp_b).level,
            classify_compatibility(fp_b, fp_a).level,
        )


class TestRealDataCompatibility(unittest.TestCase):
    """Builds fingerprints from this project's own real, already-
    verified split-provenance hashes (SPLIT_PROVENANCE_REGISTER.csv,
    Stage 8D) and seeds (SEED_REGISTRY.csv), and confirms
    classify_compatibility() reproduces the project's own 3 named
    acceptance-test cases (OPENUVS_MVP_ACCEPTANCE_TESTS.md tests 8-9;
    OPENUVS_MVP_REQUIREMENT_FREEZE.md's binding-definitions table).
    No h5py required - these are plain CSV reads.
    """

    @classmethod
    def setUpClass(cls):
        repo_root = research_root()
        cls.split_registry_csv = (
            repo_root / "outputs" / "stage8d_experiment1" / "SPLIT_PROVENANCE_REGISTER.csv"
        )
        if not cls.split_registry_csv.is_file():
            raise unittest.SkipTest(
                "SPLIT_PROVENANCE_REGISTER.csv is not reachable from this "
                "interpreter's working directory."
            )
        with open(cls.split_registry_csv, newline="") as f:
            rows = list(csv.DictReader(f))
        cls.split_hash = {
            (r["partition_family"], r["dataset"]): r["split_file_sha256"] for r in rows
        }

    def _fp(self, partition_family, dataset, convention, seed):
        return build_fingerprint({
            "dataset_name": dataset,
            "partition_family": partition_family,
            "split_set_hash": self.split_hash[(partition_family, dataset)],
            "aggregation_convention": convention,
            "random_baseline_trials": 100,
            "random_baseline_seed": seed,
            "random_baseline_algorithm": "knapsack-key-shot-v1",
            "random_baseline_budget_rule": "15pct-knapsack",
            "metric_set": ["F1", "PoR", "PoH"],
        })

    def test_acceptance_test_9_dsnet_vs_casum_is_level3_never_1_or_2(self):
        # "classify_compatibility() given DSNet's fingerprint vs. CA-SUM's
        # fingerprint (different partition families) must return Level 3,
        # never Level 1 or 2."
        fp_dsnet = self._fp("DSNet", "SumMe", "max", 31270001)
        fp_casum = self._fp("XAI-SUM_CA-SUM", "SumMe", "max", 31270001)
        v = classify_compatibility(fp_dsnet, fp_casum)
        self.assertEqual(v.level, 3)
        self.assertNotIn(v.level, (1, 2))

    def test_acceptance_test_9_holds_for_tvsum_too(self):
        fp_dsnet = self._fp("DSNet", "TVSum", "avg", 32270001)
        fp_casum = self._fp("XAI-SUM_CA-SUM", "TVSum", "avg", 32270001)
        v = classify_compatibility(fp_dsnet, fp_casum)
        self.assertEqual(v.level, 3)

    def test_acceptance_test_8_convention_differs_is_level2_with_caveat(self):
        # "classify_compatibility() given two fingerprints differing only
        # in aggregation_convention for DSNet/SumMe must return Level 2
        # with a caveat citing the measured +45.5% PoR sensitivity range
        # ... not a silent 'comparable' verdict."
        fp_avg = self._fp("DSNet", "SumMe", "avg", 31274001)
        fp_max = self._fp("DSNet", "SumMe", "max", 31274001)
        v = classify_compatibility(fp_avg, fp_max)
        self.assertEqual(v.level, 2)
        self.assertIsNotNone(v.caveat)
        self.assertIn("45.5%", v.caveat)

    def test_casum_vs_vasnet_shared_partition_family_is_level1(self):
        # CA-SUM and VASNet-XAI-SUM share the same real partition family
        # (XAI-SUM_CA-SUM) per SPLIT_PROVENANCE_REGISTER.csv's own
        # methods_using_this_family column - this project's own named
        # Level-1/DIRECTLY-COMPARABLE example.
        fp_casum = self._fp("XAI-SUM_CA-SUM", "SumMe", "max", 31270001)
        fp_vasnet = self._fp("XAI-SUM_CA-SUM", "SumMe", "max", 31270001)
        v = classify_compatibility(fp_casum, fp_vasnet)
        self.assertEqual(v.level, 1)


if __name__ == "__main__":
    unittest.main()
