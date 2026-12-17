"""Gate 5: fixed-length segmentation sensitivity, approved Option A.
Unit: original frames. N = benchmark change-point count of the video; L = ceil(n_frames / N);
segments [i*L, min((i+1)*L, n_frames) - 1], inclusive, last partial segment kept.
Budget 0.15, 100 trials, registered CA-SUM seeds. The random baseline for the fixed-length condition
is Algorithm 1 on the SAME fixed-length segments. Score upsampling is the frozen procedure.
Writes 03_segmentation/benchmark and 03_segmentation/fixed_length plus comparison files."""
import sys
sys.dont_write_bytecode = True
import json, math, time
from s9_common import *

gate = require_gate()
base = ROOT / "03_segmentation"
out_b = prepare_outdir(base / "benchmark")
out_f = prepare_outdir(base / "fixed_length")
bounds = []

def fixed_override(vid, v):
    n, N = v["n_frames"], int(len(v["cps"]))
    L = math.ceil(n / N)
    starts = list(range(0, n, L))
    cps = np.array([[s, min(s + L, n) - 1] for s in starts], dtype=np.int64)
    nfps = cps[:, 1] - cps[:, 0] + 1
    assert int(nfps.sum()) == n and cps[0, 0] == 0 and cps[-1, 1] == n - 1
    bounds.append({"video_id": vid, "n_frames": n, "benchmark_n_segments": N, "L_frames": L,
                   "fixed_n_segments": int(len(cps)), "last_segment_frames": int(nfps[-1]),
                   "first_last_boundaries_json": json.dumps(cps.tolist())})
    return cps, nfps

t0 = time.perf_counter(); res = {}
for name, ov, o in (("benchmark", None, out_b), ("fixed_length", fixed_override, out_f)):
    vrows, srows, summ, warns = [], [], {}, []
    for ds in DATASETS:
        for k in SPLITS:
            rows, srow, s, _ = evaluate_split(ds, k, proportion=0.15, n_trials=100, cps_override=ov)
            for r in rows:
                r["segmentation"] = name
                if r["empty_summary"] or r["infeasible_no_segment_fits"]:
                    warns.append({f: r[f] for f in ("dataset", "split_index", "video_id", "capacity_frames", "n_selected_frames", "min_segment_frames", "empty_summary", "infeasible_no_segment_fits")})
            vrows += rows; srows.append(srow)
            for vid, d in s.items(): summ[f"{ds}|{k}|{vid}"] = d
    write_csv(o / "per_video.csv", vrows, PER_VIDEO_FIELDS + ["segmentation"])
    write_csv(o / "per_split.csv", srows, PER_SPLIT_FIELDS)
    write_csv(o / "warnings.csv", warns, ["dataset", "split_index", "video_id", "capacity_frames", "n_selected_frames", "min_segment_frames", "empty_summary", "infeasible_no_segment_fits"])
    json.dump(summ, open(o / "selected_intervals.json", "w"))
    res[name] = (vrows, srows, warns)
# boundary outputs and comparisons (written to the fixed_length folder)
write_csv(out_f / "segment_boundaries.csv", bounds, ["video_id", "n_frames", "benchmark_n_segments", "L_frames", "fixed_n_segments", "last_segment_frames", "first_last_boundaries_json"])
bv = {(r["dataset"], r["split_index"], r["video_id"]): r for r in res["benchmark"][0]}
cmp_v = []
for r in res["fixed_length"][0]:
    b = bv[(r["dataset"], r["split_index"], r["video_id"])]
    cmp_v.append({"dataset": r["dataset"], "split_index": r["split_index"], "video_id": r["video_id"],
                  **{f"{m}_benchmark": b[m] for m in ("S", "F", "H", "PoR", "PoH")},
                  **{f"{m}_fixed": r[m] for m in ("S", "F", "H", "PoR", "PoH")},
                  **{f"{m}_diff": (r[m] - b[m]) if (r[m] is not None and b[m] is not None) else None for m in ("S", "F", "PoR", "PoH")},
                  "n_segments_benchmark": b["n_segments"], "n_segments_fixed": r["n_segments"]})
write_csv(out_f / "comparison_per_video.csv", cmp_v, list(cmp_v[0].keys()))
bs = {(r["dataset"], r["split_index"]): r for r in res["benchmark"][1]}
cmp_s = []
for r in res["fixed_length"][1]:
    b = bs[(r["dataset"], r["split_index"])]
    cmp_s.append({"dataset": r["dataset"], "split_index": r["split_index"],
                  **{f"{m}_benchmark": b[m] for m in ("S", "F", "H", "PoR", "PoH")},
                  **{f"{m}_fixed": r[m] for m in ("S", "F", "H", "PoR", "PoH")},
                  **{f"{m}_diff": r[m] - b[m] for m in ("S", "F", "PoR", "PoH")}})
write_csv(out_f / "comparison_per_split.csv", cmp_s, list(cmp_s[0].keys()))
json.dump({"option": "A", "control_gate": gate["passed"], "runtime_s": time.perf_counter() - t0, "environment": env_record(),
           "script_sha256": sha256_file(SCRIPTS / "run_segmentation.py")}, open(out_f / "run_manifest.json", "w"), indent=2)
print("benchmark vs fixed (split level)")
for c in cmp_s: print(c["dataset"], c["split_index"], "S %.6f->%.6f  F %.6f->%.6f  PoR %.3f->%.3f" % (c["S_benchmark"], c["S_fixed"], c["F_benchmark"], c["F_fixed"], c["PoR_benchmark"], c["PoR_fixed"]))
print("segments: benchmark mean %.2f, fixed mean %.2f; warnings benchmark=%d fixed=%d" % (np.mean([b["benchmark_n_segments"] for b in bounds]), np.mean([b["fixed_n_segments"] for b in bounds]), len(res["benchmark"][2]), len(res["fixed_length"][2])))
