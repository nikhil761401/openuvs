"""Phase D: controlled adapter interface (declarative data-only specs and the Python API)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from src.openuvs.adapters import (
    Adapter, AdapterError, AdapterRegistry, AdapterSpecStore, DeclarativeAdapterSpec, build_adapter,
    workspace_adapters,
)
from src.openuvs.batch import run_batch
from src.openuvs.ecosystem_common import EcosystemError
from src.openuvs.model_registry import ModelRecord
from src.openuvs.submissions import SubmissionError
from tests.test_ecosystem_batch import PICKS, Fixture, _setup, scores_for


def spec(**kw):
    base = dict(name="my_csv", version="1", description="csv column", file_format="csv",
                filename_template="{video_id}.scores.csv", key="score")
    base.update(kw)
    return DeclarativeAdapterSpec(**base)


class TestSpecValidation(unittest.TestCase):
    def test_bad_specs_rejected(self):
        for bad in (dict(filename_template="scores.csv"), dict(filename_template="../{video_id}.csv"),
                    dict(filename_template="a/{video_id}.csv"), dict(filename_template="{video_id}{video_id}{x}.csv"),
                    dict(file_format="pickle"), dict(file_format="npz", key=None), dict(key=None),
                    dict(name="bad name"), dict(description=""), dict(version="")):
            with self.assertRaises(AdapterError if "name" not in bad else EcosystemError, msg=bad):
                spec(**bad).validate()

    def test_builtin_name_cannot_be_redefined(self):
        with self.assertRaises(AdapterError):
            AdapterSpecStore().add(spec(name="DSNet"))

    def test_changed_content_under_same_name_rejected(self):
        s = AdapterSpecStore()
        s.add(spec())
        s.add(spec())  # identical is idempotent
        with self.assertRaises(AdapterError):
            s.add(spec(key="other"))

    def test_store_roundtrip_deterministic(self):
        d = Path(tempfile.mkdtemp())
        s = AdapterSpecStore()
        s.add(spec()); s.add(spec(name="a_npy", file_format="npy", key=None, filename_template="{video_id}.npy",
                                  datasets=("SumMe",)))
        s.save(d / "adapters.json")
        again = AdapterSpecStore.load(d / "adapters.json")
        self.assertEqual(again.all(), s.all())
        again.save(d / "b.json")
        self.assertEqual((d / "adapters.json").read_bytes(), (d / "b.json").read_bytes())
        self.assertEqual(workspace_adapters(d).get("my_csv").kind, "declarative")
        self.assertEqual(workspace_adapters(d / "nowhere").names(), ["CA-SUM", "DSNet", "VASNet-XAI-SUM"])

    def test_wrong_schema_rejected(self):
        d = Path(tempfile.mkdtemp())
        (d / "adapters.json").write_text(json.dumps({"schema": "nope"}))
        with self.assertRaises(EcosystemError):
            AdapterSpecStore.load(d / "adapters.json")


class TestLoaders(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.v = np.linspace(0.1, 0.9, 7)

    def _load(self, s, path):
        reg = AdapterRegistry()
        reg.register(build_adapter(s))
        return reg.load(s.name, path)

    def test_all_formats(self):
        p = self.d / "x.npy"; np.save(p, self.v)
        np.testing.assert_allclose(self._load(spec(name="a1", file_format="npy", key=None, filename_template="{video_id}.npy"), p), self.v)
        p = self.d / "x.npz"; np.savez(p, s=self.v)
        np.testing.assert_allclose(self._load(spec(name="a2", file_format="npz", key="s", filename_template="{video_id}.npz"), p), self.v)
        p = self.d / "x.json"; p.write_text(json.dumps({"out": {"s": self.v.tolist()}}))
        np.testing.assert_allclose(self._load(spec(name="a3", file_format="json", key="out.s", filename_template="{video_id}.json"), p), self.v)
        p = self.d / "x.csv"; p.write_text("frame,score\n" + "\n".join(f"{i},{x}" for i, x in enumerate(self.v)))
        np.testing.assert_allclose(self._load(spec(name="a4"), p), self.v)
        p = self.d / "y.csv"; p.write_text("\n".join(f"{i},{x}" for i, x in enumerate(self.v)))
        np.testing.assert_allclose(self._load(spec(name="a5", csv_has_header=False, key="1"), p), self.v)
        p = self.d / "x.txt"; p.write_text(" ".join(map(str, self.v)))
        np.testing.assert_allclose(self._load(spec(name="a6", file_format="txt", key=None, filename_template="{video_id}.txt"), p), self.v)

    def test_bad_content_is_a_clear_error(self):
        p = self.d / "x.npz"; np.savez(p, s=self.v)
        with self.assertRaises(AdapterError):
            self._load(spec(name="b1", file_format="npz", key="missing", filename_template="{video_id}.npz"), p)
        p = self.d / "n.npy"; np.save(p, np.array([1.0, np.nan]))
        with self.assertRaises(AdapterError):
            self._load(spec(name="b2", file_format="npy", key=None, filename_template="{video_id}.npy"), p)
        p = self.d / "m.npy"; np.save(p, np.ones((2, 2)))
        with self.assertRaises(AdapterError):
            self._load(spec(name="b3", file_format="npy", key=None, filename_template="{video_id}.npy"), p)
        p = self.d / "o.npy"; np.save(p, np.array(["a", "b"], dtype=object), allow_pickle=True)
        with self.assertRaises(AdapterError):  # object arrays (pickle) are never loaded
            self._load(spec(name="b4", file_format="npy", key=None, filename_template="{video_id}.npy"), p)


class TestInBatch(unittest.TestCase):
    def setUp(self):
        _setup()

    def test_declarative_adapter_gives_same_numbers_as_builtin(self):
        fx = Fixture()
        files = {}
        for i, vid in enumerate(fx.video_ids):
            p = fx.root / f"{vid}.scores.csv"
            p.write_text("score\n" + "\n".join(repr(float(x)) for x in scores_for(i)))
            files[vid] = p
        fx.adapters.register(build_adapter(spec(datasets=("SumMe",))))
        fx.models.register(ModelRecord(model_id="m2", version="1", display_name="C", adapter_name="my_csv"), fx.adapters)
        sub = fx.submit(model_id="m2", prediction_files=files)
        custom = run_batch(models=fx.models, adapters=fx.adapters, submission=sub, protocol=fx.protocol, h5_path=fx.h5)
        builtin = run_batch(models=fx.models, adapters=fx.adapters, submission=fx.submit(), protocol=fx.protocol, h5_path=fx.h5)
        k = ("S", "F", "H", "PoR", "PoH")
        self.assertEqual([[r[x] for x in k] for r in custom.rows], [[r[x] for x in k] for r in builtin.rows])
        self.assertEqual(custom.adapter_version, "1")

    def test_dataset_declaration_enforced_before_evaluation(self):
        fx = Fixture()
        fx.adapters.register(build_adapter(spec(datasets=("TVSum",))))
        fx.models.register(ModelRecord(model_id="m2", version="1", display_name="C", adapter_name="my_csv"), fx.adapters)
        with self.assertRaises(SubmissionError) as ctx:
            fx.submit(model_id="m2", prediction_files={"video_1": fx.root / "video_1.scores.csv"})
        self.assertIn("TVSum", str(ctx.exception))

    def test_python_api_adapter_still_works_and_builtins_intact(self):
        fx = Fixture()
        fx.adapters.register(Adapter(name="py_a", version="1", description="d",
                                     loader=lambda p: np.zeros(len(PICKS)) + 1.0, filename_for=lambda v: f"{v}.x"))
        self.assertEqual(fx.adapters.get("py_a").kind, "python")
        for n in ("DSNet", "CA-SUM", "VASNet-XAI-SUM"):
            self.assertEqual(fx.adapters.get(n).kind, "builtin")


if __name__ == "__main__":
    unittest.main()
