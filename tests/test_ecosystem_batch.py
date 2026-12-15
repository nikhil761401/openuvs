"""End-to-end tests for submission, batch execution and the experiment record.

Uses small synthetic HDF5 files only. Requires h5py (skipped otherwise).
Key check: for the built-in DSNet adapter, the batch path reproduces
`evaluate_video()` exactly, so the ecosystem layer adds no new scoring logic.
"""
from __future__ import annotations

import dataclasses
import tempfile
import unittest
from pathlib import Path

import numpy as np

try:
    import h5py
    _HAVE_H5PY = True
except ImportError:  # pragma: no cover
    _HAVE_H5PY = False

from src.openuvs.adapters import Adapter, AdapterRegistry
from src.openuvs.batch import BatchError, run_batch
from src.openuvs.experiment_registry import ExperimentStore
from src.openuvs.model_registry import ModelRecord, ModelRegistry
from src.openuvs.protocol_registry import ProtocolProfile
from src.openuvs.submissions import SubmissionError, SubmissionStore, submit_predictions
from src.openuvs.video_evaluation import evaluate_video

N_FRAMES = 20
PICKS = list(range(0, N_FRAMES, 2))


def _setup():
    if not _HAVE_H5PY:
        raise unittest.SkipTest("h5py is not installed in this interpreter.")


def write_h5(path: Path, video_ids):
    user_summary = np.zeros((3, N_FRAMES), dtype=bool)
    user_summary[0, 0:6] = True
    user_summary[1, 2:8] = True
    user_summary[2, 0:4] = True
    with h5py.File(str(path), "w") as hdf:
        for vid in video_ids:
            g = hdf.create_group(vid)
            g.create_dataset("n_frames", data=np.asarray(N_FRAMES))
            g.create_dataset("change_points", data=np.asarray([[0, 9], [10, 19]], dtype=np.int64))
            g.create_dataset("n_frame_per_seg", data=np.asarray([10, 10], dtype=np.int64))
            g.create_dataset("picks", data=np.asarray(PICKS, dtype=np.int64))
            g.create_dataset("user_summary", data=user_summary)


def scores_for(i: int) -> np.ndarray:
    rng = np.random.default_rng(100 + i)
    return rng.random(len(PICKS))


class Fixture:
    def __init__(self, video_ids=("video_1", "video_2")):
        self.root = Path(tempfile.mkdtemp(prefix="openuvs_eco_batch_"))
        self.h5 = self.root / "ds.h5"
        write_h5(self.h5, video_ids)
        self.video_ids = list(video_ids)
        self.files = {}
        for i, vid in enumerate(video_ids):
            p = self.root / f"{vid}_raw_pred.npz"
            np.savez(p, derived_frame_importance_scores=scores_for(i))
            self.files[vid] = p
        self.adapters = AdapterRegistry()
        self.models = ModelRegistry()
        self.models.register(ModelRecord(model_id="m1", version="1", display_name="M", adapter_name="DSNet",
                                         supervision="unsupervised", feature_backbone="GoogLeNet-pool5",
                                         training_conditions="t"), self.adapters)
        self.protocol = ProtocolProfile(
            protocol_id="p", version="1", dataset_name="SumMe", dataset_version="v", partition_family="DSNet",
            split_set_hash="s1", aggregation_convention="max", random_baseline_trials=20, random_baseline_seed=42)

    def submit(self, **over):
        kw = dict(models=self.models, adapters=self.adapters, model_id="m1", model_version="1",
                  dataset_name="SumMe", h5_path=self.h5, prediction_files=self.files)
        kw.update(over)
        return submit_predictions(**kw)


class TestSubmission(unittest.TestCase):
    def setUp(self):
        _setup()

    def test_valid_submission_is_only_structurally_valid(self):
        fx = Fixture()
        sub = fx.submit()
        self.assertEqual(sub.status, "structurally_valid")
        self.assertIn("not evidence", sub.note)
        self.assertEqual([f.video_id for f in sub.files], ["video_1", "video_2"])
        self.assertEqual(fx.submit().submission_id, sub.submission_id)

    def test_unregistered_model(self):
        fx = Fixture()
        with self.assertRaises(SubmissionError):
            fx.submit(model_id="ghost")

    def test_all_problems_reported_together(self):
        fx = Fixture()
        bad_name = fx.root / "wrong.npz"
        np.savez(bad_name, derived_frame_importance_scores=scores_for(0))
        short = fx.root / "video_2_raw_pred.npz"
        np.savez(short, derived_frame_importance_scores=np.ones(3))
        with self.assertRaises(SubmissionError) as ctx:
            fx.submit(prediction_files={"video_1": bad_name, "video_2": short})
        msg = str(ctx.exception)
        self.assertIn("video_1", msg)
        self.assertIn("video_2", msg)

    def test_unknown_video_in_reference(self):
        fx = Fixture()
        p = fx.root / "video_9_raw_pred.npz"
        np.savez(p, derived_frame_importance_scores=scores_for(0))
        with self.assertRaises(SubmissionError):
            fx.submit(prediction_files={"video_9": p})

    def test_store_roundtrip(self):
        fx = Fixture()
        store = SubmissionStore()
        store.add(fx.submit())
        d = fx.root / "s.json"
        store.save(d)
        again = SubmissionStore.load(d)
        self.assertEqual(again.all(), store.all())


class TestBatch(unittest.TestCase):
    def setUp(self):
        _setup()

    def test_matches_evaluate_video_exactly(self):
        fx = Fixture()
        rec = run_batch(models=fx.models, adapters=fx.adapters, submission=fx.submit(),
                        protocol=fx.protocol, h5_path=fx.h5)
        self.assertTrue(rec.verify())
        # No split manifest was given, so coverage cannot be verified and the record is never "complete".
        self.assertEqual(rec.completion_status, "coverage_unverified")
        self.assertFalse(rec.complete)
        for row in rec.rows:
            ref = evaluate_video(
                h5_path=fx.h5, prediction_path=fx.files[row["video_id"]], method_schema="DSNet",
                video_id=row["video_id"], dataset="SumMe", partition_family="DSNet", split_index=0,
                eval_metric="max", random_baseline_seed=42, n_trials=20, proportion=0.15)
            self.assertEqual((row["S"], row["F"], row["H"], row["PoR"], row["PoH"]),
                             (ref.S, ref.F, ref.H, ref.PoR, ref.PoH))

    def test_deterministic_identity(self):
        fx = Fixture()
        a = run_batch(models=fx.models, adapters=fx.adapters, submission=fx.submit(), protocol=fx.protocol, h5_path=fx.h5)
        b = run_batch(models=fx.models, adapters=fx.adapters, submission=fx.submit(), protocol=fx.protocol, h5_path=fx.h5)
        self.assertEqual((a.experiment_id, a.identity_sha256), (b.experiment_id, b.identity_sha256))

    def test_protocol_changes_identity(self):
        fx = Fixture()
        a = run_batch(models=fx.models, adapters=fx.adapters, submission=fx.submit(), protocol=fx.protocol, h5_path=fx.h5)
        avg = fx.protocol.with_aggregation("avg", "2")
        b = run_batch(models=fx.models, adapters=fx.adapters, submission=fx.submit(), protocol=avg, h5_path=fx.h5)
        self.assertNotEqual(a.experiment_id, b.experiment_id)

    def test_custom_adapter_gives_same_numbers(self):
        fx = Fixture()
        csv_files = {}
        for i, vid in enumerate(fx.video_ids):
            p = fx.root / f"{vid}.scores.csv"
            np.savetxt(p, scores_for(i), delimiter=",")
            csv_files[vid] = p
        fx.adapters.register(Adapter(
            name="csv_scores", version="1", description="one score per line",
            loader=lambda p: np.loadtxt(p, delimiter=","), filename_for=lambda v: f"{v}.scores.csv"))
        fx.models.register(ModelRecord(model_id="m2", version="1", display_name="Custom",
                                       adapter_name="csv_scores"), fx.adapters)
        sub = fx.submit(model_id="m2", prediction_files=csv_files)
        custom = run_batch(models=fx.models, adapters=fx.adapters, submission=sub, protocol=fx.protocol, h5_path=fx.h5)
        builtin = run_batch(models=fx.models, adapters=fx.adapters, submission=fx.submit(), protocol=fx.protocol, h5_path=fx.h5)
        keys = ("S", "F", "H", "PoR", "PoH")
        self.assertEqual([[r[k] for k in keys] for r in custom.rows], [[r[k] for k in keys] for r in builtin.rows])

    def test_changed_prediction_file_is_recorded_as_failure(self):
        fx = Fixture()
        sub = fx.submit()
        np.savez(fx.files["video_2"], derived_frame_importance_scores=np.ones(len(PICKS)))
        rec = run_batch(models=fx.models, adapters=fx.adapters, submission=sub, protocol=fx.protocol, h5_path=fx.h5)
        self.assertFalse(rec.complete)
        self.assertEqual((rec.n_videos_ok, rec.n_videos_failed), (1, 1))
        failed = [r for r in rec.rows if r["error"]][0]
        self.assertEqual(failed["video_id"], "video_2")
        self.assertIn("SHA-256 mismatch", failed["error"])

    def test_reference_mismatch_refused(self):
        fx = Fixture()
        sub = fx.submit()
        write_h5(fx.h5, ["video_1", "video_2", "video_3"])
        with self.assertRaises(BatchError):
            run_batch(models=fx.models, adapters=fx.adapters, submission=sub, protocol=fx.protocol, h5_path=fx.h5)

    def test_dataset_mismatch_and_unsupported_protocol_refused(self):
        fx = Fixture()
        sub = fx.submit()
        with self.assertRaises(BatchError):
            run_batch(models=fx.models, adapters=fx.adapters, submission=sub,
                      protocol=dataclasses.replace(fx.protocol, dataset_name="TVSum"), h5_path=fx.h5)
        for change in (dict(segmentation="other"), dict(random_baseline_algorithm="other"),
                       dict(random_baseline_budget_rule="20pct-knapsack"), dict(metric_set=("S", "Z"))):
            with self.assertRaises(BatchError, msg=change):
                run_batch(models=fx.models, adapters=fx.adapters, submission=sub,
                          protocol=dataclasses.replace(fx.protocol, **change), h5_path=fx.h5)

    def test_record_persists_and_verifies(self):
        fx = Fixture()
        rec = run_batch(models=fx.models, adapters=fx.adapters, submission=fx.submit(), protocol=fx.protocol, h5_path=fx.h5)
        store = ExperimentStore()
        store.add(rec)
        store.save(fx.root / "e.json")
        loaded = ExperimentStore.load(fx.root / "e.json")
        self.assertEqual(loaded.get(rec.experiment_id).record_sha256, rec.record_sha256)
        self.assertTrue(loaded.get(rec.experiment_id).verify())


class TestEcosystemCli(unittest.TestCase):
    def setUp(self):
        _setup()

    def _run(self, *argv):
        import contextlib, io
        from src.openuvs.cli import main
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_full_workflow_through_cli(self):
        fx = Fixture()
        ws = str(fx.root / "ws")
        c, o, e = self._run("model-register", "--workspace", ws, "--id", "m1", "--version", "1",
                            "--name", "M", "--adapter", "DSNet", "--supervision", "unsupervised",
                            "--backbone", "GoogLeNet-pool5", "--training", "t")
        self.assertEqual(c, 0, e)
        c, o, e = self._run("model-register", "--workspace", ws, "--id", "m1", "--version", "1",
                            "--name", "M", "--adapter", "DSNet", "--supervision", "supervised")
        self.assertEqual(c, 1)
        self.assertIn("already registered", e)
        for agg, ver in (("max", "1"), ("avg", "2")):
            c, o, e = self._run("protocol-register", "--workspace", ws, "--id", "p", "--version", ver,
                                "--dataset", "SumMe", "--dataset-version", "v", "--partition-family", "DSNet",
                                "--split-set-hash", "s1", "--aggregation", agg, "--seed", "42", "--trials", "20")
            self.assertEqual(c, 0, e)
        c, o, e = self._run("submit", "--workspace", ws, "--model-id", "m1", "--model-version", "1",
                            "--dataset", "SumMe", "--h5", str(fx.h5), "--predictions-dir", str(fx.root))
        self.assertEqual(c, 0, e)
        self.assertIn("structural check only", o)
        sub_id = o.split("Submission ")[1].split(":")[0]
        ids = []
        for ver in ("1", "2"):
            c, o, e = self._run("batch-run", "--workspace", ws, "--submission-id", sub_id, "--protocol-id", "p",
                                "--protocol-version", ver, "--h5", str(fx.h5))
            self.assertEqual(c, 0, e)
            ids.append(o.split("Experiment ")[1].split(":")[0])
        c, o, e = self._run("experiments", "--workspace", ws)
        self.assertEqual(c, 0)
        self.assertEqual(o.count("verified=True"), 2)
        c, o, e = self._run("compare", "--workspace", ws, "--experiment", ids[0], "--experiment", ids[1])
        self.assertEqual(c, 0, e)
        self.assertIn("partially_comparable", o)
        self.assertIn("No ranking is produced", o)
        c, o, e = self._run("compare", "--workspace", ws, "--experiment", ids[0])
        self.assertEqual(c, 1)

    def test_adapters_command(self):
        c, o, e = self._run("adapters")
        self.assertEqual(c, 0)
        self.assertIn("DSNet", o)


if __name__ == "__main__":
    unittest.main()
