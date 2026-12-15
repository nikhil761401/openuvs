# Interpreting Results

Every `openuvs score` run prints a human-readable summary and, with
`--output PATH`, writes the full result as JSON. Here's what each field
means, using a real example from this project's own validation evidence
(`Phase 2 (Video Evaluation and CLI Scoring)/examples/example_results/video_22_DSNet_SumMe_result.json`):

```json
{
  "S": 0.4734111543450064,
  "F": 0.37419848440343983,
  "H": 0.46247478248467633,
  "PoR": 126.51338102016496,
  "PoH": 102.36474987924178,
  "PoR_error": null,
  "PoH_error": null,
  "eval_metric": "max",
  "algorithm1_seed": 31270001,
  "n_trials": 100,
  "n_frames": 5178,
  "n_segments": 35,
  "n_annotators": 15,
  "h5_file_sha256": "...",
  "prediction_file_sha256": "...",
  "video_id": "video_22",
  "dataset": "SumMe",
  "method": "DSNet",
  "partition_family": "DSNet",
  "split_index": 0,
  "module_version": "1.0.0",
  "generated_at": "2026-12-11T09:49:45.995753+00:00"
}
```

| Field | Meaning |
|---|---|
| `S` | Your method's own keyshot F1 against the human reference. |
| `F` | Random-baseline F1 (see `evaluation-protocol.md`). |
| `H` | Human-reference upper bound. |
| `PoR` | `S / F * 100`: how your method compares to chance. Above 100 means better than random. |
| `PoH` | `S / H * 100`: how your method compares to the human ceiling. |
| `PoR_error` / `PoH_error` | Non-null only if the corresponding denominator (`F` or `H`) was exactly zero, in which case `PoR`/`PoH` itself is `null` and this field names why. |
| `eval_metric` | Which aggregation convention was actually used (`avg` or `max`), auto-derived or your override. |
| `algorithm1_seed`, `n_trials` | The exact random-baseline seed and trial count used, needed to reproduce `F`. |
| `n_frames`, `n_segments`, `n_annotators` | Counts read from the HDF5 reference data for this video. |
| `h5_file_sha256`, `prediction_file_sha256` | SHA-256 of the exact input files scored, lets you verify this result was produced from the files you think it was. |
| `module_version` | The version of the metric-engine module that produced this result. |
| `generated_at` | UTC timestamp of when the result was produced. |

## A quick sanity read

- `PoR` well above 100 and `PoH` well below 100 is the typical, expected
  pattern for a reasonable method: clearly better than random, still
  below the human ceiling.
- A near-zero `PoR`/`PoH` difference from run to run with the same seed
  confirms determinism (see `reproducibility.md`).
