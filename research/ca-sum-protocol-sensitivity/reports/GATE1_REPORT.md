# Stage 9, Gate 1 report (audit, implementation, isolation). No experiment was executed.

## Verified facts
- Primary experiment: 30 Stage 8D executions (3 methods x 2 datasets x 5 splits); 10 are CA-SUM. 100 is the per-video random-trial count. Seed registry has exactly 32 rows; the 10 CA-SUM seeds are 31280001 to 31284001 (SumMe) and 32280001 to 32284001 (TVSum).
- Primary path: `score_experiment1.py` -> `real_data_scoring.py` (`get_keyshot_summary_real`, `get_summ_f1score_real`, `compute_human_upper_bound_f1`, `run_algorithm1_real`) -> Stage 8B `knapsack_select`, `f1_score_binary`. Signatures confirmed; `proportion` is a parameter of the keyshot and Algorithm 1 functions; `score_experiment1.py` has no budget option, so Stage 9 uses its own wrappers and changes no frozen file.
- All 75 CA-SUM prediction files match the Stage 8D `SHA256_MANIFEST.txt`; all 10 checkpoint hashes match `CHECKPOINT_HASH_REGISTER.csv`.
- **Test sets are not disjoint** (XAI-SUM split files): SumMe 25 test slots contain 18 unique videos; TVSum 50 slots contain 34. Splits are therefore overlapping random hold-outs, not folds. Consequences: split SD is not an independent-sample SD; the same video is scored by different checkpoints in different splits, so cross-split comparison of that video is meaningful and `split_consistency.py` reports it descriptively.
- HDF5 conventions: see `03_segmentation/SPECIFICATION_PROPOSAL.md` (inclusive cps, constant 15 frame pick step, no frame rate stored).
- The random trial draw is `1000 * rng.random(n_segments)` from a sequentially advanced `default_rng(seed)` re-created per video, so the first 100 trials of longer runs should equal the control; this is checked, not assumed, in Gate 4.

## Files created (all new, under this folder)
`scripts/{s9_common,make_manifests,verify_integrity,verify_controls,run_budget,run_random,split_consistency}.py`, `00_protocol/{experiment_plan.md,configuration_manifest.json,ORIGINAL_OUTPUTS_SHA256_PRE.txt,GATE1_REPORT.md}`, `03_segmentation/SPECIFICATION_PROPOSAL.md`, and the empty folders 01, 02, 04, 05.

## Integrity (measured)
- Hashes of 941 existing files under `outputs/` (everything except Stage 9) recorded before any Stage 9 run; an independent `shasum` list taken first is identical.
- `verify_integrity.py` after Gate 1: changed 0, removed 0, added 0.
- Syntax checked with `ast.parse` only; scripts were imported for signature checks, not run on experiments. No bytecode files were created (4 `.pyc` files existed before Stage 9, from an earlier test run).
- Environment of the checks: Linux VM, Python 3.10.12, numpy 2.2.6, h5py 3.16.0. The native macOS interpreter has not been used here; the control gate must be run in the interpreter you choose and the environment is recorded in each run manifest.

## Not done / pending
- Gate 2 onwards (not authorized). Fixed-length segmentation (needs approval). Final report.
- Scripts are untested on real runs: bugs are possible until Gate 2 executes them. A failing Gate 2 stops the process.
