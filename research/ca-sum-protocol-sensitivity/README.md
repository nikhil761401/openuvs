# CA-SUM protocol-sensitivity experiments (research artifacts)

This folder holds the research artifacts behind Experiments 3 to 5 of the UVS topical review manuscript (Sections IX and X): how the segmentation, the summary budget and the number of random-baseline trials change the F-measure, Performance over Random (PoR) and Performance over Human (PoH) of one released CA-SUM checkpoint family.

**Status.** These are research reproduction artifacts. They are not part of the OpenUVS package, are not installed with it, and are not a stable interface. The scripts were run with the frozen research scoring code of this project (Stage 8B and 8D), not through the `openuvs` command line. OpenUVS 1.0.0 has no fixed-length segmentation option, and equivalence of the `openuvs` command line to these runs at non-default budgets was not tested.

**Scope.** One released unsupervised checkpoint family (CA-SUM), SumMe and TVSum, five splits per dataset (the test sets overlap: SumMe 25 slots, 18 distinct videos; TVSum 50 slots, 34 distinct videos), no model retraining. Findings describe the evaluated checkpoints and conditions only. They do not rank methods. The experiments are not preregistered.

**Licensing.** OpenUVS is MIT licensed. CA-SUM code, checkpoints and weights are not covered by that licence: CA-SUM is under its authors' academic, non-commercial licence, and this folder contains no CA-SUM code or weights, only derived scores and tables. SumMe and TVSum are not included. See `Phase 4 (Validation and Release Evidence)/THIRD_PARTY_NOTICES.md`.

## Folder layout

| Path | Contents |
|---|---|
| `configs/` | Budgets, trial counts, segmentation specification, seed table (`seeds.csv`), execution environment |
| `scripts/stage9_as_executed/` | The ten Stage 9 scripts exactly as executed (they need the original project layout, see `REPRODUCTION.md`) |
| `scripts/verify_reported_numbers.py` | Re-derives every reported number from `results/` and writes `figures/source_data/` |
| `scripts/build_paper_figures.py` | Draws the two paper figures from `results/` |
| `scripts/reference_alignment_diagnostics.py` | Post hoc diagnostics on the stored reference summaries (needs the HDF5 files) |
| `results/` | Per-video, per-split and summary CSVs for every condition, segment boundaries, overlap tables, control reproduction |
| `figures/` | `fig_segmentation_sensitivity` and `fig_budget_sensitivity` (PNG and PDF) and `source_data/` |
| `manifests/` | SHA-256 manifests of the Stage 9 outputs and of the 941 original Stage 8 files, configuration manifest, run manifests, execution logs |
| `reports/` | Execution report, post-execution audit, Gate 1 report, plan and segmentation specification |

## Main results (means over five splits; native aggregation)

Budget sensitivity (benchmark segmentation, 100 trials; the 15% row is the control and equals Experiment 1). The highest S in each dataset is the highest of the tested budgets, not an optimal budget.

| Dataset | Budget | S | F | PoR | PoH |
|---|---|---|---|---|---|
| SumMe | 10% | 0.4254 | 0.3984 | 107.2 | 77.1 |
| TVSum | 10% | 0.5558 | 0.4331 | 128.4 | 101.0 |
| SumMe | 15% | 0.5107 | 0.4148 | 123.2 | 93.0 |
| TVSum | 15% | 0.6134 | 0.4637 | 132.3 | 111.5 |
| SumMe | 20% | 0.4799 | 0.4160 | 115.5 | 87.3 |
| TVSum | 20% | 0.6235 | 0.4646 | 134.2 | 113.3 |
| SumMe | 30% | 0.4495 | 0.4045 | 111.2 | 81.6 |
| TVSum | 30% | 0.5758 | 0.4331 | 133.0 | 104.7 |

Segmentation sensitivity (15% budget, 100 trials; fixed-length segments have the same count as the benchmark segments).

| Dataset | Segmentation | S | F | PoR | PoH |
|---|---|---|---|---|---|
| SumMe | benchmark | 0.5107 | 0.4148 | 123.2 | 93.0 |
| SumMe | fixed | 0.4051 | 0.3473 | 117.2 | 73.4 |
| TVSum | benchmark | 0.6134 | 0.4637 | 132.3 | 111.5 |
| TVSum | fixed | 0.1621 | 0.1424 | 113.9 | 29.3 |

Random-baseline trial count (15% budget, benchmark segmentation).

| Dataset | Trials | F | PoR | SD of PoR across splits |
|---|---|---|---|---|
| SumMe | 100 | 0.4148 | 123.16 | 5.43 |
| TVSum | 100 | 0.4637 | 132.28 | 2.42 |
| SumMe | 1,000 | 0.4146 | 123.13 | 3.83 |
| TVSum | 1,000 | 0.4663 | 131.55 | 2.99 |
| SumMe | 10,000 | 0.4152 | 122.96 | 3.85 |
| TVSum | 10,000 | 0.4666 | 131.48 | 2.86 |

PoR here is the mean of the split-level PoR values. In the TVSum file all 16,894 annotator-summary transitions coincide with a benchmark segment start (SumMe: 32 of 3,860), see `results/reference_alignment_diagnostics.json`. This is a post hoc diagnostic and a candidate explanation, not a tested cause.

## Verification status

- The control (15% budget, benchmark segmentation, 100 trials) reproduced all ten stored Experiment 1 split results bit for bit before any new condition was run (`results/control_reproduction/`).
- The 10,000-trial baseline was produced by `run_random_chunked.py` (resumable parts). Its first 100 trials equal the control in 75 of 75 videos, and statistics recomputed from the stored trial arrays matched. A separate re-implementation (`scripts/independent_audit/`, report `reports/INDEPENDENT_TRIAL_AUDIT.md`) reproduced all 750,000 stored trial values (75 units by 10,000 trials) to within 3.3e-16. It shares only the NumPy generator, the registered seeds and the HDF5 files with the original code, and it is by the same author.
- The Stage 9 outputs hash to `manifests/STAGE9_OUTPUT_SHA256.txt`; the 941 original Stage 8 files were unchanged (`manifests/ORIGINAL_OUTPUTS_SHA256_PRE.txt`).
- Executed on a Linux virtual machine (aarch64, Python 3.10.12, NumPy 2.2.6, h5py 3.16.0). No native macOS reproduction is claimed.

## Known limitations

One checkpoint family, two datasets, five dependent splits; one variation at a time from a single control; one fixed-length construct and one budget grid; the origin of the reference summaries in the HDF5 files was not traced; `configuration_manifest.json` and `experiment_plan.md` record the Gate 1 state and are kept unedited (the later scripts `run_segmentation.py`, `run_random_chunked.py` and `make_final_tables.py` are covered by `STAGE9_OUTPUT_SHA256.txt`).

## Provenance, licence record and integrity audit (N2)

- `provenance/DATASET_PROVENANCE.md`: origin of the two HDF5 files, with SHA-256 hashes; scripts in `provenance/scripts/`, outputs in `provenance/results/`.
- `provenance/LICENSING_RECORD.md`: licence and redistribution status of every asset, and the open items.
- `provenance/PERMISSION_REQUEST_DRAFTS.md`: drafts for review. Nothing was sent.
- `reports/TRIAL_INTEGRITY_AUDIT.md`: audit of the 100, 1,000 and 10,000-trial records.
