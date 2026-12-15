"""Comparison report over stored experiment records.

The report lists each experiment's metrics side by side and classifies every
pair as fully, partially or not comparable (see `compatibility.py`). It never
ranks models and never declares a winner: ordering is by experiment identifier.
"""
from __future__ import annotations

from itertools import combinations

from .compatibility import EVIDENCE_NOTE, assess_experiments
from .experiment_registry import ExperimentRecord
from .model_registry import ModelRegistry
from .protocol_registry import ProtocolRegistry

CAVEATS = (
    "No ranking is produced. Differences between rows are not tests of superiority.",
    "Per-video results are not independent samples, and one split is one partition of the data.",
    "A comparability class describes recorded metadata only; it does not certify a fair head-to-head comparison.",
    "A PoH value above 100 percent does not show that a method outperforms human annotators.",
    EVIDENCE_NOTE,
)


class ComparisonError(ValueError):
    pass


def build_report(records, models: ModelRegistry, protocols: ProtocolRegistry) -> dict:
    records = sorted(records, key=lambda r: r.experiment_id)
    if len(records) < 2:
        raise ComparisonError("A comparison needs at least two experiment records.")
    for r in records:
        if not r.verify():
            raise ComparisonError(f"{r.experiment_id} does not match its identity or integrity hash.")
    profiles = {}
    for r in records:
        p = protocols.get(r.protocol_id, r.protocol_version)
        if p is None:
            raise ComparisonError(f"Protocol {r.protocol_id} {r.protocol_version} is not in the protocol registry.")
        if p.fingerprint_hash() != r.protocol_fingerprint_sha256:
            raise ComparisonError(f"Protocol {r.protocol_id} {r.protocol_version} no longer matches the record.")
        profiles[r.experiment_id] = p
    table = [{
        "experiment_id": r.experiment_id, "model": f"{r.model_id} {r.model_version}",
        "protocol": f"{r.protocol_id} {r.protocol_version}", "dataset": r.dataset_name,
        "split_index": r.split_index, "n_videos_ok": r.n_videos_ok, "n_videos_failed": r.n_videos_failed,
        "complete": r.complete, "completion_status": r.completion_status,
        "coverage_pct": r.coverage.get("coverage_pct"), **r.aggregates,
    } for r in records]
    pairs = []
    for a, b in combinations(records, 2):
        res = assess_experiments(a, b, models.get(a.model_id, a.model_version), models.get(b.model_id, b.model_version),
                                 profiles[a.experiment_id], profiles[b.experiment_id])
        pairs.append({
            "a": a.experiment_id, "b": b.experiment_id, "classification": res.classification,
            "protocol_level": res.protocol_level, "comparative_evidence_level": res.comparative_evidence_level,
            "reasons": list(res.reasons),
            "factors": [{"factor": f.factor, "status": f.status, "detail": f.detail} for f in res.factors],
        })
    return {"schema": "openuvs.comparison_report/1", "experiments": table, "pairs": pairs,
            "caveats": list(CAVEATS)}


def render_markdown(report: dict) -> str:
    def fmt(x):
        return "n/a" if x is None else f"{x:.4f}"
    lines = ["# OpenUVS comparison report", "", "## Experiments", "",
             "| Experiment | Model | Protocol | Dataset | Videos ok | Failed | Status | Coverage | mean S | mean F | mean H | mean PoR | mean PoH |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for e in report["experiments"]:
        lines.append(f"| {e['experiment_id']} | {e['model']} | {e['protocol']} | {e['dataset']} | "
                     f"{e['n_videos_ok']} | {e['n_videos_failed']} | {e['completion_status']} | "
                     f"{'n/a' if e['coverage_pct'] is None else str(e['coverage_pct']) + '%'} | {fmt(e['mean_S'])} | {fmt(e['mean_F'])} | "
                     f"{fmt(e['mean_H'])} | {fmt(e['mean_PoR'])} | {fmt(e['mean_PoH'])} |")
    lines += ["", "## Pairwise comparability", ""]
    for p in report["pairs"]:
        lines.append(f"- {p['a']} and {p['b']}: **{p['classification']}** (protocol level {p['protocol_level']})")
        for r in p["reasons"]:
            lines.append(f"  - {r}")
    lines += ["", "## Caveats", ""] + [f"- {c}" for c in report["caveats"]] + [""]
    return "\n".join(lines)
