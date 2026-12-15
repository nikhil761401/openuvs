"""Prediction adapters.

An adapter turns one method's native prediction file into a one-dimensional
array of finite importance scores, one value per sampled frame position
(`picks`) of the paired HDF5 reference. OpenUVS then upsamples that array to
frame level and aggregates it to segment scores with the same code used for the
three built-in schemas.

Built-in adapters (verified against the existing import path): DSNet, CA-SUM,
VASNet-XAI-SUM. Additional adapters can be registered by a contributor with
`AdapterRegistry.register()`. A registered adapter is only a declaration that a
loader exists: it is not evidence that the loader is correct for the method it
names, and OpenUVS makes no such claim.

Two ways to add an adapter
--------------------------
1. Declarative (data only, CLI-supported, persistent). A `DeclarativeAdapterSpec`
   names a file format (npy, npz, json, csv, txt), a file-name template and, where
   needed, a key or column. It is stored as JSON in the workspace
   (`adapters.json`) and turned into a loader by OpenUVS's own fixed code. No
   user-written code is executed, so a spec cannot run anything.
2. Python API (code, in-process only). `AdapterRegistry.register(Adapter(...))`
   accepts arbitrary callables. This runs whatever code the caller supplies, so
   it is available only to code you are already running yourself. The CLI never
   imports or executes a Python file named by a user or found in a workspace.

Prediction normalisation: every adapter output is validated to be a finite,
non-empty, one-dimensional float64 array with exactly one value per sampled
position of the HDF5 reference. OpenUVS deliberately offers no rescaling option,
because an affine change of scores can change which key-shots the knapsack picks.
"""
from __future__ import annotations

import csv
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from .ecosystem_common import EcosystemError, check_identifier, read_json, write_json_atomic
from .models import MethodSchema
from .prediction_import import _expected_prediction_filename, _load_prediction_array


class AdapterError(EcosystemError):
    """Adapter registration or loading failure."""


@dataclass(frozen=True)
class Adapter:
    name: str
    version: str
    description: str
    loader: Callable[[Path], np.ndarray]
    filename_for: Callable[[str], str]
    builtin: bool = False
    kind: str = "python"  # "builtin" | "declarative" | "python"
    datasets: tuple = ()  # datasets the adapter is declared for; empty means "not restricted by declaration"
    source: Optional[str] = None  # where the loader code or format description comes from
    input_contract: str = "one prediction file per video; one finite score per sampled frame position"


def _builtin(schema: MethodSchema) -> Adapter:
    return Adapter(
        name=schema.value,
        version="1.0.0",
        description=f"Built-in {schema.value} prediction schema (verified import path).",
        loader=lambda p, _s=schema: _load_prediction_array(Path(p), _s),
        filename_for=lambda vid, _s=schema: _expected_prediction_filename(vid, _s),
        builtin=True, kind="builtin", source="OpenUVS built-in schema",
    )


class AdapterRegistry:
    def __init__(self, *, include_builtin: bool = True) -> None:
        self._adapters: dict[str, Adapter] = {}
        if include_builtin:
            for schema in MethodSchema:
                self._adapters[schema.value] = _builtin(schema)

    def register(self, adapter: Adapter) -> Adapter:
        check_identifier(adapter.name, "adapter name")
        if not adapter.version or not adapter.description:
            raise AdapterError("An adapter needs a non-empty version and description.")
        if not callable(adapter.loader) or not callable(adapter.filename_for):
            raise AdapterError("An adapter needs callable 'loader' and 'filename_for'.")
        if adapter.name in self._adapters:
            raise AdapterError(f"An adapter named {adapter.name!r} is already registered.")
        self._adapters[adapter.name] = adapter
        return adapter

    def get(self, name: str) -> Adapter:
        try:
            return self._adapters[name]
        except KeyError:
            raise AdapterError(
                f"Unknown adapter {name!r}; registered adapters: {self.names()}."
            ) from None

    def check_dataset(self, name: str, dataset: str) -> None:
        """Refuse a dataset the adapter's author did not declare it for (empty declaration: no restriction)."""
        a = self.get(name)
        if a.datasets and dataset not in a.datasets:
            raise AdapterError(
                f"Adapter {name!r} is declared for datasets {list(a.datasets)}, not {dataset!r}."
            )

    def has(self, name: str) -> bool:
        return name in self._adapters

    def names(self) -> list[str]:
        return sorted(self._adapters)

    def load(self, name: str, path) -> np.ndarray:
        """Load a prediction file through adapter `name` and validate the array."""
        adapter = self.get(name)
        try:
            arr = np.asarray(adapter.loader(Path(path)), dtype=np.float64)
        except EcosystemError:
            raise
        except Exception as e:
            raise AdapterError(
                f"Adapter {name!r} could not read {Path(path).name!r}: {type(e).__name__}: {e}"
            ) from e
        if arr.ndim != 1 or arr.size == 0:
            raise AdapterError(
                f"Adapter {name!r} must return a non-empty 1-D array; got shape {arr.shape}."
            )
        if not np.isfinite(arr).all():
            raise AdapterError(f"Adapter {name!r} returned non-finite values.")
        return arr


# ---------------------------------------------------------------------------
# Declarative (data-only) adapters
# ---------------------------------------------------------------------------

SPEC_SCHEMA = "openuvs.adapter_specs/1"
SPEC_FORMATS = ("npy", "npz", "json", "csv", "txt")
MAX_PREDICTION_BYTES = 50 * 1024 * 1024
_TEMPLATE_OK = re.compile(r"^[A-Za-z0-9._{}-]+$")


@dataclass(frozen=True)
class DeclarativeAdapterSpec:
    name: str
    version: str
    description: str
    file_format: str
    filename_template: str  # must contain {video_id}
    key: Optional[str] = None  # npz array name; json key path with dots; csv column name
    csv_has_header: bool = True
    datasets: tuple = ()
    source: Optional[str] = None

    def validate(self) -> None:
        check_identifier(self.name, "adapter name")
        if not self.version or not self.description:
            raise AdapterError("An adapter spec needs a non-empty version and description.")
        if self.file_format not in SPEC_FORMATS:
            raise AdapterError(f"file_format must be one of {SPEC_FORMATS}; got {self.file_format!r}.")
        t = self.filename_template
        if "{video_id}" not in t or not _TEMPLATE_OK.match(t) or t.count("{") != t.count("{video_id}"):
            raise AdapterError("filename_template must contain {video_id} and only letters, digits, '.', '_', '-'; "
                               f"got {t!r}.")
        if ".." in t:
            raise AdapterError("filename_template must not contain '..'.")
        if self.file_format == "npz" and not self.key:
            raise AdapterError("An npz adapter needs a key (the array name inside the archive).")
        if self.file_format == "csv" and not self.key:
            raise AdapterError("A csv adapter needs a key (the column name, or a 0-based column index when "
                               "csv_has_header is false).")

    def to_dict(self) -> dict:
        d = asdict(self)
        d["datasets"] = list(self.datasets)
        return d


def _read_checked(path: Path) -> Path:
    if path.stat().st_size > MAX_PREDICTION_BYTES:
        raise AdapterError(f"{path.name} is larger than {MAX_PREDICTION_BYTES // (1024 * 1024)} MB; refusing to read it.")
    return path


def _load_by_spec(spec: DeclarativeAdapterSpec, path: Path) -> np.ndarray:
    path = _read_checked(Path(path))
    fmt = spec.file_format
    if fmt == "npy":
        return np.load(str(path), allow_pickle=False)
    if fmt == "npz":
        with np.load(str(path), allow_pickle=False) as z:
            if spec.key not in z.files:
                raise AdapterError(f"{path.name} has no array {spec.key!r}; it holds {sorted(z.files)}.")
            return z[spec.key]
    if fmt == "json":
        obj = json.loads(path.read_text(encoding="utf-8"))
        for part in (spec.key.split(".") if spec.key else []):
            if not isinstance(obj, dict) or part not in obj:
                raise AdapterError(f"{path.name}: key path {spec.key!r} not found.")
            obj = obj[part]
        return np.asarray(obj, dtype=np.float64)
    if fmt == "csv":
        with open(path, newline="", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        if not rows:
            raise AdapterError(f"{path.name} is empty.")
        if spec.csv_has_header:
            header, body = rows[0], rows[1:]
            if spec.key not in header:
                raise AdapterError(f"{path.name} has no column {spec.key!r}; columns are {header}.")
            idx = header.index(spec.key)
        else:
            body, idx = rows, int(spec.key)
        return np.asarray([float(r[idx]) for r in body if r], dtype=np.float64)
    return np.asarray(path.read_text(encoding="utf-8").split(), dtype=np.float64)


def build_adapter(spec: DeclarativeAdapterSpec) -> Adapter:
    spec.validate()
    return Adapter(
        name=spec.name, version=spec.version, description=spec.description,
        loader=lambda p, _s=spec: _load_by_spec(_s, p),
        filename_for=lambda vid, _s=spec: _s.filename_template.replace("{video_id}", vid),
        builtin=False, kind="declarative", datasets=tuple(spec.datasets), source=spec.source,
        input_contract=f"{spec.file_format} file named by '{spec.filename_template}'"
                       + (f", key '{spec.key}'" if spec.key else "")
                       + "; one finite score per sampled frame position",
    )


class AdapterSpecStore:
    """Persistent, data-only adapter declarations (workspace `adapters.json`)."""

    def __init__(self) -> None:
        self._specs: dict[str, DeclarativeAdapterSpec] = {}

    def add(self, spec: DeclarativeAdapterSpec) -> DeclarativeAdapterSpec:
        spec.validate()
        if spec.name in {s.value for s in MethodSchema}:
            raise AdapterError(f"{spec.name!r} is a built-in adapter name and cannot be redefined.")
        old = self._specs.get(spec.name)
        if old is not None and old != spec:
            raise AdapterError(f"Adapter {spec.name!r} is already declared with different content; "
                               "declare the change under a new name.")
        self._specs[spec.name] = spec
        return spec

    def all(self) -> list:
        return [self._specs[k] for k in sorted(self._specs)]

    def save(self, path) -> None:
        write_json_atomic(path, {"schema": SPEC_SCHEMA, "adapters": [s.to_dict() for s in self.all()]})

    @classmethod
    def load(cls, path) -> "AdapterSpecStore":
        data = read_json(path, SPEC_SCHEMA)
        store = cls()
        for d in data.get("adapters", []):
            d = dict(d)
            d["datasets"] = tuple(d.get("datasets", ()))
            try:
                store.add(DeclarativeAdapterSpec(**d))
            except TypeError as e:
                raise AdapterError(f"Malformed adapter spec: {e}") from e
        return store

    def into_registry(self, registry: "AdapterRegistry") -> "AdapterRegistry":
        for spec in self.all():
            registry.register(build_adapter(spec))
        return registry


def workspace_adapters(workspace) -> "AdapterRegistry":
    """Built-in adapters plus any declarative adapters stored in `<workspace>/adapters.json`."""
    reg = AdapterRegistry()
    p = Path(workspace) / "adapters.json"
    if p.exists():
        AdapterSpecStore.load(p).into_registry(reg)
    return reg
