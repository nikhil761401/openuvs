#!/usr/bin/env python3
"""Build a small, deterministic, synthetic example for the OpenUVS researcher guide.

This is NOT SumMe or TVSum and its numbers say nothing about any method.
It exists only so the whole OpenUVS workflow can be run end to end by anyone,
without a licensed dataset or a trained model.

Usage:
    python3 scripts/make_example_fixture.py example_fixture

Creates:
    example_fixture/data/synthetic_reference.h5      five invented videos
    example_fixture/predictions/model_a/*.npz        DSNet-format predictions
    example_fixture/predictions/model_b/*.npz        DSNet-format predictions
    example_fixture/predictions/custom/*.npy         plain .npy predictions

Requires numpy and h5py.
"""
import sys
from pathlib import Path

import h5py
import numpy as np

N_FRAMES = 200
PICKS = list(range(0, N_FRAMES, 2))
VIDEOS = ["video_1", "video_2", "video_3", "video_4", "video_5"]


def build(root: Path) -> None:
    (root / "data").mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261216)
    with h5py.File(str(root / "data" / "synthetic_reference.h5"), "w") as hdf:
        for vid in VIDEOS:
            users = np.zeros((4, N_FRAMES), dtype=bool)
            for u in range(4):
                for shot in rng.choice(10, size=2, replace=False):
                    users[u, shot * 20:(shot + 1) * 20] = True
            g = hdf.create_group(vid)
            g.create_dataset("n_frames", data=np.asarray(N_FRAMES))
            g.create_dataset("change_points", data=np.asarray([[i * 20, i * 20 + 19] for i in range(10)], dtype=np.int64))
            g.create_dataset("n_frame_per_seg", data=np.asarray([20] * 10, dtype=np.int64))
            g.create_dataset("picks", data=np.asarray(PICKS, dtype=np.int64))
            g.create_dataset("user_summary", data=users)
    for name, seed in (("model_a", 1), ("model_b", 2)):
        d = root / "predictions" / name
        d.mkdir(parents=True, exist_ok=True)
        r = np.random.default_rng(seed)
        for vid in VIDEOS:
            np.savez(d / f"{vid}_raw_pred.npz", derived_frame_importance_scores=r.random(len(PICKS)))
    d = root / "predictions" / "custom"
    d.mkdir(parents=True, exist_ok=True)
    r = np.random.default_rng(3)
    for vid in VIDEOS:
        np.save(d / f"{vid}_scores.npy", r.random(len(PICKS)))


if __name__ == "__main__":
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "example_fixture"))
    print("Wrote the synthetic example fixture.")
