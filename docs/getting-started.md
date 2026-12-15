# Getting Started

## 1. Install

Requires Python 3.9 or later. The primary validation environment is Linux with Python 3.10.12; continuous integration is configured for Python 3.9 to 3.12 and its status is on the repository's Actions tab. Other platforms are not claimed as validated.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install .
```

This installs `numpy` and `h5py` as required runtime dependencies.

Verify:

```bash
python3 -c "import openuvs; print(openuvs.__version__)"
openuvs --help
```

## 2. Get a supported dataset's HDF5 reference file

OpenUVS evaluates against HDF5-backed reference data in the
`eccv16_dataset_*_google_pool5.h5` format, for the SumMe and TVSum
datasets. OpenUVS does not bundle these files; obtain your own copy and
verify you have rights to use it for your purpose (see
[`THIRD_PARTY_NOTICES.md`](../Phase%204%20%28Validation%20and%20Release%20Evidence%29/THIRD_PARTY_NOTICES.md)).

## 3. Generate predictions with your own model

Run your trained UVS model over the dataset's videos to get per-video
importance scores. OpenUVS does not train or run your model for you; you bring your own predictions.

## 4. Put your predictions in a supported shape

See [`input-formats.md`](input-formats.md) for the exact filename and
array-shape conventions for the three currently supported prediction
schemas (DSNet, CA-SUM, VASNet-XAI-SUM).

## 5. Run `openuvs score`

```bash
# 31270001 is an EXAMPLE seed (the one used in the validation run).
# It is not a recommended or universal value: choose your own seed and
# record it alongside your results.
EXAMPLE_SEED=31270001

openuvs score \
  --h5 /path/to/eccv16_dataset_summe_google_pool5.h5 \
  --prediction /path/to/video_22_raw_pred.npz \
  --method-schema DSNet \
  --video-id video_22 \
  --dataset SumMe \
  --partition-family DSNet \
  --split-index 0 \
  --algorithm1-seed "$EXAMPLE_SEED" \
  --output result.json
```

## 6. Read your report

`result.json` is the standardized evaluation report for this release; see [`interpreting-results.md`](interpreting-results.md) for what each
field means.

## Next steps

- [`evaluation-protocol.md`](evaluation-protocol.md): how S/F/H/PoR/PoH are computed.
- [`supported-methods.md`](supported-methods.md): exactly what's validated today.
- [`faq.md`](faq.md): common errors and what they mean.
