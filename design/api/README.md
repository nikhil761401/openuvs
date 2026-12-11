# Module API Contracts (Signatures Only — No Implementation)

Each entry gives the proposed function/class signature and docstring.
None of these are implemented; writing the body is future,
separately-approved work.

## Module 1 — Dataset registry
```
class DatasetRegistry:
    def register_split(self, dataset_name: str, partition_family: str,
                        split_definitions: list[list[str]]) -> str:
        """Hash each split's video-ID set; return a provenance hash.
        Raises ValueError if a video ID appears in more than one fold
        of the same split (coverage/overlap error within one family)."""

    def check_disjoint(self, family_a: str, family_b: str) -> bool:
        """True iff no video ID is shared between the two families
        at any split index. Mirrors outputs/stage8a_preflight/
        SPLIT_OVERLAP_MATRIX.csv's existing verified computation."""
```

## Module 2 — Prediction import
```
def import_predictions(path: str, method_schema: str) -> NormalizedScores:
    """Load a method's native output file (h5, for the 3 schemas this
    project supports) and return frame/segment-level normalized scores.
    Raises PredictionFormatError on malformed input (new behavior —
    the underlying research script, real_data_scoring.py, assumes
    well-formed input and has no such check)."""
```

## Module 3 — Protocol configuration
```
def build_fingerprint(run_metadata: dict) -> ProtocolFingerprint:
    """Populate a ProtocolFingerprint from run metadata; any field not
    present in run_metadata is recorded as null, never guessed."""

def classify_compatibility(fp_a: ProtocolFingerprint,
                            fp_b: ProtocolFingerprint) -> CompatibilityVerdict:
    """Apply the 4-level classification rules from
    OPENUVS_COMPATIBILITY_RULES.md. Always populates scope_disclaimer.
    NOT YET IMPLEMENTED ANYWHERE — this is the single largest net-new
    logic component in the whole MVP (see OPENUVS_MVP_REQUIREMENT_FREEZE.md)."""
```

## Module 4 — Metric engine

**IMPLEMENTED** as `src/openuvs/metric_engine.py` (see
`ARCHITECTURE.md`'s Module 4 addendum and `KNOWN_LIMITATIONS.md` items
15-21 for the full disclosure). The signature-only proposal below
predates implementation and contained two confirmed inaccuracies,
flagged by the prior read-only Module 4 audit and left uncorrected
here deliberately (original proposal preserved for history, per this
document's own stated nature — "Signatures Only — No Implementation"
historically):
`compute_por()`/`compute_poh()` are not the real function names in
`outputs/stage8b_por_poh/por_poh.py` (they are `por()`/`poh()`), and
`compute_human_upper_bound_f1()` actually lives in
`outputs/stage8d_experiment1/scripts/real_data_scoring.py`, not in
Stage 8B at all.

The ACTUAL implemented interface does not take `NormalizedScores` as
input at all (Part B3 of the authorizing brief: `NormalizedScores`
cannot supply S/F/H, so Module 4 cannot require it as its sole input).
Instead:

```
@dataclass
class VideoMetricRecord:
    video_id: str; dataset: str; method: str; partition_family: str
    split_index: int; S: float; F: float; H: float; eval_metric: str
    algorithm1_seed: int | None = None; n_trials: int | None = None
    n_frames: int | None = None; n_segments: int | None = None
    n_annotators: int | None = None
    h5_file_sha256: str | None = None
    prediction_file_sha256: str | None = None
    prediction_file: str | None = None

def compute_video_metric(record: VideoMetricRecord) -> VideoMetricResult:
    """Compute PoR/PoH for one video from its already-supplied S/F/H.
    Raises MetricInputError on any invalid field; a zero F or H
    degrades to PoR=None/PoH=None plus a populated *_error string
    (the one documented exception - see metric_engine.py)."""

def aggregate_split(records: list[VideoMetricRecord]) -> SplitMetricResult:
    """Aggregate same-(dataset,method,partition_family,split_index)
    records: mean(S)/mean(F)/mean(H), THEN PoR/PoH - never mean of
    per-video ratios. Rejects (raises) on any invalid or mixed-
    population record - no silent partial exclusion."""
```

Both functions reuse `por_poh.py`'s formulas as a verbatim-ported
(not imported — see architecture note above) private layer, and both
were cross-checked against `por_poh.py` and `reference_impl.py`
directly (58 new tests, `tests/test_metric_engine.py`), plus a
30/30-match historical comparison against every real, already-saved
Stage 8D `metrics/*.json` split-level result (see
`KNOWN_LIMITATIONS.md` item 20). Human-reference aggregation (M5) and
random-baseline generation (M6) remain separate, unimplemented
dependencies — this implementation consumes their outputs (H and F)
and never computes them.

> **Disambiguation note (added during blueprint Module 5/6
> implementation):** the "Module 5" and "Module 6" below are THIS
> document's own MVP-register numbering (Sensitivity analysis;
> Reproducibility auditor, already implemented as `src/openuvs/
> audit.py`). A DIFFERENT pair of components — the separate,
> blueprint-numbered IEEE-manuscript design's "blueprint M5" (Human-
> Reference Aggregation) and "blueprint M6" (Random Baseline and
> Summary Budget) — has now been implemented as
> `src/openuvs/human_reference_aggregation.py` and
> `src/openuvs/random_baseline_engine.py` respectively. To avoid
> colliding with this document's own numbering, those two files are
> named for their blueprint identity only, never `module5.py`/
> `module6.py`. See `ARCHITECTURE.md`'s "Modules 5 & 6 addendum" for
> the full implementation disclosure. Nothing below this note was
> changed by that implementation — this document's own Module 5/6
> remain exactly as originally specified: signature-only, not
> implemented.

## Module 5 — Sensitivity analysis
```
def bootstrap_por_uncertainty(video_scores: list[float],
                               n_resamples: int,
                               seed: int) -> UncertaintyEstimate:
    """Thin wrapper over outputs/stage8e_strengthening/bootstrap.py's
    nested_bootstrap_por(). kind='random_baseline_bootstrap' always."""

def aggregation_sensitivity_sweep(run: RunRecord,
                                   conventions: list[str]) -> list[MetricResult]:
    """Re-score run under each convention in `conventions` (currently
    only 'avg'/'max' supported). Must reproduce the existing 30-row
    Experiment 2 table to 1e-9 tolerance, including the DSNet/SumMe
    split-4 +45.5% PoR outlier unaltered."""
```

## Module 6 — Reproducibility auditor
```
def audit_reproducibility(run_a: RunRecord, run_b: RunRecord) -> AuditResult:
    """Compare dataset_split_hash, checkpoint_hash, and
    environment_fingerprint between two runs claiming the same
    protocol. Returns per-field match/mismatch, never a single
    collapsed boolean (so a researcher can see exactly which
    provenance element diverged)."""
```

## Module 7 — Report generator
```
def generate_report(run: RunRecord,
                     compatibility: CompatibilityVerdict | None,
                     audit: AuditResult | None) -> str:
    """Render a Markdown report. Must always include: the
    random-baseline-vs-generalization-uncertainty distinction when any
    UncertaintyEstimate is present; the repeated-split descriptive-only
    restriction when any PoR/PoH value spans multiple splits; the
    scope_disclaimer verbatim when any CompatibilityVerdict is
    included. These are presence checks the test plan verifies, not
    exact-wording checks."""
```
