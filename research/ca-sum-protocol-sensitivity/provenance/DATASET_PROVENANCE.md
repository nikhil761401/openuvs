# Dataset provenance record (N2)

Scope: the two HDF5 reference files used by the Stage 8 and Stage 9 experiments,
`eccv16_dataset_summe_google_pool5.h5` and `eccv16_dataset_tvsum_google_pool5.h5`.
All numbers below are produced by the scripts in `provenance/scripts/` and stored in
`provenance/results/`. Nothing here changes any experiment or result.

## 1. Problem

The manuscript could not say where the HDF5 files came from. The experiments obtained them from a
Kaggle package whose licence field reads "Unknown", and the file contents (frame counts, change
points, reference summaries) had never been checked against an original source.

## 2. Root cause

The files were taken from a convenience mirror, not from a recorded original. Two facts were
missing: a byte-level link to a project that documents where the files came from, and an
independent check of what the reference summaries are.

## 3. Actual solution

1. Hash the files used in the experiments and compare them with the HDF5 files packed inside the
   data folders of two published repositories (CA-SUM and XAI-SUM, CERTH-ITI).
2. Check the internal structure of every video entry.
3. Rebuild the TVSum reference summaries from the original per-frame annotation file.
4. Compare frame counts with the local video files (informational only).

## 4. Implementation

| Script | Output |
|---|---|
| `provenance/scripts/verify_dataset_provenance.py` | `results/dataset_provenance_verification.json`, `results/h5_hash_comparison.csv`, `results/tvsum_user_summary_reconstruction.csv` |
| `provenance/scripts/check_video_frame_counts.py` | `results/video_frame_count_check.csv` (uses `results/h5_nframes.json`) |

## 5. Verification evidence

### 5.1 Byte identity with the CA-SUM and XAI-SUM repositories

| File | Bytes | SHA-256 | Identical to the member of the CA-SUM RAR | Identical to the member of the XAI-SUM RAR |
|---|---|---|---|---|
| SumMe HDF5 | 37,099,544 | `db3816d2504f322c1107fd5e4d8d612380b1f3ca9cb1e5ce06a113f6515ab278` | yes | yes |
| TVSum HDF5 | 125,126,256 | `ec9cbcc715887d30ba2ad46764cb810f07eb6d6241e96c0eac5fca51d398228b` | yes | yes |

Archive hashes (identical in both repositories): SumMe RAR
`567f758f4c2ac4dfc13cdeaad929c8b9bef6322ae7a3e1d463adfd82199dcf43`, TVSum RAR
`e1d5e7ade0404e2b83d77229be75c57639ca9324eaf3cca8630df5a3ec636c75`.
The Kaggle copy is therefore a mirror of the files that the CERTH-ITI repositories distribute.

### 5.2 Upstream chain stated by the distributing repositories

The READMEs of CA-SUM and XAI-SUM state that the HDF5 files were obtained from the
pytorch-vsumm-reinforce repository of Kaiyang Zhou and that the GoogleNet pool5 features come from
Ke Zhang and Wei-Lun Chao (ECCV 2016). The two READMEs do not state a licence for the datasets;
their licence covers their code. This chain is documentary: the authors of this repository did not
download the files from Zhou's repository.

### 5.3 Structure

SumMe 25 of 25 and TVSum 50 of 50 videos pass: change points cover [0, n-1] contiguously, segment
lengths sum to `n_frames`, `picks` have stride 15, `n_steps` equals the feature count, features are
1024-d, `user_summary` is binary of length `n_frames` (SumMe 15 to 18 annotators per video, TVSum 20).

### 5.4 TVSum references reproduced from the original annotations

The original TVSum annotation file `ydata-anno.tsv` (SHA-256
`13972d16f2f05016dcbb4a62563cc74db98e829facbd8151cd0276cf47b4bd98`, 1,000 rows = 50 videos x 20
annotators, one importance score per frame) is distributed inside `CA-SUM-main/data/TVSum/ydata-anno.rar`
(RAR SHA-256 `fbbdc950bdb0484535b79cbffa1f14416d79a3cdfb7156ed9b635fa28eb57dd1`). Each video was
matched to its YouTube id by frame count (unique for all 50). For each annotator the frame scores
were averaged inside every HDF5 `change_points` segment and a 0/1 knapsack selected segments at
`int(0.15 * n_frames)`; the result was expanded to frames.

Result: **1,000 of 1,000 annotator summaries and 50 of 50 videos were reproduced exactly.**
Consequence: the TVSum reference summaries are unions of benchmark (KTS) segments by construction.
This explains the manuscript's finding that all 16,894 annotator transitions fall on benchmark
segment starts. The cause is now established, not only observed.

### 5.5 SumMe

The original ETH ground-truth files were not available locally and could not be fetched, so the
SumMe `user_summary` arrays could not be compared with an original source. SumMe identity rests on
the distribution chain in 5.1 and 5.2. The near-chance alignment (32 of 3,860 transitions) is
consistent with human-drawn selections but is not proof of origin.

### 5.6 Frame counts against local video files (informational)

The experiments never read the videos. TVSum 47 of 50 entries have a video of identical frame
count; `video_16` (9,534) and `video_39` (4,165) differ by one frame from files `WG0MBPpPC6I`
(9,535) and `Se3oxnaPsz0` (4,166), and `video_19` (5,742) has no match because file `37rzWOQsNIw`
is unreadable (damaged copy). SumMe 24 of 25 equal; `video_5` Bus_in_Rock_Tunnel is 5,131 in the
HDF5 and 5,136 in the local file. These are properties of the local video copies and do not enter
any computed value. Full table: `results/video_frame_count_check.csv`.

## 6. Closure

| Item | Status |
|---|---|
| Source of the HDF5 files | Established: byte-identical to the CERTH-ITI repository copies (two repositories) |
| Upstream of those copies | Documented by the distributing repositories, not independently downloaded |
| TVSum reference annotations | Verified: 1,000 of 1,000 reproduced from the original annotation file |
| SumMe reference annotations | Not verified against the ETH original (open; the original was not obtainable here) |
| Replacement files needed | No. No difference was found, so no analysis was rerun |

To close the SumMe item, obtain the original SumMe ground truth from its authors and compare it with
`user_summary` per video; the comparison script can be adapted from `verify_dataset_provenance.py`.
