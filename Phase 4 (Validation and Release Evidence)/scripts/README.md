# Scripts

Development and verification scripts used while building and validating
OpenUVS. None of these are part of the installed package or its CLI —
they're kept here as working examples and for provenance, not as
supported entry points.

- `phase4_validation_sweep.py` — the real driver script used for this
  project's 225-video / 30-combination validation sweep against the
  Stage 8D oracle (see `Phase 4 (Validation and Release Evidence)/reports/phase4/`). A good reference if you want
  to script `openuvs score` over many videos yourself.
- `stage2b_check.py`, `verify_stage2_equivalence.py`,
  `verify_video_evaluation.py` — one-off equivalence/regression checks
  written during development (see `Phase 1 (Core Toolkit and Packaging)/internal_archive/stage_reports/` for
  the reports that reference them).
