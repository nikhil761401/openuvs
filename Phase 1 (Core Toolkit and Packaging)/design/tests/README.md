# Test Specifications (Stubs — No Executable Code)

This directory mirrors `OPENUVS_MVP_TEST_PLAN.md` one-for-one. Each
file below states the oracle, the input, and the expected output in
prose/pseudocode — none contain runnable test code. Future
implementation would translate these into pytest files.

- `test_dataset_registry.md` — Tests 1–3 from Part G's test plan,
  module 1.
- `test_prediction_import.md` — Tests 1–2, module 2.
- `test_protocol_configuration.md` — Tests 1–5, module 3.
- `test_metric_engine.md` — Tests 1–2, module 4.
- `test_sensitivity_analysis.md` — Tests 1–3, module 5 (Test 3 is the
  release-blocking DSNet/SumMe +45.5% outlier-preservation check).
- `test_reproducibility_auditor.md` — Tests 1–3, module 6.
- `test_report_generator.md` — Tests 1–2, module 7.

Each individual file is a direct expansion of its corresponding
section in `../../../OPENUVS_MVP_TEST_PLAN.md` — produced here as
placeholders establishing the directory structure a real test suite
would use; the authoritative test content is in the Part G document to
avoid duplication drift.
