"""Phase 2 (CLI integration) tests: src/openuvs/cli.py's new `score`
subcommand, plus smoke-level preservation checks for the 4 pre-existing
subcommands (register-dataset, validate-dataset, audit, import).

This file is the project's first `test_cli.py` - no CLI test file
existed before this deliverable (confirmed by the read-only audit this
deliverable's change report describes).

Design choice: every `score` test here mocks
`src.openuvs.cli.evaluate_video` directly (the exact function object
`_cmd_score()` calls) rather than exercising a real HDF5 file. This
keeps the whole file h5py-independent - CLI-layer tests should verify
argument-to-engine mapping, error handling, and result display, not
re-prove evaluate_video()'s own scientific logic (which
tests/test_video_evaluation.py already covers, natively verified).
Nothing in this file needs h5py, so nothing here is skipped by an
h5py guard; real end-to-end evaluation against the Stage 8D oracle via
the actual CLI is covered separately, as a native verification command
(see PHASE2_CLI_SCORE_VERIFICATION_COMMANDS.md), not as a unit test.

The 4 pre-existing subcommands are smoke-tested here only at the
dispatch level (argparse wiring calls the right `_cmd_*` function with
the right args) by mocking each `_cmd_*` function in turn - this
confirms `score`'s addition did not disturb the existing subparsers,
without needing real dataset directories, a registry store, or real
prediction files.
"""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from src.openuvs import cli
from src.openuvs.metric_engine import VideoMetricResult
from src.openuvs.prediction_import import PredictionFormatError
from src.openuvs.video_evaluation import ReferenceDataError
from src.openuvs.random_baseline_engine import RandomBaselineError
from src.openuvs.human_reference_aggregation import HumanReferenceError
from src.openuvs.metric_engine import MetricInputError


def _tmp_root() -> Path:
    return Path(tempfile.mkdtemp(prefix="openuvs_cli_test_"))


def _fake_result(**overrides) -> VideoMetricResult:
    """A fully-formed VideoMetricResult matching real evaluate_video()
    output shape, standing in for a real call. Defaults mirror the
    genuine, natively-confirmed Stage 8D oracle values for video_22
    (DSNet/SumMe/split0) used throughout this project's verification
    scripts, purely as realistic placeholder numbers - this test does
    NOT claim these came from a real evaluation."""
    defaults = dict(
        video_id="video_22",
        dataset="SumMe",
        method="DSNet",
        partition_family="DSNet",
        split_index=0,
        S=0.4734111543450064,
        F=0.37419848440343983,
        H=0.46247478248467633,
        PoR=126.5,
        PoH=102.3,
        eval_metric="max",
        PoR_error=None,
        PoH_error=None,
        algorithm1_seed=31270001,
        n_trials=100,
        n_frames=1200,
        n_segments=40,
        n_annotators=15,
        h5_file_sha256="db3816d2504f322c1107fd5e4d8d612380b1f3ca9cb1e5ce06a113f6515ab278",
        prediction_file_sha256="a" * 64,
        prediction_file="/fake/path/video_22_pred.npz",
    )
    defaults.update(overrides)
    return VideoMetricResult(**defaults)


_BASE_SCORE_ARGV = [
    "score",
    "--h5", "/fake/dataset.h5",
    "--prediction", "/fake/video_22_pred.npz",
    "--method-schema", "DSNet",
    "--video-id", "video_22",
    "--dataset", "SumMe",
    "--partition-family", "DSNet",
    "--split-index", "0",
    "--algorithm1-seed", "31270001",
]


class TestScoreValidInvocation(unittest.TestCase):
    """Correct argument-to-engine mapping and successful result
    display, with evaluate_video() mocked."""

    def test_valid_invocation_direct_seed_and_auto_eval_metric(self):
        fake = _fake_result()
        with mock.patch.object(cli, "evaluate_video", return_value=fake) as mocked:
            out = io.StringIO()
            with redirect_stdout(out):
                rc = cli.main(list(_BASE_SCORE_ARGV))
        self.assertEqual(rc, 0)
        mocked.assert_called_once()
        kwargs = mocked.call_args.kwargs
        self.assertEqual(kwargs["h5_path"], "/fake/dataset.h5")
        self.assertEqual(kwargs["prediction_path"], "/fake/video_22_pred.npz")
        self.assertEqual(kwargs["method_schema"], "DSNet")
        self.assertEqual(kwargs["video_id"], "video_22")
        self.assertEqual(kwargs["dataset"], "SumMe")
        self.assertEqual(kwargs["partition_family"], "DSNet")
        self.assertEqual(kwargs["split_index"], 0)
        # --eval-metric was omitted: must auto-derive SumMe -> "max"
        # via human_reference_aggregation.eval_metric_for_dataset(),
        # not a guess or a hardcoded default.
        self.assertEqual(kwargs["eval_metric"], "max")
        self.assertEqual(kwargs["random_baseline_seed"], 31270001)
        self.assertEqual(kwargs["n_trials"], 100)
        self.assertEqual(kwargs["proportion"], 0.15)
        text = out.getvalue()
        self.assertIn("S=0.473411", text)
        self.assertIn("F=0.374198", text)
        self.assertIn("H=0.462475", text)
        self.assertIn("PoR=126.500000", text)
        self.assertIn("PoH=102.300000", text)
        self.assertIn("algorithm1_seed=31270001", text)
        # The JSON dump must also be present and parse back to the
        # same scalar values (round-trip via the existing, unmodified
        # serialization.to_json()).
        json_start = text.index("{")
        parsed = json.loads(text[json_start:])
        self.assertEqual(parsed["S"], fake.S)
        self.assertEqual(parsed["PoR"], fake.PoR)

    def test_eval_metric_override_is_honored_over_auto_derivation(self):
        fake = _fake_result(dataset="TVSum", eval_metric="avg")
        argv = [
            "score",
            "--h5", "/fake/dataset.h5",
            "--prediction", "/fake/pred.npz",
            "--method-schema", "DSNet",
            "--video-id", "video_1",
            "--dataset", "TVSum",
            "--partition-family", "DSNet",
            "--split-index", "0",
            "--algorithm1-seed", "1",
            "--eval-metric", "max",  # deliberately NOT TVSum's frozen "avg"
        ]
        with mock.patch.object(cli, "evaluate_video", return_value=fake) as mocked:
            with redirect_stdout(io.StringIO()):
                rc = cli.main(argv)
        self.assertEqual(rc, 0)
        self.assertEqual(mocked.call_args.kwargs["eval_metric"], "max")

    def test_n_trials_and_proportion_overrides_are_passed_through(self):
        fake = _fake_result()
        argv = list(_BASE_SCORE_ARGV) + ["--n-trials", "50", "--proportion", "0.2"]
        with mock.patch.object(cli, "evaluate_video", return_value=fake) as mocked:
            with redirect_stdout(io.StringIO()):
                rc = cli.main(argv)
        self.assertEqual(rc, 0)
        self.assertEqual(mocked.call_args.kwargs["n_trials"], 50)
        self.assertEqual(mocked.call_args.kwargs["proportion"], 0.2)

    def test_seed_registry_lookup_path(self):
        root = _tmp_root()
        csv_path = root / "SEED_REGISTRY.csv"
        csv_path.write_text(
            "category,dataset,partition_family,split_index,seed\n"
            "algorithm1_trial,SumMe,DSNet,0,31270001\n"
        )
        fake = _fake_result()
        argv = [
            "score",
            "--h5", "/fake/dataset.h5",
            "--prediction", "/fake/video_22_pred.npz",
            "--method-schema", "DSNet",
            "--video-id", "video_22",
            "--dataset", "SumMe",
            "--partition-family", "DSNet",
            "--split-index", "0",
            "--seed-registry", str(csv_path),
        ]
        with mock.patch.object(cli, "evaluate_video", return_value=fake) as mocked:
            with redirect_stdout(io.StringIO()):
                rc = cli.main(argv)
        self.assertEqual(rc, 0)
        self.assertEqual(mocked.call_args.kwargs["random_baseline_seed"], 31270001)

    def test_seed_registry_lookup_failure_is_a_hard_error(self):
        root = _tmp_root()
        csv_path = root / "SEED_REGISTRY.csv"
        # No matching row for (SumMe, DSNet, 0) - must fail, not guess.
        csv_path.write_text("category,dataset,partition_family,split_index,seed\n")
        argv = [
            "score",
            "--h5", "/fake/dataset.h5",
            "--prediction", "/fake/video_22_pred.npz",
            "--method-schema", "DSNet",
            "--video-id", "video_22",
            "--dataset", "SumMe",
            "--partition-family", "DSNet",
            "--split-index", "0",
            "--seed-registry", str(csv_path),
        ]
        with mock.patch.object(cli, "evaluate_video") as mocked:
            with redirect_stderr(io.StringIO()) as err:
                rc = cli.main(argv)
        self.assertEqual(rc, 1)
        mocked.assert_not_called()
        self.assertIn("Seed registry lookup failed", err.getvalue())

    def test_unresolvable_dataset_without_eval_metric_override_is_a_hard_error(self):
        argv = [
            "score",
            "--h5", "/fake/dataset.h5",
            "--prediction", "/fake/pred.npz",
            "--method-schema", "DSNet",
            "--video-id", "video_1",
            "--dataset", "NotARealDataset",
            "--partition-family", "DSNet",
            "--split-index", "0",
            "--algorithm1-seed", "1",
        ]
        with mock.patch.object(cli, "evaluate_video") as mocked:
            with redirect_stderr(io.StringIO()) as err:
                rc = cli.main(argv)
        self.assertEqual(rc, 1)
        mocked.assert_not_called()
        self.assertIn("Could not determine eval_metric", err.getvalue())
        self.assertIn("--eval-metric", err.getvalue())

    def test_output_flag_writes_json_file(self):
        root = _tmp_root()
        out_path = root / "result.json"
        fake = _fake_result()
        argv = list(_BASE_SCORE_ARGV) + ["--output", str(out_path)]
        with mock.patch.object(cli, "evaluate_video", return_value=fake):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                rc = cli.main(argv)
        self.assertEqual(rc, 0)
        self.assertTrue(out_path.exists())
        parsed = json.loads(out_path.read_text())
        self.assertEqual(parsed["video_id"], "video_22")
        self.assertEqual(parsed["S"], fake.S)

    def test_zero_denominator_por_poh_displayed_with_error_text_not_a_crash(self):
        fake = _fake_result(PoR=None, PoH=None,
                             PoR_error="F (random-baseline denominator) is zero: PoR is undefined (division by zero).",
                             PoH_error="H (human-baseline denominator) is zero: PoH is undefined (division by zero).")
        with mock.patch.object(cli, "evaluate_video", return_value=fake):
            out = io.StringIO()
            with redirect_stdout(out):
                rc = cli.main(list(_BASE_SCORE_ARGV))
        self.assertEqual(rc, 0)
        text = out.getvalue()
        self.assertIn("PoR=None (F (random-baseline denominator)", text)
        self.assertIn("PoH=None (H (human-baseline denominator)", text)


class TestScoreArgumentValidation(unittest.TestCase):
    """Missing/invalid inputs and unsupported schema are rejected by
    argparse itself, before evaluate_video() is ever called."""

    def test_missing_required_flag_is_rejected(self):
        argv = [a for a in _BASE_SCORE_ARGV if a != "--dataset" and a != "SumMe"]
        # Drop --dataset/SumMe pair entirely.
        argv = [
            "score",
            "--h5", "/fake/dataset.h5",
            "--prediction", "/fake/pred.npz",
            "--method-schema", "DSNet",
            "--video-id", "video_22",
            "--partition-family", "DSNet",
            "--split-index", "0",
            "--algorithm1-seed", "1",
        ]
        with mock.patch.object(cli, "evaluate_video") as mocked:
            with redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    cli.main(argv)
        self.assertEqual(ctx.exception.code, 2)
        mocked.assert_not_called()

    def test_unsupported_method_schema_is_rejected_by_argparse(self):
        argv = [
            "score",
            "--h5", "/fake/dataset.h5",
            "--prediction", "/fake/pred.npz",
            "--method-schema", "NotAMethod",
            "--video-id", "video_1",
            "--dataset", "SumMe",
            "--partition-family", "DSNet",
            "--split-index", "0",
            "--algorithm1-seed", "1",
        ]
        with mock.patch.object(cli, "evaluate_video") as mocked:
            with redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    cli.main(argv)
        self.assertEqual(ctx.exception.code, 2)
        mocked.assert_not_called()

    def test_both_seed_flags_together_is_rejected_as_mutually_exclusive(self):
        argv = list(_BASE_SCORE_ARGV) + ["--seed-registry", "/fake/registry.csv"]
        with mock.patch.object(cli, "evaluate_video") as mocked:
            with redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    cli.main(argv)
        self.assertEqual(ctx.exception.code, 2)
        mocked.assert_not_called()

    def test_neither_seed_flag_is_rejected_as_required_group(self):
        argv = [a for a in _BASE_SCORE_ARGV if a not in ("--algorithm1-seed", "31270001")]
        with mock.patch.object(cli, "evaluate_video") as mocked:
            with redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    cli.main(argv)
        self.assertEqual(ctx.exception.code, 2)
        mocked.assert_not_called()

    def test_invalid_eval_metric_choice_is_rejected_by_argparse(self):
        argv = list(_BASE_SCORE_ARGV) + ["--eval-metric", "bogus"]
        with mock.patch.object(cli, "evaluate_video") as mocked:
            with redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    cli.main(argv)
        self.assertEqual(ctx.exception.code, 2)
        mocked.assert_not_called()


class TestScoreEngineExceptions(unittest.TestCase):
    """Every exception evaluate_video() can actually raise is caught
    and reported as a clean CLI error (exit code 1), not an
    uncaught traceback."""

    def _run_with_exception(self, exc):
        with mock.patch.object(cli, "evaluate_video", side_effect=exc):
            err = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(err):
                rc = cli.main(list(_BASE_SCORE_ARGV))
        return rc, err.getvalue()

    def test_prediction_format_error(self):
        rc, err = self._run_with_exception(PredictionFormatError("bad prediction shape"))
        self.assertEqual(rc, 1)
        self.assertIn("PredictionFormatError", err)
        self.assertIn("bad prediction shape", err)

    def test_reference_data_error(self):
        rc, err = self._run_with_exception(ReferenceDataError("corrupt reference data"))
        self.assertEqual(rc, 1)
        self.assertIn("ReferenceDataError", err)

    def test_random_baseline_error(self):
        rc, err = self._run_with_exception(RandomBaselineError("bad trial count"))
        self.assertEqual(rc, 1)
        self.assertIn("RandomBaselineError", err)

    def test_human_reference_error(self):
        rc, err = self._run_with_exception(HumanReferenceError("bad human summary"))
        self.assertEqual(rc, 1)
        self.assertIn("HumanReferenceError", err)

    def test_metric_input_error(self):
        rc, err = self._run_with_exception(MetricInputError("S out of [0,1] range"))
        self.assertEqual(rc, 1)
        self.assertIn("MetricInputError", err)


class TestExistingCommandsStillDispatch(unittest.TestCase):
    """Preservation check: adding `score` must not disturb the 4
    pre-existing subcommands' own argparse wiring. Each _cmd_* function
    is mocked so this never depends on real dataset directories, a
    registry store, or real prediction files - it only confirms
    main() still parses each command's required flags and dispatches
    to the right handler."""

    def test_register_dataset_still_dispatches(self):
        with mock.patch.object(cli, "_cmd_register_dataset", return_value=0) as mocked:
            rc = cli.main(["register-dataset", "--name", "X", "--version", "1", "--root", "/fake"])
        self.assertEqual(rc, 0)
        mocked.assert_called_once()

    def test_validate_dataset_still_dispatches(self):
        with mock.patch.object(cli, "_cmd_validate_dataset", return_value=0) as mocked:
            rc = cli.main([
                "validate-dataset", "--name", "X", "--version", "1",
                "--root", "/fake", "--manifest-in", "/fake/manifest.json",
            ])
        self.assertEqual(rc, 0)
        mocked.assert_called_once()

    def test_audit_still_dispatches(self):
        with mock.patch.object(cli, "_cmd_audit", return_value=0) as mocked:
            rc = cli.main(["audit", "--run-id", "run-1"])
        self.assertEqual(rc, 0)
        mocked.assert_called_once()

    def test_import_still_dispatches(self):
        with mock.patch.object(cli, "_cmd_import", return_value=0) as mocked:
            rc = cli.main([
                "import", "--h5", "/fake/d.h5", "--prediction", "/fake/p.npz",
                "--method-schema", "DSNet", "--video-id", "video_1",
            ])
        self.assertEqual(rc, 0)
        mocked.assert_called_once()

    def test_score_still_dispatches(self):
        with mock.patch.object(cli, "_cmd_score", return_value=0) as mocked:
            rc = cli.main(list(_BASE_SCORE_ARGV))
        self.assertEqual(rc, 0)
        mocked.assert_called_once()


if __name__ == "__main__":
    unittest.main()
