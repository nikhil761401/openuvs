# Stage 9 post-execution scientific audit

Scope: audit of the existing Stage 9 results (CA-SUM; Linux aarch64 VM run of 2026-12-17). No experiment was re-run and no existing file or result was changed. Audit computations were read-only recomputations from stored files (HDF5, predictions, per-video CSV/JSON, stored trial arrays). Audit scripts ran from outside the project folder and were not kept.

## Summary
| # | Question | Verdict |
|---|---|---|
| 1 | TVSum fixed-length F = 0.1424 "approximately chance" | **PASS with correction** (the comparison with 0.148 density was loosely worded; the correct comparison is 2pd/(p+d)) |
| 2 | 16,894/16,894 vs 32/3,860 transitions on segment starts | **PASS** (counts reproduced independently; denominator and scope clarified) |
| 3 | Fixed-length keeps segment count in all 75 videos, boundaries change | **PASS** |
| 4 | `run_random_chunked.py` equals `run_random.py` | **PASS** (static and array-level numerical equivalence; one weak check noted) |
| 5 | Budget aggregation S, F, H, PoR, PoH | **PASS** (formulas verified; three interpretation cautions) |
| 6 | Frame-level Jaccard and empty-set handling | **PASS** |
| - | Hashes and Stage 8 integrity | **PASS** |
| - | Report vs raw outputs | **PASS on numbers** (136 table cells match); 4 documentation items are stale or incomplete |

## 1. TVSum fixed-length F and chance level: PASS with corrected interpretation
**Calculation.** For a predicted summary covering fraction p of frames and a reference covering fraction d, if the two are statistically independent then expected overlap is p d n, so F1 = 2 p d / (p + d). With p = d this equals p. It is the right chance reference, not the density itself. Recomputed over all 50 TVSum test slots using each annotator's own density d_u (F1 averaged over annotators, as the scorer does):
- p = 0.15 (the capacity): independent-chance F = **0.1490**
- p = 0.1385 (mean selected fraction of the fixed-length model summaries, from `per_video.csv`): **0.1430**
- observed random baseline under fixed-length segmentation: **0.1424** (0.0006 below the lower bound 0.1430 and 0.0066 below the upper bound 0.1490; the random summaries' own selected fraction was not stored, so the two bounds are used)
- mean annotator density: 0.1480 over the 50 test slots (0.1484 over all 50 videos). It is comparable only through the formula above; "close to the density" was a coincidence of p being near d.
**Verdict:** the claim is justified: the fixed-length random baseline is at independence-level chance (slightly below it, as expected when the summaries use somewhat less than the full capacity). The benchmark random baseline is not: its F = 0.4637 is about 3.1 times the independent-chance value 0.149.
**Why the benchmark baseline is so far above chance (measured, descriptive):** in the shortest third of benchmark segments annotators select 62.1% of frames (frame-weighted), 19.4% in the middle third and 0.7% in the longest third. Annotator summaries therefore concentrate on short segments, and a random-value knapsack also prefers short segments (high value per unit length); the two share this bias, which independent chance does not have. This explanation is consistent with the numbers; the knapsack part was not measured separately here.
**Model under fixed-length segmentation:** S = 0.1621 vs F = 0.1424 (about 14% above chance); S > F in only 22 of 50 TVSum videos (SumMe fixed-length: 12 of 25), against 50/50 and 20/25 under benchmark segmentation. Splits with PoR above 100: 4 of 5 in each dataset.
**Manuscript-ready wording:** "Under fixed-length segmentation the TVSum random baseline fell from F = 0.464 to 0.142, which is within 0.007 of the value expected for a summary independent of the references (2pd/(p+d) = 0.143 to 0.149). The benchmark baseline is far above this value because the reference summaries are unions of benchmark segments that favour short segments, as does the knapsack selection. Fixed-length segmentation removes this shared structure; CA-SUM then exceeded the baseline in 22 of 50 videos, with mean S 0.162 against F 0.142."

## 2. Annotator transitions at segment starts: PASS
- Definition used: for annotator row u, a transition is an index t where u[t] != u[t-1] (t = flatnonzero(diff) + 1), t >= 1; aligned means t is a first frame of a benchmark segment (`change_points[:,0]`, inclusive indexing). A cross-check asserted that t-1 equals a segment end exactly when t equals a segment start (no off-by-one in either convention).
- Denominator: all annotators of all videos in the HDF5 files (TVSum 50 videos, SumMe 25 videos), not the 75 test slots. Independent recount: **TVSum 16,894 of 16,894 (100.00%)**; **SumMe 32 of 3,860 (0.83%)**; identical to the reported figures. Restricted to the unique test videos: TVSum 10,249 of 10,249 (34 videos); SumMe 27 of 2,797 (18 videos).
- Chance reference: if transitions were unrelated to segment starts, the expected aligned count is sum over transitions of n_segments/n_frames = 113.8 (0.67%) for TVSum and 26.2 (0.68%) for SumMe. SumMe's 32 is at chance level; TVSum's 16,894 is not.
- Off-by-one test: shifting every transition by -1, +1, +2 or +5 frames gives 0 aligned for TVSum (so alignment is exact, not approximate) and 35, 25, 20, 36 for SumMe (chance-level).
- Within-segment constancy: 0 of 47,460 TVSum annotator-segment pairs are non-constant; 2,878 of 11,517 (25%) SumMe pairs are non-constant.
**Manuscript-ready wording:** "In the TVSum HDF5 file every one of the 16,894 annotator-summary transitions coincides with a benchmark segment start and no annotator summary cuts through a segment (0 of 47,460 annotator-segment pairs), so the reference summaries are unions of benchmark segments. In SumMe, 32 of 3,860 transitions (0.83%) fall on segment starts, as expected by chance (0.68%)." Cause (how the file was produced) was not traced.

## 3. Segment count and boundaries: PASS
- Fixed count equals benchmark count in **75 of 75** slots (52 unique videos); L = ceil(n_frames/N) verified in every row; segments contiguous, start at frame 0, end at n_frames-1, all full length L except the last (last segment length 97 to 148 frames, always <= L).
- Boundaries do change: of the inner fixed boundaries, a mean 0.66% coincide with a benchmark boundary (only 12 of 52 videos have any); the mean distance from a fixed inner boundary to the nearest benchmark boundary is 61.5 frames (median 53.3). Segment-length coefficient of variation: benchmark mean 0.692, fixed mean 0.020.
- Note: equal count is not guaranteed by the formula (ceil(n/L) could be smaller than N); it holds empirically for all 75.

## 4. `run_random_chunked.py` vs `run_random.py`: PASS
- Static comparison (line diff after the argument and gate section): both call `evaluate_split(ds, k, proportion=0.15, n_trials=a.trials, keep_trials=True)` and a second `evaluate_split(..., n_trials=100)` for the control; the statistics, CSV writers and JSON fields are identical. Differences are input/output only (chunk loop, part JSON files, assembly step). No state is shared between splits: the generator is created as `default_rng(seed)` inside `run_algorithm1_real` per video, seed from the registry; no cache file is read or written.
- Numerical evidence from the stored arrays, all 75 videos: first 100 values of the 10,000-trial array equal the 100-trial array (75/75); first 1,000 equal the 1,000-trial array (75/75, the 1,000 run came from `run_random.py`); mean of the 100-trial array equals the frozen Stage 8D F bitwise (75/75). CSV statistics (F, SD, min, max, per video and per split) recomputed from the arrays: 0 mismatches in 75 rows and 10 split rows for each of 100, 1,000, 10,000 trials. Chunk part files equal the assembled CSV rows.
- Weak check noted: in `run_random.py` at 100 trials the prefix check compares an array with itself (control = tr), so that line of `prefix_check.csv` is vacuous; the substantive 100-trial equivalence is the bitwise match with the frozen Stage 8D F above.
- Limit: equivalence of the 10,000-trial run was demonstrated through prefix identity and recomputed statistics, not by a second independent execution (not permitted in this audit). Superseded by `INDEPENDENT_TRIAL_AUDIT.md`, which re-executed the baseline.

## 5. Budget aggregation: PASS, with interpretation cautions
- S, F, H per split are means of the per-video values; PoR = 100 S/F and PoH = 100 S/H are computed from the split means. Recomputation from `per_video.csv` reproduces every per-split value with maximum difference 2.8e-14 for all four budgets; per-video PoR equals 100 S/F to 1e-12; H is string-identical across the four budgets for all 75 videos.
- Caution A (aggregation): split PoR is a ratio of means; the mean of per-video PoR differs from it by -5.8 to +5.1 points across splits (mean offsets -0.41, +0.14, +0.31, -0.34 for 10, 15, 20, 30%). The manuscript must state which is used. Averages and SDs across splits in the report are means and sample SDs of split-level values.
- Caution B (budget peak): the 15% peak of S on SumMe (0.511 vs 0.425 at 10%, 0.480 at 20%, 0.450 at 30%) is partly expected because the reference summaries cover 13.1% (SumMe) and 14.8% (TVSum) of frames; F1 is highest when the predicted length matches the reference length. It should not be read as budget fragility alone; the TVSum S maximum is at 20% (0.6235).
- Caution C (PoH): PoH exceeds 100 at 15% in 6 of 10 splits (SumMe split 3: 107.4; TVSum 109.8 to 114.6). H is a leave-one-annotator-out mean F1, so PoH above 100 is not evidence of surpassing human annotators.
- The statement "PoR above 100 in every split and budget except SumMe at 10% (splits 1 and 3: 96.4, 88.8)" is confirmed.

## 6. Frame-level Jaccard: PASS
- Expansion: the scorer builds a boolean vector of length n_frames; selected segment [first,last] sets frames first..last inclusive; Stage 9 stores the run-length intervals of that vector. Verified on all 450 stored summaries (3,088 intervals): intervals sorted, non-overlapping, within [0, n_frames-1], sum of interval lengths equals `n_selected_frames` in every `per_video.csv`, every interval starts at a segment start and ends at a segment end (benchmark `change_points` for budget and benchmark runs, the stored boundaries for fixed-length), and never exceeds capacity: 0 issues.
- Independent recomputation of all 375 Jaccard values by interval arithmetic (|A and B| / (|A| + |B| - |A and B|)): maximum difference 0. Benchmark-vs-control Jaccard equals exactly 1.0 for 75/75.
- Empty sets: no empty summary exists in any run (checked directly), so 0 undefined values. The function returns NaN (flagged `undefined_both_empty`) when both are empty and 0.0 when one is empty (tested on synthetic vectors, alongside identical = 1.0 and a 1/3 example).
- Cross-split pairs: 27 pairs of the same video in different splits (SumMe 8, TVSum 19; matches the counts expected from the disjointness table). Nine pairs have Jaccard exactly 1.0; in each, the two splits' prediction arrays differ (max abs difference 0.018 to 0.565, correlation 0.43 to 0.93), so identical summaries arise from different scores through the knapsack, not from duplicated predictions.

## Integrity
- Stage 9 outputs: `sha256sum -c` over `STAGE9_OUTPUT_SHA256.txt`: 122 of 122 OK; 122 files exist besides the hash file.
- Original files: `verify_integrity.py` reports pre = 941, now = 941, changed 0, removed 0, added 0. An independently produced `shasum` list taken before Stage 9 began is identical to the list now. The frozen Stage 8 scripts match the hashes in `configuration_manifest.json`; no Stage 8 file changed.
- The seven Stage 9 scripts hashed at Gate 1 are unchanged.

## Discrepancies and documentation items (nothing changed)
1. Numbers: 136 numeric table cells in `execution_report.md` were parsed and compared with the CSVs; 0 discrepancies. Prose figures (Jaccard means, S differences, 0.0095, SD ranges, selected fractions) also match.
2. Interpretation wording in `execution_report.md`: the sentence comparing TVSum fixed-length F with the density 0.148 should be replaced by the section 1 wording; the transition counts should state the denominator (all videos in the HDF5 files).
3. `configuration_manifest.json` still says fixed-length segmentation "NOT IMPLEMENTED" and does not hash `run_segmentation.py`, `run_random_chunked.py`, `make_final_tables.py` (the first two are hashed in their run manifests; `make_final_tables.py` is not hashed anywhere). `00_protocol/experiment_plan.md` and `GATE1_REPORT.md` show Gate 1 status.
4. `prefix_check.csv` for 100 trials is vacuous (see section 4).
5. Not covered: the origin of the TVSum reference summaries, and the knapsack's short-segment bias as an independent measurement.

Pass/fail: 6 of 6 questions PASS; integrity PASS.
