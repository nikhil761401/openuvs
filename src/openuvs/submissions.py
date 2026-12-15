"""Prediction submission: attach prediction files to a registered model.

Submission is separate from model registration. It checks, for every video, that
the file name follows the adapter's convention, that the adapter can read the
file, and that the number of scores equals the number of sampled positions
(`picks`) in the paired HDF5 reference. It records SHA-256 hashes of the
reference file and of every prediction file.

The only status a submission can have is "structurally_valid". That means the
files were readable and dimensionally consistent. It is NOT evidence that the
predictions came from the stated model or checkpoint, that training was
sound, or that any result is reproducible.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

from .adapters import AdapterRegistry
from .ecosystem_common import (
    EcosystemError, check_identifier, read_json, short_id, write_json_atomic,
)
from .hashing import sha256_file
from .model_registry import ModelRegistry
from .prediction_import import PredictionFormatError, _read_h5_video_group

SCHEMA = "openuvs.submissions/1"
STATUS_NOTE = (
    "Structural validity only: files were readable and dimensionally consistent with the "
    "HDF5 reference. This is not evidence of provenance, correct training or reproducibility."
)


class SubmissionError(EcosystemError):
    pass


@dataclass(frozen=True)
class SubmissionFile:
    video_id: str
    path: str
    sha256: str


@dataclass(frozen=True)
class PredictionSubmission:
    submission_id: str
    model_id: str
    model_version: str
    adapter_name: str
    dataset_name: str
    h5_sha256: str
    files: tuple
    status: str = "structurally_valid"
    note: str = STATUS_NOTE

    def to_dict(self) -> dict:
        d = asdict(self)
        d["files"] = [asdict(f) for f in self.files]
        return d

    def file_for(self, video_id: str) -> Optional[SubmissionFile]:
        for f in self.files:
            if f.video_id == video_id:
                return f
        return None


def submit_predictions(
    *,
    models: ModelRegistry,
    adapters: AdapterRegistry,
    model_id: str,
    model_version: str,
    dataset_name: str,
    h5_path,
    prediction_files: dict,
) -> PredictionSubmission:
    """Validate and describe a set of per-video prediction files. Every problem found is
    reported together in one SubmissionError; nothing is returned for a partly valid set."""
    problems: list[str] = []
    model = models.get(model_id, model_version)
    if model is None:
        raise SubmissionError(f"Model {model_id} {model_version} is not registered.")
    if not dataset_name:
        raise SubmissionError("dataset_name must be given.")
    if not prediction_files:
        raise SubmissionError("At least one prediction file is required.")
    adapter = adapters.get(model.adapter_name)
    try:
        adapters.check_dataset(model.adapter_name, dataset_name)
    except EcosystemError as e:
        raise SubmissionError(str(e)) from e
    h5_path = Path(h5_path)
    try:
        h5_sha = sha256_file(h5_path)
    except OSError as e:
        raise SubmissionError(f"Could not read the HDF5 reference: {type(e).__name__}.") from e

    entries = []
    for video_id in sorted(prediction_files):
        path = Path(prediction_files[video_id])
        expected = adapter.filename_for(video_id)
        if path.name != expected:
            problems.append(f"{video_id}: file name {path.name!r} does not match {expected!r}.")
            continue
        try:
            scores = adapters.load(model.adapter_name, path)
            _cps, _n_frames, _nfps, picks = _read_h5_video_group(h5_path, video_id)
            sha = sha256_file(path)
        except (EcosystemError, PredictionFormatError, OSError) as e:
            problems.append(f"{video_id}: {e}")
            continue
        if len(scores) != len(picks):
            problems.append(
                f"{video_id}: {len(scores)} scores but the reference has {len(picks)} sampled positions."
            )
            continue
        entries.append(SubmissionFile(video_id=video_id, path=str(path), sha256=sha))

    if problems:
        raise SubmissionError("Submission rejected: " + " | ".join(problems))

    ident = {
        "model": [model_id, model_version], "adapter": adapter.name,
        "adapter_version": adapter.version, "dataset": dataset_name, "h5": h5_sha,
        "files": [[e.video_id, e.sha256] for e in entries],
    }
    return PredictionSubmission(
        submission_id=short_id("sub", ident), model_id=model_id, model_version=model_version,
        adapter_name=adapter.name, dataset_name=dataset_name, h5_sha256=h5_sha,
        files=tuple(entries),
    )


class SubmissionStore:
    def __init__(self) -> None:
        self._items: dict[str, PredictionSubmission] = {}

    def add(self, sub: PredictionSubmission) -> PredictionSubmission:
        self._items.setdefault(sub.submission_id, sub)
        return self._items[sub.submission_id]

    def get(self, submission_id: str) -> Optional[PredictionSubmission]:
        return self._items.get(submission_id)

    def all(self) -> list[PredictionSubmission]:
        return [self._items[k] for k in sorted(self._items)]

    def save(self, path) -> None:
        write_json_atomic(path, {"schema": SCHEMA, "submissions": [s.to_dict() for s in self.all()]})

    @classmethod
    def load(cls, path) -> "SubmissionStore":
        data = read_json(path, SCHEMA)
        store = cls()
        for d in data.get("submissions", []):
            d = dict(d)
            d["files"] = tuple(SubmissionFile(**f) for f in d["files"])
            store.add(PredictionSubmission(**d))
        return store
