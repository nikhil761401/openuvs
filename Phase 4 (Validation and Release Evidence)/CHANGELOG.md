# Changelog

All notable public-release changes to OpenUVS. This is a concise,
user-facing history. For the detailed module-by-module development
record (including native-verification transcripts at each stage), see
[`IMPLEMENTATION_CHANGELOG.md`](../Phase%201%20%28Core%20Toolkit%20and%20Packaging%29/internal_archive/stage_reports/IMPLEMENTATION_CHANGELOG.md).

## [Unreleased]

Research artifacts only. No package code, scoring behaviour, test or version
number changed.

- Added `research/ca-sum-protocol-sensitivity/`: scripts as executed,
  configurations, per-video and per-split results, figures with their source
  data, SHA-256 manifests, execution logs and audit reports for the
  segmentation, summary-budget and random-baseline trial-count experiments on
  one released CA-SUM checkpoint family. These are research reproduction
  artifacts, not OpenUVS functionality.
- Added a pointer to that folder in the README repository layout and a short
  README section. CA-SUM licensing wording is unchanged.
- Added `provenance/` (dataset provenance verification, licence record, unsent
  permission-request drafts), `reports/TRIAL_INTEGRITY_AUDIT.md` and
  `scripts/verify_trial_integrity.py`. The two HDF5 files used are byte-identical to
  the copies in the CA-SUM and XAI-SUM repositories, and all 1,000 TVSum
  annotator summaries were reproduced from the original annotation file. The
  audit of the 10,000-trial run found no inconsistency. No reported value changed.
- Added a research-artifacts page to the website and updated the licensing page
  and THIRD_PARTY_NOTICES.md. No restricted asset is in the repository.
- Added `scripts/independent_audit/` (independent re-implementation of the random baseline), `results/independent_trial_audit_{100,1000,10000}.json`, `reports/INDEPENDENT_TRIAL_AUDIT.md`, `scripts/verify_section_x_numbers.py` and `results/section_x_number_check.txt`. All 750,000 stored trial values of the 10,000-trial run were reproduced (max difference 3.3e-16). One manuscript range was corrected (analytic chance F lower bound 0.143 to 0.145).

## [1.0.0] - 2026-12-15

First complete release. The version number moves from 0.5.0 to 1.0.0; the
evaluation logic, the metric formulas and the validated prediction schemas
are unchanged from 0.5.0.

- Added a dedicated CA-SUM entry (academic, non-commercial licence, not MIT) to `THIRD_PARTY_NOTICES.md`, the README licence section, the licensing page and the adapter documentation. Documentation only.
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


### Ecosystem layer and experiment records

The scoring engine, metric formulas and the three validated prediction schemas are unchanged.

- Experiment records now carry an identity hash (declared inputs only) and a separate record integrity hash (the whole record). Schema `openuvs.experiments/2`; records in the earlier layout are refused with a message to re-run `batch-run`.
- Split manifests (`openuvs.split_manifest/1`): sealed lists of expected videos, with coverage accounting (`complete`, `partial`, `incomplete_failures`, `coverage_unverified`, `invalid`). Protocols may pin a manifest. A run without a manifest is never reported as complete.
- Comparability is assessed from the stored records (integrity, reference file, manifest, evaluated videos, seed, trials, aggregation, adapter and scoring version, coverage). Comparison reports gain completion and coverage columns.
- Data-only declarative adapters (`npy`, `npz`, `json`, `csv`, `txt`) registered from the command line; Python adapters stay API only and the CLI never runs user code.
- New commands: `adapter-register`, `adapter-check`, `manifest-create`, `manifest-verify`, `experiment-verify`; new options on `submit`, `batch-run` and `protocol-register` (`--split-manifest`, `--split-index`, `--allow-partial`). `register-dataset` and `validate-dataset` remain.
- Fix: protocol comparison no longer fails when only one of two profiles pins a manifest. `submit` lists the missing video identifiers.
- Tests: 396 run, all pass, 1 skipped (OK, skipped=1). Verified on macOS (Python 3.12.0, numpy 1.26.4, h5py 3.11.0) and on Linux (Python 3.10.12; there 2 skipped, see KNOWN_LIMITATIONS). Eight earlier skips were a test path problem: the tests looked for the research data one folder level too high. Only the path lookup changed (tests/fixtures.py research_root(), or the OPENUVS_RESEARCH_ROOT environment variable); no scientific logic, data or expected value changed. The remaining skip is the Stage 8D normalized-score oracle test, blocked because no raw normalized-scores artifact exists. Real-data regression: 30 combinations, 225 videos, worst per-video difference 0.0, all records complete and verified.
- Website: new Roadmap page, ecosystem workflow guide (twelve tested steps), redesigned homepage and updated ecosystem, limitations and guide pages.
- New `DEVELOPMENT_ROADMAP.md` and a baseline audit.
- Not implemented: public or hosted catalogue, submission portal, plug-in discovery, contributor review pipeline, independent reproduction, ranking.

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
