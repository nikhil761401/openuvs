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
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from .ecosystem_common import EcosystemError, check_identifier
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


def _builtin(schema: MethodSchema) -> Adapter:
    return Adapter(
        name=schema.value,
        version="1.0.0",
        description=f"Built-in {schema.value} prediction schema (verified import path).",
        loader=lambda p, _s=schema: _load_prediction_array(Path(p), _s),
        filename_for=lambda vid, _s=schema: _expected_prediction_filename(vid, _s),
        builtin=True,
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
