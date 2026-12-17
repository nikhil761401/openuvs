# Fixed-length segmentation: evidence and proposed specification (NOT approved, NOT implemented)

## Evidence from the HDF5 files (read-only inspection, all 25 SumMe and 50 TVSum test slots)
- `change_points`: shape (n_segments, 2), **inclusive** [first, last] frame indices. Verified for every inspected video: first segment starts at 0, last segment ends at n_frames-1, `n_frame_per_seg == last - first + 1`, and `sum(n_frame_per_seg) == n_frames`. The final benchmark segment is therefore simply whatever remains (partial-length last segment is allowed).
- `picks`: constant step of 15 frames, first pick 0, last pick is the largest multiple of 15 below n_frames. The frozen scorer (`upsample_scores`) assigns each pick's score to frames [picks[i], picks[i+1]) and the last pick to the end of the video.
- Frame rate is **not stored** in the HDF5 files (no `video_fps` dataset, no attributes). So seconds cannot be established from the data files. 15 frames per pick equals 2 fps only under a nominal 30 fps assumption, which the files do not state.
- `user_summary` length equals n_frames for every video: all quantities live on the original frame axis.
- Benchmark segment lengths (frames): SumMe min 7, median 126, max 2133; TVSum min 10, median 120, max 997.
- Segment value in the scorer: `int(1000 * mean(frame_scores[first:last+1]))`; weight: segment length; capacity: `int(n_frames * budget)`.

## Defensible specifications
**Option A (recommended): equal-count fixed-length segments.** Unit: original frames. For each video, take the benchmark segment count N = len(change_points) and set L = ceil(n_frames / N). Segments are [i*L, min((i+1)*L, n_frames) - 1] for i = 0 .. ceil(n_frames/L) - 1. The last segment is the shorter remainder. Boundaries are inclusive, as in the benchmark. No duration constant is invented; segment count is matched to the benchmark, so the comparison isolates boundary placement from segment granularity. The realised count may differ from N by rounding and is recorded.
**Option B (optional second condition): one global length.** L = 120 frames (8 picks), chosen only because it is close to the benchmark medians (126 and 120). This is a choice by the author, not derived from a project document; it must be approved explicitly if used.
Not proposed: a seconds-based length (frame rate not in the data); length defined in picks with boundaries forced onto the pick grid (possible, but changes the boundary rule).

## Other parts of the rule (same for A and B)
- Mapping picks to frames: frozen `upsample_scores`, unchanged. Scores, predictions, budget (15 percent), splits, H and metric aggregation unchanged.
- Random baseline: Algorithm 1 is run on the **same fixed-length segments** with the registered split seed and 100 trials (a random baseline on benchmark segments would not be a like-for-like denominator). Please confirm.
- Outputs: boundaries per video (CSV), per-video and per-split S, F, H, PoR, PoH, Jaccard against the benchmark 15 percent control summary, warnings for empty or infeasible summaries.
- KTS is not used.

## Decision required from the author
Approve Option A, Option B, or both, and confirm the random-baseline rule. Until then `run_segmentation.py` is intentionally not written.
