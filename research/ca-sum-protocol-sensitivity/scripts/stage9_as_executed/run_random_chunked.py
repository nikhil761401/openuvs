"""Gate 4 (10,000 trials only): same computation as run_random.py, executed in resumable chunks because a
single call is limited to about 3 minutes in this environment. Parts are never overwritten.
Usage: run_random_chunked.py --trials 10000 --parts SumMe:0,SumMe:1,SumMe:2
When all 10 parts exist the final CSVs are assembled in the same format as run_random.py."""
import sys
sys.dont_write_bytecode = True
import argparse, json, time
from s9_common import *

ap = argparse.ArgumentParser(); ap.add_argument("--trials", type=int, required=True); ap.add_argument("--parts", required=True)
a = ap.parse_args()
if a.trials != 10000: raise SystemExit("chunked script is only for 10000 trials")
gate = require_gate()
out = ROOT / "02_random_baseline" / f"trials_{a.trials}"
if ROOT not in out.parents: raise SystemExit("bad path")
(out / "trials").mkdir(parents=True, exist_ok=True); (out / "parts").mkdir(exist_ok=True)
for item in a.parts.split(","):
    ds, k = item.split(":"); k = int(k)
    pf = out / "parts" / f"{ds}_split{k}.json"
    if pf.exists(): print("exists, skipping", pf.name); continue
    t0 = time.perf_counter()
    rows, srow, _, tr = evaluate_split(ds, k, proportion=0.15, n_trials=a.trials, keep_trials=True)
    _, _, _, ctrl = evaluate_split(ds, k, proportion=0.15, n_trials=100, keep_trials=True)
    prefix = []
    for r in rows:
        t = tr[r["video_id"]]
        prefix.append({"dataset": ds, "split_index": k, "video_id": r["video_id"], "n_trials": a.trials,
                       "first100_identical_to_control": bool(np.array_equal(t[:100], ctrl[r["video_id"]]))})
        r.update({"F_sd_trials": float(np.std(t, ddof=1)), "F_min": float(t.min()), "F_max": float(t.max())})
    ts = np.mean(np.stack([tr[r["video_id"]] for r in rows]), axis=0)
    srow.update({"F_sd_trials": float(np.std(ts, ddof=1)), "F_min": float(ts.min()), "F_max": float(ts.max())})
    np.savez_compressed(out / "trials" / f"{ds}_split{k}.npz", **tr)
    json.dump({"rows": rows, "srow": srow, "prefix": prefix, "runtime_s": time.perf_counter() - t0,
               "environment": env_record()}, open(pf, "w"))
    print(f"{ds} split{k}: F={srow['F']:.6f} sd={srow['F_sd_trials']:.6f} min={srow['F_min']:.6f} max={srow['F_max']:.6f} PoR={srow['PoR']} prefix_ok={all(p['first100_identical_to_control'] for p in prefix)} t={time.perf_counter()-t0:.1f}s")
names = [f"{ds}_split{k}.json" for ds in DATASETS for k in SPLITS]
if all((out / "parts" / n).exists() for n in names) and not (out / "per_split.csv").exists():
    vrows, srows, prefix = [], [], []
    for n in names:
        d = json.load(open(out / "parts" / n)); vrows += d["rows"]; srows.append(d["srow"]); prefix += d["prefix"]
    write_csv(out / "per_video.csv", vrows, PER_VIDEO_FIELDS + ["F_sd_trials", "F_min", "F_max"])
    write_csv(out / "per_split.csv", srows, PER_SPLIT_FIELDS + ["F_sd_trials", "F_min", "F_max"])
    write_csv(out / "prefix_check.csv", prefix, ["dataset", "split_index", "video_id", "n_trials", "first100_identical_to_control"])
    json.dump({"n_trials": a.trials, "control_gate": gate["passed"], "all_prefix_identical": all(p["first100_identical_to_control"] for p in prefix),
               "sd_definition": "sample SD (ddof=1) across trials; split-level uses the per-trial mean over the split's videos",
               "chunked": True, "script_sha256": sha256_file(SCRIPTS / "run_random_chunked.py")}, open(out / "run_manifest.json", "w"), indent=2)
    print("ASSEMBLED. prefix_all_identical =", all(p["first100_identical_to_control"] for p in prefix))
