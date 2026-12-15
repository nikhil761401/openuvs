"""Real-data check of the ecosystem layer (model registry, submission, protocol
registry, batch runner, experiment record) against two existing records:

  1. Phase 4 per-video results (PHASE4_PER_VIDEO_RESULTS.json), produced by the
     `score` command: per-video S, F, H must match exactly.
  2. The Stage 8D oracle (PER_SPLIT_METRICS.csv): per-split mean S, F, H must
     match, and the split-level PoR/PoH must equal 100*S/F and 100*S/H.

It reads the project's own SumMe/TVSum HDF5 files, saved prediction files, checkpoint
hash register and split provenance register, and writes nothing into them. It also
builds one comparison report (SumMe, split 0, three methods) to show the
comparability classes on real provenance data. Run from the repository root:

    PYTHONPATH=src python3 <this script> ROOT OUTPUT_JSON

ROOT is the folder that holds `outputs/`, `5 Dataset/` and `V9.7_Manuscript/`.
"""
from __future__ import annotations

import csv
import glob
import json
import os
import sys
import tempfile
from pathlib import Path

from openuvs.adapters import AdapterRegistry
from openuvs.batch import run_batch
from openuvs.comparison import build_report, render_markdown
from openuvs.split_manifest import SplitManifest
from openuvs.model_registry import ModelRecord, ModelRegistry
from openuvs.protocol_registry import ProtocolProfile, ProtocolRegistry
from openuvs.submissions import submit_predictions

METHODS = {  # oracle name -> (folder, adapter, suffix)
    "DSNet": ("DSNet", "DSNet", "_raw_pred.npz"),
    "CA-SUM": ("CA_SUM", "CA-SUM", "_importance_scores.npy"),
    "VASNet": ("VASNet_XAI_SUM", "VASNet-XAI-SUM", "_importance_scores.npy"),
}


def main(root: str, out_json: str) -> int:
    root = Path(root)
    stage8d = root / "outputs" / "stage8d_experiment1"
    data_dir = root / "5 Dataset" / "Datasets in h5 - SumMe, TVSum"
    h5_for = {"SumMe": data_dir / "eccv16_dataset_summe_google_pool5.h5",
              "TVSum": data_dir / "eccv16_dataset_tvsum_google_pool5.h5"}
    oracle = list(csv.DictReader(open(stage8d / "PER_SPLIT_METRICS.csv")))
    phase4 = json.load(open(Path(__file__).resolve().parents[1] / "reports" / "phase4" / "PHASE4_PER_VIDEO_RESULTS.json"))
    p4 = {(r["method"], r["dataset"], str(r["split_index"]), r["video_id"]): r for r in phase4}

    supp = root / "V9.7_Manuscript" / "supp_src"
    ckpt = {(r["method"], r["dataset"], r["split_index"]): r["sha256"]
            for r in csv.DictReader(open(supp / "CHECKPOINT_HASH_REGISTER.csv")) if r["artifact_type"] == "checkpoint"}
    split_hash = {(r["partition_family"], r["dataset"]): r["split_file_sha256"]
                  for r in csv.DictReader(open(supp / "SPLIT_PROVENANCE_REGISTER.csv"))}
    ckpt_name = {"DSNet": "DSNet (anchor-based)", "CA-SUM": "CA-SUM", "VASNet": "VASNet-XAI-SUM"}
    supervision = {"DSNet": "supervised", "CA-SUM": "unsupervised", "VASNet": "supervised"}  # as stated in the manuscript
    adapters = AdapterRegistry()
    models, protocols, records = ModelRegistry(), ProtocolRegistry(), {}
    combos, worst_video, worst_split, n_videos, n_missing = [], 0.0, 0.0, 0, 0
    for row in oracle:
        method, dataset, split = row["method"], row["dataset"], row["split_index"]
        folder, adapter, suffix = METHODS[method]
        mid = f"{method.replace('-', '_')}_{dataset}_split{split}"
        models.register(ModelRecord(
            model_id=mid, version="1", display_name=f"{method} released checkpoint, {dataset} split {split}",
            adapter_name=adapter, supervision=supervision[method], feature_backbone="GoogLeNet pool5 (per HDF5 file name)",
            training_conditions="released checkpoint, no retraining", checkpoint_sha256=ckpt[(ckpt_name[method], dataset, split)]),
            adapters)
        files = {}
        for pf in sorted(glob.glob(str(stage8d / "predictions" / folder / dataset / f"split{split}" / f"*{suffix}"))):
            files[os.path.basename(pf)[:-len(suffix)]] = pf
        h5 = h5_for[dataset]
        sub = submit_predictions(models=models, adapters=adapters, model_id=mid, model_version="1",
                                 dataset_name=dataset, h5_path=h5, prediction_files=files)
        # Expected test videos come from the Phase 4 per-video results (an independent, earlier artifact),
        # not from the submitted prediction files, so the coverage check is a real comparison.
        expected = tuple(sorted(k[3] for k in p4 if k[:3] == (method, dataset, split)))
        manifest = SplitManifest(dataset_name=dataset, dataset_version="eccv16_google_pool5",
                                 partition_family=row["partition_family"], split_index=int(split),
                                 test_video_ids=expected)
        protocol = protocols.register(ProtocolProfile(
            protocol_id=f"stage8d-{dataset}-{row['partition_family']}-split{split}-{method.replace('-', '_')}", version="1",
            dataset_name=dataset, dataset_version="eccv16_google_pool5", partition_family=row["partition_family"],
            split_set_hash=split_hash[(row["partition_family"], dataset)], aggregation_convention=row["eval_metric"],
            random_baseline_trials=int(row["n_trials"]), random_baseline_seed=int(row["algorithm1_seed"]),
            split_manifest_sha256=manifest.sha256()))
        rec = run_batch(models=models, adapters=adapters, submission=sub, protocol=protocol,
                        h5_path=h5, manifest=manifest)
        records[(method, dataset, split)] = rec
        dv = 0.0
        for r in rec.rows:
            n_videos += 1
            ref = p4.get((method, dataset, split, r["video_id"]))
            if ref is None:
                n_missing += 1
                continue
            dv = max(dv, abs(r["S"] - ref["S"]), abs(r["F"] - ref["F"]), abs(r["H"] - ref["H"]))
        a = rec.aggregates
        ds = max(abs(a["mean_S"] - float(row["S"])), abs(a["mean_F"] - float(row["F"])),
                 abs(a["mean_H"] - float(row["H"])))
        por_ok = abs(100 * a["mean_S"] / a["mean_F"] - float(row["PoR"])) < 1e-6
        poh_ok = abs(100 * a["mean_S"] / a["mean_H"] - float(row["PoH"])) < 1e-6
        worst_video, worst_split = max(worst_video, dv), max(worst_split, ds)
        combos.append({"method": method, "dataset": dataset, "split": split, "n_videos": len(rec.rows),
                       "complete": rec.complete, "completion_status": rec.completion_status,
                       "n_expected": rec.coverage["n_expected"], "coverage_pct": rec.coverage["coverage_pct"],
                       "verified": rec.verify(), "max_abs_diff_video_vs_phase4": dv,
                       "max_abs_diff_split_mean_vs_oracle": ds, "PoR_ratio_matches": por_ok,
                       "PoH_ratio_matches": poh_ok})
    example = [records[(m, "SumMe", "0")] for m in ("DSNet", "CA-SUM", "VASNet")]
    report = build_report(example, models, protocols)
    md = render_markdown(report)
    md = ("# Comparison example: SumMe, split 0, three released checkpoints\n\n"
          "Generated by `ecosystem_real_data_check.py` from the project's own prediction files, checkpoint hash "
          "register and split provenance register. DSNet and VASNet are supervised and CA-SUM is unsupervised; "
          "DSNet uses a different partition from the other two. These are descriptive records, not a ranking.\n\n"
          + md.split("\n", 2)[2])
    Path(out_json).with_name("ECOSYSTEM_COMPARISON_EXAMPLE.md").write_text(md, encoding="utf-8")
    Path(out_json).with_name("ECOSYSTEM_COMPARISON_EXAMPLE.json").write_text(json.dumps(report, indent=2, sort_keys=True))
    summary = {"combinations": len(combos), "videos": n_videos, "videos_without_phase4_row": n_missing,
               "all_complete": all(c["complete"] for c in combos), "all_verified": all(c["verified"] for c in combos),
               "worst_abs_diff_video_vs_phase4": worst_video, "worst_abs_diff_split_mean_vs_oracle": worst_split,
               "all_PoR_PoH_ratios_match": all(c["PoR_ratio_matches"] and c["PoH_ratio_matches"] for c in combos)}
    Path(out_json).write_text(json.dumps({"summary": summary, "combinations": combos}, indent=2, sort_keys=True))
    print(json.dumps(summary, indent=2, sort_keys=True))
    ok = (summary["all_complete"] and summary["all_verified"] and n_missing == 0
          and worst_video < 1e-12 and worst_split < 1e-9 and summary["all_PoR_PoH_ratios_match"])
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
