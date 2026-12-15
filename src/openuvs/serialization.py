"""Deterministic JSON serialization for dataclasses defined in models.py.

Standard-library only (dataclasses.asdict + json). Enum values are
serialized as their .value string. Keys are sorted and output is
stable so that repeated serialization of an unchanged object produces
byte-identical output (a documented Stage 8G MVP requirement:
"deterministic registry serialization").
"""
from __future__ import annotations

import dataclasses
import json
from enum import Enum
from typing import Any


def _default(obj: Any) -> Any:
    if isinstance(obj, Enum):
        return obj.value
    if dataclasses.is_dataclass(obj):
        return dataclasses.asdict(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def to_json(obj: Any, *, indent: int = 2) -> str:
    """Serialize a dataclass (or nested dataclasses) to deterministic JSON."""
    if dataclasses.is_dataclass(obj):
        payload = dataclasses.asdict(obj)
    else:
        payload = obj
    return json.dumps(payload, default=_default, indent=indent, sort_keys=True)
