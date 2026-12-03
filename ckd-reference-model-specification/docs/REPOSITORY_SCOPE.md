# Repository scope

This repository provides code and aggregate evidence for the comparator-specification study described in *Baseline representation can reverse conclusions about incremental value in clinical AI*.

## Included

- `original_simulation/`: final frozen v1.2.0 simulation source, scenario definitions, calibrated-anchor materials, seed registry, execution validation and compact aggregate results.
- `posthoc/`: separately executed injection–recovery and paired noise-perturbation analyses.
- `ml_reference/`: specification-level implementations illustrating reported model families; these are not replacements for the frozen clinical model-fitting programs.
- `figures/`: figure-reproduction code and supporting aggregate inputs.
- `supplementary_data/`: numerical workbooks and an historical source-to-workbook transfer map.
- `environment/` and `validation/`: environment and validation records. Historical environment receipts must not be mistaken for installation requirements.
- `Zenodo_release/`: preserved snapshot of the deposited supplementary and reproducibility materials, including the separately released TALA HTML. The [Zenodo DOI](https://doi.org/10.5281/zenodo.22862896) identifies the authoritative published deposit.

## Not distributed

Patient-level records, original individual empirical predictions, restricted raw hospital data and identifiable linkage keys are excluded from the intended public materials. The 161,782,329-byte original replicate-level simulation file is also not included in the public GitHub or Zenodo release; its historical identity is recorded, and aggregate simulation outputs are provided.

The original October archive established the S/B/F saved-prediction provenance and the original F feature manifest. The public release does not imply that these restricted original files have been redistributed. The later L predictions, saved historical fold vector and some laboratory-source details remain unavailable for independent verification.

The original simulation, the two post hoc experiments, the October saved-prediction audit and the specification-level model reference have different execution scopes. They must not be described as one interchangeable or completely reproducible clinical pipeline.
