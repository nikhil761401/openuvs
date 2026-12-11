# Third-Party Notices

**Status: review in progress, not complete.** This file discloses, as
precisely as the project's own documentation allows, which parts of
OpenUVS's evaluation logic were ported (reimplemented, not imported as a
dependency) from pre-existing code in this project's own research
pipeline, rather than written from scratch for OpenUVS. It does **not**
yet constitute a completed legal review of upstream licensing terms —
see "Open items" below. The MIT license on this repository covers
OpenUVS's own original code; it does not, by itself, establish
redistribution rights over logic ported from elsewhere.

## What was ported, and from where

Per this project's own `ARCHITECTURE.md`, `STAGE2_FINAL_REPORT.md`, and
`OPENUVS_M5_M6_CLOSURE_REPORT.md`, the following functions are disclosed
as **ported (reimplemented against a verified equivalence standard), not
imported as a library dependency**, from this project's own earlier
research-pipeline source files (not part of this repository):

| OpenUVS function(s) | Ported from (project-internal path) |
|---|---|
| `_upsample_scores` / `_frame_scores_to_seg_scores` (prediction normalization) | `outputs/stage8d_experiment1/scripts/real_data_scoring.py` |
| F1 scoring (method score **S**, random-baseline score **F**) | `outputs/stage8d_experiment1/scripts/real_data_scoring.py`'s `get_summ_f1score_real()` and related functions |
| PoR / PoH computation (`_por()` / `_poh()`) | `outputs/stage8b_por_poh/por_poh.py` |
| Nested-bootstrap PoR uncertainty estimation | `outputs/stage8b_por_poh/por_poh.py`'s `_nested_bootstrap_por()` |

Each port is accompanied, in this project's own stage reports, by an
equivalence check against its source (see `STAGE2_FINAL_REPORT.md` and
`OPENUVS_M5_M6_CLOSURE_REPORT.md` for the specific real-data comparisons
run) — those checks establish that the port behaves identically to its
source, not that the source's own upstream licensing has been cleared.

## Open items (not yet resolved)

1. **Provenance of the `stage8b`/`stage8d` scripts themselves.** Those
   scripts are not part of this repository and are not included in this
   public release. Whether they were written from scratch for this
   project's own research, or themselves adapt logic from the original
   DSNet, CA-SUM, or VASNet-XAI-SUM method repositories (or from the
   SumMe/TVSum dataset papers' own reference code), has not yet been
   traced and documented here.
2. **Upstream license terms**, if any such adaptation exists: whether the
   original source permitted redistribution and modification, and what
   attribution or notice-retention it requires.
3. **Dataset rights.** SumMe and TVSum reference data are not included in
   this repository (users supply their own local copies), but this
   project has not yet published a clear statement of the terms under
   which that data may be obtained and used for evaluation.

Until items 1-2 are resolved, treat the ported functions listed above as
carrying an unresolved upstream-attribution question, independent of this
repository's own MIT license.

## How to help close this

If you can identify the original source of the `stage8b`/`stage8d`
scripts' logic (a specific paper's reference implementation, with its
license), please open a GitHub issue or pull request referencing this
file.
