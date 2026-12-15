"""Stage 2B real-data equivalence check — READ ONLY. Prints only; writes
nothing, modifies nothing. Run from inside open_uvs_mvp/ with a Python
interpreter that has h5py installed (confirmed: your environment, h5py
3.11.0)."""
import sys, importlib.util
from pathlib import Path
import numpy as np
import h5py

sys.path.insert(0, ".")
from src.openuvs.prediction_import import import_predictions
from src.openuvs.models import MethodSchema

spec = importlib.util.spec_from_file_location(
    "orig_rds", "../../stage8d_experiment1/scripts/real_data_scoring.py")
orig_rds = importlib.util.module_from_spec(spec); spec.loader.exec_module(orig_rds)
spec2 = importlib.util.spec_from_file_location(
    "orig_se1", "../../stage8d_experiment1/scripts/score_experiment1.py")
orig_se1 = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(orig_se1)

H5 = "../../../5 Dataset/Datasets in h5 - SumMe, TVSum/eccv16_dataset_summe_google_pool5.h5"
pairs = [
    ("DSNet", MethodSchema.DSNET, "DSNet",
     "../../stage8d_experiment1/predictions/DSNet/SumMe/split4/video_3_raw_pred.npz", "video_3"),
    ("CA-SUM", MethodSchema.CA_SUM, "CA-SUM",
     "../../stage8d_experiment1/predictions/CA_SUM/SumMe/split0/video_16_importance_scores.npy", "video_16"),
    ("VASNet-XAI-SUM", MethodSchema.VASNET_XAI_SUM, "VASNet",
     "../../stage8d_experiment1/predictions/VASNet_XAI_SUM/SumMe/split0/video_16_importance_scores.npy", "video_16"),
]

all_pass = True
for name, schema, orig_method_arg, pred_path, video_id in pairs:
    print(f"=== {name} / video={video_id} ===")
    print(f"  h5 path: {H5}")
    print(f"  prediction path: {pred_path}")

    with h5py.File(H5, "r") as hdf:
        grp = hdf[video_id]
        cps = np.asarray(grp["change_points"][...], dtype=np.int64)
        n_frames = int(np.asarray(grp["n_frames"][...]))
        picks = np.asarray(grp["picks"][...], dtype=np.int64)

    pred_scores, _ = orig_se1.load_prediction(orig_method_arg, str(Path(pred_path).parent), video_id)
    fs_orig = orig_rds.upsample_scores(pred_scores, picks, n_frames)
    seg_orig = orig_rds.frame_scores_to_seg_scores(fs_orig, cps)

    result = import_predictions(H5, pred_path, schema.value, video_id)
    print(f"  h5_file_sha256 (from importer):         {result.h5_file_sha256}")
    print(f"  prediction_file_sha256 (from importer):  {result.prediction_file_sha256}")

    fs_new = np.array(result.frame_scores)
    seg_new = np.array(result.seg_scores)

    fs_exact = np.array_equal(fs_orig, fs_new)
    seg_exact = np.array_equal(seg_orig, seg_new)
    fs_maxabs = float(np.max(np.abs(fs_orig - fs_new))) if fs_orig.shape == fs_new.shape else None
    seg_maxabs = float(np.max(np.abs(seg_orig.astype(float) - seg_new.astype(float)))) if seg_orig.shape == seg_new.shape else None
    fs_maxrel = float(np.max(np.abs(fs_orig - fs_new) / np.maximum(np.abs(fs_orig), 1e-12))) if fs_orig.shape == fs_new.shape else None

    print(f"  frame_scores: orig shape={fs_orig.shape} dtype={fs_orig.dtype} | new shape={fs_new.shape} dtype={fs_new.dtype}")
    print(f"  frame_scores: exact_equal={fs_exact} max_abs_diff={fs_maxabs} max_rel_diff={fs_maxrel}")
    print(f"  seg_scores:   orig shape={seg_orig.shape} dtype={seg_orig.dtype} | new shape={seg_new.shape} dtype={seg_new.dtype}")
    print(f"  seg_scores:   exact_equal={seg_exact} max_abs_diff={seg_maxabs}")
    print()
    all_pass &= (fs_exact and seg_exact)

print("FINAL:", "PASS (all 3 methods)" if all_pass else "see per-method results above — not all exact")