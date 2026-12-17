"""Gate 1 helper: hashes only, runs no experiment.
Writes 00_protocol/ORIGINAL_OUTPUTS_SHA256_PRE.txt (all files under outputs/ except stage9)
and 00_protocol/configuration_manifest.json. Refuses to overwrite existing files."""
import sys
sys.dont_write_bytecode = True
import json
from s9_common import *

proto = ROOT / "00_protocol"
pre = proto / "ORIGINAL_OUTPUTS_SHA256_PRE.txt"
cfg = proto / "configuration_manifest.json"
for p in (pre, cfg):
    if p.exists():
        raise SystemExit(f"refusing to overwrite {p}")

lines = []
for p in sorted(OUTPUTS.rglob("*")):
    if p.is_file() and ROOT not in p.parents:
        lines.append(f"{sha256_file(p)}  {p.relative_to(OUTPUTS).as_posix()}")
pre.write_text("\n".join(lines) + "\n")

reg = registry()
man = {}
for ln in open(EXP1 / "SHA256_MANIFEST.txt"):
    if ln.strip():
        h, rel = ln.rstrip("\n").split("  ", 1)
        man[rel] = h
ck = {}
import csv
for r in csv.DictReader(open(EXP1 / "CHECKPOINT_HASH_REGISTER.csv")):
    ck[(r["method"], r["dataset"], r["split_index"])] = r

inputs = {"h5": {}, "split_files": {}, "seed_registry": {"path": str(SEEDREG.relative_to(BASE)), "sha256": sha256_file(SEEDREG)},
          "splits": {}}
for ds in DATASETS:
    inputs["h5"][ds] = {"path": str(h5_path(ds).relative_to(BASE)), "sha256": sha256_file(h5_path(ds))}
    inputs["split_files"][ds] = {"path": str(split_file(ds).relative_to(BASE)), "sha256": sha256_file(split_file(ds))}
    for k in SPLITS:
        npy = {}
        for vid in test_keys(ds, k):
            p = pred_dir(ds, k) / f"{vid}_importance_scores.npy"
            npy[vid] = {"sha256": sha256_file(p),
                        "matches_stage8d_manifest": man.get(f"predictions/CA_SUM/{ds}/split{k}/{vid}_importance_scores.npy") == sha256_file(p)}
        c = ck.get(("CA-SUM", ds, str(k)))
        cp = BASE / c["path"] if c else None
        inputs["splits"][f"{ds}_split{k}"] = {
            "test_keys": test_keys(ds, k), "seed": seed_for(reg, ds, k), "predictions": npy,
            "checkpoint_path": c["path"] if c else None, "checkpoint_sha256_recorded": c["sha256"] if c else None,
            "checkpoint_sha256_now": sha256_file(cp) if cp and cp.is_file() else None}

frozen = {}
for p in [EXP1 / "scripts" / "score_experiment1.py", EXP1 / "scripts" / "real_data_scoring.py",
          EXP1 / "scripts" / "seed_registry.py", STAGE8B / "random_baseline.py", STAGE8B / "por_poh.py"]:
    frozen[str(p.relative_to(OUTPUTS))] = sha256_file(p)

cfgd = {"stage": "stage9_casum_protocol_sensitivity", "created": env_record(),
        "primary_executions_in_stage8d": 30, "casum_executions": 10,
        "experiments": {"budget": [0.10, 0.15, 0.20, 0.30], "control_budget": 0.15,
                        "random_trials": [100, 1000, 10000], "control_trials": 100,
                        "seeds": "only the 10 registered CA-SUM seeds (partition family XAI-SUM_CA-SUM)",
                        "tolerance_abs": 1e-12, "fixed_length_segmentation": "NOT IMPLEMENTED: awaiting human approval of the specification"},
        "frozen_code_sha256": frozen, "inputs": inputs,
        "stage9_scripts_sha256": {p.name: sha256_file(p) for p in sorted(SCRIPTS.glob("*.py"))},
        "originals_manifest": {"file": "00_protocol/ORIGINAL_OUTPUTS_SHA256_PRE.txt", "n_files": len(lines),
                               "sha256_of_manifest": sha256_file(pre)}}
cfg.write_text(json.dumps(cfgd, indent=2))
bad = [f"{k}:{v}" for k, s in inputs["splits"].items() for v, d in s["predictions"].items() if not d["matches_stage8d_manifest"]]
ckbad = [k for k, s in inputs["splits"].items() if s["checkpoint_sha256_now"] != s["checkpoint_sha256_recorded"]]
print("originals hashed:", len(lines)); print("prediction hash mismatches vs Stage 8D manifest:", bad)
print("checkpoint hash mismatches (None = file not present here):", ckbad)
