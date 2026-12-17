"""Gate 2: reproduce the 10 CA-SUM controls (15 percent budget, 100 trials) and compare per video
and per split with the frozen Stage 8D metrics JSON. Does NOT read shared_algorithm1 caches."""
import sys
sys.dont_write_bytecode = True
import json, time
from s9_common import *

TOL = 1e-12
out = prepare_outdir(ROOT / "00_protocol" / "control_reproduction")
reg = registry()
if len(reg.rows) != 32:
    raise SystemExit("seed registry row count != 32")
vrows, srows, issues = [], [], []
t0 = time.perf_counter()
all_bit = True; max_diff = 0.0
for ds in DATASETS:
    h5sha = sha256_file(h5_path(ds))
    for k in SPLITS:
        fr = json.load(open(EXP1 / "metrics" / f"CA-SUM_{ds}_split{k}_metrics.json"))
        if fr["algorithm1_seed"] != seed_for(reg, ds, k): issues.append(f"{ds} split{k}: seed differs from registry")
        if fr["h5_sha256"] != h5sha: issues.append(f"{ds} split{k}: h5 hash differs from frozen record")
        rows, srow, _, _ = evaluate_split(ds, k, proportion=0.15, n_trials=100)
        if [r["video_id"] for r in rows] != [r["video_id"] for r in fr["per_video"]]:
            issues.append(f"{ds} split{k}: video order or set differs")
        for r, f in zip(rows, fr["per_video"]):
            for m in ("S", "F", "H"):
                d = abs(r[m] - f[m]); max_diff = max(max_diff, d)
                r[m + "_frozen"] = f[m]; r[m + "_absdiff"] = d; r[m + "_bit_identical"] = (r[m] == f[m])
                all_bit &= (r[m] == f[m])
            vrows.append(r)
        for m in ("S", "F", "H", "PoR", "PoH"):
            d = abs(srow[m] - fr[m]); max_diff = max(max_diff, d)
            srow[m + "_frozen"] = fr[m]; srow[m + "_absdiff"] = d; srow[m + "_bit_identical"] = (srow[m] == fr[m])
            all_bit &= (srow[m] == fr[m])
        srows.append(srow)
vf = PER_VIDEO_FIELDS + [f"{m}_{s}" for m in ("S", "F", "H") for s in ("frozen", "absdiff", "bit_identical")]
sf = PER_SPLIT_FIELDS + [f"{m}_{s}" for m in ("S", "F", "H", "PoR", "PoH") for s in ("frozen", "absdiff", "bit_identical")]
write_csv(out / "control_per_video.csv", vrows, vf)
write_csv(out / "control_per_split.csv", srows, sf)
passed = (not issues) and max_diff <= TOL
res = {"passed": bool(passed), "tolerance_abs": TOL, "max_abs_diff": max_diff, "bit_identical_all": bool(all_bit),
       "n_splits": len(srows), "n_videos": len(vrows), "issues": issues, "runtime_s": time.perf_counter() - t0,
       "environment": env_record()}
json.dump(res, open(out / "CONTROL_GATE_RESULT.json", "w"), indent=2)
print(json.dumps({k: v for k, v in res.items() if k != "environment"}, indent=2))
sys.exit(0 if passed else 1)
