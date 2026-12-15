# OpenUVS — Phase 4 Validation Report (Scientific and Technical Validation)

**Date:** 2026-12-11

**Important note on evidence tier:** everything in this report was run inside the bridged Linux environment on your Mac (accessed via the connected-folder bridge), reading your real HDF5 datasets and prediction files directly — **not** your native macOS/PyCharm/Python 3.12 environment. This is a different, additional evidence tier from the native-terminal verification used for every other claim in this project so far. The numbers below are real and were not fabricated, but if you want this same sweep re-run and pasted from your own native terminal as an extra layer of confidence (e.g. for the manuscript's reproducibility section), I can hand you the `phase4_validation_sweep.py` script delivered alongside this report to run yourself — it needs only `pip install .` plus `h5py`.

Environment used for this report: Python 3.10.12, numpy 2.2.6, h5py 3.16.0 (pip-installed for this task), package installed from your project's own `src/` + `pyproject.toml` with no modification.

---

## Task A — Cross-method / cross-dataset validation

Every combination your own Stage 8D Experiment 1 produced was re-scored through the packaged `openuvs score` CLI as a real subprocess call (not a library shortcut) and compared against `PER_SPLIT_METRICS.csv` — your own pre-existing oracle, computed independently of this package.

- **30 / 30 combinations** (3 methods × 2 datasets × 5 splits)
- **225 / 225 videos** scored (25 SumMe + 50 TVSum, × 3 methods) — **0 errors**
- For every combination, the mean of the per-video S/F/H the CLI produced was compared to the oracle's own mean S/F/H for that split.
- **Maximum absolute difference across all 30 combinations: S ≈ 1.11×10⁻¹⁶, F ≈ 1.11×10⁻¹⁶, H ≈ 1.11×10⁻¹⁶** — i.e. floating-point machine epsilon. Every combination matched the oracle exactly; the packaged CLI reproduces your existing research pipeline's numbers in every case, not just the one spot-check from Phase 2.
- Both seed-resolution paths were exercised across the sweep (`--algorithm1-seed`, read directly from the oracle's own `algorithm1_seed` column) and separately cross-checked against `--seed-registry` (see Task B).
- Both `--eval-metric` values were exercised: `max` (SumMe) and `avg` (TVSum), matching the frozen per-dataset convention in every one of the 30 combinations.

Full per-combination table: `PHASE4_COMBO_COMPARISON.csv`. Full per-video results (all 225): `PHASE4_PER_VIDEO_RESULTS.json`. The script that produced them: `phase4_validation_sweep.py`.

## Task B — Robustness / edge-case checks

Eight targeted tests, all against real files from your project (not synthetic stand-ins):

| # | Test | Result |
|---|------|--------|
| 1 | Same invocation run twice | Bit-identical JSON output except the `generated_at` timestamp — determinism confirmed |
| 2 | `--seed-registry SEED_REGISTRY.csv` instead of `--algorithm1-seed` | Looked up seed `31270001` correctly, produced identical S/F/H/PoR/PoH to the direct-seed run |
| 3 | Nonexistent `--h5` path | Clean failure: `PredictionFormatError: HDF5 file not found`, exit code 1 |
| 4 | Nonexistent `--prediction` path | Clean failure: filename-pattern mismatch caught before any file-open attempt, exit code 1 |
| 5 | Correct DSNet `.npz` file, but `--method-schema CA-SUM` claimed | Clean failure: expected-filename mismatch for the claimed schema, exit code 1 |
| 6 | `--video-id` not present in the given split/prediction file | Clean failure: expected-filename mismatch, exit code 1 |
| 7 | Correct SumMe prediction file, but TVSum `--h5` supplied | Clean failure: `Incompatible score and dataset dimensions` (346 vs 378 sample positions), exit code 1 |
| 8 | Neither `--algorithm1-seed` nor `--seed-registry` supplied | argparse correctly enforces the mutually-exclusive required group: `error: one of the arguments --algorithm1-seed --seed-registry is required`, exit code 2 |

No test produced a silently wrong number. Every failure mode is caught with a specific, informative error before any score is computed.

## Task C — Independent code/technical review

Read `cli.py`'s `_cmd_score()` and `video_evaluation.py`'s `evaluate_video()` directly (not from memory of the earlier Phase 2 work):

- `evaluate_video()`'s own docstring states it "introduces NO new scientific logic — every number it produces comes from an already-existing, already-tested function in this package," and its body confirms this: it only calls `import_predictions`, `read_reference_data`, `compute_summary_budget`, `select_keyshot_summary`, `aggregate_reference_f1`, `run_random_baseline`, and `compute_human_reference_upper_bound` — all pre-existing, frozen functions — then assembles the result via `metric_engine.compute_video_metric()`.
- `_cmd_score()`'s own docstring states it "never computes S/F/H/PoR/PoH itself... never duplicates `evaluate_video()`'s own scientific logic," and its body confirms this: it resolves CLI flags, resolves the seed via either `--algorithm1-seed` or `SeedRegistryReader`, calls `evaluate_video()` exactly once, and prints/serializes the result.
- No undocumented schema-compatibility assumption was found — the only three schemas handled are `DSNet`, `CA-SUM`, `VASNet-XAI-SUM`, matching what's claimed everywhere else in the documentation.

This independently confirms (not merely restates) the "pure orchestration" claim already made in `ARCHITECTURE.md`'s Phase 2 addendum.

## Task D — This write-up

This report is the write-up itself, delivered alongside `PHASE4_COMBO_COMPARISON.csv` and `PHASE4_PER_VIDEO_RESULTS.json` as the underlying evidence.

---

## Overall Phase 4 status

**All 4 tasks are COMPLETE.** The packaged `openuvs` CLI has now been validated against your own pre-existing research pipeline across every combination it produced (30/30, 225/225 videos, exact match), tested against 8 realistic failure modes (all handled cleanly), and independently code-audited (confirmed to add no new scientific logic).

## What this does NOT establish

- This is Linux-VM (bridged) evidence, not native-macOS evidence — see the note at the top. If the manuscript's reproducibility claims require native-environment evidence specifically, re-running `phase4_validation_sweep.py` on your Mac and pasting the output would close that gap.
- This validates that the **packaged CLI reproduces your existing pipeline's own numbers** — it does not re-derive or independently re-validate the underlying scientific formulas themselves (those were already frozen and are out of scope here, per your standing restriction against new scientific logic).
- No new dataset, method, or split beyond what Stage 8D Experiment 1 already produced was evaluated.
