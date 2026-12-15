# Release proposal: OpenUVS 1.2.0 (draft, not published)

This is a proposal for the maintainer. No version was bumped, no tag or GitHub Release was created, and the package, `CITATION.cff` and website still say 1.1.0.

## Version decision

Minor release, 1.2.0. Reasons: new commands (`adapter-register`, `adapter-check`, `manifest-create`, `manifest-verify`, `experiment-verify`) and new options, plus a changed experiment record layout (`openuvs.experiments/2`; 1.1.0 records are refused with a message to re-run `batch-run`). A patch release would hide that. The scoring path and its numbers are unchanged.

## Changes since 1.1.0

Listed in `CHANGELOG.md` under "Unreleased".

## Checks run (Linux, Python 3.10.12)

- Full test suite: 376 run, all pass, 9 skipped (author's real data files absent), 0 failed.
- Real-data regression on the author's files: 30 combinations, 225 videos, all records complete and verified, worst per-video difference 0.0, worst split-mean difference 1.1e-16.
- `--help` works for all 17 commands. Syntax of source, tests and scripts parses as Python 3.9.
- Website link check: no broken links apart from the roadmap link, which resolves once `DEVELOPMENT_ROADMAP.md` is pushed.
- Not run: Python 3.9, 3.11 and 3.12 test runs, GitHub Actions, publishing the site.

## Steps for the maintainer

1. Review the diff and push to a branch or main as you decide.
2. Confirm CI is green for Python 3.9 to 3.12.
3. Bump `__version__` in `src/openuvs/__init__.py`, `version` and `date-released` in `CITATION.cff`, and the version text in the website footer and homepage.
4. Rename the changelog heading from Unreleased to `[1.2.0]` with the date.
5. Tag `v1.2.0` and create the GitHub Release.

## Draft release notes

OpenUVS 1.2.0 adds split manifests with coverage accounting, identity and integrity hashes for experiment records, data-only declarative adapters, comparability assessed from stored records, a roadmap and a twelve-step workflow guide. Experiment records from 1.1.0 must be recreated. The scoring formulas are unchanged. Evidence is the author's own; comparability rules are not externally validated; there is no hosted service, catalogue or ranking.
