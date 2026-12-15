# Ecosystem walkthrough

All commands take `--workspace DIR`, a local folder where JSON registries are kept. Replace the placeholders with your own files. Built-in adapters are listed with `openuvs adapters`. The steps marked *(unreleased)* exist in the repository after 1.1.0 and are proposed for 1.2.0. The tested, step by step version with real captured output is the website's [ecosystem workflow guide](../../docs/guide/ecosystem-workflow.html).

```bash
WS=./ws

# 0. (unreleased) Optional: declare a data-only adapter and a split manifest
openuvs adapter-register --workspace $WS --name my_npy --version 1 --description "one .npy per video" \
  --format npy --filename-template "{video_id}.npy"
openuvs adapter-check --workspace $WS --adapter my_npy --h5 eccv16_dataset_summe_google_pool5.h5 --predictions-dir ./predictions
openuvs manifest-create --output split0.manifest.json --dataset SumMe --dataset-version eccv16_google_pool5 \
  --partition-family DSNet --split-index 0 --test-ids-file test_ids.txt
openuvs manifest-verify --manifest split0.manifest.json

# 1. Register a model (metadata only)
openuvs model-register --workspace $WS --id dsnet_summe_s0 --version 1 \
  --name "DSNet released checkpoint, SumMe split 0" --adapter DSNet \
  --supervision supervised --backbone "GoogLeNet pool5" \
  --training "released checkpoint, no retraining" --checkpoint-sha256 <64 hex chars>

# 2. Register an evaluation protocol (immutable once stored)
openuvs protocol-register --workspace $WS --id summe-dsnet-split0 --version 1 \
  --dataset SumMe --dataset-version eccv16_google_pool5 --partition-family DSNet \
  --split-set-hash <64 hex chars> --aggregation avg --seed 31270001
  # (unreleased) add --split-manifest split0.manifest.json to pin the expected videos

# 3. Submit predictions (structural validation only)
openuvs submit --workspace $WS --model-id dsnet_summe_s0 --model-version 1 \
  --dataset SumMe --h5 eccv16_dataset_summe_google_pool5.h5 --predictions-dir ./predictions

# 4. Evaluate every video under the protocol
openuvs batch-run --workspace $WS --submission-id <id from step 3> \
  --protocol-id summe-dsnet-split0 --protocol-version 1 --h5 eccv16_dataset_summe_google_pool5.h5
  # (unreleased) add --split-index N and --split-manifest FILE; --allow-partial records a subset as partial

# 5. List records, then compare two or more experiments
openuvs experiments --workspace $WS
openuvs experiment-verify --workspace $WS --experiment <exp-id-1>     # (unreleased) re-check both hashes
openuvs compare --workspace $WS --experiment <exp-id-1> --experiment <exp-id-2> --output report.md
```

Run `openuvs <command> --help` for the exact options of each command (the lines above show the main ones). The report lists comparability classes and the differences to disclose. It does not rank methods.
