"""Synthetic test fixtures. No original project dataset is ever touched here.

Every fixture builds a temporary directory of small, invented text
files, never a copy of or reference to SumMe/TVSum data.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path


def research_root() -> Path:
    """Folder that holds the original research outputs (outputs/, 5 Dataset/, 4 Repo/).

    The real-data tests read these files; they never write to them. Resolution
    order: the OPENUVS_RESEARCH_ROOT environment variable, then the nearest
    ancestor of this file that contains both outputs/stage8d_experiment1 and
    5 Dataset, then the historical default (four levels above this file).
    """
    env = os.environ.get("OPENUVS_RESEARCH_ROOT")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "outputs" / "stage8d_experiment1").is_dir() and (parent / "5 Dataset").is_dir():
            return parent
    return here.parents[3 + 1]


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
