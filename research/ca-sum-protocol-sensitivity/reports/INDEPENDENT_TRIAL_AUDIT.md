# Independent re-execution of the random-baseline trials

Date: 2026-12-17. Scope: the 100-, 1,000- and 10,000-trial random baselines of the CA-SUM protocol-sensitivity study.

## What was done

`scripts/independent_audit/trial_kernel.c` re-implements the 0/1 knapsack (dynamic programming, standard backtrack)
and the per-annotator F1 (2 x overlap / (predicted + reference), maximum for SumMe and mean for TVSum). It was
written from the written specification and imports no Stage 8B or Stage 8D module. `independent_trial_audit.py`
draws the segment scores as `(1000 * rng.random((T, n))).astype(int64)` from `np.random.default_rng(seed)` with the
registered per-video seed, computes the overlaps from the HDF5 `user_summary` through prefix sums, and compares
every value with the stored `.npz` arrays.

## Result

| Trials | Units | Max absolute difference | Units above 1e-12 | Result |
|---|---|---|---|---|
| 100 | 75 | 3.33e-16 | 0 | PASS |
| 1,000 | 75 | 3.33e-16 | 0 | PASS |
| 10,000 | 75 | 3.33e-16 | 0 | PASS |

The 10,000-trial run (750,000 values) took 6 s. The result also shows that the chunked, resumable run equals a
single-call draw.

## Limits

- The re-implementation shares the NumPy generator, the registered seeds and the HDF5 files with the original run, so it
  does not test those inputs. The HDF5 files are covered by `provenance/`.
- It was written by the same author team and run in the same Linux virtual machine type. It is an independent
  implementation, not an independent group. No native macOS reproduction is claimed.
- It checks the baseline trials. It does not re-derive the model predictions.
