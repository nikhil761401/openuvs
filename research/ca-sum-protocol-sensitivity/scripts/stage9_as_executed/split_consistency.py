"""Gate 6: split-level consistency and frame-level Jaccard. Post-processing of Stage 9 outputs only.
Jaccard: each selected segment [first,last] (inclusive frame indices) becomes True frames of an
n_frames-long boolean vector; J = |A and B| / |A or B|; NaN (flagged) if both are empty."""
import sys
sys.dont_write_bytecode = True
import csv, glob, json, itertools
from s9_common import *

out = prepare_outdir(ROOT / "04_split_consistency")
def mask(d):
    m = np.zeros(d["n_frames"], dtype=bool)
    for a, b in d["intervals"]: m[a:b + 1] = True
    return m
def jac(x, y):
    u = (x | y).sum()
    return float("nan") if u == 0 else float((x & y).sum() / u)

# 1. disjointness of test sets
disj = []
for ds in DATASETS:
    keys = [k2 for k in SPLITS for k2 in test_keys(ds, k)]
    from collections import Counter
    c = Counter(keys)
    disj.append({"dataset": ds, "test_slots": len(keys), "unique_videos": len(c), "disjoint": len(c) == len(keys),
                 "videos_in_more_than_one_split": sum(1 for v in c.values() if v > 1)})
write_csv(out / "test_set_disjointness.csv", disj, list(disj[0].keys()))

# 2. mean, SD, min, max, CV across the 5 splits for each condition
def stats(rows, label_fields):
    res = []
    keyset = sorted({(r["dataset"],) + tuple(r[f] for f in label_fields) for r in rows})
    for key in keyset:
        sel = [r for r in rows if r["dataset"] == key[0] and tuple(r[f] for f in label_fields) == key[1:]]
        for m in ("S", "F", "H", "PoR", "PoH"):
            v = np.array([float(r[m]) for r in sel if r[m] not in ("", "None")])
            if len(v) < 2: continue
            mean = float(v.mean()); sd = float(v.std(ddof=1))
            res.append({"dataset": key[0], **{f: key[1 + i] for i, f in enumerate(label_fields)}, "metric": m, "n_splits": len(v),
                        "mean": mean, "sd": sd, "min": float(v.min()), "max": float(v.max()), "cv": (sd / mean if mean else float("nan"))})
    return res
cons = []
for d in sorted(glob.glob(str(ROOT / "01_budget_sensitivity" / "budget_*" / "per_split.csv"))):
    cons += [dict(r, experiment="budget") for r in stats(list(csv.DictReader(open(d))), ["budget"])]
for d in sorted(glob.glob(str(ROOT / "02_random_baseline" / "trials_*" / "per_split.csv"))):
    cons += [dict(r, experiment="random_trials") for r in stats(list(csv.DictReader(open(d))), ["n_trials"])]
for d in sorted(glob.glob(str(ROOT / "03_segmentation" / "*" / "per_split.csv"))):
    cons += [dict(r, experiment="segmentation:" + Path(d).parent.name) for r in stats(list(csv.DictReader(open(d))), ["budget"])]
fields = ["experiment", "dataset", "budget", "n_trials", "metric", "n_splits", "mean", "sd", "min", "max", "cv"]
write_csv(out / "split_consistency_table.csv", [{f: r.get(f, "") for f in fields} for r in cons], fields)

# 3. per-video Jaccard of each variant against the 15 percent benchmark-segmentation control
jr = []
ctrl_path = ROOT / "01_budget_sensitivity" / "budget_15" / "selected_intervals.json"
if ctrl_path.is_file():
    ctrl = json.load(open(ctrl_path))
    variants = sorted(glob.glob(str(ROOT / "01_budget_sensitivity" / "budget_*" / "selected_intervals.json")))
    variants += sorted(glob.glob(str(ROOT / "03_segmentation" / "*" / "selected_intervals.json")))
    for vp in variants:
        if Path(vp) == ctrl_path: continue
        cond = Path(vp).parent.name
        var = json.load(open(vp))
        for key, d in var.items():
            if key not in ctrl: continue
            j = jac(mask(d), mask(ctrl[key]))
            ds, k, vid = key.split("|")
            jr.append({"condition": cond, "dataset": ds, "split_index": k, "video_id": vid, "jaccard_vs_15pct_control": j,
                       "undefined_both_empty": j != j})
    write_csv(out / "jaccard_vs_control_per_video.csv", jr, ["condition", "dataset", "split_index", "video_id", "jaccard_vs_15pct_control", "undefined_both_empty"])
    # 4. same video appearing in several splits (test sets are not disjoint): descriptive only
    byvid = {}
    for key in ctrl:
        ds, k, vid = key.split("|"); byvid.setdefault((ds, vid), []).append((k, key))
    cs = []
    for (ds, vid), lst in sorted(byvid.items()):
        for (k1, a), (k2, b) in itertools.combinations(lst, 2):
            cs.append({"dataset": ds, "video_id": vid, "split_a": k1, "split_b": k2, "jaccard_15pct_summaries": jac(mask(ctrl[a]), mask(ctrl[b]))})
    write_csv(out / "cross_split_same_video_jaccard.csv", cs, ["dataset", "video_id", "split_a", "split_b", "jaccard_15pct_summaries"])
print("disjointness:", disj); print("consistency rows:", len(cons), "jaccard rows:", len(jr))
