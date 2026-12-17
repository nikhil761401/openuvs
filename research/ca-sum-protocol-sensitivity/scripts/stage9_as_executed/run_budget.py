"""Gate 3: summary-budget sensitivity. Only the budget changes. Usage: run_budget.py --budget 0.10"""
import sys
sys.dont_write_bytecode = True
import argparse, json, time
from s9_common import *

ap = argparse.ArgumentParser(); ap.add_argument("--budget", type=float, required=True)
ap.add_argument("--n-trials", type=int, default=100)
a = ap.parse_args()
if a.budget not in (0.10, 0.15, 0.20, 0.30):
    raise SystemExit("budget not in the approved grid (0.10, 0.15, 0.20, 0.30)")
gate = require_gate()
out = prepare_outdir(ROOT / "01_budget_sensitivity" / f"budget_{int(round(a.budget * 100))}")
t0 = time.perf_counter(); vrows, srows, summ, warns = [], [], {}, []
for ds in DATASETS:
    for k in SPLITS:
        rows, srow, s, _ = evaluate_split(ds, k, proportion=a.budget, n_trials=a.n_trials)
        vrows += rows; srows.append(srow)
        for vid, d in s.items(): summ[f"{ds}|{k}|{vid}"] = d
        for r in rows:
            if r["empty_summary"] or r["infeasible_no_segment_fits"]:
                warns.append({k2: r[k2] for k2 in ("dataset", "split_index", "video_id", "budget", "capacity_frames", "n_selected_frames", "min_segment_frames", "empty_summary", "infeasible_no_segment_fits")})
write_csv(out / "per_video.csv", vrows, PER_VIDEO_FIELDS)
write_csv(out / "per_split.csv", srows, PER_SPLIT_FIELDS)
write_csv(out / "warnings.csv", warns, ["dataset", "split_index", "video_id", "budget", "capacity_frames", "n_selected_frames", "min_segment_frames", "empty_summary", "infeasible_no_segment_fits"])
json.dump(summ, open(out / "selected_intervals.json", "w"))
json.dump({"budget": a.budget, "n_trials": a.n_trials, "control_gate": gate["passed"], "n_warnings": len(warns),
           "runtime_s": time.perf_counter() - t0, "environment": env_record(),
           "script_sha256": sha256_file(SCRIPTS / "run_budget.py")}, open(out / "run_manifest.json", "w"), indent=2)
print(f"budget={a.budget} splits={len(srows)} videos={len(vrows)} warnings={len(warns)}")
for r in srows: print(r["dataset"], r["split_index"], "S=%.6f F=%.6f H=%.6f PoR=%s PoH=%s" % (r["S"], r["F"], r["H"], r["PoR"], r["PoH"]))
