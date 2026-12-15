"""Shared helpers for the OpenUVS ecosystem modules (model registry, adapters,
submissions, protocol registry, experiment registry, comparison).

Deterministic JSON: keys are sorted and the output has no run-dependent
content, so saving an unchanged registry twice produces identical bytes.
Identifiers are derived from content (SHA-256), so re-registering identical
content is idempotent and differing content under the same identifier is
rejected rather than overwritten.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class EcosystemError(ValueError):
    """Base class for ecosystem validation and persistence errors."""


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def content_sha256(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def short_id(prefix: str, obj: Any) -> str:
    return f"{prefix}-{content_sha256(obj)[:12]}"


def utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def check_identifier(value: str, label: str) -> str:
    if not isinstance(value, str) or not ID_PATTERN.match(value):
        raise EcosystemError(
            f"{label} must be 1-64 characters (letters, digits, '.', '_', '-'), "
            f"starting with a letter or digit; got {value!r}."
        )
    return value


def check_sha256(value, label: str):
    if value is None:
        return None
    if not isinstance(value, str) or not SHA256_PATTERN.match(value):
        raise EcosystemError(f"{label} must be a 64-character lowercase hex SHA-256 digest.")
    return value


def write_json_atomic(path, payload: Any) -> None:
    """Write deterministic JSON via a temporary file and an atomic rename."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=True) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def read_json(path, expected_schema: str) -> dict:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise EcosystemError(f"File not found: {path.name}") from None
    except (OSError, json.JSONDecodeError) as e:
        raise EcosystemError(f"Could not read {path.name}: {type(e).__name__}.") from e
    if not isinstance(data, dict) or data.get("schema") != expected_schema:
        raise EcosystemError(
            f"{path.name} is not a '{expected_schema}' file (unexpected or missing 'schema')."
        )
    return data
