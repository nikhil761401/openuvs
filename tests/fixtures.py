"""Synthetic test fixtures. No original project dataset is ever touched here.

Every fixture builds a temporary directory of small, invented text
files, never a copy of or reference to SumMe/TVSum data.
"""
from __future__ import annotations

import tempfile
from pathlib import Path


def make_synthetic_dataset_dir(tmp_path: Path, files: dict[str, bytes]) -> Path:
    """Create `files` (relative_path -> content bytes) under tmp_path."""
    for rel, content in files.items():
        full = tmp_path / rel
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_bytes(content)
    return tmp_path


DEFAULT_SYNTHETIC_FILES = {
    "video_001/features.txt": b"synthetic-feature-data-001",
    "video_002/features.txt": b"synthetic-feature-data-002",
    "splits/split_0.txt": b"video_001\nvideo_002\n",
}
