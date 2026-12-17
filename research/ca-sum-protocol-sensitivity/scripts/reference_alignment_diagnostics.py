"""Post hoc diagnostics on the reference summaries stored in the SumMe / TVSum HDF5 files.
(1) Do annotator-summary transitions coincide with benchmark segment starts?
(2) Analytic F-measure expected for a summary that is statistically independent of the references.
Read-only; no model is run. Research reproduction script, not part of the general-purpose OpenUVS package.
Usage: python reference_alignment_diagnostics.py --h5-dir <dir with eccv16_dataset_{summe,tvsum}_google_pool5.h5> --results ../results --out ../results/reference_alignment_diagnostics.json"""
import argparse, csv, json
from pathlib import Path
import numpy as np, h5py

ap = argparse.ArgumentParser()
ap.add_argument("--h5-dir", required=True); ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args(); R = Path(a.results)
out = {}

def starts_of(cps): return {int(x) for x in cps[:, 0]}
for ds in ("SumMe", "TVSum"):
    f = h5py.File(Path(a.h5_dir) / f"eccv16_dataset_{ds.lower()}_google_pool5.h5", "r")
    tot = al = pairs = nonconst = 0; shifts = {s: 0 for s in (-1, 1, 2, 5)}; exp_chance = 0.0
    for vid in f.keys():
        us = f[vid]["user_summary"][...]; cps = f[vid]["change_points"][...]; n = int(f[vid]["n_frames"][()])
        st = starts_of(cps)
        for u in us:
            t = np.flatnonzero(u[1:] != u[:-1]) + 1
            tot += len(t); al += sum(1 for x in t if int(x) in st)
            for s in shifts: shifts[s] += sum(1 for x in t if int(x) + s in st)
            exp_chance += len(t) * (len(cps) - 1) / (n - 1)   # starts at t>=1 among n-1 possible positions
            for c in cps:
                seg = u[c[0]:c[1] + 1]; pairs += 1; nonconst += int(seg.min() != seg.max())
    out[f"transitions_{ds}"] = {"transitions": tot, "on_segment_start": al, "fraction": al / tot, "expected_if_unrelated": exp_chance,
                                "shifted_counts": shifts, "annotator_segment_pairs": pairs, "pairs_not_constant": nonconst}
    print(ds, out[f"transitions_{ds}"])
    f.close()

# analytic independent-chance F for the fixed-length slots: F1 = 2pd/(p+d); 'avg' over annotators (TVSum), 'max' (SumMe)
pv = list(csv.DictReader(open(R / "fixed_length/per_video.csv")))
for ds in ("SumMe", "TVSum"):
    f = h5py.File(Path(a.h5_dir) / f"eccv16_dataset_{ds.lower()}_google_pool5.h5", "r")
    vals15, valsm = [], []
    for r in [x for x in pv if x["dataset"] == ds]:
        us = f[r["video_id"]]["user_summary"][...].astype(float); d = us.mean(axis=1)
        pm = float(r["n_selected_frames"]) / float(r["n_frames"])
        for p, lst in ((0.15, vals15), (pm, valsm)):
            g = 2 * p * d / (p + d)
            lst.append(g.max() if ds == "SumMe" else g.mean())
    out[f"independent_chance_F_{ds}"] = {"p_equals_capacity_0.15": float(np.mean(vals15)), "p_equals_model_selected_fraction": float(np.mean(valsm)),
        "mean_annotator_density": float(np.mean([f[r["video_id"]]["user_summary"][...].mean() for r in pv if r["dataset"] == ds]))}
    print(ds, out[f"independent_chance_F_{ds}"]); f.close()
Path(a.out).write_text(json.dumps(out, indent=2))
