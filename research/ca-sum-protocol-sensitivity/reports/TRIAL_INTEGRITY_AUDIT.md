# Stage 9 trial-integrity audit (N2)

Read-only audit of the executed 100, 1,000 and 10,000-trial random-baseline records. Nothing was
rerun. Script: `scripts/verify_trial_integrity.py`. Result file: `results/trial_integrity_audit.json`.

Command (run from this folder; `STAGE9_DIR` is the Stage 9 output folder that holds
`02_random_baseline/`):

    python3 -I scripts/verify_trial_integrity.py --stage9 "$STAGE9_DIR" --seeds configs/seeds.csv --out results/trial_integrity_audit.json

## Problem

The 10,000-trial run used a chunked script (three invocations because one call was limited to about
three minutes). Its integrity had been checked by a prefix flag and recomputed statistics, but not
audited end to end.

## Root cause

An execution-environment limit forced chunking. Chunking is a risk only if seeds restart, a chunk is
missing, or statistics are stored inconsistently.

## Solution and implementation

The script re-reads the stored arrays and compares them with every stored summary. The per-video
random generator is created from the registered split seed, so a longer run must begin with exactly
the arrays of a shorter run.

## Verification evidence (19 of 19 checks pass)

| Check | Result |
|---|---|
| Completeness: 10 chunk files, 75 per-video rows, 75 stored arrays in each of the 100, 1,000 and 10,000-trial runs | pass |
| Array length equals the trial count for every unit | pass |
| All values finite and within [0, 1] | pass |
| Same (dataset, split, video) keys in all three runs | pass |
| First 100 of 10,000 equal the stored 100-trial arrays (75 of 75) | pass |
| First 1,000 of 10,000 equal the stored 1,000-trial arrays (75 of 75) | pass |
| First 100 of 1,000 equal the stored 100-trial arrays | pass |
| Logged prefix flags (`prefix_check.csv`): 75 of 75 True | pass |
| Per-video mean, SD (ddof 1), minimum and maximum recomputed from the arrays equal the stored values | pass, maximum difference 0 |
| Per-split F and PoR = 100 S / F recomputed equal the stored values | pass, maximum difference 2.8e-14 |
| Seed column of all 75 rows equals the registered split seed (10 seeds) | pass |
| Python, NumPy, h5py, platform identical across the 10 chunk files; 3 invocations (command line and timestamps differ by design) | pass |

Seed continuity follows from the prefix identity: no chunk restarted from a different seed.

## Closure

No inconsistency was found, so no reported value changed and no rerun was made. This audit (stored records
only) did not re-execute the run. The independent re-execution was done afterwards and is recorded in
`INDEPENDENT_TRIAL_AUDIT.md` (all 750,000 stored trial values reproduced, maximum difference 3.3e-16).
