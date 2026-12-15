"""Experiment registry: persistent, tamper-evident evaluation records.

Each record binds one model, one prediction submission, one protocol profile and
one HDF5 reference (by SHA-256) to the per-video metric outputs, the random seed
and trial count, and the software and environment that produced them.

Two different hashes are kept, because they prove different things.

identity_sha256 (experiment identity)
    SHA-256 of the result-defining INPUTS only: model, submission and the
    SHA-256 of every prediction file, protocol identifier, version and
    fingerprint, dataset, reference-file SHA-256, split index and split manifest
    hash, seed, trial count, aggregation, adapter name and version. It excludes
    outputs, timestamps and environment, so an identical re-run maps to the same
    identity and `experiment_id` ("exp-" plus the first 12 hex characters). It
    proves that two records were produced from the same declared inputs. It does
    not prove that their outputs agree, or that the inputs are what a contributor
    says they are.

record_sha256 (record integrity)
    SHA-256 of the complete serialized record: identity, outputs (per-video rows,
    aggregates, coverage), provenance and environment (OpenUVS, Python, platform
    and NumPy versions) and the creation timestamp. Changing any stored field,
    including the timestamp, makes `verify()` fail. It proves the stored record is
    unchanged since it was created. It does not prove who created it, that the
    environment fields are truthful, or that the computation was correct: anyone
    able to edit a file can also recompute both hashes, so a hash is tamper
    evidence against accidental or casual edits, not a signature.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Optional

from .ecosystem_common import EcosystemError, content_sha256, read_json, write_json_atomic

SCHEMA = "openuvs.experiments/2"
LEGACY_SCHEMA = "openuvs.experiments/1"


class ExperimentRegistryError(EcosystemError):
    pass


@dataclass(frozen=True)
class ExperimentRecord:
    experiment_id: str
    model_id: str
    model_version: str
    submission_id: str
    adapter_name: str
    adapter_version: str
    protocol_id: str
    protocol_version: str
    protocol_fingerprint_sha256: str
    dataset_name: str
    h5_sha256: str
    split_index: int
    split_manifest_id: Optional[str]
    split_manifest_sha256: Optional[str]
    n_trials: int
    random_baseline_seed: int
    eval_metric: str
    rows: tuple
    aggregates: dict
    coverage: dict
    completion_status: str
    n_videos_ok: int
    n_videos_failed: int
    complete: bool
    openuvs_version: str
    python_version: str
    platform: str
    numpy_version: str
    created_utc: str
    identity_sha256: str
    record_sha256: str

    # ---- A1: identity ----
    def identity_payload(self) -> dict:
        return {
            "model": [self.model_id, self.model_version],
            "submission": self.submission_id,
            "predictions": sorted([r["video_id"], r["prediction_sha256"]] for r in self.rows),
            "adapter": [self.adapter_name, self.adapter_version],
            "protocol": [self.protocol_id, self.protocol_version, self.protocol_fingerprint_sha256],
            "dataset": self.dataset_name, "h5": self.h5_sha256, "split_index": self.split_index,
            "split_manifest_sha256": self.split_manifest_sha256,
            "n_trials": self.n_trials, "seed": self.random_baseline_seed, "eval_metric": self.eval_metric,
        }

    def compute_identity_sha256(self) -> str:
        return content_sha256(self.identity_payload())

    # ---- A2: full-record integrity ----
    def record_payload(self) -> dict:
        d = asdict(self)
        d.pop("record_sha256")
        d["rows"] = [dict(r) for r in self.rows]
        return d

    def compute_record_sha256(self) -> str:
        return content_sha256(self.record_payload())

    def verify_detail(self) -> dict:
        ident = self.compute_identity_sha256()
        return {
            "identity_matches": ident == self.identity_sha256,
            "experiment_id_matches": self.experiment_id == "exp-" + ident[:12],
            "record_matches": self.compute_record_sha256() == self.record_sha256,
        }

    def verify(self) -> bool:
        """True only when identity, experiment id and the full-record hash all still match."""
        return all(self.verify_detail().values())

    def to_dict(self) -> dict:
        d = asdict(self)
        d["rows"] = [dict(r) for r in self.rows]
        return d


def seal_record(**values) -> ExperimentRecord:
    """Build a record from every field except the two hashes and the id, then seal it."""
    values = dict(values)
    values["rows"] = tuple(values["rows"])
    draft = ExperimentRecord(experiment_id="", identity_sha256="", record_sha256="", **values)
    ident = draft.compute_identity_sha256()
    with_id = _replace(draft, experiment_id="exp-" + ident[:12], identity_sha256=ident)
    return _replace(with_id, record_sha256=with_id.compute_record_sha256())


def _replace(rec: ExperimentRecord, **changes) -> ExperimentRecord:
    d = {f.name: getattr(rec, f.name) for f in fields(rec)}
    d.update(changes)
    return ExperimentRecord(**d)


class ExperimentStore:
    def __init__(self) -> None:
        self._items: dict[str, ExperimentRecord] = {}

    def add(self, rec: ExperimentRecord) -> ExperimentRecord:
        if not rec.verify():
            raise ExperimentRegistryError("Record does not match its own identity or integrity hash; refusing to store it.")
        existing = self._items.get(rec.experiment_id)
        if existing is None:
            self._items[rec.experiment_id] = rec
            return rec
        if existing.rows != rec.rows or existing.aggregates != rec.aggregates:
            raise ExperimentRegistryError(
                f"{rec.experiment_id}: same inputs (identity) but different results than the stored record. "
                "Evaluation is expected to be deterministic; investigate before storing."
            )
        return existing

    def get(self, experiment_id: str) -> Optional[ExperimentRecord]:
        return self._items.get(experiment_id)

    def all(self) -> list[ExperimentRecord]:
        return [self._items[k] for k in sorted(self._items)]

    def query(self, *, model_id: Optional[str] = None, protocol_id: Optional[str] = None,
              dataset_name: Optional[str] = None) -> list[ExperimentRecord]:
        out = []
        for r in self.all():
            if model_id and r.model_id != model_id:
                continue
            if protocol_id and r.protocol_id != protocol_id:
                continue
            if dataset_name and r.dataset_name != dataset_name:
                continue
            out.append(r)
        return out

    def save(self, path) -> None:
        write_json_atomic(path, {"schema": SCHEMA, "experiments": [r.to_dict() for r in self.all()]})

    @classmethod
    def load(cls, path) -> "ExperimentStore":
        try:
            data = read_json(path, SCHEMA)
        except EcosystemError:
            try:
                read_json(path, LEGACY_SCHEMA)
            except EcosystemError:
                raise
            raise ExperimentRegistryError(
                f"{getattr(path, 'name', path)} uses the older '{LEGACY_SCHEMA}' record layout (one content hash). "
                "Its records cannot be upgraded because the new identity and integrity hashes cover fields it "
                "never stored; re-run batch-run to create '" + SCHEMA + "' records."
            ) from None
        store = cls()
        known = {f.name for f in fields(ExperimentRecord)}
        for d in data.get("experiments", []):
            d = dict(d)
            if set(d) != known:
                raise ExperimentRegistryError(f"Malformed experiment entry: fields {sorted(set(d) ^ known)} differ.")
            d["rows"] = tuple(d["rows"])
            store.add(ExperimentRecord(**d))
        return store
