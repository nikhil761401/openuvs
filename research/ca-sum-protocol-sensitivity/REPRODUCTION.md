# Reproduction guide

Three levels, from cheapest to most complete. Replace paths with your own.

## Level 1: re-derive tables and figures from the stored results (no data needed)

```
cd research/ca-sum-protocol-sensitivity/scripts
python verify_reported_numbers.py --results ../results --out ../figures/source_data
python build_paper_figures.py --results ../results --out ../figures
```

Requires Python 3.10 or later with NumPy and Matplotlib. `verify_reported_numbers.py` exits with a non-zero status if any reported number differs from the stored CSVs.

## Level 2: re-derive the reference diagnostics (needs the SumMe and TVSum HDF5 files)

```
python reference_alignment_diagnostics.py --h5-dir <folder with eccv16_dataset_summe_google_pool5.h5 and eccv16_dataset_tvsum_google_pool5.h5> --results ../results --out ../results/reference_alignment_diagnostics.json
```

The datasets are not distributed here. Obtain them from their authors and check their terms. Requires h5py.

## Level 3: re-run the experiments (needs the original project layout)

The scripts in `scripts/stage9_as_executed/` import frozen Stage 8 research code and read the stored CA-SUM prediction files, the seed registry, the HDF5 files and the XAI-SUM split files. They expect this layout, which is not part of this repository:

```
<project>/
  5 Dataset/Datasets in h5 - SumMe, TVSum/eccv16_dataset_{summe,tvsum}_google_pool5.h5
  4 Repo/XAI-SUM-main/data/splits/{summe,tvsum}_splits.json
  outputs/stage8b_por_poh/             (frozen scoring code)
  outputs/stage8b1_statistical_amendment/SEED_REGISTRY.csv
  outputs/stage8d_experiment1/         (frozen scoring code, stored CA-SUM predictions)
  outputs/stage9_casum_protocol_sensitivity/scripts/   (copy of scripts/stage9_as_executed/)
```

Commands, in the order they were run (each writes only inside `outputs/stage9_casum_protocol_sensitivity/`). The control gate must pass first; every later script refuses to run otherwise.

```
python make_manifests.py                                   # Gate 1: hashes of the original files and inputs
python verify_controls.py                                  # Gate 2: control reproduction, stops on any difference
python run_budget.py --budget 0.10                         # Experiment 4
python run_budget.py --budget 0.15
python run_budget.py --budget 0.20
python run_budget.py --budget 0.30
python run_random.py --trials 100                          # Experiment 5
python run_random.py --trials 1000
python run_random_chunked.py --trials 10000 --parts SumMe:0,SumMe:1,SumMe:2          # resumable parts
python run_random_chunked.py --trials 10000 --parts SumMe:3,SumMe:4,TVSum:0,TVSum:1
python run_random_chunked.py --trials 10000 --parts TVSum:2,TVSum:3,TVSum:4
python run_segmentation.py                                 # Experiment 3 (benchmark and fixed-length)
python split_consistency.py                                # overlap and Jaccard tables
python make_final_tables.py                                # results.csv, summary_tables.csv
python verify_integrity.py                                 # 941 original files unchanged
```

The grouping of the chunked parts above is an example; the logs in `manifests/logs/` show the grouping that was used, and any grouping gives the same parts. Results should match the stored CSVs bit for bit on the same platform; differences on other platforms are possible and, if found, should be reported.

## Optional audits (read-only)

The trial-integrity audit needs the Stage 9 output folder that holds the stored arrays and is not part of a fresh clone:

    python3 -I scripts/verify_trial_integrity.py --stage9 "$STAGE9_DIR" --seeds configs/seeds.csv --out results/trial_integrity_audit.json

The independent re-execution of the random baseline (a separate C knapsack and F1 kernel; needs gcc, NumPy and h5py) is run once per trial count:

    python3 scripts/independent_audit/independent_trial_audit.py --h5-dir H5DIR --splits-dir SPLITS_DIR --seeds configs/seeds.csv --stored "$STAGE9_DIR/02_random_baseline/trials_10000/trials" --trials 10000 --out results/independent_trial_audit_10000.json

The check of every number quoted in the manuscript's Section X against the stored CSVs is `python3 scripts/verify_section_x_numbers.py --results results --out results/section_x_number_check.txt` (137 checks, all pass).

The dataset provenance check needs the HDF5 files and the CA-SUM repository's RAR archives, plus `unrar-cffi`:

    python3 -I provenance/scripts/verify_dataset_provenance.py --h5-dir H5DIR --casum-data CASUM_DATA --xai-data XAI_DATA --out provenance/results
