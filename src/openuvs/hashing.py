"""SHA-256 hashing utilities. Standard-library only (hashlib)."""
from __future__ import annotations

import hashlib
from pathlib import Path

_CHUNK_SIZE = 1 << 20  # 1 MiB


def sha256_file(path: Path) -> str:
    """Return the SHA-256 hex digest of a file's contents.

    Reads in fixed-size chunks so this works for files of any size
    without loading the whole file into memory - important given this
    project's datasets/checkpoints can be large, even though this
    module itself never reads the original SumMe/TVSum data (see
    KNOWN_LIMITATIONS.md: synthetic fixtures only for Stage 1 tests).
    """
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(_CHUNK_SIZE)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
