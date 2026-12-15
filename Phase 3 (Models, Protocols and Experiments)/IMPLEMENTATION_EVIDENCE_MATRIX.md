# Implementation evidence matrix (version 1.1.0, plus unreleased additions)

Status classes:
1. Implemented and verified
2. Implemented but partially validated
3. Designed but not implemented
4. Future direction

"Verified" means covered by automated tests in this repository (`python -m unittest discover -s tests -t .`: 376 tests run, all pass, 9 skipped because real research data files are absent in the environment where this was last run (Linux, Python 3.10.12)) and, where noted, by the real-data check in Phase 4. The real-data check shows the ecosystem layer reproduces the existing scoring path exactly; it is not independent validation of the metrics.

| Capability | Class | Evidence |
|---|---|---|
| Dataset registry, HDF5 reading | 1 | Phase 1 and 2 tests; 225 video evaluations in Phase 4 sweep |
| Prediction import (three schemas) | 1 | `tests/` prediction import tests; real Stage 8D files |
| Scoring S, F, H, PoR, PoH | 1 | Unit tests; split means match the project oracle to 1.1e-16 over 30 combinations |
| Protocol fingerprint, four-level classifier | 1 | Existing tests; reused unchanged by `compatibility.py` |
| Reproducibility auditor (five dimensions) | 1 | Existing tests |
| Model registry | 1 | `tests/test_ecosystem_registries.py` |
| Built-in adapters (three) | 1 | Registry tests; batch equality tests; real data |
| Prediction submission (structural validation) | 1 | `tests/test_ecosystem_batch.py`; real data. Validates structure only |
| Versioned protocol registry, fingerprint check | 1 | Registry tests (immutability, tamper detection) |
| Batch runner | 1 | Exact equality with `evaluate_video`; failure recording; refusal tests; real data (225 videos, worst per-video difference 0.0) |
| Experiment registry with hash verification | 1 | Registry tests and tamper tests; all 30 real records verify |
| Command-line interface for the ecosystem (7 commands in 1.1.0; 5 more unreleased) | 1 | CLI tests incl. full workflow; `--help` check |
| Split manifests and coverage accounting (unreleased) | 1 | `tests/test_split_manifest.py`, batch tests; real data: every record has a manifest and is complete |
| Identity hash and record integrity hash (unreleased) | 1 | `tests/test_experiment_integrity.py`; all 30 real records verify |
| Comparability from stored records (unreleased) | 2 | `tests/test_record_comparability.py`; rules author-designed, not externally validated |
| Data-only declarative adapters (unreleased) | 2 | `tests/test_adapter_specs.py`; synthetic files only, no third-party method integrated |
| Python (code) adapters | 2 | Tested with a synthetic adapter only; API only, never loaded by the CLI |
| Three-class comparability rules | 2 | Unit tests and a real example; rules are author-designed and not externally validated |
| Comparison reports | 2 | Unit and CLI tests; one real example (SumMe split 0). No external user trial |
| Sensitivity analysis | 2 | Unit tests; not part of the 225-video sweep |
| Contributor validation pipeline for adapters and protocols | 3 | Design intent only |
| Submission portal, review workflow | 4 | Not implemented; see `DEVELOPMENT_ROADMAP.md` |
| Standalone report generator | 3 | Deliberately not built |
| Public or hosted catalogue | 4 | Not implemented |
| Automatic model discovery or download | 4 | Not implemented |
| Additional datasets and models beyond the three released checkpoints | 4 | Not implemented |
| Independent head-to-head reproduction (Level 3 evidence) | 4 | Out of scope for the tool |

Real-data evidence: `Phase 4 (Validation and Release Evidence)/reports/ecosystem/ECOSYSTEM_REAL_DATA_VALIDATION.json` (1.1.0, kept as generated) and `.../reports/ecosystem/regression_after_hardening/` (after the split-manifest and hash changes).
