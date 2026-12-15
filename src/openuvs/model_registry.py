"""Model registry: structured metadata describing a UVS method.

Registration records WHAT a method is (supervision, feature backbone, training
conditions, checkpoint hash, upstream citation and licence, which adapter reads
its predictions). It is separate from prediction submission. A registered model
has status "registered": registration is a metadata record, not evidence that
any result is correct or reproducible.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional

from .adapters import AdapterRegistry
from .ecosystem_common import (
    EcosystemError, check_identifier, check_sha256, read_json, write_json_atomic,
)

SCHEMA = "openuvs.model_registry/1"
SUPERVISION_VALUES = ("unsupervised", "weakly-supervised", "supervised", "unspecified")


class ModelRegistryError(EcosystemError):
    pass


@dataclass(frozen=True)
class ModelRecord:
    model_id: str
    version: str
    display_name: str
    adapter_name: str
    supervision: str = "unspecified"
    feature_backbone: Optional[str] = None
    training_conditions: Optional[str] = None
    checkpoint_sha256: Optional[str] = None
    upstream_citation: Optional[str] = None
    upstream_url: Optional[str] = None
    upstream_license: Optional[str] = None
    contributors: tuple = ()
    notes: Optional[str] = None
    status: str = field(default="registered", init=False)

    def validate(self) -> None:
        check_identifier(self.model_id, "model_id")
        check_identifier(self.version, "version")
        if not self.display_name or not self.display_name.strip():
            raise ModelRegistryError("display_name must be non-empty.")
        if not self.adapter_name:
            raise ModelRegistryError("adapter_name must be given.")
        if self.supervision not in SUPERVISION_VALUES:
            raise ModelRegistryError(
                f"supervision must be one of {SUPERVISION_VALUES}; got {self.supervision!r}."
            )
        check_sha256(self.checkpoint_sha256, "checkpoint_sha256")

    def to_dict(self) -> dict:
        d = asdict(self)
        d["contributors"] = list(self.contributors)
        return d


class ModelRegistry:
    def __init__(self) -> None:
        self._records: dict[tuple, ModelRecord] = {}

    def register(self, record: ModelRecord, adapters: Optional[AdapterRegistry] = None) -> ModelRecord:
        record.validate()
        if adapters is not None and not adapters.has(record.adapter_name):
            raise ModelRegistryError(
                f"Adapter {record.adapter_name!r} is not registered; registered adapters: "
                f"{adapters.names()}."
            )
        key = (record.model_id, record.version)
        existing = self._records.get(key)
        if existing is not None:
            if existing == record:
                return existing
            raise ModelRegistryError(
                f"{record.model_id} {record.version} is already registered with different "
                f"metadata. Register the changed metadata under a new version."
            )
        self._records[key] = record
        return record

    def get(self, model_id: str, version: str) -> Optional[ModelRecord]:
        return self._records.get((model_id, version))

    def all_records(self) -> list[ModelRecord]:
        return [self._records[k] for k in sorted(self._records)]

    def save(self, path) -> None:
        write_json_atomic(path, {
            "schema": SCHEMA,
            "models": [r.to_dict() for r in self.all_records()],
        })

    @classmethod
    def load(cls, path) -> "ModelRegistry":
        data = read_json(path, SCHEMA)
        reg = cls()
        for d in data.get("models", []):
            d = dict(d)
            d.pop("status", None)
            d["contributors"] = tuple(d.get("contributors") or ())
            try:
                reg.register(ModelRecord(**d))
            except TypeError as e:
                raise ModelRegistryError(f"Malformed model entry: {e}") from e
        return reg
