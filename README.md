
# OpenUVS

**An evaluation and reproducibility toolkit for Unsupervised Video Summarization (UVS).**

[![Website](https://img.shields.io/badge/Website-OpenUVS-blue?style=flat&logo=githubpages)](https://nikhil761401.github.io/openuvs/)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](#installation)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Official Website:** https://nikhil761401.github.io/openuvs/

Current release: **v0.5.0**. Last updated: 2026-12-11.

## What OpenUVS is

Two papers can both report "F1 = 0.52 on SumMe" and mean different things
by it: different train/test splits, a different convention for averaging
against multiple human annotators (max vs. average), a random-baseline
comparison computed with a different, unreported seed, or none at all.

OpenUVS is a Python package and command-line tool that takes a trained
UVS model's per-video predictions and scores them through one documented,
versioned evaluation pipeline, producing a standardized, self-verifying
report: the method's F1 (**S**), a random-baseline F1 (**F**), a
human-agreement upper bound (**H**), and the method's performance
relative to each (**PoR**, **PoH**) — together with the SHA-256 hash of
every input file and the exact random-baseline seed used, so a result can
be checked against its own inputs rather than simply trusted.

This README describes the current state of the package. For the
module-by-module development history (what was built in which stage,
and the native-verification evidence collected along the way), see
[`IMPLEMENTATION_CHANGELOG.md`](internal_archive/stage_reports/IMPLEMENTATION_CHANGELOG.md).

## What OpenUVS does

- **Dataset registration and file-integrity validation** (`register-dataset`, `validate-dataset`) — `src/openuvs/registry.py`
- **Prediction import and score normalization** for three supported schemas (`import`) — `src/openuvs/prediction_import.py`
- **Human-reference aggregation and upper-bound (H) computation** — `src/openuvs/human_reference_aggregation.py`
- **Random-baseline generation (F)**, summary-budget calculation, knapsack-based keyshot selection — `src/openuvs/random_baseline_engine.py`
- **Metric computation** — S, F, H, PoR, PoH, from per-video inputs — `src/openuvs/metric_engine.py`
- **Protocol fingerprinting and compatibility classification** (5-level scheme, with a structural scope disclaimer on every verdict) — `src/openuvs/protocol_configuration.py`
- **Sensitivity analysis** — nested-bootstrap PoR uncertainty, per-video aggregation-convention sweeps — `src/openuvs/sensitivity_analysis.py`
- **Provenance auditing** — explicit PASS / FAIL / INDETERMINATE outcomes across 5 dimensions — `src/openuvs/audit.py`
- **Single-video evaluation CLI** — `openuvs score`, the orchestration entry point that runs the full pipeline (import → reference read → S → F → H → PoR/PoH) for one video and reports the result — `src/openuvs/video_evaluation.py`, `src/openuvs/cli.py`

## What OpenUVS does not do

- **No multi-video experiment orchestration or persisted run registry.** `score` evaluates one video at a time from directly-supplied file paths; there is no `--run-id` workflow against a stored registry of runs. See the CLI reference below.
- **No separate report-generation system.** `score --output PATH`'s JSON output (the full result: S/F/H/PoR/PoH plus provenance) is this release's standardized, machine-readable report; there is no additional report-builder on top of it.
- **No browser-based evaluation interface.** This project's GitHub Pages site (`docs/index.html`) is a static landing/documentation page; it is not an interactive evaluation platform. Evaluation is performed locally through the CLI.
- **Three supported prediction schemas only**: `DSNet`, `CA-SUM`, `VASNet-XAI-SUM`. Compatibility with other method outputs has not been validated.
- **Public licensing of third-party-derived logic and dataset redistribution rights are still under review** — see [License and acknowledgements](#license-and-acknowledgements) below and [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

See [`KNOWN_LIMITATIONS.md`](KNOWN_LIMITATIONS.md) for the complete, itemized limitations list maintained across development.

## Supported scope

- **Prediction schemas**: `DSNet` (`.npz`, raw per-frame scores), `CA-SUM` (`.npy`, per-frame importance), `VASNet-XAI-SUM` (`.npy`, per-frame importance). See `PREDICTION_IMPORT_SPEC.md`.
- **Datasets validated against**: SumMe, TVSum (HDF5-backed reference data, `eccv16_dataset_*_google_pool5.h5` format).
- **Evaluation-metric convention**: auto-derived per dataset (SumMe → max, TVSum → avg) via `human_reference_aggregation.eval_metric_for_dataset()`, or overridable with `--eval-metric`.
- Support for additional methods, datasets, or protocols beyond this should not be assumed without separate validation.

## Installation

Requires Python 3.9+ (developed and tested on 3.12; see [`CONTRIBUTING.md`](CONTRIBUTING.md) for the versions covered by CI).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install .
```

This installs `numpy` and `h5py` as required runtime dependencies — `h5py` is required, not optional, because HDF5-based evaluation is part of the core workflow.

Verify the install:

```bash
python3 -c "import openuvs; print(openuvs.__version__)"
openuvs --help
```

## Quickstart

```bash
openuvs score \
  --h5 /path/to/eccv16_dataset_summe_google_pool5.h5 \
  --prediction /path/to/video_22_raw_pred.npz \
  --method-schema DSNet \
  --video-id video_22 \
  --dataset SumMe \
  --partition-family DSNet \
  --split-index 0 \
  --algorithm1-seed 31270001 \
  --output result.json
```

`score` prints a human-readable summary (S, F, H, eval_metric, PoR/PoH, seed,
n_trials, proportion, n_frames/n_segments/n_annotators, both file hashes) to
the terminal, then the full result as JSON; with `--output PATH` it also
writes that JSON to disk. That file **is** the standardized evaluation
report for this release.

## CLI reference

The installed `openuvs` command exposes five subcommands:

| Command | Purpose |
|---|---|
| `register-dataset` | Register a dataset directory into the Dataset Registry |
| `validate-dataset` | Validate a registered dataset's files against its manifest |
| `audit` | Run the Reproducibility Auditor against a provenance record |
| `import` | Import and normalize a prediction file for a supported schema |
| `score` | Evaluate one video's prediction against its HDF5 reference data and report S/F/H/PoR/PoH |

```
openuvs score \
  --h5 PATH --prediction PATH \
  --method-schema {DSNet,CA-SUM,VASNet-XAI-SUM} \
  --video-id ID --dataset NAME --partition-family NAME --split-index N \
  (--algorithm1-seed INT | --seed-registry PATH) \
  [--eval-metric {avg,max}] [--n-trials N] [--proportion P] \
  [--dataset-reference LABEL] [--output PATH]
```

Run `openuvs <command> --help` for command-specific options. `--algorithm1-seed`
and `--seed-registry` are mutually exclusive and one is required; `--seed-registry`
looks the seed up from a CSV via `random_baseline_engine.SeedRegistryReader` (an
exact, non-regenerated row lookup on dataset/partition_family/split_index).

## Output interpretation

Each `score` result reports:

- **S** — the method's own F1 against the (aggregated) human reference.
- **F** — a random-baseline F1, from a 100-trial (default) knapsack-based random keyshot selection.
- **H** — a leave-one-out human-reference upper bound.
- **PoR, PoH** — the method's performance relative to the random baseline and to the human upper bound, respectively.
- Provenance: SHA-256 of the HDF5 reference file and the prediction file, the seed used, `n_trials`, `proportion`, and counts of frames/segments/annotators.

## Validation

In a controlled comparison against this project's own existing research
pipeline's saved outputs (not an independent re-derivation of the
underlying evaluation formulas), the packaged `score` CLI reproduced all
**30** tested method × dataset × split combinations — 3 prediction
schemas (DSNet, CA-SUM, VASNet-XAI-SUM) × 2 datasets (SumMe, TVSum) × 5
splits each — across **225** total video evaluations (25 SumMe + 50
TVSum videos, each scored once per method, 3 methods), with 0 errors and
maximum absolute differences in S, F, and H of approximately
1.11 × 10⁻¹⁶ (double-precision floating-point machine epsilon). Eight
additional targeted robustness/edge-case checks (determinism,
seed-registry lookup, malformed-path and schema-mismatch handling,
incompatible dataset dimensions, and the required-seed-flag group) all
produced clean, specific error messages rather than silent incorrect
results.

This establishes implementation-level numerical agreement within the
tested scope (3 schemas, 2 datasets, 5 splits each); it does not by
itself constitute an independent proof of the underlying scientific
formulas, nor validation across schemas, datasets, or splits beyond
those tested. The validation run executed in a bridged Linux environment,
not the native macOS environment used for the rest of this project's
independent verification — see
[`PHASE4_VALIDATION_REPORT.md`](reports/phase4/PHASE4_VALIDATION_REPORT.md) for the full
methodology, evidence, and this distinction, and
[`PHASE4_COMBO_COMPARISON.csv`](reports/phase4/PHASE4_COMBO_COMPARISON.csv) /
[`PHASE4_PER_VIDEO_RESULTS.json`](reports/phase4/PHASE4_PER_VIDEO_RESULTS.json) for the
raw per-combination and per-video results.

## Architecture

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the directory layout, module
responsibilities, and data flow (its current-state summary is at the top
of that file; the remainder is the stage-by-stage architectural record).

## Reproducibility and provenance

Every evaluation records the SHA-256 of its input files and its exact
random-baseline seed, so a result can be checked against its own inputs.
`openuvs audit` runs the separate Reproducibility Auditor against a
whole-run provenance record across 5 dimensions (dimensions 4-5 are
permanently INDETERMINATE by design — see
[`REPRODUCIBILITY_AUDITOR_SPEC.md`](internal_archive/specs/REPRODUCIBILITY_AUDITOR_SPEC.md)).
`openuvs score` does not itself invoke the auditor; it displays only the
provenance fields a single-video result already carries.

## Known limitations

The full, itemized limitations list (including the historical
Stage-8D normalized-score oracle gap, and a disclosed real-data
compatibility test history) is maintained in
[`KNOWN_LIMITATIONS.md`](KNOWN_LIMITATIONS.md). The headline items as of
this release:

- Public licensing of third-party-derived logic is pending review (see below).
- Dataset redistribution rights for SumMe/TVSum have not been independently verified; no dataset files are included in this repository.
- `score` operates on one video at a time from direct file paths; there is no persisted multi-video run registry.
- Validation (see above) covers 3 schemas × 2 datasets × 5 splits; broader coverage has not been established.

## Citation

The manuscript describing this work is currently under peer review; no
publication to cite yet. See [`CITATION.cff`](CITATION.cff) for how to
cite the software itself in the meantime.

## License and acknowledgements

This repository is released under the [MIT License](LICENSE). Some
algorithmic logic in this package was ported from an existing research
pipeline (and, in turn, from published UVS method implementations);
source attribution and a review of each upstream component's own license
and notice-retention requirements are tracked in
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) — **that review is in
progress and not yet complete.** The MIT license on this repository's own
original code does not by itself establish redistribution rights over
ported third-party logic or over any dataset; see `THIRD_PARTY_NOTICES.md`
for the current state of that review.

## Directory map

- `src/openuvs/` — implemented package: `models.py`, `hashing.py`, `serialization.py`, `registry.py`, `audit.py`, `prediction_import.py`, `human_reference_aggregation.py`, `random_baseline_engine.py`, `metric_engine.py`, `protocol_configuration.py`, `sensitivity_analysis.py`, `video_evaluation.py`, `cli.py`, `store.py`.
- `tests/` — standard-library `unittest` test suite (one file per module, plus `fixtures.py` and an integration test).
- `docs/` — the GitHub Pages site (`index.html`) plus researcher documentation pages (getting started, evaluation protocol, input formats, supported methods, interpreting results, extending OpenUVS, reproducibility, FAQ).
- `examples/` — real, verified example CLI invocations (`example_commands/`) and example output (`example_results/`). No sample prediction/dataset files are bundled — see `examples/README.md`.
- `templates/` — minimal, text-only templates for a new prediction schema and an experiment configuration, pointing at the authoritative specs in `internal_archive/specs/`.
- `scripts/` — development/verification scripts used while building and validating this package (not part of the installed package).
- `reports/phase4/` — the Phase 4 scientific/technical validation evidence (225/225 videos, 30/30 combinations) referenced above.
- `design/` — original design-stage specifications (data model, API contracts, CLI workflow, report format, test specs); retained for historical reference now that the corresponding modules are implemented.
- `ARCHITECTURE.md`, `KNOWN_LIMITATIONS.md` — current architecture and the complete, itemized limitations list, both kept at the repository root since researchers and contributors need them directly.
- `internal_archive/` — historical stage/audit/closure reports (`stage_reports/`), native macOS/PyCharm independent test-run logs (`native_verification_logs/`), and detailed module specs (`specs/`) collected during development. Nothing here was deleted; it's kept for provenance but moved out of the way of a first-time researcher. See `internal_archive/README.md`.

## Running the tests

```bash
python3 -m unittest discover -s tests -t . -v
```

See [`TEST_PLAN.md`](internal_archive/specs/TEST_PLAN.md) for the full acceptance-test matrix and
[`IMPLEMENTATION_CHANGELOG.md`](internal_archive/stage_reports/IMPLEMENTATION_CHANGELOG.md) for historical
run logs (bridge-session and native) at each development stage.
