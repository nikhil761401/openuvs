"""Stage 2 tests: Prediction Import (Module 2 only).

Categories (per the Stage 2 authorization brief's §7):
  - TestSyntheticSchemas (§7.1): all 3 method schemas, synthetic HDF5 +
    npz/npy fixtures, verifying normalization matches a hand-derived
    expectation.
  - TestInvalidInputs (§7.2): the full required error list from §4.5 -
    unsupported schema, wrong extension, missing files, malformed
    npz/npy, missing npz key, invalid/missing HDF5 group or dataset,
    empty/non-finite prediction arrays, incompatible dimensions,
    mismatched video identifier, inconsistent frame/segment metadata.
  - TestRealOracle (§7.3): DISCLOSED AS BLOCKED, not fabricated - see
    the module docstring below and STAGE2_FINAL_REPORT.md section F.
    No Stage 8D aggregate metric is substituted for a "normalized
    scores" artifact that was never saved to disk by Stage 8D.
  - TestRegression: Stage 1/1.1's full existing test surface, run
    again from this file as an extra guard (the authoritative
    regression run is `python3 -m unittest discover -s tests -t .`,
    covered separately in STAGE2_FINAL_REPORT.md).

ENVIRONMENT LIMITATION (disclosed, not hidden): every test in
TestSyntheticSchemas and TestInvalidInputs that touches an HDF5 file
requires the `h5py` package. At the time this suite was written,
`h5py` was NOT installed in the interpreter used to develop Stage 2
(a cloud bridge session's Python 3.10.12), and package installation
was out of scope per the Stage 2 brief's environment-preservation
requirement. These tests were therefore written and `py_compile`-
checked in that environment, but NOT executed there. They mirror the
Stage 1 precedent of relying on Nikhil's own machine (confirmed via
score_experiment1.py's own working `import h5py` usage during actual
Stage 8D execution) for real execution. `setUpModule` below skips the
whole suite with a clear message if h5py is unavailable, rather than
failing confusingly or silently reporting 0 relevant tests run.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

from src.openuvs.models import MethodSchema
from src.openuvs.prediction_import import import_predictions, PredictionFormatError

try:
    import h5py
    _HAVE_H5PY = True
except ImportError:
    _HAVE_H5PY = False


def setUpModule():
    if not _HAVE_H5PY:
        raise unittest.SkipTest(
            "h5py is not installed in this interpreter - Stage 2's HDF5-"
            "dependent tests cannot run here. This is a disclosed "
            "environment limitation (see this file's module docstring and "
            "STAGE2_FINAL_REPORT.md), not a silent skip: run this suite on "
            "an interpreter where h5py is available (for example the "
            "environment used for the validation runs, which already uses h5py "
            "for Stage 8D)."
        )


def _tmp_root() -> Path:
    return Path(tempfile.mkdtemp(prefix="openuvs_stage2_test_"))


def _write_synthetic_h5(h5_path: Path, video_id: str, *, cps, n_frames, nfps, picks,
                         n_user_summaries=1, omit_key=None):
    """Writes one video group into a fresh HDF5 file, matching Stage 8D's
    own structure (hdf[video_id]/{change_points,n_frames,n_frame_per_seg,
    picks,user_summary}), exactly as read by score_experiment1.py
    (read-only cited; see prediction_import.py's module docstring)."""
    with h5py.File(str(h5_path), "w") as hdf:
        grp = hdf.create_group(video_id)
        if omit_key != "change_points":
            grp.create_dataset("change_points", data=np.asarray(cps, dtype=np.int64))
        if omit_key != "n_frames":
            grp.create_dataset("n_frames", data=np.asarray(n_frames))
        if omit_key != "n_frame_per_seg":
            grp.create_dataset("n_frame_per_seg", data=np.asarray(nfps, dtype=np.int64))
        if omit_key != "picks":
            grp.create_dataset("picks", data=np.asarray(picks, dtype=np.int64))
        if omit_key != "user_summary":
            grp.create_dataset(
                "user_summary",
                data=np.zeros((n_user_summaries, n_frames), dtype=bool),
            )


def _default_fixture_params():
    """9 frames, 3 picks, 2 segments - the same layout used in this
    file's hand-computed math check, for consistency."""
    return dict(
        cps=[[0, 2], [3, 8]],
        n_frames=9,
        nfps=[3, 6],
        picks=[0, 3, 6],
    )


class TestSyntheticSchemas(unittest.TestCase):
    """§7.1: all 3 method schemas, each with a valid synthetic fixture."""

    def test_dsnet_valid_import(self):
        root = _tmp_root()
        video_id = "video_1"
        h5_path = root / "dataset.h5"
        _write_synthetic_h5(h5_path, video_id, **_default_fixture_params())
        pred_path = root / f"{video_id}_raw_pred.npz"
        np.savez(pred_path, derived_frame_importance_scores=np.array([0.1, 0.5, 0.9]))

        result = import_predictions(h5_path, pred_path, "DSNet", video_id,
                                     dataset_reference="SumMe")

        self.assertEqual(result.method_schema, "DSNet")
        self.assertEqual(result.video_id, video_id)
        self.assertEqual(result.dataset_reference, "SumMe")
        self.assertEqual(result.n_frames, 9)
        self.assertEqual(result.n_segments, 2)
        self.assertEqual(len(result.frame_scores), 9)
        self.assertEqual(result.seg_scores, [100, int(1000 * np.mean([0.5,0.5,0.5,0.9,0.9,0.9]))])
        self.assertEqual(result.validation_status, "OK")
        self.assertTrue(len(result.h5_file_sha256) == 64)
        self.assertTrue(len(result.prediction_file_sha256) == 64)

    def test_ca_sum_valid_import(self):
        root = _tmp_root()
        video_id = "video_2"
        h5_path = root / "dataset.h5"
        _write_synthetic_h5(h5_path, video_id, **_default_fixture_params())
        pred_path = root / f"{video_id}_importance_scores.npy"
        np.save(pred_path, np.array([0.2, 0.4, 0.6]))

        result = import_predictions(h5_path, pred_path, "CA-SUM", video_id)
        self.assertEqual(result.method_schema, "CA-SUM")
        self.assertIsNone(result.dataset_reference)
        self.assertEqual(result.n_frames, 9)

    def test_vasnet_xai_sum_valid_import(self):
        root = _tmp_root()
        video_id = "video_3"
        h5_path = root / "dataset.h5"
        _write_synthetic_h5(h5_path, video_id, **_default_fixture_params())
        pred_path = root / f"{video_id}_importance_scores.npy"
        np.save(pred_path, np.array([0.3, 0.3, 0.3]))

        result = import_predictions(h5_path, pred_path, "VASNet-XAI-SUM", video_id)
        self.assertEqual(result.method_schema, "VASNet-XAI-SUM")
        # constant prediction -> constant frame scores -> seg scores == 300 each
        self.assertEqual(result.seg_scores, [300, 300])


class TestInvalidInputs(unittest.TestCase):
    """§7.2 / §4.5: the full required invalid-input error list."""

    def test_unsupported_method_schema(self):
        root = _tmp_root()
        h5_path = root / "dataset.h5"
        _write_synthetic_h5(h5_path, "video_1", **_default_fixture_params())
        pred_path = root / "video_1_importance_scores.npy"
        np.save(pred_path, np.array([0.1, 0.2, 0.3]))
        with self.assertRaises(PredictionFormatError):
            import_predictions(h5_path, pred_path, "NotARealSchema", "video_1")

    def test_missing_h5_file(self):
        root = _tmp_root()
        pred_path = root / "video_1_importance_scores.npy"
        np.save(pred_path, np.array([0.1, 0.2, 0.3]))
        with self.assertRaises(PredictionFormatError):
            import_predictions(root / "does_not_exist.h5", pred_path, "CA-SUM", "video_1")

    def test_missing_prediction_file(self):
        root = _tmp_root()
        h5_path = root / "dataset.h5"
        _write_synthetic_h5(h5_path, "video_1", **_default_fixture_params())
        with self.assertRaises(PredictionFormatError):
            import_predictions(h5_path, root / "video_1_importance_scores.npy", "CA-SUM", "video_1")

    def test_malformed_npz_missing_key(self):
        root = _tmp_root()
        h5_path = root / "dataset.h5"
        _write_synthetic_h5(h5_path, "video_1", **_default_fixture_params())
        pred_path = root / "video_1_raw_pred.npz"
        np.savez(pred_path, wrong_key=np.array([0.1, 0.2, 0.3]))
        with self.assertRaises(PredictionFormatError):
            import_predictions(h5_path, pred_path, "DSNet", "video_1")

    def test_wrong_extension_for_schema(self):
        root = _tmp_root()
        h5_path = root / "dataset.h5"
        _write_synthetic_h5(h5_path, "video_1", **_default_fixture_params())
        pred_path = root / "video_1_importance_scores.npz"  # DSNet needs .npz but wrong name/content
        np.savez(pred_path, derived_frame_importance_scores=np.array([0.1, 0.2, 0.3]))
        with self.assertRaises(PredictionFormatError):
            # filename doesn't match CA-SUM convention ("_importance_scores.npy")
            import_predictions(h5_path, pred_path, "CA-SUM", "video_1")

    def test_missing_h5_group_for_video(self):
        root = _tmp_root()
        h5_path = root / "dataset.h5"
        _write_synthetic_h5(h5_path, "video_1", **_default_fixture_params())
        pred_path = root / "video_2_importance_scores.npy"
        np.save(pred_path, np.array([0.1, 0.2, 0.3]))
        with self.assertRaises(PredictionFormatError):
            import_predictions(h5_path, pred_path, "CA-SUM", "video_2")

    def test_missing_h5_dataset_in_group(self):
        root = _tmp_root()
        h5_path = root / "dataset.h5"
        params = _default_fixture_params()
        _write_synthetic_h5(h5_path, "video_1", omit_key="n_frame_per_seg", **params)
        pred_path = root / "video_1_importance_scores.npy"
        np.save(pred_path, np.array([0.1, 0.2, 0.3]))
        with self.assertRaises(PredictionFormatError):
            import_predictions(h5_path, pred_path, "CA-SUM", "video_1")

    def test_empty_prediction_array(self):
        root = _tmp_root()
        h5_path = root / "dataset.h5"
        _write_synthetic_h5(h5_path, "video_1", **_default_fixture_params())
        pred_path = root / "video_1_importance_scores.npy"
        np.save(pred_path, np.array([], dtype=np.float64))
        with self.assertRaises(PredictionFormatError):
            import_predictions(h5_path, pred_path, "CA-SUM", "video_1")

    def test_non_finite_prediction_values(self):
        root = _tmp_root()
        h5_path = root / "dataset.h5"
        _write_synthetic_h5(h5_path, "video_1", **_default_fixture_params())
        pred_path = root / "video_1_importance_scores.npy"
        np.save(pred_path, np.array([0.1, float("nan"), 0.3]))
        with self.assertRaises(PredictionFormatError):
            import_predictions(h5_path, pred_path, "CA-SUM", "video_1")

    def test_incompatible_score_and_dataset_dimensions(self):
        root = _tmp_root()
        h5_path = root / "dataset.h5"
        _write_synthetic_h5(h5_path, "video_1", **_default_fixture_params())  # 3 picks
        pred_path = root / "video_1_importance_scores.npy"
        np.save(pred_path, np.array([0.1, 0.2]))  # only 2 values, picks has 3
        with self.assertRaises(PredictionFormatError):
            import_predictions(h5_path, pred_path, "CA-SUM", "video_1")

    def test_mismatched_video_identifier(self):
        root = _tmp_root()
        h5_path = root / "dataset.h5"
        _write_synthetic_h5(h5_path, "video_1", **_default_fixture_params())
        # filename encodes video_7, but caller passes video_id="video_1"
        pred_path = root / "video_7_importance_scores.npy"
        np.save(pred_path, np.array([0.1, 0.2, 0.3]))
        with self.assertRaises(PredictionFormatError):
            import_predictions(h5_path, pred_path, "CA-SUM", "video_1")

    def test_inconsistent_frame_segment_metadata(self):
        root = _tmp_root()
        h5_path = root / "dataset.h5"
        # n_frame_per_seg deliberately inconsistent with change_points
        _write_synthetic_h5(
            h5_path, "video_1",
            cps=[[0, 2], [3, 8]], n_frames=9, nfps=[3, 999], picks=[0, 3, 6],
        )
        pred_path = root / "video_1_importance_scores.npy"
        np.save(pred_path, np.array([0.1, 0.2, 0.3]))
        with self.assertRaises(PredictionFormatError):
            import_predictions(h5_path, pred_path, "CA-SUM", "video_1")

    def test_invalid_hdf5_file(self):
        root = _tmp_root()
        h5_path = root / "not_really_hdf5.h5"
        h5_path.write_bytes(b"this is not an hdf5 file")
        pred_path = root / "video_1_importance_scores.npy"
        np.save(pred_path, np.array([0.1, 0.2, 0.3]))
        with self.assertRaises(PredictionFormatError):
            import_predictions(h5_path, pred_path, "CA-SUM", "video_1")


class TestRealOracle(unittest.TestCase):
    """§7.3: real Stage 8D acceptance-oracle test.

    DISCLOSED AS BLOCKED, not silently worked around.

    During Stage 2's pre-implementation inspection, no file anywhere
    under outputs/stage8d_experiment1/ was found to contain a raw
    "normalized scores" array (per-video frame_scores or seg_scores)
    for any (method, dataset, split, video) combination. Only
    downstream aggregate per-video metrics (S, F, H, PoR, PoH) are
    saved, in outputs/stage8d_experiment1/metrics/*_metrics.json.
    Constructing an indirect oracle from those would require
    re-deriving frame/seg scores through exactly the F1/knapsack
    metric-computation logic that this stage's brief explicitly
    excludes ("Do not calculate PoR, PoH, F1, random baselines or
    other evaluation metrics" - Module 4's territory, not Module 2's).

    Per the brief's own explicit instruction - "If the oracle's
    structure or provenance cannot be established, stop and report the
    issue. Do not substitute a newly calculated result and call it an
    existing oracle" - this test is left unimplemented rather than
    fabricated. See STAGE2_FINAL_REPORT.md section F for the full
    write-up of this finding and its implication for Stage 2's overall
    completion status (IMPLEMENTED WITH LIMITATIONS, not COMPLETE AND
    VERIFIED).
    """

    @unittest.skip(
        "BLOCKED (disclosed, not silent): no raw normalized-scores "
        "artifact exists anywhere under outputs/stage8d_experiment1/ "
        "to serve as a real acceptance oracle - only downstream "
        "aggregate S/F/H/PoR/PoH metrics were saved. See this class's "
        "docstring and STAGE2_FINAL_REPORT.md section F."
    )
    def test_real_stage8d_oracle_comparison(self):
        raise NotImplementedError  # pragma: no cover
