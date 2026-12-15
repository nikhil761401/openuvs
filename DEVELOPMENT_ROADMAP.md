# OpenUVS development roadmap

This is a plan, not a record of completed work. Each stage states what it would deliver and what would have to be true before it is called done. **Status** says what exists today. No stage beyond Stage 2 is claimed as complete, and the order is a proposal that depends on the maintainers' time and on community interest.

OpenUVS is evaluation infrastructure for unsupervised video summarization. It does not train models, rank methods, certify a "fair" comparison or define a universal protocol. Everything runs locally; nothing is hosted.

## Where things stand

The repository has four phase folders:

| Phase | Folder | Status |
|---|---|---|
| 1 | `Phase 1 (Core Toolkit and Packaging)` | Implemented |
| 2 | `Phase 2 (Video Evaluation and CLI Scoring)` | Implemented |
| 3 | `Phase 3 (Models, Protocols and Experiments)` | Implemented, with limited validation |
| 4 | `Phase 4 (Validation and Release Evidence)` | Implemented |

Released: 1.1.0 (2026-12-15). In the repository but unreleased (proposed as 1.2.0): split manifests with coverage accounting, identity and integrity hashes for experiment records, data-only declarative adapters, and comparability assessed from stored records.

## Stage 1: Generalise the evaluation engine and adapters

- **Objective:** let a researcher evaluate a method that is not one of the three built-in layouts without editing OpenUVS.
- **Prerequisites:** the batch runner and adapter registry (done); an agreed list of the prediction layouts that real UVS repositories use.
- **Deliverables:** more declarative formats where they can be read without running code; a documented, tested adapter contract for Python adapters; adapter conformance checks; documented dataset requirements for datasets beyond SumMe and TVSum.
- **Acceptance criteria:** at least one third-party method (not DSNet, CA-SUM or VASNet) is integrated and its predictions reproduce that method's own published evaluation on the same split, or the difference is explained; the CLI still never runs user code.
- **Dependencies:** access to a method's predictions and the dataset reference file.
- **Status:** partly implemented. Three built-in adapters and data-only declarative adapters exist (synthetic tests only). No third-party method has been integrated. Not complete.

## Stage 2: Versioned protocols and split manifests

- **Objective:** make "same protocol, same videos" a checked statement instead of an assumption.
- **Prerequisites:** the protocol registry (done).
- **Deliverables:** sealed split manifests, coverage accounting, protocols that pin a manifest, comparability from stored records.
- **Acceptance criteria:** unreleased code covered by tests and a real-data regression (met on the author's data); a release containing it; manifests for each split of the supported datasets published with their provenance; external review of the comparability rules.
- **Dependencies:** a release decision; people outside the project to review the rules.
- **Status:** implemented in the repository and unreleased. The rules are author-designed and not externally validated, so this stage is not marked complete.

## Stage 3: Model registration and prediction submission

- **Objective:** make it routine to record which model and checkpoint a set of predictions came from.
- **Prerequisites:** Stages 1 and 2.
- **Deliverables:** a stricter model metadata schema; checks that a prediction set matches a registered model's adapter and split; guidance on citing the source of a checkpoint.
- **Acceptance criteria:** a user can go from a released checkpoint to a verified submission with documented steps; submission checks stay structural and say so.
- **Dependencies:** community feedback on which metadata matters.
- **Status:** a local model registry and structural submission checks exist. The stricter schema and provenance checks are future work.

## Stage 4: Experiment registries, provenance and comparison reports

- **Objective:** keep a durable, checkable record of what was run and make comparison reports easier to read and share.
- **Prerequisites:** Stages 2 and 3.
- **Deliverables:** record export and import between workspaces; richer comparison reports; provenance fields for environment and software versions; a record format versioning policy.
- **Acceptance criteria:** records move between machines and still verify; reports state every difference that affects comparability; none ranks methods.
- **Dependencies:** a stable record schema.
- **Status:** local experiment records with two hashes and comparison reports exist. Export, import and the versioning policy are future work.

## Stage 5: Controlled community contribution and review

- **Objective:** let researchers contribute models, adapters, datasets, split manifests, versioned protocols, experiment records and validation evidence through a reviewed process.
- **Prerequisites:** Stages 1 to 4; contribution guidelines; at least one reviewer besides the author.
- **Deliverables:** contribution templates; a documented review checklist; automated checks that a pull request must pass; a record of who reviewed what.
- **Acceptance criteria:** at least one external contribution has gone through the process end to end.
- **Dependencies:** community participation and maintainer capacity.
- **Status:** future. Contributions today are ordinary GitHub issues and pull requests. There is no submission portal and nothing can be uploaded through the website.

## Stage 6: Public catalogue

- **Objective:** a browsable, versioned catalogue of reviewed models, protocols and records.
- **Prerequisites:** Stage 5, a hosting plan and a licensing review of every catalogued item.
- **Deliverables:** a static or hosted catalogue with provenance and licence shown for each entry.
- **Acceptance criteria:** every entry traces to a verified record; licences are stated; the catalogue does not rank.
- **Dependencies:** licence clearance for datasets and third-party models; maintenance commitment.
- **Status:** future. Not implemented.

## Stage 7: Independent validation

- **Objective:** show whether the metrics and the comparability rules hold up when checked by people other than the author.
- **Prerequisites:** a released version and documentation that others can follow.
- **Deliverables:** an independent reimplementation or review of the metrics; independent reproduction of published results with the toolkit; published findings including disagreements.
- **Acceptance criteria:** results from at least one independent group are published, whatever they show.
- **Dependencies:** outside researchers.
- **Status:** future. All current evidence is the author's own.

## Cross-cutting

- Licensing: keep the MIT licence on original code, preserve third-party notices, and resolve the open provenance and dataset-redistribution questions in `Phase 4 (Validation and Release Evidence)/THIRD_PARTY_NOTICES.md` before anything is redistributed.
- Environment: the primary validation environment is Linux with Python 3.10.12; CI is configured for Python 3.9 to 3.12.
- Scientific integrity: scoring formulas, datasets, stored predictions and recorded experimental outputs are not changed by roadmap work.
