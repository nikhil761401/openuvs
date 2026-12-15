# Evaluation Protocol

## Why this exists

Two papers can both report "F1 = 0.52 on SumMe" and mean different
things by it: different train/test splits, a different convention for
averaging against multiple human annotators (max vs. average), a
random-baseline comparison computed with a different, unreported seed,
or none at all. OpenUVS documents its default conventions and applies them
consistently. Explicit overrides are permitted and recorded, so a result it
reports can be checked against its own inputs and compared against
another result it reports.

## The five reported quantities

For one video:

- **S**, the method's own keyshot F1 score against the (aggregated)
  human reference.
- **F**, a random-baseline F1 score: a knapsack-based random keyshot
  selection, repeated `n_trials` times (default 100) at a given
  `proportion` of the video's length (default 0.15), averaged.
- **H**, a leave-one-out human-reference upper bound: each human
  annotator's summary is scored against the other annotators' summaries,
  and aggregated.
- **PoR** ("Performance over Random"): `S / F * 100`.
- **PoH** ("Performance over Human"): `S / H * 100`.

Both PoR and PoH raise a clear error (reported as `PoR_error`/`PoH_error`
in the JSON result, never a silently wrong number) if their denominator
is exactly zero.

## Evaluation-metric convention (avg vs. max)

Each dataset has one documented convention for how a method's score is
aggregated against multiple human annotators:

- **SumMe → max** (score against the best-matching annotator)
- **TVSum → avg** (score averaged across annotators)

This is auto-derived from `--dataset` via
`human_reference_aggregation.eval_metric_for_dataset()`. You can override
it explicitly with `--eval-metric {avg,max}`; an unrecognized dataset
with no override is a hard error, never a silent guess.

## What's configurable vs. fixed

- **Fixed by default, and always recorded**: the per-dataset
  aggregation convention above (unless you explicitly override it), and
  the exact formulas for S, F, H, PoR, PoH.
- **Explicit, overridable flags**: `--eval-metric`, `--n-trials`,
  `--proportion`. Every evaluation records which values were actually used
  (the result JSON carries `eval_metric` and `n_trials`; the printed
  summary also shows `proportion`), so a deviation from the defaults is
  visible and traceable, not silently applied.
- **Required, not defaulted**: the random-baseline seed
  (`--algorithm1-seed` or `--seed-registry`); there is no "no seed"
  path; one of the two is mandatory.

## Reproducibility auditing

`openuvs score` is a single-video orchestration command; it does not
itself invoke the separate Reproducibility Auditor (`openuvs audit`),
which audits a whole-run provenance record across 5 dimensions
(dimensions 4-5 are permanently `INDETERMINATE` by design). See
[`reproducibility.md`](reproducibility.md).

## Scientific foundations

The evaluation conventions implemented here build on the standard-split
and random-baseline practices discussed in prior UVS evaluation work,
notably Otani et al. (2019) and Apostolidis et al. (2020); OpenUVS does
not introduce new evaluation mathematics of its own; see
[`../ARCHITECTURE.md`](../Phase%201%20%28Core%20Toolkit%20and%20Packaging%29/ARCHITECTURE.md) for exactly which functions
are ported from this project's own earlier research pipeline, and
[`../THIRD_PARTY_NOTICES.md`](../Phase%204%20%28Validation%20and%20Release%20Evidence%29/THIRD_PARTY_NOTICES.md) for the
still-open question of their ultimate upstream provenance.
