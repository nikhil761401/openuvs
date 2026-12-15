"""Versioned protocol registry.

A protocol profile states every evaluation choice that affects a result: dataset
and version, split definition, human-reference aggregation (average or maximum,
both kept as explicit alternatives), summary budget, segmentation assumption,
metric set, random-baseline procedure, trial count and seed, and the software
that implements it. Profiles are immutable once registered: a changed profile
must be registered under a new version. Nothing here asserts that any single
convention is correct, only that it is explicit and recorded.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from typing import Optional

from . import __version__
from .ecosystem_common import (
    EcosystemError, check_identifier, check_sha256, content_sha256, read_json, write_json_atomic,
)
from .models import ProtocolFingerprint
from .protocol_configuration import build_fingerprint

SCHEMA = "openuvs.protocol_registry/1"
AGGREGATIONS = ("avg", "max")
DEFAULT_METRICS = ("S", "F", "H", "PoR", "PoH")


class ProtocolRegistryError(EcosystemError):
    pass


@dataclass(frozen=True)
class ProtocolProfile:
    protocol_id: str
    version: str
    dataset_name: str
    dataset_version: str
    partition_family: str
    split_set_hash: str
    aggregation_convention: str
    summary_budget: float = 0.15
    segmentation: str = "change-points-from-hdf5-reference"
    metric_set: tuple = DEFAULT_METRICS
    random_baseline_algorithm: str = "knapsack-key-shot-v1"
    random_baseline_budget_rule: str = "15pct-knapsack"
    random_baseline_trials: int = 100
    random_baseline_seed: int = 0
    software_name: str = "openuvs"
    software_version: str = __version__
    split_manifest_sha256: Optional[str] = None  # optional pin to one split manifest (see split_manifest.py)
    notes: Optional[str] = None

    def validate(self) -> None:
        check_identifier(self.protocol_id, "protocol_id")
        check_identifier(self.version, "version")
        for label in ("dataset_name", "dataset_version", "partition_family", "split_set_hash",
                      "segmentation", "random_baseline_algorithm", "random_baseline_budget_rule"):
            if not getattr(self, label):
                raise ProtocolRegistryError(f"{label} must be non-empty.")
        if self.aggregation_convention not in AGGREGATIONS:
            raise ProtocolRegistryError(
                f"aggregation_convention must be one of {AGGREGATIONS}; "
                f"got {self.aggregation_convention!r}."
            )
        if not (0.0 < float(self.summary_budget) <= 1.0):
            raise ProtocolRegistryError("summary_budget must be in (0, 1].")
        if not self.metric_set:
            raise ProtocolRegistryError("metric_set must be non-empty.")
        if not isinstance(self.random_baseline_trials, int) or self.random_baseline_trials < 1:
            raise ProtocolRegistryError("random_baseline_trials must be a positive integer.")
        if not isinstance(self.random_baseline_seed, int):
            raise ProtocolRegistryError("random_baseline_seed must be an integer.")
        if self.split_manifest_sha256 is not None:
            check_sha256(self.split_manifest_sha256, "split_manifest_sha256")

    def _semantic(self) -> dict:
        d = asdict(self)
        d.pop("notes")
        d["metric_set"] = list(self.metric_set)
        if d.get("split_manifest_sha256") is None:
            # Omitted when unset so protocols registered before manifests existed keep their fingerprint.
            d.pop("split_manifest_sha256", None)
        return d

    def fingerprint_hash(self) -> str:
        """SHA-256 of every field that can change a result (notes excluded)."""
        return content_sha256(self._semantic())

    def to_protocol_fingerprint(self, checkpoint_hash: Optional[str] = None) -> ProtocolFingerprint:
        return build_fingerprint({
            "dataset_name": self.dataset_name,
            "dataset_version": self.dataset_version,
            "partition_family": self.partition_family,
            "split_set_hash": self.split_set_hash,
            "aggregation_convention": self.aggregation_convention,
            "random_baseline_trials": self.random_baseline_trials,
            "random_baseline_seed": self.random_baseline_seed,
            "random_baseline_algorithm": self.random_baseline_algorithm,
            "random_baseline_budget_rule": self.random_baseline_budget_rule,
            "metric_set": list(self.metric_set),
            "software_version": self.software_version,
            "checkpoint_hash": checkpoint_hash,
        })

    def to_dict(self) -> dict:
        d = asdict(self)
        d["metric_set"] = list(self.metric_set)
        d["fingerprint_sha256"] = self.fingerprint_hash()
        return d

    def with_aggregation(self, convention: str, new_version: str) -> "ProtocolProfile":
        """A sibling profile that differs only in aggregation convention, under a new version."""
        return replace(self, aggregation_convention=convention, version=new_version)


def diff_profiles(a: ProtocolProfile, b: ProtocolProfile) -> dict:
    da, db = a._semantic(), b._semantic()
    keys = sorted(set(da) | set(db))
    return {k: (da.get(k), db.get(k)) for k in keys if da.get(k) != db.get(k) and k != "version"}


class ProtocolRegistry:
    def __init__(self) -> None:
        self._profiles: dict[tuple, ProtocolProfile] = {}

    def register(self, profile: ProtocolProfile) -> ProtocolProfile:
        profile.validate()
        key = (profile.protocol_id, profile.version)
        existing = self._profiles.get(key)
        if existing is not None:
            if existing._semantic() == profile._semantic():
                return existing
            raise ProtocolRegistryError(
                f"{profile.protocol_id} version {profile.version} is already registered with "
                f"different content ({sorted(diff_profiles(existing, profile))}). Profiles are "
                f"immutable: register the change under a new version."
            )
        self._profiles[key] = profile
        return profile

    def get(self, protocol_id: str, version: str) -> Optional[ProtocolProfile]:
        return self._profiles.get((protocol_id, version))

    def versions(self, protocol_id: str) -> list[str]:
        return sorted(v for (pid, v) in self._profiles if pid == protocol_id)

    def all_profiles(self) -> list[ProtocolProfile]:
        return [self._profiles[k] for k in sorted(self._profiles)]

    def save(self, path) -> None:
        write_json_atomic(path, {"schema": SCHEMA, "protocols": [p.to_dict() for p in self.all_profiles()]})

    @classmethod
    def load(cls, path) -> "ProtocolRegistry":
        data = read_json(path, SCHEMA)
        reg = cls()
        for d in data.get("protocols", []):
            d = dict(d)
            recorded = d.pop("fingerprint_sha256", None)
            d["metric_set"] = tuple(d["metric_set"])
            try:
                profile = ProtocolProfile(**d)
            except TypeError as e:
                raise ProtocolRegistryError(f"Malformed protocol entry: {e}") from e
            if recorded is not None and recorded != profile.fingerprint_hash():
                raise ProtocolRegistryError(
                    f"{profile.protocol_id} {profile.version}: stored fingerprint does not match "
                    f"its content; the file was altered or written by an incompatible version."
                )
            reg.register(profile)
        return reg
