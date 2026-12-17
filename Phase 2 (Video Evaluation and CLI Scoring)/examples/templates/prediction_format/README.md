# Prediction format templates

OpenUVS expects your model's per-video predictions as a single file per
video, named and shaped exactly as below for your schema. The
authoritative spec is `Phase 1 (Core Toolkit and Packaging)/internal_archive/specs/PREDICTION_IMPORT_SPEC.md`;
this file is a quick, practical starting point.

## DSNet schema

- **Filename:** `{video_id}_raw_pred.npz`
- **Format:** a NumPy `.npz` archive containing one array under the key
  `derived_frame_importance_scores` — a 1-D array of per-frame importance
  scores (one float per frame of the source video).

```python
import numpy as np

frame_scores = my_model_output  # 1-D array, one score per frame
np.savez("video_22_raw_pred.npz", derived_frame_importance_scores=frame_scores)
```

## CA-SUM / VASNet-XAI-SUM schema

Note: CA-SUM is distributed by its authors under an academic, non-commercial licence, not OpenUVS's MIT licence. This template only describes the shape of a prediction file. See `THIRD_PARTY_NOTICES.md`.

- **Filename:** `{video_id}_importance_scores.npy`
- **Format:** a NumPy `.npy` file containing a 1-D array of per-frame
  importance scores, loadable with `np.load(...).astype(np.float64)`.

```python
import numpy as np

frame_scores = my_model_output  # 1-D array, one score per frame
np.save("video_22_importance_scores.npy", frame_scores)
```

## If your model's output doesn't match either shape

Adapting a 1-D per-frame score array into one of these two formats is
normally a few lines of NumPy. If your model instead produces per-segment
or per-shot scores, you'll need to expand them to per-frame first — see
`Phase 1 (Core Toolkit and Packaging)/internal_archive/specs/PREDICTION_IMPORT_SPEC.md` for exactly how OpenUVS
interprets the array against the paired HDF5 reference data.

Support for additional schemas beyond these two filename/array shapes has
not been validated — see `CONTRIBUTING.md` if you'd like to propose one.
