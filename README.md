# OpenUVS

**Reproducible evaluation for Unsupervised Video Summarization.**

[![Website](https://img.shields.io/badge/Website-OpenUVS-blue?style=flat&logo=githubpages)](https://nikhil761401.github.io/openuvs/)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](#install)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Official Website:** https://nikhil761401.github.io/openuvs/

[![OpenUVS website](docs/assets/website-preview.png)](https://nikhil761401.github.io/openuvs/)

Current release: **v1.1.0** (2026-12-15). The repository also contains unreleased work proposed as 1.2.0; it is marked *(unreleased)* below.

OpenUVS runs locally as a Python package and command line. It is not a hosted service, and nothing is uploaded anywhere.

## What it does

Two papers can both report "F1 = 0.52 on SumMe" and mean different things: different splits, a different way of combining human summaries (max or average), or an unreported random baseline. OpenUVS scores the predictions your model already made through one documented protocol and saves a record of exactly how each number was produced.

For each video you get five numbers: **S** (your summary against the human reference), **F** (a random baseline), **H** (how well humans agree with each other), and **PoR** and **PoH** (S relative to F and to H). The result also records the SHA-256 hash of every input file, the random-baseline seed, the number of trials and the aggregation convention.

OpenUVS does not train or run models. Around the scoring engine it keeps local registries of models, adapters and evaluation protocols, runs whole sets of videos in one command, stores hashed experiment records and writes comparison reports that disclose how comparable two results are. They never rank methods. Supported prediction formats: DSNet (`.npz`), CA-SUM (`.npy`) and VASNet-XAI-SUM (`.npy`), scored on SumMe and TVSum (HDF5 reference data). Other methods, datasets or protocols should not be assumed to work without separate validation.

## Who it is for

Researchers who build or compare unsupervised video summarization methods and want a stated, checkable evaluation protocol, and reviewers or readers who want to know what a reported number measured.

## Install

```bash
git clone https://github.com/nikhil761401/openuvs.git
cd openuvs
python3 -m venv .venv && source .venv/bin/activate
pip install .
openuvs --help
```

Requires Python 3.9 or later. The primary validation environment is Linux with Python 3.10.12; continuous integration is configured for Python 3.9 to 3.12. Other platforms are not claimed as validated.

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

The seed `31270001` is an example; choose your own. `result.json` is the evaluation record. A real example is in [`Phase 2 (Video Evaluation and CLI Scoring)/examples/`](Phase%202%20%28Video%20Evaluation%20and%20CLI%20Scoring%29/examples/), and the full workflow is in the [getting started guide](docs/getting-started.md).

## The ecosystem workflow

Beyond scoring one video, the typical order is:

1. `adapter-register` / `adapter-check` *(unreleased)*: declare how your predictions are stored, for plain array files, and test it. Python adapters are API only.
2. `manifest-create` / `manifest-verify` *(unreleased)*: list the videos a split is expected to contain and seal that list.
3. `model-register`: record the model, adapter and checkpoint hash.
4. `protocol-register`: store a versioned, immutable protocol (dataset, split hash, aggregation, seed), optionally pinning the manifest.
5. `submit`: check your prediction files for structure.
6. `batch-run`: evaluate every video under the protocol and store an experiment record. A run without a manifest is recorded as `coverage_unverified`, never as complete; a subset needs `--allow-partial` and is marked partial.
7. `experiments`, `experiment-verify` *(unreleased)*: list and re-check records. Each record has an identity hash and a separate integrity hash.
8. `compare`: write a report that classifies pairs as fully, partially or not comparable and lists every difference.

Each step is shown with real, captured output in the [ecosystem workflow guide](docs/guide/ecosystem-workflow.html) and as a [command walkthrough](Phase%203%20%28Models%2C%20Protocols%20and%20Experiments%29/examples/ECOSYSTEM_WALKTHROUGH.md). Other commands: `register-dataset`, `validate-dataset`, `import`, `audit`. Run `openuvs <command> --help` for options.

## Repository structure and roadmap

The four phase folders are listed in the table at the end. The staged plan, including what is future work, is in [`DEVELOPMENT_ROADMAP.md`](DEVELOPMENT_ROADMAP.md); the website has the same on its [roadmap page](https://nikhil761401.github.io/openuvs/roadmap.html).

## Growing with the UVS research community

This is a direction, not a service. There is no submission portal, public catalogue, approval workflow or hosted service, and nothing can be uploaded through the website. Today, contributions are GitHub issues and pull requests. Over time the aim is for researchers to be able to contribute models, adapters, datasets, split manifests, versioned protocols, experiment records and validation evidence, so that OpenUVS gives:

1. Stronger evaluation infrastructure.
2. Better comparability when protocols are compatible.
3. Improved reproducibility.
4. Transparent interpretation of published results.
5. A more consistent methodological direction for the UVS community.

OpenUVS does not rank methods, claim state-of-the-art results or define a universal protocol.

## Validation

The packaged `score` command was compared against this project's own earlier research outputs and reproduced all 30 tested method, dataset and split combinations (225 video evaluations) with 0 errors, and the batch layer reproduces the same numbers exactly (worst per-video difference 0.0). This is a consistency check against the same pipeline's saved outputs, not an independent re-derivation of the metrics. The test suite has 376 tests (all pass, 9 skipped when the author's real data files are absent) on Linux with Python 3.10.12. See [`Phase 4 (Validation and Release Evidence)/reports/phase4/`](Phase%204%20%28Validation%20and%20Release%20Evidence%29/reports/phase4/PHASE4_VALIDATION_REPORT.md) for the report and per-video results.

## Limitations

- SumMe and TVSum are not bundled. Get your own copy from the dataset authors and check their terms.
- There is no hosted or public catalogue, submission portal or automatic model discovery, and comparison reports never rank methods or certify a fair comparison.
- Evidence is the author's own. The comparability rules are author-designed and have not been validated by others.
- Validation covers 3 released checkpoints and 3 prediction formats, 2 datasets and 5 splits only.
- The provenance of some ported evaluation logic is not fully traced (see License below).

The complete list is in [`Phase 4 (Validation and Release Evidence)/KNOWN_LIMITATIONS.md`](Phase%204%20%28Validation%20and%20Release%20Evidence%29/KNOWN_LIMITATIONS.md).

## Cite

Use [`CITATION.cff`](CITATION.cff) (GitHub's "Cite this repository" button reads it). Cite the release or the exact commit you used.

## License

Original code is released under the [MIT License](LICENSE). Parts of the scoring path (prediction upsampling, segment scoring and keyshot summary construction) replicate DSNet's `vsumm_helper.py` (MIT, copyright 2020 Jiahao Li); its notice is reproduced in [`Phase 4 (Validation and Release Evidence)/THIRD_PARTY_NOTICES.md`](Phase%204%20%28Validation%20and%20Release%20Evidence%29/THIRD_PARTY_NOTICES.md). No derivation from CA-SUM, XAI-SUM or VASNet code has been found, but the origin of other ported logic is not fully confirmed. Those projects have their own licences (DSNet and VASNet: MIT; CA-SUM and XAI-SUM: academic, non-commercial use with notice retention). The MIT licence here does not establish rights over third-party code, SumMe or TVSum. Nothing here implies that commercial use is permitted. Details: [`Phase 4 (Validation and Release Evidence)/THIRD_PARTY_NOTICES.md`](Phase%204%20%28Validation%20and%20Release%20Evidence%29/THIRD_PARTY_NOTICES.md).

## Repository layout

| Folder | Contents |
|---|---|
| `src/openuvs/` | The installable package |
| `tests/` | Unit and integration tests (`python -m unittest discover -s tests -t .`) |
| `docs/` | Website and researcher guides |
| `DEVELOPMENT_ROADMAP.md` | Staged plan (future work marked as such) |
| `Phase 1 (Core Toolkit and Packaging)/` | Architecture, design records, historical archive |
| `Phase 2 (Video Evaluation and CLI Scoring)/` | Scoring examples and verification script |
| `Phase 3 (Models, Protocols and Experiments)/` | Ecosystem documentation and evidence matrix |
| `Phase 4 (Validation and Release Evidence)/` | Validation reports, limitations, changelog, notices |
| `.github/` | CI, [contributing](.github/CONTRIBUTING.md), [security](.github/SECURITY.md) |
