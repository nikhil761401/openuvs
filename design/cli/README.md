# Proposed CLI Workflow (Design)

```
openuvs register-dataset --name SumMe --family dsnet_own --splits splits_dsnet.json
openuvs register-dataset --name SumMe --family ca_sum_vasnet_shared --splits splits_shared.json
openuvs import --method DSNet --input dsnet_predictions.h5 --dataset SumMe --split 0
openuvs score --run-id <id> --baseline-trials 100 --seed 20260001
openuvs sensitivity --run-id <id> --sweep aggregation_convention
openuvs audit --run-id-a <id1> --run-id-b <id2>
openuvs compat --run-id-a <id1> --run-id-b <id2>
openuvs report --run-id <id> --output report.md
```

Each subcommand maps to exactly one module's public API (above). No
subcommand spans multiple modules' responsibilities. `openuvs score`
depends on `register-dataset` and `import` having been run first for
the referenced run; this dependency ordering mirrors MVP1→MVP2→MVP3's
phase dependencies in `OPENUVS_MVP_RELEASE_CRITERIA.md`.

**Implementation note (Phase 2, additive, this document left
unmodified above — "Signatures Only" historical record):** a `score`
subcommand now exists in `src/openuvs/cli.py`, but with a different
interface than sketched above. The `--run-id` workflow sketched here
assumes a persisted run produced by `register-dataset`+`import` that
can later be looked up by id; no such run/prediction registry exists
anywhere in this project (`import`'s `NormalizedScores` output is
intentionally never persisted — see `KNOWN_LIMITATIONS.md` item 13),
so the implemented `score` takes direct file-path flags instead
(`--h5`/`--prediction`/`--method-schema`/`--video-id`/`--dataset`/
`--partition-family`/`--split-index`, plus
`--algorithm1-seed`/`--seed-registry` for the seed), matching
`import`'s own already-established convention. See the README's
"Phase 2 addition" section and `KNOWN_LIMITATIONS.md` item 32 for the
full, disclosed interface and the reasoning behind this deviation. The
`sensitivity`, `compat`, and `report` subcommands sketched above
remain unimplemented design only, as before.
