"""CLI commands for the ecosystem layer.

All commands work on a workspace directory holding deterministic JSON files:
models.json, protocols.json, submissions.json, experiments.json and, once a
declarative adapter has been registered, adapters.json. Adapters added through
the CLI are data-only declarations (file format, file-name template, key); the
CLI never imports or runs Python code named by a user. Custom Python adapters
are available through the Python API only (`AdapterRegistry.register`).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .adapters import (
    AdapterError, AdapterRegistry, AdapterSpecStore, DeclarativeAdapterSpec, SPEC_FORMATS, workspace_adapters,
)
from .batch import run_batch
from .comparison import ComparisonError, build_report, render_markdown
from .ecosystem_common import EcosystemError, write_json_atomic
from .experiment_registry import ExperimentStore
from .model_registry import ModelRecord, ModelRegistry
from .protocol_registry import ProtocolProfile, ProtocolRegistry
from .split_manifest import SplitManifest
from .submissions import SubmissionStore, submit_predictions


def _ws(args) -> Path:
    return Path(args.workspace)


def _load(cls, path: Path):
    return cls.load(path) if path.exists() else cls()


def _fail(e: Exception) -> int:
    print(f"Error: {type(e).__name__}: {e}", file=sys.stderr)
    return 1


def _read_ids(inline, file) -> tuple:
    ids = []
    if inline:
        ids += [t.strip() for t in inline.split(",") if t.strip()]
    if file:
        ids += [ln.strip() for ln in Path(file).read_text(encoding="utf-8").splitlines() if ln.strip()]
    return tuple(ids)


def _cmd_adapters(args) -> int:
    try:
        reg = workspace_adapters(args.workspace) if args.workspace else AdapterRegistry()
    except EcosystemError as e:
        return _fail(e)
    for n in reg.names():
        a = reg.get(n)
        ds = ",".join(a.datasets) if a.datasets else "any"
        print(f"{n}\tv{a.version}\t{a.kind}\tdatasets={ds}\t{a.description}")
    return 0


def _cmd_adapter_register(args) -> int:
    ws = _ws(args)
    try:
        store = _load(AdapterSpecStore, ws / "adapters.json")
        spec = store.add(DeclarativeAdapterSpec(
            name=args.name, version=args.version, description=args.description, file_format=args.format,
            filename_template=args.filename_template, key=args.key, csv_has_header=not args.no_csv_header,
            datasets=tuple(args.dataset or ()), source=args.source,
        ))
        store.save(ws / "adapters.json")
    except EcosystemError as e:
        return _fail(e)
    print(f"Declared adapter {spec.name} v{spec.version} ({spec.file_format}, '{spec.filename_template}'). "
          "A declaration is not evidence that the files are correct for any method.")
    return 0


def _cmd_adapter_check(args) -> int:
    try:
        import h5py
        from .prediction_import import _read_h5_video_group
        adapters = workspace_adapters(_ws(args))
        adapter = adapters.get(args.adapter)
        if args.dataset:
            adapters.check_dataset(args.adapter, args.dataset)
        with h5py.File(args.h5, "r") as hdf:
            keys = sorted(hdf.keys())
        ok, problems = 0, []
        for vid in keys:
            p = Path(args.predictions_dir) / adapter.filename_for(vid)
            if not p.exists():
                continue
            try:
                n = len(adapters.load(args.adapter, p))
                expected = len(_read_h5_video_group(Path(args.h5), vid)[3])
                if n != expected:
                    problems.append(f"{vid}: {n} scores but {expected} sampled positions")
                else:
                    ok += 1
            except EcosystemError as e:
                problems.append(f"{vid}: {e}")
        print(f"Adapter {adapter.name} v{adapter.version}: {ok} file(s) readable and dimensionally consistent, "
              f"{len(problems)} problem(s), {len(keys)} reference videos.")
        for pr in problems:
            print("  " + pr)
    except (EcosystemError, ImportError, OSError) as e:
        return _fail(e)
    return 0 if not problems else 2


def _cmd_manifest_create(args) -> int:
    try:
        m = SplitManifest(
            dataset_name=args.dataset, dataset_version=args.dataset_version, partition_family=args.partition_family,
            split_index=args.split_index, test_video_ids=_read_ids(args.test_ids, args.test_ids_file),
            train_video_ids=_read_ids(args.train_ids, args.train_ids_file),
            val_video_ids=_read_ids(args.val_ids, args.val_ids_file), reference_sha256=args.reference_sha256,
            manifest_version=args.manifest_version, notes=args.notes,
        )
        m.save(args.output)
    except (EcosystemError, OSError) as e:
        return _fail(e)
    print(f"Wrote {m.manifest_id()} (SHA-256 {m.sha256()}) with {len(m.test_video_ids)} test videos to {args.output}.")
    return 0


def _cmd_manifest_verify(args) -> int:
    try:
        m = SplitManifest.load(args.manifest)
    except EcosystemError as e:
        return _fail(e)
    print(f"{m.manifest_id()}: OK. {m.dataset_name} {m.dataset_version}, family {m.partition_family}, "
          f"split {m.split_index}, {len(m.test_video_ids)} test videos, SHA-256 {m.sha256()}.")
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
        ), workspace_adapters(ws))
        models.save(ws / "models.json")
    except EcosystemError as e:
        return _fail(e)
    print(f"Registered model {rec.model_id} {rec.version} (status: {rec.status}).")
    return 0


def _cmd_protocol_register(args) -> int:
    ws = _ws(args)
    try:
        protos = _load(ProtocolRegistry, ws / "protocols.json")
        pin = None
        if args.split_manifest:
            m = SplitManifest.load(args.split_manifest)
            if (m.dataset_name, m.dataset_version, m.partition_family) != (
                    args.dataset, args.dataset_version, args.partition_family):
                raise EcosystemError("The split manifest's dataset, dataset version or partition family differs "
                                     "from the protocol being registered.")
            pin = m.sha256()
        p = protos.register(ProtocolProfile(
            protocol_id=args.id, version=args.version, dataset_name=args.dataset,
            dataset_version=args.dataset_version, partition_family=args.partition_family,
            split_set_hash=args.split_set_hash, aggregation_convention=args.aggregation,
            summary_budget=args.budget, random_baseline_trials=args.trials,
            random_baseline_seed=args.seed, split_manifest_sha256=pin,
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
        adapters = workspace_adapters(ws)
        model = models.get(args.model_id, args.model_version)
        if model is None:
            raise EcosystemError(f"Model {args.model_id} {args.model_version} is not registered.")
        adapter = adapters.get(model.adapter_name)
        adapters.check_dataset(model.adapter_name, args.dataset)
        if args.split_manifest:
            keys = sorted(SplitManifest.load(args.split_manifest).test_video_ids)
        else:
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
    what = "expected test videos (split manifest)" if args.split_manifest else "reference videos"
    print(f"Submission {sub.submission_id}: {len(sub.files)} of {len(keys)} {what} have a prediction "
          f"file. Status: {sub.status} (structural check only).")
    absent = [k for k in keys if k not in files]
    if absent:
        shown = ", ".join(absent[:10]) + (f", and {len(absent) - 10} more" if len(absent) > 10 else "")
        print(f"  No prediction file found (by the adapter's file-name rule) for: {shown}", file=sys.stderr)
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
        manifest = SplitManifest.load(args.split_manifest) if args.split_manifest else None
        rec = run_batch(models=models, adapters=workspace_adapters(ws), submission=sub, protocol=protocol,
                        h5_path=args.h5, split_index=args.split_index, manifest=manifest,
                        allow_partial=args.allow_partial)
        store = _load(ExperimentStore, ws / "experiments.json")
        store.add(rec)
        store.save(ws / "experiments.json")
    except EcosystemError as e:
        return _fail(e)
    a = rec.aggregates
    c = rec.coverage
    print(f"Experiment {rec.experiment_id}: {rec.n_videos_ok} ok, {rec.n_videos_failed} failed, "
          f"status={rec.completion_status}, complete={rec.complete}.")
    if c["n_expected"]:
        print(f"  coverage: {c['n_evaluated']} of {c['n_expected']} expected videos evaluated ({c['coverage_pct']}%), "
              f"missing={len(c['missing'])}, unexpected={len(c['unexpected'])}, duplicates={len(c['duplicates'])}")
    else:
        print("  coverage: not verified (no split manifest given; the expected video set is unknown)")
    print(f"  mean S={a['mean_S']} F={a['mean_F']} H={a['mean_H']} PoR={a['mean_PoR']} PoH={a['mean_PoH']}")
    if rec.n_videos_failed:
        return 2
    return 0


def _cmd_experiments(args) -> int:
    try:
        store = _load(ExperimentStore, _ws(args) / "experiments.json")
    except EcosystemError as e:
        return _fail(e)
    for r in store.query(model_id=args.model_id, protocol_id=args.protocol_id):
        print(f"{r.experiment_id}\t{r.model_id} {r.model_version}\t{r.protocol_id} {r.protocol_version}\t"
              f"{r.dataset_name}\tok={r.n_videos_ok} failed={r.n_videos_failed}\t{r.completion_status}\t"
              f"verified={r.verify()}")
    return 0


def _cmd_experiment_verify(args) -> int:
    try:
        store = _load(ExperimentStore, _ws(args) / "experiments.json")
    except EcosystemError as e:
        return _fail(e)
    r = store.get(args.experiment)
    if r is None:
        return _fail(EcosystemError(f"Experiment {args.experiment!r} not found."))
    d = r.verify_detail()
    print(f"{r.experiment_id}: identity_sha256={r.identity_sha256}")
    print(f"  record_sha256={r.record_sha256}")
    for k, v in d.items():
        print(f"  {k}: {v}")
    return 0 if all(d.values()) else 2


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
    p.add_argument("--workspace", default=None, help="Also list declarative adapters stored in this workspace.")
    p.set_defaults(func=_cmd_adapters)

    p = sub.add_parser("adapter-register", help="Declare a data-only adapter (file format and name template).")
    common(p)
    p.add_argument("--name", required=True); p.add_argument("--version", required=True)
    p.add_argument("--description", required=True)
    p.add_argument("--format", required=True, choices=list(SPEC_FORMATS))
    p.add_argument("--filename-template", required=True, help="Must contain {video_id}, e.g. {video_id}_scores.npy")
    p.add_argument("--key", default=None, help="npz array name, json key path, or csv column")
    p.add_argument("--no-csv-header", action="store_true"); p.add_argument("--dataset", action="append")
    p.add_argument("--source", default=None)
    p.set_defaults(func=_cmd_adapter_register)

    p = sub.add_parser("adapter-check", help="Check that an adapter can read prediction files before evaluation.")
    common(p)
    p.add_argument("--adapter", required=True); p.add_argument("--h5", required=True)
    p.add_argument("--predictions-dir", required=True); p.add_argument("--dataset", default=None)
    p.set_defaults(func=_cmd_adapter_check)

    p = sub.add_parser("manifest-create", help="Create a sealed split manifest listing the expected test videos.")
    p.add_argument("--output", required=True)
    p.add_argument("--dataset", required=True); p.add_argument("--dataset-version", required=True)
    p.add_argument("--partition-family", required=True); p.add_argument("--split-index", required=True, type=int)
    p.add_argument("--test-ids", default=None, help="Comma-separated video identifiers.")
    p.add_argument("--test-ids-file", default=None, help="One video identifier per line.")
    p.add_argument("--train-ids", default=None); p.add_argument("--train-ids-file", default=None)
    p.add_argument("--val-ids", default=None); p.add_argument("--val-ids-file", default=None)
    p.add_argument("--reference-sha256", default=None); p.add_argument("--manifest-version", default="1")
    p.add_argument("--notes", default=None)
    p.set_defaults(func=_cmd_manifest_create)

    p = sub.add_parser("manifest-verify", help="Verify a split manifest's recorded SHA-256.")
    p.add_argument("--manifest", required=True)
    p.set_defaults(func=_cmd_manifest_verify)

    p = sub.add_parser("model-register", help="Register a model's metadata (not a validation).")
    common(p)
    p.add_argument("--id", required=True); p.add_argument("--version", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--adapter", required=True,
                   help="Adapter name: DSNet, CA-SUM, VASNet-XAI-SUM or one declared with adapter-register.")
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
    p.add_argument("--split-manifest", default=None, help="Pin this protocol to one split manifest's SHA-256.")
    p.add_argument("--notes", default=None)
    p.set_defaults(func=_cmd_protocol_register)

    p = sub.add_parser("submit", help="Submit a directory of prediction files for a registered model.")
    common(p)
    p.add_argument("--model-id", required=True); p.add_argument("--model-version", required=True)
    p.add_argument("--dataset", required=True); p.add_argument("--h5", required=True)
    p.add_argument("--predictions-dir", required=True)
    p.add_argument("--split-manifest", default=None,
                   help="Look for prediction files only for this manifest's expected test videos.")
    p.set_defaults(func=_cmd_submit)

    p = sub.add_parser("batch-run", help="Evaluate every video of a submission under a registered protocol.")
    common(p)
    p.add_argument("--submission-id", required=True); p.add_argument("--protocol-id", required=True)
    p.add_argument("--protocol-version", required=True); p.add_argument("--h5", required=True)
    p.add_argument("--split-index", type=int, default=None, help="Defaults to 0, or to the manifest's split index.")
    p.add_argument("--split-manifest", default=None, help="Sealed split manifest naming the expected test videos.")
    p.add_argument("--allow-partial", action="store_true",
                   help="Evaluate a subset of the expected videos on purpose; the record is marked partial.")
    p.set_defaults(func=_cmd_batch_run)

    p = sub.add_parser("experiments", help="List stored experiment records.")
    common(p)
    p.add_argument("--model-id", default=None); p.add_argument("--protocol-id", default=None)
    p.set_defaults(func=_cmd_experiments)

    p = sub.add_parser("experiment-verify", help="Check a stored record's identity and integrity hashes.")
    common(p)
    p.add_argument("--experiment", required=True)
    p.set_defaults(func=_cmd_experiment_verify)

    p = sub.add_parser("compare", help="Compare stored experiments (comparability classes, no ranking).")
    common(p)
    p.add_argument("--experiment", action="append", required=True, help="Experiment id; give at least two.")
    p.add_argument("--output", default=None, help="Write a .md or .json report instead of printing.")
    p.set_defaults(func=_cmd_compare)
