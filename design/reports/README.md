# Report Format Template (Design)

```markdown
# OpenUVS Run Report — <run_id>

**Method:** <method_name>  **Dataset:** <dataset_name>
**Partition family:** <partition_family>  **Split:** <split_index>

## Metrics
| Metric | Value |
|---|---|
| F1 | <f1> |
| PoR | <por> |
| PoH | <poh> |

## Uncertainty
<if uncertainty present: state kind explicitly, e.g.
"Random-baseline sampling uncertainty (nested bootstrap, N=<n_resamples>
resamples): 95% CI [<ci_lower>, <ci_upper>]. This addresses
random-baseline sampling uncertainty only — distinct from
model-generalization uncertainty.">

## Compatibility (if comparing to another run)
**Label:** <label>
**Rationale:** <rationale>
<scope_disclaimer, verbatim, always included when label is present>

## Reproducibility
<per-field match/mismatch table: dataset_split_hash, checkpoint_hash,
environment_fingerprint>

## Mandatory disclosures
- If split_index spans more than one value across the reported
  metrics: "The 5 standard splits are a repeated, non-independent
  hold-out regime; this report contains no inferential statistic
  across splits."
- If protocol approval status is referenced: sourced to
  METHODS_GOVERNANCE_STATEMENT.md's category, never stated as
  unqualified "approved."
```
