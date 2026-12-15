"""CLI commands for the ecosystem layer.

All commands work on a workspace directory holding four deterministic JSON files:
models.json, protocols.json, submissions.json, experiments.json. Custom adapters
are registered through the Python API (`AdapterRegistry.register`); the CLI uses
the three built-in adapters.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .adapters import AdapterRegistry
from .batch import run_batch
from .comparison import ComparisonError, build_report, render_markdown
from .ecosystem_common import EcosystemError, write_json_atomic
from .experiment_registry import ExperimentStore
from .model_registry import ModelRecord, ModelRegistry
from .protocol_registry import ProtocolProfile, ProtocolRegistry
from .submissions import SubmissionStore, submit_predictions


def _ws(args) -> Path:
    return Path(args.workspace)


def _load(cls, path: Path):
    return cls.load(path) if path.exists() else cls()


def _fail(e: Exception) -> int:
    print(f"Error: {type(e).__name__}: {e}", file=sys.stderr)
    return 1


def _cmd_adapters(args) -> int:
    reg = AdapterRegistry()
    for n in reg.names():
        a = reg.get(n)
        print(f"{n}\tv{a.version}\t{'built-in' if a.builtin else 'custom'}\t{a.description}")
    return 0


def _cmd_model_register(args) -> int:
    ws = _ws(args)
    try:
        models = _load(ModelRegistry, ws / "models.json")
        rec = models.register(ModelRecord(
            model_id=args.id, version=args.version, display_name=args.name, adapter_name=args.adapter,
            supervision=args.supervision, feature_backbone=args.backbone, training_conditions=args.training,
            checkpoint_sha256=args.checkpoint_sha256, upstream_citation=args.citation, upstream_url=args.url,
            upstream_license=args.license, contributors=tuple(args.contributor or ()), notes=args.notes,
        ), AdapterRegistry())
        models.save(ws / "models.json")
    except EcosystemError as e:
        return _fail(e)
    print(f"Registered model {rec.model_id} {rec.version} (status: {rec.status}).")
    return 0


def _cmd_protocol_register(args) -> int:
    ws = _ws(args)
    try:
        protos = _load(ProtocolRegistry, ws / "protocols.json")
        p = protos.register(ProtocolProfile(
            protocol_id=args.id, version=args.version, dataset_name=args.dataset,
            dataset_version=args.dataset_version, partition_family=args.partition_family,
            split_set_hash=args.split_set_hash, aggregation_convention=args.aggregation,
            summary_budget=args.budget, random_baseline_trials=args.trials,
            random_baseline_seed=args.seed,
            random_baseline_budget_rule=f"{args.budget * 100:g}pct-knapsack", notes=args.notes,
        ))
        protos.save(ws / "protocols.json")
    except EcosystemError as e:
        return _fail(e)
    print(f"Registered protocol {p.protocol_id} {p.version}, fingerprint {p.fingerprint_hash()}.")
    return 0


def _cmd_submit(args) -> int:
    ws = _ws(args)
    try:
        import h5py
        models = _load(ModelRegistry, ws / "models.json")
        adapters = AdapterRegistry()
        model = models.get(args.model_id, args.model_version)
        if model is None:
            raise EcosystemError(f"Model {args.model_id} {args.model_version} is not registered.")
        adapter = adapters.get(model.adapter_name)
        with h5py.File(args.h5, "r") as hdf:
            keys = sorted(hdf.keys())
        files = {}
        for vid in keys:
            p = Path(args.predictions_dir) / adapter.filename_for(vid)
            if p.exists():
                files[vid] = p
        sub = submit_predictions(models=models, adapters=adapters, model_id=args.model_id,
                                 model_version=args.model_version, dataset_name=args.dataset,
                                 h5_path=args.h5, prediction_files=files)
        store = _load(SubmissionStore, ws / "submissions.json")
        store.add(sub)
        store.save(ws / "submissions.json")
    except (EcosystemError, ImportError, OSError) as e:
        return _fail(e)
    print(f"Submission {sub.submission_id}: {len(sub.files)} of {len(keys)} reference videos have a prediction "
          f"file. Status: {sub.status} (structural check only).")
    return 0


def _cmd_batch_run(args) -> int:
    ws = _ws(args)
    try:
        models = _load(ModelRegistry, ws / "models.json")
        protos = _load(ProtocolRegistry, ws / "protocols.json")
        subs = _load(SubmissionStore, ws / "submissions.json")
        sub = subs.get(args.submission_id)
        if sub is None:
            raise EcosystemError(f"Submission {args.submission_id!r} not found.")
        protocol = protos.get(args.protocol_id, args.protocol_version)
        if protocol is None:
            raise EcosystemError(f"Protocol {args.protocol_id} {args.protocol_version} not found.")
        rec = run_batch(models=models, adapters=AdapterRegistry(), submission=sub, protocol=protocol,
                        h5_path=args.h5, split_index=args.split_index)
        store = _load(ExperimentStore, ws / "experiments.json")
        store.add(rec)
        store.save(ws / "experiments.json")
    except EcosystemError as e:
        return _fail(e)
    a = rec.aggregates
    print(f"Experiment {rec.experiment_id}: {rec.n_videos_ok} ok, {rec.n_videos_failed} failed, "
          f"complete={rec.complete}.")
    print(f"  mean S={a['mean_S']} F={a['mean_F']} H={a['mean_H']} PoR={a['mean_PoR']} PoH={a['mean_PoH']}")
    return 0 if rec.complete else 2


def _cmd_experiments(args) -> int:
    try:
        store = _load(ExperimentStore, _ws(args) / "experiments.json")
    except EcosystemError as e:
        return _fail(e)
    for r in store.query(model_id=args.model_id, protocol_id=args.protocol_id):
        print(f"{r.experiment_id}\t{r.model_id} {r.model_version}\t{r.protocol_id} {r.protocol_version}\t"
              f"{r.dataset_name}\tok={r.n_videos_ok} failed={r.n_videos_failed}\tverified={r.verify()}")
    return 0


def _cmd_compare(args) -> int:
    ws = _ws(args)
    try:
        store = _load(ExperimentStore, ws / "experiments.json")
        recs = []
        for eid in args.experiment:
            r = store.get(eid)
            if r is None:
                raise EcosystemError(f"Experiment {eid!r} not found.")
            recs.append(r)
        report = build_report(recs, _load(ModelRegistry, ws / "models.json"),
                              _load(ProtocolRegistry, ws / "protocols.json"))
    except (EcosystemError, ComparisonError) as e:
        return _fail(e)
    text = render_markdown(report)
    if args.output:
        out = Path(args.output)
        if out.suffix.lower() == ".json":
            write_json_atomic(out, report)
        else:
            out.write_text(text, encoding="utf-8")
        print(f"Comparison report written to {out}", file=sys.stderr)
    else:
        print(text)
    return 0


def add_ecosystem_commands(sub: argparse._SubParsersAction) -> None:
    def common(p):
        p.add_argument("--workspace", required=True, help="Directory holding the registry JSON files.")

    p = sub.add_parser("adapters", help="List the available prediction adapters.")
    p.set_defaults(func=_cmd_adapters)

    p = sub.add_parser("model-register", help="Register a model's metadata (not a validation).")
    common(p)
    p.add_argument("--id", required=True); p.add_argument("--version", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--adapter", required=True, choices=["DSNet", "CA-SUM", "VASNet-XAI-SUM"])
    p.add_argument("--supervision", default="unspecified",
                   choices=["unsupervised", "weakly-supervised", "supervised", "unspecified"])
    p.add_argument("--backbone", default=None); p.add_argument("--training", default=None)
    p.add_argument("--checkpoint-sha256", default=None); p.add_argument("--citation", default=None)
    p.add_argument("--url", default=None); p.add_argument("--license", default=None)
    p.add_argument("--contributor", action="append"); p.add_argument("--notes", default=None)
    p.set_defaults(func=_cmd_model_register)

    p = sub.add_parser("protocol-register", help="Register an immutable, versioned protocol profile.")
    common(p)
    p.add_argument("--id", required=True); p.add_argument("--version", required=True)
    p.add_argument("--dataset", required=True); p.add_argument("--dataset-version", required=True)
    p.add_argument("--partition-family", required=True); p.add_argument("--split-set-hash", required=True)
    p.add_argument("--aggregation", required=True, choices=["avg", "max"])
    p.add_argument("--seed", required=True, type=int)
    p.add_argument("--budget", type=float, default=0.15); p.add_argument("--trials", type=int, default=100)
    p.add_argument("--notes", default=None)
    p.set_defaults(func=_cmd_protocol_register)

    p = sub.add_parser("submit", help="Submit a directory of prediction files for a registered model.")
    common(p)
    p.add_argument("--model-id", required=True); p.add_argument("--model-version", required=True)
    p.add_argument("--dataset", required=True); p.add_argument("--h5", required=True)
    p.add_argument("--predictions-dir", required=True)
    p.set_defaults(func=_cmd_submit)

    p = sub.add_parser("batch-run", help="Evaluate every video of a submission under a registered protocol.")
    common(p)
    p.add_argument("--submission-id", required=True); p.add_argument("--protocol-id", required=True)
    p.add_argument("--protocol-version", required=True); p.add_argument("--h5", required=True)
    p.add_argument("--split-index", type=int, default=0)
    p.set_defaults(func=_cmd_batch_run)

    p = sub.add_parser("experiments", help="List stored experiment records.")
    common(p)
    p.add_argument("--model-id", default=None); p.add_argument("--protocol-id", default=None)
    p.set_defaults(func=_cmd_experiments)

    p = sub.add_parser("compare", help="Compare stored experiments (comparability classes, no ranking).")
    common(p)
    p.add_argument("--experiment", action="append", required=True, help="Experiment id; give at least two.")
    p.add_argument("--output", default=None, help="Write a .md or .json report instead of printing.")
    p.set_defaults(func=_cmd_compare)
