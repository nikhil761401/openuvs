"""OpenUVS Lab - Implementation Stage 1 (+ Stage 1.1, Stage 2, Module 4).

Modules implemented to date: dataset registry (Module 1), prediction
import (Module 2), reproducibility auditor (Module 6), metric engine
(Module 4 - blueprint M4 scope only: PoR/PoH computation, per-video
and split-level result records, from already-computed upstream
S/F/H - see src/openuvs/metric_engine.py's module docstring for the
exact boundary). Design-only status for the remaining modules
(protocol-compatibility classifier, sensitivity analysis, report
generator) is unchanged - see
outputs/stage8g_resolution/OPENUVS_MVP_REQUIREMENT_FREEZE.md.
Human-reference aggregation (blueprint M5) and random-baseline
generation (blueprint M6) remain separate, unimplemented dependencies
of Module 4, never silently absorbed into it.

This package depends only on the Python standard library, plus numpy
(already used by prediction_import.py and metric_engine.py) and h5py
(prediction_import.py only, imported lazily).
"""

__version__ = "0.4.0+module4"
