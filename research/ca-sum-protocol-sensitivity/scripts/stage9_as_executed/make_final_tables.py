"""Gate 7 helper: assembles results.csv and summary_tables.csv from measured Stage 9 outputs; checks
that the 15 percent budget run, the 100-trial run and the benchmark-segmentation run equal the controls."""
import sys
sys.dont_write_bytecode = True
import csv, glob, json
from s9_common import *
out = prepare_outdir(ROOT / "05_final_report")
rows = []
def add(exp, cond, path):
    for r in csv.DictReader(open(path)):
        rows.append({"experiment": exp, "condition": cond, "dataset": r["dataset"], "split_index": r["split_index"],
                     **{m: r[m] for m in ("S", "F", "H", "PoR", "PoH")}, "n_trials": r.get("n_trials", ""),
                     "n_empty_summaries": r.get("n_empty_summaries", "")})
ctrl = {(r["dataset"], r["split_index"]): r for r in csv.DictReader(open(ROOT / "00_protocol/control_reproduction/control_per_split.csv"))}
for p in sorted(glob.glob(str(ROOT / "01_budget_sensitivity/budget_*/per_split.csv"))): add("budget", Path(p).parent.name, p)
for p in sorted(glob.glob(str(ROOT / "02_random_baseline/trials_*/per_split.csv"))): add("random_trials", Path(p).parent.name, p)
for p in sorted(glob.glob(str(ROOT / "03_segmentation/*/per_split.csv"))): add("segmentation", Path(p).parent.name, p)
write_csv(out / "results.csv", rows, ["experiment", "condition", "dataset", "split_index", "S", "F", "H", "PoR", "PoH", "n_trials", "n_empty_summaries"])
# control equality of the three 'control' conditions (per split, exact string equality of repr floats)
chk = []
for exp, cond in (("budget", "budget_15"), ("random_trials", "trials_100"), ("segmentation", "benchmark")):
    sel = [r for r in rows if r["experiment"] == exp and r["condition"] == cond]
    ok = all(all(float(r[m]) == float(ctrl[(r["dataset"], r["split_index"])][m]) for m in ("S", "F", "H", "PoR", "PoH")) for r in sel)
    chk.append({"condition": f"{exp}/{cond}", "n_splits": len(sel), "bit_identical_to_gate2_control": ok})
write_csv(out / "control_equivalence_check.csv", chk, ["condition", "n_splits", "bit_identical_to_gate2_control"])
import shutil
shutil.copy(ROOT / "04_split_consistency/split_consistency_table.csv", out / "summary_tables.csv")
print(chk)
