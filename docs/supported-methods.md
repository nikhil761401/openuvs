# Supported Methods

OpenUVS currently validates exactly **three** prediction schemas:

- **DSNet**
- **CA-SUM**
- **VASNet**, using the **XAI-SUM** implementation's output convention
  (schema name `VASNet-XAI-SUM`)

These are schemas for the *shape of a prediction file* (see
[`input-formats.md`](input-formats.md)), not a bundled copy of each
method's own training code. OpenUVS does not train, run, or load
checkpoints for DSNet, CA-SUM, or VASNet — you bring your own model's
predictions, shaped to match one of these three schemas.

## What "supported" means here

A schema is "supported" because OpenUVS's packaged `score` CLI has been
validated to reproduce this project's own existing research pipeline's
results for method/dataset/split combinations using that schema (225
videos, 30 combinations across exactly these 3 schemas × 2 datasets × 5
splits each — see [`../reports/phase4/`](../reports/phase4/)). It does
**not** mean OpenUVS has been validated against every published UVS
method, or that a new method's output can be scored correctly just
because it superficially resembles one of these shapes.

## Methods not currently supported

- **PGL-SUM** — considered during development but deferred; it has
  outstanding compatibility issues that were not resolved for this
  release. It is not a supported prediction schema.
- Any other UVS method's native output format — not validated. See
  [`extending-openuvs.md`](extending-openuvs.md) for how to adapt your
  own model's output to one of the three supported schemas, or how to
  propose support for a new one.

## Datasets

Validated against **SumMe** and **TVSum**, in the
`eccv16_dataset_*_google_pool5.h5` HDF5 format. No other dataset format
has been validated.
