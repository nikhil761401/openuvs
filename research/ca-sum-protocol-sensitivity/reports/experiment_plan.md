# Stage 9: CA-SUM protocol sensitivity, execution plan

Scope: CA-SUM, SumMe and TVSum, 5 splits each (10 executions, part of the 30 Stage 8D primary executions). All outputs under `outputs/stage9_casum_protocol_sensitivity/`. Stage 8 records are read-only inputs.

| Gate | Content | Script | Status |
|---|---|---|---|
| 1 | Audit, scripts, manifests, isolation check | `make_manifests.py`, `verify_integrity.py` | done (see GATE1_REPORT.md) |
| 2 | Reproduce 10 controls (15 percent, 100 trials), tolerance 1e-12, report bit-identity | `verify_controls.py` | **not run, awaiting authorization** |
| 3 | Budget 10, 15, 20, 30 percent | `run_budget.py --budget X` | not run |
| 4 | Trials 100, 1000, 10000, seeds from the 10 registered, prefix check | `run_random.py --trials N` | not run |
| 5 | Fixed-length segmentation | not written | awaiting approval of `03_segmentation/SPECIFICATION_PROPOSAL.md` |
| 6 | Split consistency, Jaccard | `split_consistency.py` | not run |
| 7 | Final report | to be written from measured outputs | not started |

Run order for Gates 2 to 4 (each from the folder `scripts/`, native interpreter, no installs):
```
python3 -B verify_controls.py
python3 -B verify_integrity.py
python3 -B run_budget.py --budget 0.15      # then 0.10, 0.20, 0.30
python3 -B run_random.py --trials 100       # then 1000, then 10000
python3 -B split_consistency.py
python3 -B verify_integrity.py
```
`run_budget.py` and `run_random.py` refuse to start unless `00_protocol/control_reproduction/CONTROL_GATE_RESULT.json` records `passed: true`. Every script refuses to write outside the Stage 9 folder or into a non-empty output folder. `-B` and `sys.dont_write_bytecode` prevent bytecode files in the Stage 8 folders. The shared `shared_algorithm1_*.json` caches are never read or written; the control compares only against the frozen `metrics/*.json` records.

Definitions: S, F, H per video as in Stage 8D; split value = mean over test videos; PoR = 100 S/F and PoH = 100 S/H from the split means (per-video PoR and PoH are derived values for reporting only). H does not depend on the budget. Standard deviations are sample SDs (ddof=1); CV = SD/mean over the 5 splits. Jaccard: selected segments [first,last] (inclusive) are expanded to a frame-level boolean vector of length n_frames; J = |A and B| / |A or B|; undefined (flagged) if both summaries are empty.
