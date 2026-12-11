# Contributing to OpenUVS

Thanks for considering a contribution. This project is young and its
contribution process is intentionally lightweight for now.

## Reporting issues

Open a GitHub issue with:
- What you ran (the exact `openuvs` command, or the Python call).
- What you expected vs. what happened (full error text/traceback if any).
- Your environment: Python version, OS, and `pip show openuvs` / `pip list` output.

## Proposing changes

1. Fork the repository and create a branch for your change.
2. Keep changes focused — one logical change per pull request.
3. Add or update tests under `tests/` for any behavior change. The suite is
   plain `unittest`:
   ```bash
   python3 -m unittest discover -s tests -t . -v
   ```
4. Make sure the full suite passes locally before opening the PR.
5. Describe, in the PR description, what changed and why, and which tests
   cover it.

## Scope notes

- Evaluation-affecting logic (anything touching `metric_engine.py`,
  `human_reference_aggregation.py`, `random_baseline_engine.py`,
  `video_evaluation.py`) is scientifically sensitive: changes here should
  include a clear explanation of the expected effect on S/F/H/PoR/PoH, and
  ideally a comparison against the existing validation evidence in
  `PHASE4_VALIDATION_REPORT.md`.
- Adding support for a new prediction schema should follow the existing
  pattern in `prediction_import.py` and come with its own test file,
  mirroring `tests/test_prediction_import.py`.
- See `KNOWN_LIMITATIONS.md` for known gaps that are good first places to
  contribute.

## Supported Python versions

See `.github/workflows/ci.yml` for the versions this project tests against
in CI; `pyproject.toml`'s `requires-python` should stay consistent with
that matrix.

## Code of conduct

Be respectful and constructive. Disagreements about code and design are
fine and expected; personal attacks are not.
