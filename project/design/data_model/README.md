# OpenUVS Core Data Model (Design)

## RunRecord
Represents one evaluation run.
- `run_id`: str (UUID)
- `method_name`: str (e.g. "DSNet", "CA-SUM", "VASNet-XAI-SUM")
- `dataset_name`: str (e.g. "SumMe", "TVSum")
- `protocol_fingerprint`: ProtocolFingerprint (see below)
- `metrics`: MetricResult (see below)
- `provenance`: ProvenanceRecord (see below)
- `created_at`: ISO-8601 timestamp (generation time, never backdated —
  binding per this project's governance rules)

## ProtocolFingerprint
Carries the fields this project's own Stage 8F
`OPENUVS_PROTOCOL_FINGERPRINT_SCHEMA.json` already defines, unchanged:
- `partition_family`: str (e.g. "dsnet_own", "ca_sum_vasnet_shared")
- `split_index`: int (0–4)
- `aggregation_convention`: "avg" | "max" | null (null = not recorded,
  triggers INSUFFICIENT PROTOCOL INFORMATION in the classifier)
- `random_baseline_trials`: int | null
- `random_baseline_seed`: int | null (sourced to the seed registry
  when present)
- `metric_definitions`: list[str] (e.g. ["F1", "PoR", "PoH"])

## MetricResult
- `f1`: float
- `por`: float | null
- `poh`: float | null
- `uncertainty`: UncertaintyEstimate | null (see below)

## UncertaintyEstimate
- `kind`: "random_baseline_bootstrap" | "aggregation_sensitivity"
  (never a bare "uncertainty" — the kind must always be stated,
  because this project's governance rule requires these sources never
  be conflated)
- `point_estimate`: float
- `ci_lower`: float | null
- `ci_upper`: float | null
- `n_resamples`: int | null

## ProvenanceRecord
- `dataset_split_hash`: str (SHA-256)
- `checkpoint_hash`: str (SHA-256) | null
- `environment_fingerprint`: dict | null (package versions, Python
  version — NOT YET DESIGNED in detail; flagged as a Part G "new
  implementation required" item)

## CompatibilityVerdict
- `run_id_a`, `run_id_b`: str
- `label`: "DIRECTLY_COMPARABLE" | "CONDITIONALLY_COMPARABLE" |
  "NOT_DIRECTLY_COMPARABLE" | "INSUFFICIENT_PROTOCOL_INFORMATION"
- `rationale`: str (must cite the specific fingerprint field(s) that
  drove the classification)
- `scope_disclaimer`: str (a fixed string, always present, stating
  that this label is a protocol-matching claim only — never implies
  scientific equivalence; see `OPENUVS_MVP_REQUIREMENT_FREEZE.md`)
