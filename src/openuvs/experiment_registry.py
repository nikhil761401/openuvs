"""Experiment registry: persistent, tamper-evident evaluation records.

Each record binds one model, one prediction submission, one protocol profile and
one HDF5 reference (by SHA-256) to the per-video metric outputs, the random seed
and trial count, and the software and environment that produced them. The record
identifier is a hash of the result-defining content, so identical re-runs map to
the same record and `verify()` detects any edit to the stored values.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Optional

from .ecosystem_common import EcosystemError, content_sha256, read_json, short_id, write_json_atomic

SCHEMA = "openuvs.experiments/1"


class ExperimentRegistryError(EcosystemError):
    pass


@dataclass(frozen=True)
class ExperimentRecord:
    experiment_id: str
    model_id: str
    model_version: str
    submission_id: str
    adapter_name: str
    protocol_id: str
    protocol_version: str
    protocol_fingerprint_sha256: str
    dataset_name: str
    h5_sha256: str
    split_index: int
    n_trials: int
    random_baseline_seed: int
    eval_metric: str
    rows: tuple
    aggregates: dict
    n_videos_ok: int
    n_videos_failed: int
    complete: bool
    openuvs_version: str
    python_version: str
    platform: str
    numpy_version: str
    created_utc: str
    content_sha256: str

    def identity_payload(self) -> dict:
        return {
            "model": [self.model_id, self.model_version], "submission": self.submission_id,
            "protocol": [self.protocol_id, self.protocol_version, self.protocol_fingerprint_sha256],
            "dataset": self.dataset_name, "h5": self.h5_sha256, "split_index": self.split_index,
            "n_trials": self.n_trials, "seed": self.random_baseline_seed,
            "eval_metric": self.eval_metric, "rows": [dict(r) for r in self.rows],
            "aggregates": self.aggregates,
        }

    def verify(self) -> bool:
        """True when the stored content still matches its recorded hash and identifier."""
        digest = content_sha256(self.identity_payload())
        return digest == self.content_sha256 and self.experiment_id == "exp-" + digest[:12]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["rows"] = [dict(r) for r in self.rows]
        return d


def make_experiment_id(payload: dict) -> tuple:
    digest = content_sha256(payload)
    return "exp-" + digest[:12], digest


class ExperimentStore:
    def __init__(self) -> None:
        self._items: dict[str, ExperimentRecord] = {}

    def add(self, rec: ExperimentRecord) -> ExperimentRecord:
        if not rec.verify():
            raise ExperimentRegistryError("Record does not match its own content hash; refusing to store it.")
        return self._items.setdefault(rec.experiment_id, rec)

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
        data = read_json(path, SCHEMA)
        store = cls()
        for d in data.get("experiments", []):
            d = dict(d)
            d["rows"] = tuple(d["rows"])
            store.add(ExperimentRecord(**d))
        return store
