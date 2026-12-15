# Baseline audit, 2026-12-16

Taken before the hardening work, from the repository at commit `3263f8c` ("Updated"), version 1.1.0. Environment: Linux, Python 3.10.12.

## State found

- Four phase folders present and correctly named. CI matrix Python 3.9 to 3.12 (left unchanged).
- Test suite: 15 skipped. Six skips were a path problem (the Phase 2 verification script was looked up at the repository root, where it no longer lives); nine are real-data files that exist only on the author's machine.
- Experiment records carried one `content_sha256`, which mixed declared inputs, outputs and environment, so identical experiments could get different identities and an edited record could not be told apart from a different experiment.
- Comparability looked only at protocol and model metadata, not at what a record says was evaluated.
- Nothing stated which videos a split should contain, so a subset run could look complete.
- Adapters other than the three built-in ones needed Python code.
- Website: no roadmap page; homepage did not show the four phases, the local-only nature of evaluation or the limits of the evidence; ecosystem and guide pages described only the seven 1.1.0 commands.
- Documentation said "developed and tested on 3.12" and pointed at a stale `../THIRD_PARTY_NOTICES.md` path.

## What changed

See `CHANGELOG.md` (Unreleased, proposed 1.2.0). Scoring formulas, datasets, stored predictions and recorded experimental outputs were not changed. The manuscript was not changed. Historical validation reports were kept as generated; the post-change regression is in `reports/ecosystem/regression_after_hardening/`.

## Residual risks found and left open

- Provenance of some ported evaluation logic is not fully traced.
- Dataset redistribution rights are unverified; the Kaggle sources list the licence as unknown.
- CA-SUM and XAI-SUM terms are academic and non-commercial.
- Evidence is the author's own and not independently reproduced.
- Pre-existing historical files contain dash characters that were left as they were.
