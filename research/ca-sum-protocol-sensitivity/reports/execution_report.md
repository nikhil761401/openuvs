# Stage 9 execution report: CA-SUM protocol sensitivity (measured results)

Executed on a Linux VM, not native macOS: Linux 6.8.0-149 aarch64, Python 3.10.12, NumPy 2.2.6, h5py 3.16.0, PyYAML 6.0.4, CPU only, 2026-12-17. Native macOS reproduction is NOT claimed. No package was installed. All outputs are under `outputs/stage9_casum_protocol_sensitivity/`.

## Gate results
| Gate | Result |
|---|---|
| 1 Audit and isolation | done, 941 original files hashed before any run |
| 2 Control reproduction | **PASS**: 10 splits, 75 videos, max abs difference 0.0, bit-identical for S, F, H (per video and per split) and PoR, PoH (per split); seeds equal registry; HDF5, 75 prediction and 10 checkpoint hashes match the frozen records |
| 3 Budget | executed, 0 empty or infeasible summaries |
| 4 Random trials | executed 100, 1000, 10000; first 100 trials identical to control for every video at 1000 and 10000 (75/75 each) |
| 5 Fixed-length (Option A) | executed |
| 6 Consistency, Jaccard | executed |
| Integrity after all runs | changed 0, removed 0, added 0 over the 941 original files |

The 15 percent budget run, the 100-trial run and the benchmark-segmentation run are each bit-identical to the Gate 2 control (`05_final_report/control_equivalence_check.csv`).

## Split-level results, mean over the 5 splits (SD across splits, CV)
SD is sample SD (n = 5). Test sets are not disjoint, so these SDs describe variation across overlapping random hold-outs, not independent samples.

### Experiment 1: summary budget (H does not depend on the budget)
| Dataset | Budget | S | F | PoR | PoH |
|---|---|---|---|---|---|
| SumMe | 10% | 0.4254 (0.0504, 11.8%) | 0.3984 (0.0285) | 107.2 (15.2, 14.2%) | 77.1 (6.9) |
| SumMe | 15% control | 0.5107 (0.0378, 7.4%) | 0.4148 (0.0266) | 123.2 (5.4, 4.4%) | 93.0 (8.7) |
| SumMe | 20% | 0.4799 (0.0379, 7.9%) | 0.4160 (0.0231) | 115.5 (8.8, 7.6%) | 87.3 (6.5) |
| SumMe | 30% | 0.4495 (0.0267, 5.9%) | 0.4045 (0.0230) | 111.2 (5.6, 5.1%) | 81.6 (2.3) |
| TVSum | 10% | 0.5558 (0.0228, 4.1%) | 0.4331 (0.0174) | 128.4 (3.4, 2.7%) | 101.0 (1.0) |
| TVSum | 15% control | 0.6134 (0.0231, 3.8%) | 0.4637 (0.0147) | 132.3 (2.4, 1.8%) | 111.5 (1.9) |
| TVSum | 20% | 0.6235 (0.0197, 3.2%) | 0.4646 (0.0140) | 134.2 (2.6, 1.9%) | 113.3 (1.8) |
| TVSum | 30% | 0.5758 (0.0124, 2.2%) | 0.4331 (0.0115) | 133.0 (2.0, 1.5%) | 104.7 (2.4) |

Observed ranges: PoR was above 100 in every split and budget except SumMe at 10% (split 1: 96.4, split 3: 88.8). On SumMe, S and PoR are highest at the 15% budget and lower at 10%, 20%, 30%; on TVSum PoR varies by about 6 points across budgets (128 to 134). Selected fraction averaged 0.098, 0.148, 0.198, 0.298 of frames. Frame-level Jaccard of the selected summaries against the 15% control: 10% budget SumMe 0.597, TVSum 0.617; 20% 0.623, 0.703; 30% 0.488, 0.492 (per-video means; minima 0.141 SumMe at 20%, 0.285 TVSum at 10%).

### Experiment 2: random-baseline trials (registered seeds only, S unchanged)
| Dataset | Trials | F mean over splits | PoR mean (SD, CV) | PoR range |
|---|---|---|---|---|
| SumMe | 100 | 0.4148 | 123.16 (5.43, 4.4%) | 119.4 to 132.7 |
| SumMe | 1,000 | 0.4146 | 123.13 (3.83, 3.1%) | 120.9 to 129.9 |
| SumMe | 10,000 | 0.4152 | 122.96 (3.85, 3.1%) | 120.6 to 129.7 |
| TVSum | 100 | 0.4637 | 132.28 (2.42, 1.8%) | 129.1 to 134.6 |
| TVSum | 1,000 | 0.4663 | 131.55 (2.99, 2.3%) | 127.4 to 134.4 |
| TVSum | 10,000 | 0.4666 | 131.48 (2.86, 2.2%) | 127.2 to 134.2 |

Per-split F at 10,000 trials changed from the 100-trial value by at most 0.0095 (SumMe split 3: F 0.4150 to 0.4245, PoR 132.7 to 129.7). Within a split, the SD of the split-level F across trials was 0.043 to 0.049 (SumMe) and 0.021 to 0.030 (TVSum) at 10,000 trials. Per-trial minima and maxima are in `02_random_baseline/trials_*/per_split.csv`.

### Experiment 3: fixed-length segmentation (Option A, budget 15%, 100 trials, random baseline on the same fixed segments)
Benchmark segment count equals fixed segment count in 75 of 75 videos; the last partial segment had 97 to 148 frames. No empty or infeasible summary.
| Dataset | Segmentation | S | F | PoR | PoH |
|---|---|---|---|---|---|
| SumMe | benchmark | 0.5107 | 0.4148 | 123.2 | 93.0 |
| SumMe | fixed-length | 0.4051 (SD 0.0837) | 0.3473 | 117.2 (SD 25.9) | 73.4 |
| TVSum | benchmark | 0.6134 | 0.4637 | 132.3 | 111.5 |
| TVSum | fixed-length | 0.1621 (SD 0.0390) | 0.1424 | 113.9 (SD 27.9) | 29.3 |

Per video, S was lower under fixed-length segmentation in 18 of 25 SumMe videos (mean difference -0.106) and in 50 of 50 TVSum videos (mean difference -0.451). SumMe split 3 fell from S 0.551 to 0.264 (PoR 132.7 to 71.9). Jaccard against the benchmark 15% summaries: SumMe mean 0.109, TVSum 0.116.
**Diagnostic that bears on interpretation (measured):** in the TVSum HDF5 file, 16,894 of 16,894 annotator-summary transitions (100%) fall exactly on benchmark segment start frames; in SumMe 32 of 3,860 (0.8%). The TVSum reference summaries are therefore built on the benchmark segmentation. The fixed-length F of 0.142 for TVSum is close to the annotators' mean summary density (0.148), i.e. chance level. The TVSum fixed-length result mainly reflects that the reference is tied to the benchmark boundaries, so it should not be read as model fragility on its own. This is a statement about the evaluation, supported by these counts; the cause (how the file was constructed) was not traced to a source document.

### Experiment 4: split-level consistency and overlap
- Test sets are not disjoint: SumMe 25 test slots contain 18 unique videos (6 videos appear in more than one split); TVSum 50 slots contain 34 (13 videos). Splits are overlapping random hold-outs.
- Dispersion across splits at the control: SumMe S 0.5107 (SD 0.0378, CV 7.4%, range 0.451 to 0.551), PoR 123.2 (CV 4.4%); TVSum S 0.6134 (SD 0.0231, CV 3.8%, range 0.596 to 0.652), PoR 132.3 (CV 1.8%). The full table (all metrics, conditions) is `04_split_consistency/split_consistency_table.csv`.
- Cross-split overlap of the same video's 15% summaries (descriptive; different checkpoints): SumMe 8 pairs, Jaccard mean 0.761 (0.396 to 1.000); TVSum 19 pairs, mean 0.818 (0.513 to 1.000).

## Deviations and caveats (all)
1. Environment is a Linux aarch64 VM; no native macOS run.
2. The 10,000-trial run was launched in the background twice and was stopped by the environment before producing output; no partial files were left. It was then run with `run_random_chunked.py` (same computation, resumable in chunks) instead of `run_random.py`; the 100 and 1000 runs used `run_random.py`.
3. Gate 5 script was written after your approval; it was not written at Gate 1.
4. In `CASUM_Stage9_Readonly_Audit_and_Execution_Plan.md` the TVSum split 4 control H was rounded as 0.582753; the stored value is 0.58275226 (0.582752).
5. Per-video PoR and PoH are derived values for reporting; split PoR and PoH use split means.
6. SDs and CVs use 5 overlapping splits and are descriptive; no significance claim is made.
7. Conclusions apply to the released CA-SUM checkpoints evaluated here.

## Integrity
SHA-256 of every Stage 9 output is in `05_final_report/STAGE9_OUTPUT_SHA256.txt`. Original manifest: `00_protocol/ORIGINAL_OUTPUTS_SHA256_PRE.txt` (941 files); `verify_integrity.py` after the final run: changed 0, removed 0, added 0.
