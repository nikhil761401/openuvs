# Changelog

All notable public-release changes to OpenUVS. This is a concise,
user-facing history. For the detailed module-by-module development
record (including native-verification transcripts at each stage), see
[`IMPLEMENTATION_CHANGELOG.md`](../Phase%201%20%28Core%20Toolkit%20and%20Packaging%29/internal_archive/stage_reports/IMPLEMENTATION_CHANGELOG.md).

## [Unreleased] - proposed 1.2.0

A minor release is proposed (new commands and a changed record layout). The package version, `CITATION.cff` and website still say 1.1.0 until a release is made. The scoring engine, metric formulas and the three validated prediction schemas are unchanged.

- Experiment records now carry an identity hash (declared inputs only) and a separate record integrity hash (the whole record). Schema `openuvs.experiments/2`; records in the earlier layout are refused with a message to re-run `batch-run`.
- Split manifests (`openuvs.split_manifest/1`): sealed lists of expected videos, with coverage accounting (`complete`, `partial`, `incomplete_failures`, `coverage_unverified`, `invalid`). Protocols may pin a manifest. A run without a manifest is never reported as complete.
- Comparability is assessed from the stored records (integrity, reference file, manifest, evaluated videos, seed, trials, aggregation, adapter and scoring version, coverage). Comparison reports gain completion and coverage columns.
- Data-only declarative adapters (`npy`, `npz`, `json`, `csv`, `txt`) registered from the command line; Python adapters stay API only and the CLI never runs user code.
- New commands: `adapter-register`, `adapter-check`, `manifest-create`, `manifest-verify`, `experiment-verify`; new options on `submit`, `batch-run` and `protocol-register` (`--split-manifest`, `--split-index`, `--allow-partial`). `register-dataset` and `validate-dataset` remain.
- Fix: protocol comparison no longer fails when only one of two profiles pins a manifest. `submit` lists the missing video identifiers.
- Tests: 376 run on Linux with Python 3.10.12, all pass, 9 skipped because the author's real data files are absent (6 earlier skips fixed by a test import path). Real-data regression: 30 combinations, 225 videos, worst per-video difference 0.0, all records complete and verified.
- Website: new Roadmap page, ecosystem workflow guide (twelve tested steps), redesigned homepage and updated ecosystem, limitations and guide pages.
- New `DEVELOPMENT_ROADMAP.md`, baseline audit and a draft GitHub Release proposal (not published).
- Not implemented: public or hosted catalogue, submission portal, plug-in discovery, contributor review pipeline, independent reproduction, ranking.

## [1.1.0] - 2026-12-15

Adds the ecosystem layer. The scoring engine, metric formulas and the three
validated prediction schemas are unchanged from 1.0.0.

- New modules: model registry, adapter registry, prediction submission
  (structural validation only), versioned protocol registry, three-class
  comparability assessment, batch evaluation, tamper-evident experiment
  records and comparison reports (no ranking).
- Seven new commands: `adapters`, `model-register`, `protocol-register`,
  `submit`, `batch-run`, `experiments`, `compare`. Custom adapters are
  registered through the Python API.
- 43 new tests. Real-data check over 30 combinations (225 videos): the batch
  runner matches the existing per-video path exactly and the project's
  split-level reference to 1.1e-16.
- Repository reorganised into four titled phase folders (Phase 1 to Phase 4)
  beside `src/`, `tests/`, `docs/` and `.github/`. Historical files were
  moved, not edited, apart from relative links.
- Website: new Ecosystem page and updated guides.
- Not implemented: public or hosted catalogue, automatic model discovery,
  contributor validation pipeline, training, independent reproduction,
  ranking.

## [1.0.0] - 2026-12-15

First complete release. The version number moves from 0.5.0 to 1.0.0; the
evaluation logic, the metric formulas and the validated prediction schemas
are unchanged from 0.5.0.

- Expanded `THIRD_PARTY_NOTICES.md`: component-wise attribution, the full
  upstream licence texts (DSNet, VASNet, CA-SUM, XAI-SUM, KTS notice), required
  notices and the open provenance items. Documentation only.
- Tidied the repository root: maintainer material moved into `project/`,
  templates into `Phase 2 (Video Evaluation and CLI Scoring)/examples/templates/`, and `CONTRIBUTING.md` and
  `SECURITY.md` into `.github/`. No code changed.
- Redesigned the project website: a compact navigation, a rewritten
  homepage, readable in-site documentation pages rendered from `docs/*.md`,
  and dedicated Licensing and provenance and Known limitations pages.
- Metrics Explorer now rejects values outside 0 to 1 and shows no result for
  invalid input.
- Clarified licence and provenance wording (README, `THIRD_PARTY_NOTICES.md`,
  `CITATION.cff`) and removed the peer-review claim from the citation text.
- Documentation now states that `proportion` is shown in the printed summary
  and is not a field of the result JSON.
- Marked `31270001` as an example seed in the documentation and example
  command.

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
