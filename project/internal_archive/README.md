# Internal Archive

This folder holds historical development material that is not needed to
install, use, or evaluate with OpenUVS, but which is kept (not deleted)
for provenance and maintainer reference.

- **`stage_reports/`** — the module-by-module stage/audit/closure reports
  written during development (Stage 1 through the Phase 2 release-execution
  report), plus `IMPLEMENTATION_CHANGELOG.md`, the full development diary
  with native-verification transcripts pasted at each stage.
- **`native_verification_logs/`** — the actual terminal transcripts from
  independent test runs on the author's own machine (native macOS,
  PyCharm-configured interpreter), collected at each development stage as
  evidence that bridge-session results were reproduced natively.
- **`specs/`** — the detailed, stage-by-stage design/acceptance
  specifications for the Dataset Registry, Prediction Import, and
  Reproducibility Auditor modules, and the full test-plan acceptance matrix
  (`TEST_PLAN.md`).

Nothing here was deleted or rewritten when the public repository was
reorganized; files were moved with `git mv` so their history is preserved.
If you're a researcher just trying to use OpenUVS, you almost certainly
don't need anything in this folder — start with the root `README.md`
instead. If you're a contributor who wants the full development history
behind a specific module, this is where it lives.
