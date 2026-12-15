"""Minimal CLI for Stage 1 (+ Stage 1.1 persistence). Stdlib only (argparse).

Not a full implementation of the CLI workflow in
open_uvs_mvp/design/cli/README.md (that design spans all 7 MVP
modules; only `register-dataset`/`validate-dataset`/`audit`/`import`/
`score` are wired up here). Scope is deliberately narrow: Stage 1
authorizes only Dataset Registry + Reproducibility Auditor; Stage 1.1
authorizes only adding file-backed persistence to it.

Stage 1.1 adds an optional `--store PATH` flag to `register-dataset`
and `validate-dataset` (and to `audit`'s registry lookup). Before
Stage 1.1, every CLI invocation started a brand-new, empty in-memory
DatasetRegistry, so no registration or validation history survived
between CLI calls. With `--store PATH` given, each command now loads
the existing registry from that path first (or starts empty if the
path does not exist yet - the documented "no store file yet" case),
applies its operation, and saves the registry back to the same path
before exiting - so repeated CLI invocations against the same
`--store` path accumulate state across process restarts. Omitting
`--store` preserves the exact original Stage 1 behavior (a fresh,
non-persisted registry every call) for full backward compatibility.

Stage 2 adds a single new `import` subcommand (Prediction Import,
Module 2 only). It is intentionally thin: it parses 4-5 flags, calls
openuvs.prediction_import.import_predictions(), and prints/saves the
resulting NormalizedScores as JSON via the existing generic
serialization.to_json(). `import` never touches DatasetRegistry or
--store: NormalizedScores is an independent representation (frozen
decision #3 of the Stage 2 authorization), so it has nothing to do
with the registry commands above.

Phase 2 (CLI integration deliverable) adds a single new `score`
subcommand, the first evaluation/scoring command this CLI has ever
had. It is additive-only orchestration over the already-implemented
and already-natively-verified `video_evaluation.evaluate_video()`
(Module 4 orchestration layer): it maps CLI flags to that function's
keyword arguments, calls it, and displays the resulting
`VideoMetricResult` (S/F/H/PoR/PoH plus provenance). It introduces NO
new scientific logic of its own - exactly like `evaluate_video()`
itself, `_cmd_score()` is pure plumbing.

`score` takes direct file-path flags (`--h5`/`--prediction`/
`--method-schema`/`--video-id`), the same established pattern `import`
already uses - NOT the `--run-id`-based invocation sketched in
design/cli/README.md's aspirational design doc. That design assumes a
persisted "run" produced by `register-dataset`+`import` that can later
be looked up by id; no such run-registry exists anywhere in this
project (see KNOWN_LIMITATIONS.md item 13: NormalizedScores from
`import` is intentionally never persisted), and inventing one here
would be a new, unrelated persistence module, out of this
deliverable's authorized scope. `score` therefore never touches
DatasetRegistry/--store either, for the same reason `import` doesn't.

The "frozen evaluation protocol" `score` accepts or loads is three
independent, already-implemented pieces (there is no single
project file that holds all three together):
  - `--eval-metric {avg,max}`: an optional override of the frozen
    per-dataset convention (`human_reference_aggregation.
    eval_metric_for_dataset()` - SumMe="max", TVSum="avg"). Auto-
    derived from `--dataset` when omitted.
  - `--algorithm1-seed INT` / `--seed-registry PATH` (mutually
    exclusive, exactly one required): either the seed is supplied
    directly, or it is looked up from a seed-registry CSV via
    `random_baseline_engine.SeedRegistryReader.get_algorithm1_seed()`
    (verbatim lookup keyed on dataset/partition_family/split_index -
    never regenerated or guessed).
  - `--n-trials` / `--proportion`: expose `evaluate_video()`'s own
    frozen defaults (100 / 0.15) as overridable flags rather than
    silently hardcoding them.

`score` does NOT invoke the Reproducibility Auditor (`audit.py`'s
`audit()`). That function audits a whole-run `ProvenanceRecord`/
`ProtocolFingerprint` (split_set_hash, checkpoint_hash,
aggregation_convention, software_version, etc.) - fields that do not
correspond to what one `evaluate_video()` call has available.
Fabricating a mapping onto those fields would mean inventing values
`score` has no real way to supply, which this deliverable's governing
instructions explicitly forbid ("never silently invent missing
protocol values"). Instead `score` displays the provenance fields
`VideoMetricResult` already carries (h5_file_sha256,
prediction_file_sha256, algorithm1_seed, n_trials, eval_metric) - this
is a disclosed, deliberate scope boundary, not an oversight.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .models import ProtocolFingerprint, ProvenanceRecord
from .registry import DatasetRegistry
from .audit import audit, current_environment_fingerprint, human_readable_report as audit_human_report
from .registry import DatasetRegistry as _DR  # noqa: F401 (re-export clarity)
from .serialization import to_json
from .prediction_import import import_predictions, PredictionFormatError
from .video_evaluation import evaluate_video, ReferenceDataError
from .random_baseline_engine import SeedRegistryReader, RandomBaselineError
from .human_reference_aggregation import eval_metric_for_dataset, HumanReferenceError
from .metric_engine import MetricInputError


def _cmd_register_dataset(args: argparse.Namespace) -> int:
    registry = DatasetRegistry.load(args.store) if args.store else DatasetRegistry()
    root = Path(args.root)
    manifest = registry.build_manifest_from_directory(
        args.name, args.version, root, notes=args.notes or ""
    )
    record = registry.register(args.name, args.version, manifest, allow_reregister=bool(args.store))
    print(f"Registered {args.name} v{args.version}: "
          f"{len(manifest.files)} files, status={record.status.value}")
    if args.manifest_out:
        Path(args.manifest_out).write_text(to_json(manifest))
        print(f"Manifest written to {args.manifest_out}")
    if args.store:
        registry.save(args.store)
        print(f"Registry store updated: {args.store}")
    return 0


def _cmd_validate_dataset(args: argparse.Namespace) -> int:
    registry = DatasetRegistry.load(args.store) if args.store else DatasetRegistry()
    manifest_data = json.loads(Path(args.manifest_in).read_text())
    from .models import DatasetManifest, FileEntry
    manifest = DatasetManifest(
        dataset_name=manifest_data["dataset_name"],
        dataset_version=manifest_data["dataset_version"],
        files=[FileEntry(**f) for f in manifest_data["files"]],
        notes=manifest_data.get("notes", ""),
    )
    registry.register(args.name, args.version, manifest, allow_reregister=True)
    report = registry.validate(
        args.name, args.version, Path(args.root),
        reject_unexpected_files=args.reject_unexpected,
    )
    print(DatasetRegistry.human_readable_report(report))
    if args.report_out:
        Path(args.report_out).write_text(to_json(report))
    if args.store:
        registry.save(args.store)
        print(f"Registry store updated: {args.store}")
    return 0 if report.status.value == "VALIDATED" else 1


def _cmd_audit(args: argparse.Namespace) -> int:
    fp = ProtocolFingerprint(
        dataset_name=args.dataset_name,
        dataset_version=args.dataset_version,
        partition_family=args.partition_family,
        split_set_hash=args.split_set_hash,
        aggregation_convention=args.aggregation_convention,
        random_baseline_trials=args.random_baseline_trials,
        random_baseline_seed=args.random_baseline_seed,
        metric_set=args.metric_set.split(",") if args.metric_set else None,
        checkpoint_hash=args.checkpoint_hash,
        software_version=sys.version.split()[0],
    )
    record = ProvenanceRecord(
        run_id=args.run_id,
        protocol_fingerprint=fp,
        environment_fingerprint=current_environment_fingerprint(),
    )
    # Stage 1.1: an optional --store lets artifact_integrity be checked
    # against a persisted registry's records instead of always being
    # INDETERMINATE for "no registry supplied" (unchanged default when
    # --store is omitted, matching Stage 1's original CLI behavior).
    registry = DatasetRegistry.load(args.store) if args.store else None
    report = audit(record, registry=registry)
    print(audit_human_report(report))
    if args.report_out:
        Path(args.report_out).write_text(to_json(report))
    return 0


def _cmd_import(args: argparse.Namespace) -> int:
    """Stage 2, Module 2 only: import and normalize one video's
    prediction. Never computes PoR/PoH/F1 or any other metric - this
    command's output is a NormalizedScores JSON dump, nothing more."""
    try:
        result = import_predictions(
            h5_path=args.h5,
            prediction_path=args.prediction,
            method_schema=args.method_schema,
            video_id=args.video_id,
            dataset_reference=args.dataset_reference,
        )
    except PredictionFormatError as e:
        print(f"Prediction import failed: {e}", file=sys.stderr)
        return 1
    print(to_json(result))
    if args.output:
        Path(args.output).write_text(to_json(result))
        print(f"Normalized scores written to {args.output}", file=sys.stderr)
    return 0


def _cmd_score(args: argparse.Namespace) -> int:
    """Phase 2 CLI integration: additive orchestration of
    video_evaluation.evaluate_video() (Module 4). Maps CLI flags to
    that function's keyword arguments, resolves the frozen-protocol
    inputs it requires (eval_metric / algorithm1_seed), calls it
    exactly once, and displays the resulting VideoMetricResult. Never
    computes S/F/H/PoR/PoH itself, never silently invents a missing
    protocol value (an unresolvable eval_metric or seed is a hard
    error, not a default), and never duplicates evaluate_video()'s own
    scientific logic."""
    # --- Resolve random_baseline_seed: direct flag, or seed-registry
    # CSV lookup (SeedRegistryReader never regenerates/guesses a seed;
    # a missing/ambiguous row is a hard error, not a fallback). The
    # argparse mutually-exclusive group below guarantees exactly one
    # of these two was supplied.
    if args.algorithm1_seed is not None:
        seed = args.algorithm1_seed
    else:
        try:
            reader = SeedRegistryReader(args.seed_registry)
            seed = reader.get_algorithm1_seed(
                args.dataset, args.partition_family, args.split_index
            )
        except RandomBaselineError as e:
            print(f"Seed registry lookup failed: {e}", file=sys.stderr)
            return 1
        except OSError as e:
            print(f"Could not read seed registry file {args.seed_registry!r}: {e}", file=sys.stderr)
            return 1

    # --- Resolve eval_metric: explicit override, or the frozen
    # per-dataset convention. An unrecognized dataset name is a hard
    # error (HumanReferenceError), never a silent guess.
    if args.eval_metric is not None:
        eval_metric = args.eval_metric
    else:
        try:
            eval_metric = eval_metric_for_dataset(args.dataset)
        except HumanReferenceError as e:
            print(f"Could not determine eval_metric for dataset {args.dataset!r}: {e}", file=sys.stderr)
            print("Pass --eval-metric explicitly to override.", file=sys.stderr)
            return 1

    try:
        result = evaluate_video(
            h5_path=args.h5,
            prediction_path=args.prediction,
            method_schema=args.method_schema,
            video_id=args.video_id,
            dataset=args.dataset,
            partition_family=args.partition_family,
            split_index=args.split_index,
            eval_metric=eval_metric,
            random_baseline_seed=seed,
            n_trials=args.n_trials,
            proportion=args.proportion,
            dataset_reference=args.dataset_reference,
        )
    except (PredictionFormatError, ReferenceDataError, RandomBaselineError,
            HumanReferenceError, MetricInputError) as e:
        print(f"Evaluation failed: {type(e).__name__}: {e}", file=sys.stderr)
        return 1

    por_str = f"{result.PoR:.6f}" if result.PoR is not None else f"None ({result.PoR_error})"
    poh_str = f"{result.PoH:.6f}" if result.PoH is not None else f"None ({result.PoH_error})"
    print(
        f"video_id={result.video_id} dataset={result.dataset} method={result.method} "
        f"partition_family={result.partition_family} split_index={result.split_index}\n"
        f"  S={result.S:.6f} F={result.F:.6f} H={result.H:.6f} eval_metric={result.eval_metric}\n"
        f"  PoR={por_str} PoH={poh_str}\n"
        f"  algorithm1_seed={result.algorithm1_seed} n_trials={result.n_trials} "
        f"proportion={args.proportion}\n"
        f"  n_frames={result.n_frames} n_segments={result.n_segments} "
        f"n_annotators={result.n_annotators}\n"
        f"  h5_file_sha256={result.h5_file_sha256}\n"
        f"  prediction_file_sha256={result.prediction_file_sha256}\n"
        f"  prediction_file={result.prediction_file}"
    )
    print(to_json(result))
    if args.output:
        Path(args.output).write_text(to_json(result))
        print(f"Video metric result written to {args.output}", file=sys.stderr)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="openuvs")
    sub = parser.add_subparsers(dest="command", required=True)

    p1 = sub.add_parser("register-dataset", help="Hash a directory and register it as a dataset version.")
    p1.add_argument("--name", required=True)
    p1.add_argument("--version", required=True)
    p1.add_argument("--root", required=True)
    p1.add_argument("--notes", default="")
    p1.add_argument("--manifest-out", default=None)
    p1.add_argument("--store", default=None,
                     help="Path to a persistent registry JSON store (Stage 1.1). "
                          "Loaded before, and saved after, this command if given; "
                          "omit for Stage 1's original non-persisted behavior.")
    p1.set_defaults(func=_cmd_register_dataset)

    p2 = sub.add_parser("validate-dataset", help="Validate a directory against a previously saved manifest JSON.")
    p2.add_argument("--name", required=True)
    p2.add_argument("--version", required=True)
    p2.add_argument("--root", required=True)
    p2.add_argument("--manifest-in", required=True)
    p2.add_argument("--report-out", default=None)
    p2.add_argument("--reject-unexpected", action="store_true")
    p2.add_argument("--store", default=None,
                     help="Path to a persistent registry JSON store (Stage 1.1). "
                          "Loaded before, and saved after, this command if given; "
                          "omit for Stage 1's original non-persisted behavior.")
    p2.set_defaults(func=_cmd_validate_dataset)

    p3 = sub.add_parser("audit", help="Audit a provenance record described via CLI flags.")
    p3.add_argument("--run-id", required=True)
    p3.add_argument("--dataset-name", default=None)
    p3.add_argument("--dataset-version", default=None)
    p3.add_argument("--partition-family", default=None)
    p3.add_argument("--split-set-hash", default=None)
    p3.add_argument("--aggregation-convention", default=None)
    p3.add_argument("--random-baseline-trials", type=int, default=None)
    p3.add_argument("--random-baseline-seed", type=int, default=None)
    p3.add_argument("--metric-set", default=None, help="comma-separated, e.g. F1,PoR,PoH")
    p3.add_argument("--checkpoint-hash", default=None)
    p3.add_argument("--report-out", default=None)
    p3.add_argument("--store", default=None,
                     help="Path to a persistent registry JSON store (Stage 1.1), "
                          "used to check artifact_integrity against a real, "
                          "persisted registry instead of being INDETERMINATE "
                          "for lack of a registry. Omit for Stage 1's original behavior.")
    p3.set_defaults(func=_cmd_audit)

    p4 = sub.add_parser(
        "import",
        help="Stage 2, Module 2 only: import and normalize one video's "
             "prediction (DSNet/CA-SUM/VASNet-XAI-SUM). No scoring/metric "
             "command is provided here - see the separate 'score' command.",
    )
    p4.add_argument("--h5", required=True, help="Path to the paired HDF5 dataset-metadata file.")
    p4.add_argument("--prediction", required=True, help="Path to the method's native prediction file (.npz or .npy).")
    p4.add_argument("--method-schema", required=True, choices=["DSNet", "CA-SUM", "VASNet-XAI-SUM"])
    p4.add_argument("--video-id", required=True, help="Video identifier - looked up in the HDF5 file and checked against the prediction filename.")
    p4.add_argument("--dataset-reference", default=None, help="Optional free-form label (e.g. SumMe); never validated against DatasetRegistry.")
    p4.add_argument("--output", default=None, help="Optional path to write the NormalizedScores JSON to.")
    p4.set_defaults(func=_cmd_import)

    p5 = sub.add_parser(
        "score",
        help="Evaluate one video's prediction against its HDF5 reference data "
             "and report S/F/H/PoR/PoH (Module 4, orchestrated via "
             "video_evaluation.evaluate_video()). Pure CLI orchestration - "
             "computes no scientific result itself.",
    )
    p5.add_argument("--h5", required=True, help="Path to the paired HDF5 dataset-metadata file.")
    p5.add_argument("--prediction", required=True, help="Path to the method's native prediction file (.npz or .npy).")
    p5.add_argument("--method-schema", required=True, choices=["DSNet", "CA-SUM", "VASNet-XAI-SUM"])
    p5.add_argument("--video-id", required=True, help="Video identifier - looked up in the HDF5 file and checked against the prediction filename.")
    p5.add_argument("--dataset", required=True, help="Dataset name, e.g. SumMe or TVSum (used for the frozen eval-metric lookup and as provenance).")
    p5.add_argument("--partition-family", required=True, help="e.g. DSNet or CA_SUM_VASNet_shared; used for the seed-registry lookup and as provenance.")
    p5.add_argument("--split-index", required=True, type=int)
    p5.add_argument(
        "--eval-metric", choices=["avg", "max"], default=None,
        help="Override the frozen per-dataset evaluation convention "
             "(human_reference_aggregation.eval_metric_for_dataset). "
             "Omit to auto-derive from --dataset.",
    )
    seed_group = p5.add_mutually_exclusive_group(required=True)
    seed_group.add_argument(
        "--algorithm1-seed", type=int, default=None,
        help="Directly supply the random-baseline (Algorithm 1) trial seed.",
    )
    seed_group.add_argument(
        "--seed-registry", default=None,
        help="Path to a seed-registry CSV (e.g. SEED_REGISTRY.csv); the seed "
             "is looked up via SeedRegistryReader using --dataset/"
             "--partition-family/--split-index. Never guesses a seed.",
    )
    p5.add_argument("--n-trials", type=int, default=100, help="Random-baseline trial count (frozen project default: 100).")
    p5.add_argument("--proportion", type=float, default=0.15, help="Summary-budget proportion (frozen project default: 0.15).")
    p5.add_argument("--dataset-reference", default=None, help="Optional free-form label; never validated against DatasetRegistry.")
    p5.add_argument("--output", default=None, help="Optional path to write the VideoMetricResult JSON to.")
    p5.set_defaults(func=_cmd_score)

    from .ecosystem_cli import add_ecosystem_commands
    add_ecosystem_commands(sub)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
