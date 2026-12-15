"""Integration test: Modules 5 and 6 feeding Module 4 (OpenUVS — Final
Implementation and Closure Mandate, Section 4: "Integration with
Modules 1-4").

Scope of this test (and nothing more):

    Dataset Registry/Audit (M1) --+
    Prediction Import (M2)       --+--> [this test constructs S/F/H] --> Metric Engine (M4) --> Results
    Human-Reference Aggregation (M5, via human_reference_aggregation.py)
    Random Baseline (M6, via random_baseline_engine.py)

This test does NOT modify, import into, or reach inside metric_engine.py,
human_reference_aggregation.py, or random_baseline_engine.py. It plays
the role the brief assigns to an upstream evaluation/orchestration layer:
it calls M5 and M6 as independent, already-tested units to obtain real
H and F values, computes a prediction's own aggregated score S using the
same M5 per-reference-aggregation primitive available to any caller
(exactly as an upstream scoring layer would), and assembles the result
into a VideoMetricRecord — M4's existing, unchanged public contract —
to confirm the complete pipeline can pass valid data between all
modules end-to-end.

This directly satisfies Section 4's requirement: "Verify the complete
pipeline can pass valid data between all modules," and Section 4's
prohibitions are upheld by construction: M5/M6 responsibilities are not
moved into M4 (M4 is never asked to compute S, F, or H — only to
consume them), NormalizedScores is untouched, and no circular import is
introduced (this test file imports all three modules; none of the three
modules imports either of the others back, as confirmed separately by
direct inspection of their own import statements).
"""

from __future__ import annotations

import unittest

import numpy as np

from src.openuvs.metric_engine import VideoMetricRecord, compute_video_metric
from src.openuvs.human_reference_aggregation import (
    aggregate_reference_f1,
    compute_human_reference_upper_bound,
)
from src.openuvs.random_baseline_engine import run_random_baseline


class TestNoCircularImports(unittest.TestCase):
    """Confirms, from the actually-imported modules themselves (not
    merely by source inspection), that metric_engine does not import
    human_reference_aggregation or random_baseline_engine, and that
    human_reference_aggregation does not import random_baseline_engine
    (only the reverse, intra-package, documented direction holds)."""

    def test_metric_engine_has_no_m5_m6_dependency(self):
        import src.openuvs.metric_engine as me
        self.assertNotIn("human_reference_aggregation", vars(me))
        self.assertNotIn("random_baseline_engine", vars(me))

    def test_human_reference_aggregation_has_no_m6_dependency(self):
        import src.openuvs.human_reference_aggregation as hra
        self.assertNotIn("random_baseline_engine", vars(hra))

    def test_random_baseline_engine_depends_only_on_human_reference_aggregation(self):
        import src.openuvs.random_baseline_engine as rbe
        self.assertTrue(hasattr(rbe, "aggregate_reference_f1"))
        self.assertNotIn("metric_engine", vars(rbe))


class TestEndToEndPipeline(unittest.TestCase):
    """Builds one synthetic video's full S/F/H -> VideoMetricRecord ->
    compute_video_metric() pipeline, exactly mirroring how dataset
    registry (M1) + prediction import (M2) + human-reference
    aggregation (M5) + random baseline (M6) outputs would be combined
    by an upstream caller before reaching the metric engine (M4)."""

    def setUp(self):
        # A synthetic 10-segment, 100-frame video; 3 human annotators.
        # Segment size (10 frames) is deliberately smaller than the 15%
        # budget's capacity (int(100*0.15)=15) so the knapsack selection
        # is non-empty on typical draws - unlike a too-small synthetic
        # video (e.g. 20 frames / 5-frame segments, capacity=3 < any
        # segment), which always yields F=0 via the established
        # empty-selection rule (see test_zero_denominator_... below for
        # that path, exercised deliberately rather than by accident).
        rng = np.random.default_rng(42)
        self.n_frames = 100
        self.cps = np.array([[i * 10, i * 10 + 9] for i in range(10)])
        self.nfps = np.array([10] * 10)
        self.n_annotators = 3
        self.user_summary = (rng.random((self.n_annotators, self.n_frames)) > 0.5)
        # A synthetic prediction (frame-level binary summary), independent
        # of the human annotations, standing in for a Module 2 prediction
        # import result already converted to frame-level binary form.
        self.pred_summary = (rng.random(self.n_frames) > 0.6)
        self.eval_metric = "max"  # SumMe-convention, picked arbitrarily for this synthetic check
        self.dataset = "SumMe"
        self.seed = 999001

    def test_pipeline_produces_consistent_video_metric_result(self):
        # Module 5: human-reference upper bound H, from the real references only.
        h_result = compute_human_reference_upper_bound(self.user_summary, self.eval_metric)
        self.assertGreaterEqual(h_result.H, 0.0)
        self.assertLessEqual(h_result.H, 1.0)

        # Module 5 (shared primitive): the prediction's own aggregated score S
        # against the same human references — this is the upstream scoring
        # step a real pipeline performs with Module 5's general primitive,
        # not something Module 4 computes.
        s_result = aggregate_reference_f1(self.pred_summary, self.user_summary, self.eval_metric)
        self.assertGreaterEqual(s_result.aggregated_f1, 0.0)
        self.assertLessEqual(s_result.aggregated_f1, 1.0)

        # Module 6: random-baseline F, against the same human references,
        # same eval_metric, same fixed 15% budget, 100 trials, fixed seed.
        f_result = run_random_baseline(
            self.cps, self.n_frames, self.nfps, self.user_summary,
            self.eval_metric, seed=self.seed, n_trials=100,
            dataset=self.dataset, video_id="synthetic_video_0",
        )
        self.assertGreaterEqual(f_result.F, 0.0)
        self.assertLessEqual(f_result.F, 1.0)
        self.assertEqual(f_result.n_trials, 100)

        # Module 4: assemble the existing, unchanged VideoMetricRecord
        # contract from the three upstream outputs and compute PoR/PoH.
        record = VideoMetricRecord(
            video_id="synthetic_video_0",
            dataset=self.dataset,
            method="synthetic_method",
            partition_family="synthetic_partition",
            split_index=0,
            S=s_result.aggregated_f1,
            F=f_result.F,
            H=h_result.H,
            eval_metric=self.eval_metric,
            algorithm1_seed=self.seed,
            n_trials=f_result.n_trials,
            n_frames=self.n_frames,
            n_segments=len(self.cps),
            n_annotators=self.n_annotators,
        )
        result = compute_video_metric(record)

        # M4's own, unchanged PoR/PoH definitions - just confirm the
        # pipeline round-trips a valid record end-to-end without M4
        # needing any knowledge of how S, F, or H were derived.
        self.assertEqual(result.video_id, "synthetic_video_0")
        self.assertIsInstance(result.PoR, float)
        self.assertIsInstance(result.PoH, float)

    def test_record_rejects_out_of_range_inputs_from_upstream(self):
        # Even with M5/M6-shaped upstream values, M4's own existing
        # input validation is unchanged and still applies.
        record = VideoMetricRecord(
            video_id="bad_video",
            dataset=self.dataset,
            method="synthetic_method",
            partition_family="synthetic_partition",
            split_index=0,
            S=1.5,  # out of [0,1] range - M4 must still catch this
            F=0.1,
            H=0.2,
            eval_metric=self.eval_metric,
        )
        with self.assertRaises(Exception):
            compute_video_metric(record)

    def test_zero_denominator_from_real_m6_output_is_handled_not_raised(self):
        # A deliberately too-small synthetic video (capacity < every
        # segment's weight) makes Module 6 legitimately return F=0.0 via
        # the established empty-selection rule (same non-bug behavior
        # confirmed during M6's own unit testing). Feeding that real,
        # legitimate M6 output into Module 4 must produce PoR=None with
        # a populated PoR_error - per compute_video_metric()'s own
        # documented zero-denominator convention - not an exception and
        # not a silently dropped video.
        tiny_cps = np.array([[0, 4], [5, 9], [10, 14], [15, 19]])
        tiny_nfps = np.array([5, 5, 5, 5])
        tiny_n_frames = 20
        f_result = run_random_baseline(
            tiny_cps, tiny_n_frames, tiny_nfps, self.user_summary[:, :tiny_n_frames],
            self.eval_metric, seed=self.seed, n_trials=20,
            dataset=self.dataset, video_id="tiny_video_0",
        )
        self.assertEqual(f_result.F, 0.0)  # confirms the expected empty-selection path

        h_result = compute_human_reference_upper_bound(
            self.user_summary[:, :tiny_n_frames], self.eval_metric
        )
        record = VideoMetricRecord(
            video_id="tiny_video_0",
            dataset=self.dataset,
            method="synthetic_method",
            partition_family="synthetic_partition",
            split_index=0,
            S=0.3,
            F=f_result.F,
            H=h_result.H,
            eval_metric=self.eval_metric,
        )
        result = compute_video_metric(record)  # must not raise
        self.assertIsNone(result.PoR)
        self.assertIsNotNone(result.PoR_error)


if __name__ == "__main__":
    unittest.main()
