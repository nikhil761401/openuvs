# Experiment configuration template

**There is no `--config` file flag or persisted experiment-configuration
loader in the current CLI.** `openuvs score` takes its configuration as
command-line flags, one video at a time (see the root `README.md`'s CLI
reference). This template is a plain worksheet for planning a batch of
invocations by hand (or scripting a loop over it yourself) — it is not
consumed by any OpenUVS command.

```yaml
# experiment_configuration.template.yaml — fill in per video/method you plan to score.
# This file is NOT read by openuvs; it's a planning worksheet.

dataset: SumMe              # SumMe | TVSum
partition_family: DSNet     # must match your prediction's method schema
split_index: 0              # which split's seed-registry row / reference split applies
method_schema: DSNet        # DSNet | CA-SUM | VASNet-XAI-SUM
video_id: video_22
h5_path: /path/to/eccv16_dataset_summe_google_pool5.h5
prediction_path: /path/to/video_22_raw_pred.npz

# One of these two (mutually exclusive, exactly one required by the CLI):
algorithm1_seed: 31270001
# seed_registry_path: /path/to/SEED_REGISTRY.csv

# Optional overrides (omit to use the frozen defaults):
eval_metric: null    # avg | max — auto-derived from dataset if omitted
n_trials: null        # defaults to 100
proportion: null      # defaults to 0.15

output_path: result.json
```

For scoring many videos, write a small script that reads a table like
this (CSV, YAML, whatever fits your workflow) and shells out to
`openuvs score` once per row — see `Phase 4 (Validation and Release Evidence)/scripts/phase4_validation_sweep.py`
in this repository for a real, working example of exactly that pattern
(used for this project's own 225-video validation sweep).
