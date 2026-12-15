"""End-to-end CLI tests for adapters, split manifests, coverage, integrity and comparison.

These run exactly the commands shown in the ecosystem workflow guide (with
synthetic files in place of the example paths), so the documented argument
names are checked against the real parser.
"""
from __future__ import annotations

import contextlib
import io
import json
import unittest
from pathlib import Path

import numpy as np

from tests.test_ecosystem_batch import Fixture, _setup, scores_for


def cli(*argv):
    from src.openuvs.cli import main
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as e:  # argparse errors
            code = e.code
    return code, out.getvalue(), err.getvalue()


class TestWorkflow(unittest.TestCase):
    def setUp(self):
        _setup()
        self.fx = Fixture(video_ids=("video_1", "video_2", "video_3"))
        self.ws = str(self.fx.root / "ws")
        self.pred = self.fx.root / "csvpred"
        self.pred.mkdir()
        for i, vid in enumerate(self.fx.video_ids):
            (self.pred / f"{vid}.scores.csv").write_text("score\n" + "\n".join(repr(float(x)) for x in scores_for(i)))
        self.manifest = str(self.fx.root / "split0.json")

    def ok(self, *argv):
        c, o, e = cli(*argv)
        self.assertEqual(c, 0, f"{argv}\n{o}\n{e}")
        return o

    def test_documented_workflow(self):
        fx, ws = self.fx, self.ws
        h5 = str(fx.h5)
        out = self.ok("adapters")
        self.assertIn("DSNet", out); self.assertIn("builtin", out)
        self.ok("adapter-register", "--workspace", ws, "--name", "my_csv", "--version", "1",
                "--description", "One score per row in a CSV column", "--format", "csv",
                "--filename-template", "{video_id}.scores.csv", "--key", "score", "--dataset", "SumMe")
        self.assertIn("my_csv", self.ok("adapters", "--workspace", ws))
        out = self.ok("adapter-check", "--workspace", ws, "--adapter", "my_csv", "--h5", h5,
                      "--predictions-dir", str(self.pred), "--dataset", "SumMe")
        self.assertIn("3 file(s) readable", out)
        c, o, e = cli("adapter-check", "--workspace", ws, "--adapter", "my_csv", "--h5", h5,
                      "--predictions-dir", str(self.pred), "--dataset", "TVSum")
        self.assertEqual(c, 1)

        self.ok("manifest-create", "--output", self.manifest, "--dataset", "SumMe", "--dataset-version", "v",
                "--partition-family", "DSNet", "--split-index", "0", "--test-ids", "video_1,video_2,video_3")
        self.assertIn("OK", self.ok("manifest-verify", "--manifest", self.manifest))

        self.ok("model-register", "--workspace", ws, "--id", "csvmodel", "--version", "1", "--name", "CSV model",
                "--adapter", "my_csv", "--supervision", "unsupervised", "--backbone", "GoogLeNet-pool5",
                "--training", "t")
        self.ok("model-register", "--workspace", ws, "--id", "dsnet", "--version", "1", "--name", "DSNet",
                "--adapter", "DSNet", "--supervision", "unsupervised", "--backbone", "GoogLeNet-pool5",
                "--training", "t")
        self.ok("protocol-register", "--workspace", ws, "--id", "p", "--version", "1", "--dataset", "SumMe",
                "--dataset-version", "v", "--partition-family", "DSNet", "--split-set-hash", "s1",
                "--aggregation", "max", "--seed", "42", "--trials", "20", "--split-manifest", self.manifest)

        out = self.ok("submit", "--workspace", ws, "--model-id", "csvmodel", "--model-version", "1",
                      "--dataset", "SumMe", "--h5", h5, "--predictions-dir", str(self.pred),
                      "--split-manifest", self.manifest)
        self.assertIn("3 of 3 expected test videos", out)
        sub_a = out.split("Submission ")[1].split(":")[0]
        out = self.ok("submit", "--workspace", ws, "--model-id", "dsnet", "--model-version", "1",
                      "--dataset", "SumMe", "--h5", h5, "--predictions-dir", str(fx.root),
                      "--split-manifest", self.manifest)
        sub_b = out.split("Submission ")[1].split(":")[0]

        ids = []
        for sub in (sub_a, sub_b):
            out = self.ok("batch-run", "--workspace", ws, "--submission-id", sub, "--protocol-id", "p",
                          "--protocol-version", "1", "--h5", h5, "--split-manifest", self.manifest)
            self.assertIn("status=complete", out)
            self.assertIn("3 of 3 expected videos evaluated (100.0%)", out)
            ids.append(out.split("Experiment ")[1].split(":")[0])
        listing = self.ok("experiments", "--workspace", ws)
        self.assertIn("verified=True", listing); self.assertIn("complete", listing)
        out = self.ok("experiment-verify", "--workspace", ws, "--experiment", ids[0])
        self.assertIn("record_matches: True", out)

        rep = self.fx.root / "report.md"
        self.ok("compare", "--workspace", ws, "--experiment", ids[0], "--experiment", ids[1], "--output", str(rep))
        text = rep.read_text()
        # Same protocol, manifest, videos and reference, but different adapters and no checkpoint hashes:
        # the assessment must say so and must not claim full comparability.
        self.assertIn("partially_comparable", text)
        self.assertIn("prediction_representation", text)
        self.assertIn("checkpoint_provenance", text)
        self.assertIn("No ranking is produced", text)

        # tamper with the stored record: every command that loads it must refuse
        p = Path(ws) / "experiments.json"
        data = json.loads(p.read_text())
        data["experiments"][0]["aggregates"]["mean_S"] = 0.999
        p.write_text(json.dumps(data))
        c, o, e = cli("experiments", "--workspace", ws)
        self.assertEqual(c, 1)
        self.assertIn("identity or integrity", e)

    def test_partial_requires_explicit_flag(self):
        fx, ws, h5 = self.fx, self.ws, str(self.fx.h5)
        self.ok("manifest-create", "--output", self.manifest, "--dataset", "SumMe", "--dataset-version", "v",
                "--partition-family", "DSNet", "--split-index", "0", "--test-ids", "video_1,video_2,video_3")
        self.ok("model-register", "--workspace", ws, "--id", "dsnet", "--version", "1", "--name", "D", "--adapter", "DSNet")
        self.ok("protocol-register", "--workspace", ws, "--id", "p", "--version", "1", "--dataset", "SumMe",
                "--dataset-version", "v", "--partition-family", "DSNet", "--split-set-hash", "s1",
                "--aggregation", "max", "--seed", "42", "--trials", "20")
        (fx.root / "video_3_raw_pred.npz").unlink()
        out = self.ok("submit", "--workspace", ws, "--model-id", "dsnet", "--model-version", "1", "--dataset", "SumMe",
                      "--h5", h5, "--predictions-dir", str(fx.root), "--split-manifest", self.manifest)
        self.assertIn("2 of 3 expected test videos", out)
        sub = out.split("Submission ")[1].split(":")[0]
        base = ("batch-run", "--workspace", ws, "--submission-id", sub, "--protocol-id", "p",
                "--protocol-version", "1", "--h5", h5, "--split-manifest", self.manifest)
        c, o, e = cli(*base)
        self.assertEqual(c, 1)
        self.assertIn("video_3", e); self.assertIn("Nothing was evaluated", e)
        out = self.ok(*base, "--allow-partial")
        self.assertIn("status=partial", out); self.assertIn("complete=False", out)
        self.assertIn("2 of 3 expected videos evaluated (66.6667%)", out)

    def test_no_manifest_reports_unverified_coverage(self):
        fx, ws, h5 = self.fx, self.ws, str(self.fx.h5)
        self.ok("model-register", "--workspace", ws, "--id", "dsnet", "--version", "1", "--name", "D", "--adapter", "DSNet")
        self.ok("protocol-register", "--workspace", ws, "--id", "p", "--version", "1", "--dataset", "SumMe",
                "--dataset-version", "v", "--partition-family", "DSNet", "--split-set-hash", "s1",
                "--aggregation", "max", "--seed", "42", "--trials", "20")
        out = self.ok("submit", "--workspace", ws, "--model-id", "dsnet", "--model-version", "1", "--dataset", "SumMe",
                      "--h5", h5, "--predictions-dir", str(fx.root))
        sub = out.split("Submission ")[1].split(":")[0]
        out = self.ok("batch-run", "--workspace", ws, "--submission-id", sub, "--protocol-id", "p",
                      "--protocol-version", "1", "--h5", h5)
        self.assertIn("status=coverage_unverified", out)
        self.assertIn("not verified", out)

    def test_manifest_cli_errors(self):
        c, o, e = cli("manifest-create", "--output", self.manifest, "--dataset", "SumMe", "--dataset-version", "v",
                      "--partition-family", "DSNet", "--split-index", "0", "--test-ids", "a,a")
        self.assertEqual(c, 1)
        self.assertIn("duplicate", e)
        self.ok("manifest-create", "--output", self.manifest, "--dataset", "SumMe", "--dataset-version", "v",
                "--partition-family", "DSNet", "--split-index", "0", "--test-ids", "a,b")
        d = json.loads(Path(self.manifest).read_text())
        d["test_video_ids"].append("c")
        Path(self.manifest).write_text(json.dumps(d))
        c, o, e = cli("manifest-verify", "--manifest", self.manifest)
        self.assertEqual(c, 1)
        self.assertIn("manifest_sha256", e)


if __name__ == "__main__":
    unittest.main()
