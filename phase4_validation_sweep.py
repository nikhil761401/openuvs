import csv, json, os, subprocess, sys, glob

ROOT = os.path.expanduser("~/mnt/aUVS FINAL/1a Final Review Paper V9.7")
STAGE8D = os.path.join(ROOT, "outputs", "stage8d_experiment1")
DATA_DIR = os.path.join(ROOT, "5 Dataset", "Datasets in h5 - SumMe, TVSum")
PRED_DIR = os.path.join(STAGE8D, "predictions")

H5_FOR_DATASET = {
    "SumMe": os.path.join(DATA_DIR, "eccv16_dataset_summe_google_pool5.h5"),
    "TVSum": os.path.join(DATA_DIR, "eccv16_dataset_tvsum_google_pool5.h5"),
}

METHOD_MAP = {
    "DSNet":  ("DSNet", "DSNet", "_raw_pred.npz"),
    "CA-SUM": ("CA_SUM", "CA-SUM", "_importance_scores.npy"),
    "VASNet": ("VASNet_XAI_SUM", "VASNet-XAI-SUM", "_importance_scores.npy"),
}

oracle_rows = list(csv.DictReader(open(os.path.join(STAGE8D, "PER_SPLIT_METRICS.csv"))))

per_video_results = []
combo_summaries = []
errors = []

for row in oracle_rows:
    method = row["method"]
    dataset = row["dataset"]
    split_index = row["split_index"]
    partition_family = row["partition_family"]
    eval_metric = row["eval_metric"]
    algorithm1_seed = row["algorithm1_seed"]
    n_trials = row["n_trials"]
    folder, schema, suffix = METHOD_MAP[method]
    split_dir = os.path.join(PRED_DIR, folder, dataset, f"split{split_index}")
    pred_files = sorted(glob.glob(os.path.join(split_dir, f"*{suffix}")))
    h5_path = H5_FOR_DATASET[dataset]

    combo_S, combo_F, combo_H = [], [], []
    for pf in pred_files:
        fname = os.path.basename(pf)
        video_id = fname[:-len(suffix)]
        out_json = "/tmp/_phase4_out.json"
        cmd = [
            os.path.expanduser("~/.local/bin/openuvs"), "score",
            "--h5", h5_path,
            "--prediction", pf,
            "--method-schema", schema,
            "--video-id", video_id,
            "--dataset", dataset,
            "--partition-family", partition_family,
            "--split-index", split_index,
            "--eval-metric", eval_metric,
            "--algorithm1-seed", algorithm1_seed,
            "--n-trials", n_trials,
            "--output", out_json,
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if proc.returncode != 0:
                errors.append({"method": method, "dataset": dataset, "split": split_index,
                                "video_id": video_id, "stderr": proc.stderr.strip()[:500]})
                continue
            with open(out_json) as fh:
                result = json.load(fh)
            S = result.get("S"); F = result.get("F"); H = result.get("H")
            combo_S.append(S); combo_F.append(F); combo_H.append(H)
            per_video_results.append({
                "method": method, "dataset": dataset, "split_index": split_index,
                "video_id": video_id, "S": S, "F": F, "H": H,
            })
        except Exception as e:
            errors.append({"method": method, "dataset": dataset, "split": split_index,
                            "video_id": video_id, "stderr": str(e)[:500]})

    n = len(combo_S)
    mean_S = sum(combo_S)/n if n else None
    mean_F = sum(combo_F)/n if n else None
    mean_H = sum(combo_H)/n if n else None
    oracle_S = float(row["S"]); oracle_F = float(row["F"]); oracle_H = float(row["H"])
    combo_summaries.append({
        "method": method, "dataset": dataset, "split_index": split_index,
        "n_videos_expected": row["n_videos"], "n_videos_scored": n,
        "mean_S": mean_S, "oracle_S": oracle_S, "diff_S": (mean_S - oracle_S) if mean_S is not None else None,
        "mean_F": mean_F, "oracle_F": oracle_F, "diff_F": (mean_F - oracle_F) if mean_F is not None else None,
        "mean_H": mean_H, "oracle_H": oracle_H, "diff_H": (mean_H - oracle_H) if mean_H is not None else None,
    })

with open("/tmp/phase4_per_video.json", "w") as f:
    json.dump(per_video_results, f, indent=2)
with open("/tmp/phase4_combo_summary.json", "w") as f:
    json.dump(combo_summaries, f, indent=2)
with open("/tmp/phase4_errors.json", "w") as f:
    json.dump(errors, f, indent=2)

print(f"Total videos scored: {len(per_video_results)}")
print(f"Total combos: {len(combo_summaries)}")
print(f"Total errors: {len(errors)}")
max_abs_diff_S = max((abs(c["diff_S"]) for c in combo_summaries if c["diff_S"] is not None), default=None)
max_abs_diff_F = max((abs(c["diff_F"]) for c in combo_summaries if c["diff_F"] is not None), default=None)
max_abs_diff_H = max((abs(c["diff_H"]) for c in combo_summaries if c["diff_H"] is not None), default=None)
print(f"Max abs diff S (mean vs oracle): {max_abs_diff_S}")
print(f"Max abs diff F (mean vs oracle): {max_abs_diff_F}")
print(f"Max abs diff H (mean vs oracle): {max_abs_diff_H}")
