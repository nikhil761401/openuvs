"""Stage 9 shared helpers. Imports the frozen Stage 8B / 8D code read-only.
Nothing here writes outside outputs/stage9_casum_protocol_sensitivity/."""
import sys
sys.dont_write_bytecode = True   # never create .pyc files in frozen stage8 folders
import csv, hashlib, json, platform, time
from pathlib import Path
import numpy as np

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent                       # .../outputs/stage9_casum_protocol_sensitivity
OUTPUTS = ROOT.parent
BASE = OUTPUTS.parent
EXP1 = OUTPUTS / "stage8d_experiment1"
STAGE8B = OUTPUTS / "stage8b_por_poh"
SEEDREG = OUTPUTS / "stage8b1_statistical_amendment" / "SEED_REGISTRY.csv"
H5DIR = BASE / "5 Dataset" / "Datasets in h5 - SumMe, TVSum"
SPLITDIR = BASE / "4 Repo" / "XAI-SUM-main" / "data" / "splits"
GATE_FILE = ROOT / "00_protocol" / "control_reproduction" / "CONTROL_GATE_RESULT.json"
PARTITION = "XAI-SUM_CA-SUM"
DATASETS = ["SumMe", "TVSum"]
SPLITS = [0, 1, 2, 3, 4]

sys.path.insert(0, str(STAGE8B))
sys.path.insert(0, str(EXP1 / "scripts"))
from random_baseline import knapsack_select, f1_score_binary      # noqa: E402  (Stage 8B, frozen)
from por_poh import por, poh                                        # noqa: E402
import real_data_scoring as rds                                     # noqa: E402  (Stage 8D, frozen)
from seed_registry import SeedRegistry                              # noqa: E402


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def h5_path(ds):
    return H5DIR / f"eccv16_dataset_{ds.lower()}_google_pool5.h5"


def split_file(ds):
    return SPLITDIR / f"{ds.lower()}_splits.json"


def pred_dir(ds, k):
    return EXP1 / "predictions" / "CA_SUM" / ds / f"split{k}"


def eval_metric(ds):
    return "avg" if ds == "TVSum" else "max"      # frozen convention (score_experiment1.py)


def test_keys(ds, k):
    with open(split_file(ds)) as f:
        return json.load(f)[k]["test_keys"]


def registry():
    return SeedRegistry(str(SEEDREG))


def seed_for(reg, ds, k):
    return reg.get_algorithm1_seed(ds, PARTITION, k)


def env_record():
    import h5py
    return {"python": sys.version.split()[0], "numpy": np.__version__, "h5py": h5py.__version__,
            "platform": platform.platform(), "machine": platform.machine(),
            "executable": sys.executable, "argv": sys.argv,
            "time_local": time.strftime("%Y-%m-%d %H:%M:%S %z")}


def prepare_outdir(path):
    path = Path(path).resolve()
    if ROOT not in path.parents:
        raise RuntimeError(f"refusing to write outside {ROOT}: {path}")
    if path.exists() and any(path.iterdir()):
        raise RuntimeError(f"refusing to overwrite non-empty output directory: {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_csv(path, rows, fields):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def require_gate():
    if not GATE_FILE.is_file():
        raise RuntimeError("Gate 2 not passed: run verify_controls.py first (no CONTROL_GATE_RESULT.json).")
    g = json.load(open(GATE_FILE))
    if not g.get("passed"):
        raise RuntimeError("Gate 2 FAILED: control reproduction did not pass. Stop and investigate.")
    return g


def safe_por_poh(S, F, H):
    out = {}
    for name, fn, d in (("PoR", por, F), ("PoH", poh, H)):
        try:
            out[name] = float(fn(S, d))
        except Exception as e:                      # reported, never hidden
            out[name] = None
            out[name + "_error"] = f"{type(e).__name__}: {e}"
    return out


def load_video(hdf, vid):
    g = hdf[vid]
    return {"cps": np.asarray(g["change_points"][...], dtype=np.int64),
            "n_frames": int(np.asarray(g["n_frames"][...])),
            "nfps": np.asarray(g["n_frame_per_seg"][...], dtype=np.int64),
            "picks": np.asarray(g["picks"][...], dtype=np.int64),
            "user_summary": np.asarray(g["user_summary"][...], dtype=np.bool_)}


def intervals_from_mask(mask):
    m = np.asarray(mask, dtype=np.int8)
    d = np.diff(np.concatenate([[0], m, [0]]))
    return [[int(a), int(b) - 1] for a, b in zip(np.where(d == 1)[0], np.where(d == -1)[0])]


def evaluate_split(ds, k, proportion=0.15, n_trials=100, cps_override=None, keep_trials=False):
    """Frozen Stage 8D scoring of CA-SUM for one (dataset, split) at a given budget.
    Returns (per_video_rows, split_row, summaries, trials_by_video)."""
    import h5py
    reg = registry()
    seed = seed_for(reg, ds, k)
    metric = eval_metric(ds)
    rows, summaries, trials = [], {}, {}
    hdf = h5py.File(str(h5_path(ds)), "r")
    try:
        for vid in test_keys(ds, k):
            v = load_video(hdf, vid)
            cps, nfps = v["cps"], v["nfps"]
            if cps_override is not None:
                cps, nfps = cps_override(vid, v)
            pred = np.load(pred_dir(ds, k) / f"{vid}_importance_scores.npy").astype(np.float64)
            mask = rds.get_keyshot_summary_real(pred, cps, v["n_frames"], nfps, v["picks"],
                                                knapsack_select, proportion=proportion)
            S = rds.get_summ_f1score_real(mask, v["user_summary"], f1_score_binary, metric)
            H = rds.compute_human_upper_bound_f1(v["user_summary"], metric, f1_score_binary)
            tf, F = rds.run_algorithm1_real(cps, v["n_frames"], nfps, v["user_summary"], metric, seed,
                                            knapsack_select, f1_score_binary, n_trials=n_trials,
                                            proportion=proportion)
            capacity = int(v["n_frames"] * proportion)
            nsel = int(mask.sum())
            row = {"dataset": ds, "split_index": k, "video_id": vid, "budget": proportion,
                   "S": S, "F": F, "H": H, "n_frames": v["n_frames"], "n_segments": int(len(cps)),
                   "capacity_frames": capacity, "n_selected_frames": nsel,
                   "min_segment_frames": int(np.min(nfps)),
                   "empty_summary": nsel == 0, "infeasible_no_segment_fits": bool(capacity < int(np.min(nfps))),
                   "n_trials": n_trials, "seed": seed}
            row.update(safe_por_poh(S, F, H))
            rows.append(row)
            summaries[vid] = {"n_frames": v["n_frames"], "intervals": intervals_from_mask(mask)}
            if keep_trials:
                trials[vid] = np.asarray(tf, dtype=np.float64)
    finally:
        hdf.close()
    S_ = float(np.mean([r["S"] for r in rows])); F_ = float(np.mean([r["F"] for r in rows]))
    H_ = float(np.mean([r["H"] for r in rows]))
    split_row = {"dataset": ds, "split_index": k, "budget": proportion, "n_videos": len(rows),
                 "S": S_, "F": F_, "H": H_, "n_trials": n_trials, "seed": seed,
                 "n_empty_summaries": sum(r["empty_summary"] for r in rows)}
    split_row.update(safe_por_poh(S_, F_, H_))
    return rows, split_row, summaries, trials

PER_VIDEO_FIELDS = ["dataset", "split_index", "video_id", "budget", "S", "F", "H", "PoR", "PoH",
                    "PoR_error", "PoH_error", "n_frames", "n_segments", "capacity_frames",
                    "n_selected_frames", "min_segment_frames", "empty_summary",
                    "infeasible_no_segment_fits", "n_trials", "seed"]
PER_SPLIT_FIELDS = ["dataset", "split_index", "budget", "n_videos", "S", "F", "H", "PoR", "PoH",
                    "PoR_error", "PoH_error", "n_trials", "seed", "n_empty_summaries"]
