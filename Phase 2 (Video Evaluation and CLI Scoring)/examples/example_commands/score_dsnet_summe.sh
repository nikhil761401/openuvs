#!/usr/bin/env bash
# A real, verified example invocation of `openuvs score`.
#
# This scores video_22 (SumMe, split 0) against its DSNet prediction. The
# resulting S/F/H values exactly match this project's own independently
# computed research pipeline for this video (see Phase 4 (Validation and Release Evidence)/reports/phase4/).
#
# Replace the --h5 and --prediction paths with your own dataset file and
# your own model's prediction file in one of the three supported schemas
# (DSNet, CA-SUM, VASNet-XAI-SUM).

# 31270001 is an EXAMPLE seed (the one used in the validation run). It is
# not a recommended or universal value: choose your own seed and record it.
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
