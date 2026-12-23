# OpenUVS

**From model predictions to verifiable research evidence.**

[![Website](https://img.shields.io/badge/Website-OpenUVS-blue?style=flat&logo=githubpages)](https://nikhil761401.github.io/openuvs/)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](#install)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![CI](https://github.com/nikhil761401/openuvs/actions/workflows/ci.yml/badge.svg)](https://github.com/nikhil761401/openuvs/actions/workflows/ci.yml)
[![Quickstart](https://github.com/nikhil761401/openuvs/actions/workflows/quickstart.yml/badge.svg)](https://github.com/nikhil761401/openuvs/actions/workflows/quickstart.yml)

[![OpenUVS website: the research workflow, from predictions to comparability assessment](docs/assets/website-preview-v2.png)](https://nikhil761401.github.io/openuvs/)

**Website:** https://nikhil761401.github.io/openuvs/

OpenUVS is an open research infrastructure for evaluating, recording, verifying and comparing experiments in unsupervised video summarization (UVS). It runs locally as a Python package and command line. It is not a hosted service, and nothing is uploaded anywhere. It does not train models and it does not rank them.

## Explore the website

| Page | What it covers |
|---|---|
| [Overview](https://nikhil761401.github.io/openuvs/) | The journey from your predictions to a verified, comparable record, and the full workflow diagram |
| [Capabilities](https://nikhil761401.github.io/openuvs/capabilities.html) | The twelve working parts, each with its inputs and outputs |
| [How it works](https://nikhil761401.github.io/openuvs/how-it-works.html) | The nine stages from model output to comparability |
| [Researcher guide](https://nikhil761401.github.io/openuvs/researcher-guide.html) | A 14-stage walkthrough on a synthetic fixture, with Windows, macOS and Linux commands |
| [Architecture](https://nikhil761401.github.io/openuvs/architecture.html) | Components, the four phases and the 17 commands |
| [Roadmap](https://nikhil761401.github.io/openuvs/roadmap.html) | Future work, marked as such |

## The problem

Two papers can both report "F1 = 0.52 on SumMe" and mean different things: different splits, a different way of combining human summaries (max or average), an unreported random baseline, or predictions from a checkpoint nobody kept. A score is the output of a chain of choices, and each choice can move the number.

OpenUVS scores the predictions your model already made through one documented protocol, and keeps a record of exactly how each number was produced.

## How it works

Your model produces predictions outside OpenUVS. Everything after that is OpenUVS.

| Stage | Takes in | Produces |
|---|---|---|
| Predictions | Your model's saved importance scores | One file per test video |
| Adapters | The file format of those predictions | One score per sampled position |
| Protocols | Aggregation, seed, trials, dataset | A versioned, immutable protocol with a fingerprint |
| Split manifests | The ids of the expected test videos | A sealed list with its own SHA-256 |
| Submission | The prediction folder and a registered model | A structurally validated submission with file hashes |
| Evaluation | A submission and a protocol | Per-video S, F, H, PoR and PoH, and their aggregates |
| Experiment record | The results and everything they came from | One stored record with coverage and references |
| Verification | An experiment id | An identity check and an integrity check |
| Comparison | Two or more experiment ids | A comparability class and every difference. No ranking |

For each video you get five numbers: **S** (your summary against the human reference), **F** (a random baseline), **H** (how well humans agree with each other), and **PoR** and **PoH** (S relative to F and to H).

## What you receive

- Per-video metrics and their aggregates, with the number of videos behind each.
- Provenance: which adapter read which files, and their SHA-256 hashes.
- Dataset and split references, so a result points back to what it was computed from.
- An experiment identity, an integrity result, and a coverage summary (expected, evaluated, missing, unexpected, duplicate).
- Comparability classes for pairs of experiments, with every difference listed.
- Reports exported as Markdown or JSON.

Integrity checks detect edits to a stored record. They are not a digital signature and they do not show that the science is correct. Comparability classes disclose differences. They are not a ranking.

## Core capabilities

Evaluation engine, prediction adapters, model registry, protocol registry, dataset registry, split manifests, submission validation, batch evaluation, experiment registry, integrity verification, comparability assessment and comparison reports. The website describes each one with its inputs and outputs: https://nikhil761401.github.io/openuvs/capabilities.html

Supported prediction formats: DSNet (`.npz`), CA-SUM (`.npy`) and VASNet-XAI-SUM (`.npy`) are built in, scored on SumMe and TVSum (HDF5 reference data). Other methods can declare a data-only adapter (npy, npz, json, csv or txt plus a file name template). Other methods, datasets or protocols should not be assumed to work without separate validation.

## Install

Requires Python 3.9 or later. The test suite was run on macOS (Python 3.12.0) and on Linux (Python 3.10.12), and continuous integration is configured for Python 3.9 to 3.12. Windows and macOS commands are given below. An install and example-fixture check runs in continuous integration on Ubuntu and Windows (not macOS); the full test suite runs in continuous integration on Ubuntu only.

**Linux and macOS**

```bash
git clone https://github.com/nikhil761401/openuvs.git
cd openuvs
python3 -m venv .venv
source .venv/bin/activate
pip install .
openuvs --help
```

**Windows (PowerShell)**

```powershell
git clone https://github.com/nikhil761401/openuvs.git
cd openuvs
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install .
openuvs --help
```

If PowerShell refuses to run the activation script, allow it for the current session with `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and try again.

## Start with five test videos

The [researcher guide](https://nikhil761401.github.io/openuvs/researcher-guide.html) walks through 14 stages, from environment setup to an exported comparison report, with the exact command for Windows, macOS and Linux at every step. It runs on a small synthetic fixture that you can build yourself:

```bash
python3 scripts/make_example_fixture.py example_fixture
```

The fixture is invented data. It validates the software workflow and says nothing about any method, and it is not SumMe or TVSum. Experiment and submission ids differ from run to run.

## Score one video

```bash
openuvs score \
  --h5 /path/to/eccv16_dataset_summe_google_pool5.h5 \
  --prediction /path/to/video_22_raw_pred.npz \
  --method-schema DSNet \
  --video-id video_22 --dataset SumMe \
  --partition-family DSNet --split-index 0 \
  --algorithm1-seed 31270001 \
  --output result.json
```

On Windows PowerShell, put the command on one line or end each line with a backtick instead of a backslash. The seed `31270001` is an example; choose your own. A real example output is in [`Phase 2 (Video Evaluation and CLI Scoring)/examples/`](Phase%202%20%28Video%20Evaluation%20and%20CLI%20Scoring%29/examples/).

## The workflow in commands

There are 17 commands. Run `openuvs <command> --help` for the options of each.

1. `register-dataset`, `validate-dataset`: hash a dataset folder, then check it later against that record.
2. `adapters`, `adapter-register`, `adapter-check`: list the built-in adapters, declare a data-only adapter for your own file layout, and test it.
3. `manifest-create`, `manifest-verify`: list the videos a split is expected to contain, seal that list, and verify it.
4. `model-register`: record the model, supervision, backbone and checkpoint hash.
5. `protocol-register`: store a versioned, immutable protocol (dataset, split hash, aggregation, seed, trials), optionally pinning the manifest.
6. `submit`: check your prediction files for structure and length.
7. `batch-run`: evaluate every video under the protocol and store an experiment record. A run without a manifest is recorded as `coverage_unverified`, never as complete. A subset needs `--allow-partial` and is marked partial.
8. `experiments`, `experiment-verify`: list stored records and re-check one. Each record has an identity hash and a separate integrity hash.
9. `compare`: write a report that classes pairs as fully, partially or not comparable and lists every difference (`--output report.md` or `report.json`).
10. `score`, `import`, `audit`: score one video, import earlier results, and audit them.

## Repository layout

| Folder | Contents |
|---|---|
| `src/openuvs/` | The installable package |
| `tests/` | Unit and integration tests (`python -m unittest discover -s tests -t .`) |
| `scripts/` | The synthetic example fixture generator |
| `docs/` | The website and researcher guides |
| `DEVELOPMENT_ROADMAP.md` | The technical roadmap, with future work marked as such |
| `Phase 1 (Core Toolkit and Packaging)/` | Architecture, design records, historical archive |
| `Phase 2 (Video Evaluation and CLI Scoring)/` | Scoring examples and verification script |
| `Phase 3 (Models, Protocols and Experiments)/` | Ecosystem documentation and evidence matrix |
| `Phase 4 (Validation and Release Evidence)/` | Validation reports, limitations, changelog, notices |
| `research/ca-sum-protocol-sensitivity/` | Research reproduction artifacts for the manuscript's segmentation, budget and trial-count experiments (not part of the package) |
| `.github/` | CI, [contributing](.github/CONTRIBUTING.md), [security](.github/SECURITY.md) |

## Research artifacts

The folder [`research/ca-sum-protocol-sensitivity/`](research/ca-sum-protocol-sensitivity/README.md) holds the scripts, configurations, results and checksums behind three additional protocol-sensitivity experiments on one released CA-SUM checkpoint family (segmentation, summary budget, random-baseline trial count). They are research reproduction artifacts, not OpenUVS functionality: they were run with this project's frozen research scoring code and not through the `openuvs` command line. CA-SUM remains under its authors' academic, non-commercial licence. Dataset provenance, the licence record and a trial-integrity audit are in the same folder under `provenance/` and `reports/`; see also the [research artifacts page](https://nikhil761401.github.io/openuvs/research-artifacts.html).

## Roadmap

The staged technical plan, including what is future work, is in [`DEVELOPMENT_ROADMAP.md`](DEVELOPMENT_ROADMAP.md) and on the [roadmap page](https://nikhil761401.github.io/openuvs/roadmap.html). There is currently no public submission portal, hosted evaluation service or public model catalogue. Contributions are GitHub issues and pull requests. Release history is in the [changelog](Phase%204%20%28Validation%20and%20Release%20Evidence%29/CHANGELOG.md).

## Validation

The packaged `score` command was compared against this project's own earlier research outputs and reproduced all 30 tested method, dataset and split combinations (225 video evaluations) with 0 errors, and the batch layer reproduces the same numbers exactly (worst per-video difference 0.0). This is a consistency check against the same pipeline's saved outputs, not an independent re-derivation of the metrics. The test suite has 396 tests. On macOS with Python 3.12.0 and the author's research data present, 395 pass and 1 is skipped (the blocked Stage 8D normalized-score oracle test, for which no raw artifact exists). On Linux with Python 3.10.12, 394 pass and 2 are skipped (that test, and one oracle comparison whose stored prediction path exists only on the author's Mac). See [`Phase 4 (Validation and Release Evidence)/reports/phase4/`](Phase%204%20%28Validation%20and%20Release%20Evidence%29/reports/phase4/PHASE4_VALIDATION_REPORT.md) for the report and per-video results.

## Methodology note

The comparability classes are an author-defined framework. The rules were designed by the OpenUVS authors, they read recorded metadata only, and they have not been validated by anyone else.

## Limitations

- SumMe and TVSum are not bundled. Get your own copy from the dataset authors and check their terms.
- Comparison reports never rank methods or certify a fair comparison.
- Evidence is the author's own. Validation covers 3 released checkpoints and 3 prediction formats, 2 datasets and 5 splits only.
- The provenance of some ported evaluation logic is not fully traced (see License below).

The complete list is in [`Phase 4 (Validation and Release Evidence)/KNOWN_LIMITATIONS.md`](Phase%204%20%28Validation%20and%20Release%20Evidence%29/KNOWN_LIMITATIONS.md).

## Cite

Use [`CITATION.cff`](CITATION.cff) (GitHub's "Cite this repository" button reads it). The current version is 1.0.0. Cite the release or the exact commit you used.

## License

Original code is released under the [MIT License](LICENSE). Parts of the scoring path (prediction upsampling, segment scoring and keyshot summary construction) replicate DSNet's `vsumm_helper.py` (MIT, copyright 2020 Jiahao Li); its notice is reproduced in [`Phase 4 (Validation and Release Evidence)/THIRD_PARTY_NOTICES.md`](Phase%204%20%28Validation%20and%20Release%20Evidence%29/THIRD_PARTY_NOTICES.md). No derivation from CA-SUM, XAI-SUM or VASNet code has been found, but the origin of other ported logic is not fully confirmed. Those projects have their own licences (DSNet and VASNet: MIT; CA-SUM and XAI-SUM: academic, non-commercial use with notice retention). CA-SUM is not covered by OpenUVS's MIT licence: it remains under its authors' academic, non-commercial licence (copyright 2022, Apostolidis, Balaouras, Mezaris and Patras / CERTH-ITI; https://github.com/e-apostolidis/CA-SUM). OpenUVS contains no CA-SUM code or weights and only reads the prediction files that a user produces with it. Using or redistributing CA-SUM code requires following its original terms, commercial use needs separate permission from its rights holders, and citing the paper does not grant it. The MIT licence here does not establish rights over third-party code, SumMe or TVSum. Nothing here implies that commercial use is permitted. Details: [`Phase 4 (Validation and Release Evidence)/THIRD_PARTY_NOTICES.md`](Phase%204%20%28Validation%20and%20Release%20Evidence%29/THIRD_PARTY_NOTICES.md).
