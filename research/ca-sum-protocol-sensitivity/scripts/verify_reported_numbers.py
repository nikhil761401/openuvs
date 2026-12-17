"""Re-derive every number that the manuscript reports about the Stage 9 CA-SUM protocol-sensitivity runs
from the stored per-video / per-split CSV files, and write the source tables used by the figures.

Research reproduction script (read-only). It is NOT part of the general-purpose OpenUVS package.
Usage: python verify_reported_numbers.py --results ../results --out ../figures/source_data
"""
import argparse, csv, json, math
from pathlib import Path
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--results", required=True, help="directory with the copied Stage 9 result CSVs")
ap.add_argument("--out", required=True, help="directory for derived source tables")
a = ap.parse_args()
R, O = Path(a.results), Path(a.out); O.mkdir(parents=True, exist_ok=True)

def rd(p):
    with open(R / p, newline="") as f: return list(csv.DictReader(f))
def fl(x): return float(x) if x not in ("", None) else float("nan")
def mean(v): return float(np.mean(v))
def sd(v): return float(np.std(v, ddof=1))
def wr(name, rows, cols):
    with open(O / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in rows: w.writerow({c: r.get(c, "") for c in cols})

fails = []
def check(label, got, want, tol):
    ok = abs(got - want) <= tol
    print(("PASS " if ok else "FAIL ") + f"{label}: got {got:.6g}, reported {want}")
    if not ok: fails.append(label)

DS = ("SumMe", "TVSum")
def agg(rows, key):  # mean over the five split rows
    return {d: mean([fl(r[key]) for r in rows if r["dataset"] == d]) for d in DS}

# ---- budget sensitivity (per_split files, 5 splits per dataset) ----
budget_rows = []
rep_S = {("SumMe",10):.4254,("SumMe",15):.5107,("SumMe",20):.4799,("SumMe",30):.4495,
         ("TVSum",10):.5558,("TVSum",15):.6134,("TVSum",20):.6235,("TVSum",30):.5758}
for b in (10, 15, 20, 30):
    sp = rd(f"budget_{b}/per_split.csv")
    pv = rd(f"budget_{b}/per_video.csv")
    for d in DS:
        s = [r for r in sp if r["dataset"] == d]; v = [r for r in pv if r["dataset"] == d]
        row = {"budget_pct": b, "dataset": d, "n_splits": len(s), "n_videos": len(v)}
        for k in ("S", "F", "H", "PoR", "PoH"):
            vals = [fl(r[k]) for r in s]
            row[k] = mean(vals); row[k + "_sd"] = sd(vals); row[k + "_min"] = min(vals); row[k + "_max"] = max(vals)
        row["S_cv"] = row["S_sd"] / row["S"]
        row["selected_fraction_mean"] = mean([fl(r["n_selected_frames"]) / fl(r["n_frames"]) for r in v])
        row["capacity_fraction_mean"] = mean([fl(r["capacity_frames"]) / fl(r["n_frames"]) for r in v])
        row["n_empty_summaries"] = sum(1 for r in v if r["empty_summary"] == "True")
        row["n_splits_PoR_gt_100"] = sum(1 for r in s if fl(r["PoR"]) > 100)
        budget_rows.append(row)
        check(f"budget {b}% {d} S", row["S"], rep_S[(d, b)], 5e-5)
# Jaccard versus the 15% control
jr = rd("jaccard_vs_control_per_video.csv")
jmap = {}
for r in jr:
    jmap.setdefault((r["condition"], r["dataset"]), []).append(fl(r["jaccard_vs_15pct_control"]))
for row in budget_rows:
    k = (f"budget_{row['budget_pct']}", row["dataset"])
    if row["budget_pct"] == 15: row["jaccard_vs_15"] = 1.0
    else: row["jaccard_vs_15"] = mean(jmap[k]); row["jaccard_min"] = min(jmap[k]); row["jaccard_n"] = len(jmap[k])
cols = list(budget_rows[0].keys()) + ["jaccard_min", "jaccard_n"]
wr("budget_summary.csv", budget_rows, list(dict.fromkeys(cols)))
# per-split table (supplement)
ps = []
for b in (10, 15, 20, 30):
    for r in rd(f"budget_{b}/per_split.csv"):
        ps.append({"budget_pct": b, **{k: r[k] for k in ("dataset", "split_index", "S", "F", "H", "PoR", "PoH", "seed")}})
wr("budget_per_split.csv", ps, ["budget_pct", "dataset", "split_index", "S", "F", "H", "PoR", "PoH", "seed"])

# ---- random-baseline trial sensitivity ----
trial_rows = []
rep_PoR = {("SumMe",100):123.16,("SumMe",1000):123.13,("SumMe",10000):122.96,
           ("TVSum",100):132.28,("TVSum",1000):131.55,("TVSum",10000):131.48}
for n in (100, 1000, 10000):
    sp = rd(f"trials_{n}/per_split.csv")
    for d in DS:
        s = [r for r in sp if r["dataset"] == d]
        row = {"n_trials": n, "dataset": d}
        for k in ("S", "F", "PoR"):
            row[k] = mean([fl(r[k]) for r in s])
        row["PoR_sd_across_splits"] = sd([fl(r["PoR"]) for r in s])
        row["PoR_min"] = min(fl(r["PoR"]) for r in s); row["PoR_max"] = max(fl(r["PoR"]) for r in s)
        row["F_trial_sd_mean"] = mean([fl(r["F_sd_trials"]) for r in s])  # SD of per-video F over trials, mean over splits (per-split row = mean over its videos)
        trial_rows.append(row)
        check(f"trials {n} {d} PoR", row["PoR"], rep_PoR[(d, n)], 5e-3)
# per-video trial SD (video-level)
for n in (100, 1000, 10000):
    pv = rd(f"trials_{n}/per_video.csv")
    for d in DS:
        v = [fl(r["F_sd_trials"]) for r in pv if r["dataset"] == d]
        for row in trial_rows:
            if row["n_trials"] == n and row["dataset"] == d:
                row["video_F_trial_sd_mean"] = mean(v); row["video_F_trial_sd_min"] = min(v); row["video_F_trial_sd_max"] = max(v)
wr("random_trials_summary.csv", trial_rows, list(trial_rows[0].keys()))
pc = rd("trials_10000/prefix_check.csv")
print("prefix_check 10000: identical in", sum(1 for r in pc if r["first100_identical_to_control"] == "True"), "of", len(pc))
# split-level F drift between trial counts
drift = []
d100 = {(r["dataset"], r["split_index"]): fl(r["F"]) for r in rd("trials_100/per_split.csv")}
d10k = {(r["dataset"], r["split_index"]): fl(r["F"]) for r in rd("trials_10000/per_split.csv")}
for k in d100: drift.append(abs(d100[k] - d10k[k]))
print("max split-level |F(100) - F(10000)| =", max(drift))

# ---- segmentation sensitivity ----
seg_rows = []
rep = {("SumMe","benchmark"):(.5107,.4148,123.2,93.0),("SumMe","fixed"):(.4051,.3473,117.2,73.4),
       ("TVSum","benchmark"):(.6134,.4637,132.3,111.5),("TVSum","fixed"):(.1621,.1424,113.9,29.3)}
cmp_s = rd("fixed_length/comparison_per_split.csv"); cmp_v = rd("fixed_length/comparison_per_video.csv")
for d in DS:
    s = [r for r in cmp_s if r["dataset"] == d]; v = [r for r in cmp_v if r["dataset"] == d]
    for tag, suf in (("benchmark", "_benchmark"), ("fixed", "_fixed")):
        row = {"dataset": d, "segmentation": tag}
        for k in ("S", "F", "H", "PoR", "PoH"):
            vals = [fl(r[k + suf]) for r in s]
            row[k] = mean(vals); row[k + "_sd"] = sd(vals); row[k + "_min"] = min(vals); row[k + "_max"] = max(vals)
        row["n_videos_S_gt_F"] = sum(1 for r in v if fl(r["S" + suf]) > fl(r["F" + suf])); row["n_videos"] = len(v)
        row["n_splits_PoR_gt_100"] = sum(1 for r in s if fl(r["PoR" + suf]) > 100)
        seg_rows.append(row)
        for kk, w, t in zip(("S", "F", "PoR", "PoH"), rep[(d, tag)], (5e-5, 5e-5, .05, .05)):
            check(f"segmentation {d} {tag} {kk}", row[kk], w, t)
jj = {}
for r in jr:
    if r["condition"] == "fixed_length": jj.setdefault(r["dataset"], []).append(fl(r["jaccard_vs_15pct_control"]))
for row in seg_rows:
    row["jaccard_vs_benchmark_summary"] = 1.0 if row["segmentation"] == "benchmark" else mean(jj[row["dataset"]])
wr("segmentation_summary.csv", seg_rows, list(seg_rows[0].keys()))
wr("segmentation_per_split.csv", cmp_s, list(cmp_s[0].keys()))
# segment count and boundary statistics
sb = rd("fixed_length/segment_boundaries.csv")
same = sum(1 for r in sb if r["benchmark_n_segments"] == r["fixed_n_segments"])
print("segment boundaries rows:", len(sb), "equal segment count in", same)
seg_cmp_slots = sum(1 for r in cmp_v if r["n_segments_benchmark"] == r["n_segments_fixed"])
print("slots with equal segment count (75 expected):", seg_cmp_slots, "of", len(cmp_v))

# ---- split overlap ----
for r in rd("test_set_disjointness.csv"): print("overlap", r)
cs = rd("cross_split_same_video_jaccard.csv")
for d in DS:
    v = [fl(r["jaccard_15pct_summaries"]) for r in cs if r["dataset"] == d]
    print(f"cross-split same-video Jaccard {d}: pairs {len(v)} mean {mean(v):.3f} min {min(v):.3f} identical {sum(1 for x in v if x == 1.0)}")

print("\nFAILED CHECKS:", fails if fails else "none")
raise SystemExit(1 if fails else 0)
