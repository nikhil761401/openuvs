# Changelog

All notable public-release changes to OpenUVS. This is a concise,
user-facing history. For the detailed module-by-module development
record (including native-verification transcripts at each stage), see
[`IMPLEMENTATION_CHANGELOG.md`](internal_archive/stage_reports/IMPLEMENTATION_CHANGELOG.md).

## [0.5.0] - 2026-12-11

Public-release cleanup pass:

- Rewrote `README.md` to describe the current package (previously opened
  with an outdated "4 of 7 modules implemented" status from an early
  development stage).
- Fixed the stale `src/openuvs/__init__.py` module docstring (previously
  described Protocol Configuration and Sensitivity Analysis as
  design-only, and Human-Reference/Random-Baseline as unimplemented,
  though all four had since been implemented).
- Regenerated `IMPLEMENTATION_MANIFEST.json` from the actual public
  repository tree (it previously reflected an earlier, private
  development snapshot and both omitted and included files that didn't
  match the released tree).
- Added `CITATION.cff`, `CONTRIBUTING.md`, `SECURITY.md`,
  `THIRD_PARTY_NOTICES.md` (disclosure of ported evaluation logic;
  upstream-license review still open), and this file.
- Added a GitHub Actions CI workflow (`.github/workflows/ci.yml`):
  install, test suite, import smoke test, CLI `--help` check, across a
  small Python version matrix.
- Corrected website (`docs/index.html`) wording: the evaluation protocol
  has documented defaults plus explicit, recorded configuration
  overrides (not an unconditionally "frozen" protocol); added a
  validation-methodology/scope note; clarified the 225-video count
  (25 SumMe + 50 TVSum videos, each scored once per method, 3 methods).
- Removed a duplicate `h5py` declaration from `pyproject.toml`'s `test`
  extra (already a runtime dependency).

## [0.4.0] - development

Module 4 (Metric Engine) integration and the `score` CLI command; see
`IMPLEMENTATION_CHANGELOG.md` for the full history through this point,
including Modules 1-3, 5, 6, and the Phase 2/Phase 4 validation work.
