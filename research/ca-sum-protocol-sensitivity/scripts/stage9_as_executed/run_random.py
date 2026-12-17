"""Gate 4: random-baseline trial-count sensitivity with the 10 registered seeds only.
Usage: run_random.py --trials 1000"""
import sys
sys.dont_write_bytecode = True
import argparse, json, time
from s9_common import *

ap = argparse.ArgumentParser(); ap.add_argument("--trials", type=int, required=True)
a = ap.parse_args()
if a.trials not in (100, 1000, 10000):
    raise SystemExit("trial count not in the approved set (100, 1000, 10000)")
gate = require_gate()
out = prepare_outdir(ROOT / "02_random_baseline" / f"trials_{a.trials}")
(out / "trials").mkdir()
t0 = time.perf_counter(); vrows, srows, prefix = [], [], []
for ds in DATASETS:
    for k in SPLITS:
        rows, srow, _, tr = evaluate_split(ds, k, proportion=0.15, n_trials=a.trials, keep_trials=True)
        ctrl = tr
        if a.trials != 100:
            _, _, _, ctrl = evaluate_split(ds, k, proportion=0.15, n_trials=100, keep_trials=True)
        for r in rows:
            t = tr[r["video_id"]]
            ok = bool(np.array_equal(t[:100], ctrl[r["video_id"]]))
            prefix.append({"dataset": ds, "split_index": k, "video_id": r["video_id"], "n_trials": a.trials, "first100_identical_to_control": ok})
            r.update({"F_sd_trials": float(np.std(t, ddof=1)), "F_min": float(t.min()), "F_max": float(t.max())})
        trial_split = np.mean(np.stack([tr[r["video_id"]] for r in rows]), axis=0)
        srow.update({"F_sd_trials": float(np.std(trial_split, ddof=1)), "F_min": float(trial_split.min()), "F_max": float(trial_split.max())})
        np.savez_compressed(out / "trials" / f"{ds}_split{k}.npz", **tr)
        vrows += rows; srows.append(srow)
write_csv(out / "per_video.csv", vrows, PER_VIDEO_FIELDS + ["F_sd_trials", "F_min", "F_max"])
write_csv(out / "per_split.csv", srows, PER_SPLIT_FIELDS + ["F_sd_trials", "F_min", "F_max"])
write_csv(out / "prefix_check.csv", prefix, ["dataset", "split_index", "video_id", "n_trials", "first100_identical_to_control"])
json.dump({"n_trials": a.trials, "control_gate": gate["passed"], "all_prefix_identical": all(p["first100_identical_to_control"] for p in prefix),
           "sd_definition": "sample SD (ddof=1) across trials; split-level uses the per-trial mean over the split's videos",
           "runtime_s": time.perf_counter() - t0, "environment": env_record(),
           "script_sha256": sha256_file(SCRIPTS / "run_random.py")}, open(out / "run_manifest.json", "w"), indent=2)
print(f"trials={a.trials} prefix_all_identical={all(p['first100_identical_to_control'] for p in prefix)}")
for r in srows: print(r["dataset"], r["split_index"], "F=%.6f sd=%.6f min=%.6f max=%.6f PoR=%s" % (r["F"], r["F_sd_trials"], r["F_min"], r["F_max"], r["PoR"]))
