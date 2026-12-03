# Baseline representation can reverse conclusions about incremental value in clinical AI

**Modelling code and reproducibility materials** for the CKD comparator-specification study.

The scientific project is organised in [`ckd-reference-model-specification/`](ckd-reference-model-specification/). Its [documentation](ckd-reference-model-specification/README.md) describes the model comparisons, simulation design, post hoc analyses and reproduction boundaries.

**Published archival deposit:** [Zenodo · DOI 10.5281/zenodo.22862896](https://doi.org/10.5281/zenodo.22862896).

## Find the modelling materials

| Material | Location |
| --- | --- |
| Original frozen 100-scenario simulation, protocol, seeds and aggregate results | [`original_simulation/`](ckd-reference-model-specification/original_simulation/) |
| Post hoc injection–recovery and paired noise-perturbation implementations | [`posthoc/`](ckd-reference-model-specification/posthoc/) |
| Specification-level reference model implementations | [`ml_reference/`](ckd-reference-model-specification/ml_reference/) |
| Figure reproduction and supplementary data | [`figures/`](ckd-reference-model-specification/figures/) and [`supplementary_data/`](ckd-reference-model-specification/supplementary_data/) |
| Computational environment and validation evidence | [`environment/`](ckd-reference-model-specification/environment/) and [`validation/`](ckd-reference-model-specification/validation/) |
| Local snapshot of the separately published Zenodo deposit | [`Zenodo_release/`](ckd-reference-model-specification/Zenodo_release/) |

## Scientific scope

The study compares different representations of the **same baseline predictors** when assessing the apparent incremental value of an additional predictor panel. The empirical endpoint measures short-term laboratory change in eGFR, not incident chronic kidney disease or established clinical deterioration. The original simulation and the two post hoc sensitivity programmes are distinct analytical components.

The October 2026 recovery verified the available original S/B/F saved predictions and the F feature manifest. These **restricted individual predictions and source clinical data are not distributed**. The authenticated original L predictions, archived fold assignments and some source laboratory metadata remain unavailable. Full clinical model-development replay therefore requires restricted inputs and cannot be performed from these public materials alone.

The reconstructed R45 analyte panel used in the post hoc injection–recovery analysis is **not** the original empirical F panel.

TALA v1.2.2 is a separate appraisal tool supplied within the published Zenodo materials; it was not used to produce the study's numerical results. Its copyright is held by Ulster University.

## Citation and rights

For citation information, see [`CITATION.cff`](CITATION.cff). The published Zenodo record is the archival identifier for these materials. This repository does not claim an open-source licence for all its contents; see [`RIGHTS_AND_REUSE.md`](RIGHTS_AND_REUSE.md) and any component-specific notices.
