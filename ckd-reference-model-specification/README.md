# How reference model specification shapes apparent incremental predictive value

This repository contains reproducibility materials for the CKD comparator-specification study.

## Study purpose

The study examines whether the apparent incremental predictive value of a candidate model changes
when the same baseline information is represented differently in the comparator. It separates
baseline functional-form effects, learner effects, and added-information effects.

The clinical patient-level dataset is not redistributed here.

## Repository contents

- `original_simulation/` — executed frozen v1.2.0 100-scenario simulation package, accepted anchor,
  seed records, validation evidence, and compact final results.
- `posthoc/injection_recovery/` — executable post hoc injection-recovery analysis.
- `posthoc/noise_perturbation/` — executable post hoc paired noise-perturbation analysis.
- `ml_reference/` — specification-level reference implementation of the main model families.
- `figures/` — reproduction material for Figures 4 and 6.
- `supplementary_data/` — Supplementary Data 1–3 and the SI table-transfer map.
- `environment/` — frozen environment specifications for the original simulation.
- `provenance/` — key execution/recovery validation records.
- `docs/` — data-availability and release/Zenodo notes.

## Original prespecified simulation

The final v1.2.0 scientific execution is recorded as **PASS**:

- 100/100 scenarios complete
- 21,200 successful replicate records
- 0 invalid scenarios
- 0 duplicate replicate keys
- 0 failure-attempt records

The large file `replicate_results_v1.2.0.jsonl.gz` is intentionally excluded from GitHub and is
reserved for the final Zenodo deposition.

Recorded identity:
- size: 161,782,329 bytes
- SHA-256: `ef3fd63193f0da924905490009890c732c6e015eb1194216bd69dd72e83d5a6d`

## Post hoc analyses

The two post hoc analyses are separate from the original 100-scenario programme and did not overwrite it.

### Injection-recovery

The deposited package reconstructs an outcome-blind panel called **R45**. R45 is not the unrecovered
terminal empirical F panel and must not be described as F. Full re-execution requires the restricted
original clinical archive, which is not distributed.

### Paired noise perturbation

The deposited package contains the executable paired measurement-error sensitivity analysis. Full
re-execution likewise requires the restricted original clinical archive.

## Controlled-data boundary

This repository does **not** contain:
- patient-level clinical records;
- reversible identifiers/linkage keys;
- individual-level empirical predictions or fold assignments;
- the restricted raw Quanzhou archive.

The original terminal 45-analyte manifest and terminal preprocessing specification for empirical
model F remain unrecovered.

## GitHub and Zenodo

This GitHub repository is the clean code and reproducibility interface for the project.

The final Zenodo record is the archival publication release and is intended to contain the fixed
reproducibility archive, Supplementary Data 1–3, the original frozen simulation material, and large
machine-readable outputs that are not suitable for the GitHub tree.

The GitHub and Zenodo releases should remain scientifically consistent, but their directory layouts do
not need to be identical.

## Release status

Keep this repository **private** while the manuscript and metadata are being finalised. Before public
release, confirm the author list, licence, final data-access statement, manuscript citation, and Zenodo DOI.

`CITATION.cff.template` is intentionally a template until those details are final.
