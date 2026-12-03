# Baseline representation can reverse conclusions about incremental value in clinical AI

**Code, aggregate results and reproducibility materials** for the CKD comparator-specification study.

**Published research deposit:** [Zenodo — DOI: 10.5281/zenodo.22862896](https://doi.org/10.5281/zenodo.22862896)

## Overview

This study examines how alternative representations of the **same baseline information** in a reference model can change conclusions about the apparent incremental predictive value of a candidate machine-learning model. The empirical application evaluates short-interval changes in estimated glomerular filtration rate (eGFR), alongside controlled simulation and post hoc sensitivity analyses.

The empirical endpoint is an **operational laboratory-change outcome**, not incident chronic kidney disease or confirmed clinical deterioration. The analysis distinguishes baseline functional-form, learner and additional-information comparisons without assigning causal contributions to any one component.

## Repository structure

| Directory | Contents |
| --- | --- |
| `original_simulation/` | Frozen simulation implementation (v1.2.0), scenario specifications, calibrated-anchor materials, seed registry, validation records and aggregate results. |
| `posthoc/injection_recovery/` | Post hoc semi-synthetic injection–recovery implementation and supporting materials. |
| `posthoc/noise_perturbation/` | Post hoc paired noise-perturbation implementation and supporting materials. |
| `ml_reference/` | Reference implementations and specifications for the principal model families. |
| `figures/` | Figure-reproduction scripts and supporting aggregate inputs. |
| `supplementary_data/` | Supplementary numerical workbooks and table-mapping materials. |
| `environment/` | Recorded computational environment specifications. |
| `validation/` | Validation and reproducibility records. |
| `Zenodo_release/` | Preserved snapshot of deposited reproducibility materials and TALA HTML; see the published Zenodo DOI for the archival record. |
| `docs/` | Data-availability and methodological documentation. |

The [Zenodo deposit](https://doi.org/10.5281/zenodo.22862896) is the archival record for the released supplementary workbooks and consolidated reproducibility materials. Files may be organised differently between the two repositories.

## Original simulation

The recorded frozen v1.2.0 execution completed **100 of 100 scenarios**, with **21,200 successful replicate records**, no invalid scenarios, no duplicate replicate keys and no recorded failed attempts. The public materials provide the implementation, specifications, seeds, validation evidence and aggregate outputs.

The large replicate-level file `replicate_results_v1.2.0.jsonl.gz` (161,782,329 bytes; SHA-256 `ef3fd63193f0da924905490009890c732c6e015eb1194216bd69dd72e83d5a6d`) is **not included** in this repository or the released Zenodo bundle. Its recorded identity is retained for provenance; its absence limits direct rechecking of every original replicate.

## Recovered empirical audit

Following recovery of the original terminal empirical archive in October 2026, the original **S (spline logistic), B (baseline XGBoost) and F (full-panel XGBoost)** saved predictions and the original F 45-analyte feature manifest were verified. The saved-output audit reproduced **52 performance measures**, **26 calibration coefficients** and **75 historical bootstrap summaries** within the documented numerical tolerances. Subsequent timing and event-direction diagnostics evaluated unchanged predictions with patient-grouped resampling; the original models were not retrained for that audit.

The original empirical prediction files and patient-level clinical data are not public. The later linear comparator **L** is not represented by an authenticated original prediction file in the recovered terminal archive. The historical saved fold-membership vector and some laboratory-source metadata also remain unavailable. These limits should not be confused with a failure of the verified S/B/F saved-output checks.

## Post hoc analyses

The injection–recovery study uses a separately specified, outcome-blind reconstructed analyte panel, **R45**. R45 is **not** the original empirical F panel and is not interchangeable with it. The paired noise-perturbation study evaluates specified constructed-outcome sensitivities. These analyses are post hoc and did not replace the frozen 100-scenario simulation or the original empirical model-development decision.

## Data access and reproducibility

No patient-level clinical records, identifiable linkage keys, individual empirical predictions or restricted raw hospital extracts are distributed in this repository. Some empirical analyses require authorised clinical inputs for complete re-execution. Public code and aggregate outputs support examination of the documented methods and checks, but do not constitute independent reproduction of restricted source-data construction or original clinical model training.

## Companion software

**TALA v1.2.2 (Tool for Appraising Learning Algorithms)** is provided separately as Supplementary Software 1 through the [Zenodo record](https://doi.org/10.5281/zenodo.22862896). TALA was not used to generate the numerical results reported in the study. Copyright in TALA is held by **Ulster University**. The TALA HTML is retained within the `Zenodo_release/` snapshot; it is not part of the modelling source code or a dependency of the analyses.

## Citation and rights

Please cite the associated study and the [Zenodo reproducibility record](https://doi.org/10.5281/zenodo.22862896) when using these materials. The manuscript's final journal citation can be added when available.

The code and other deposited materials remain subject to their applicable copyright and licensing terms. Public visibility alone does not grant a general software reuse licence. TALA's ownership and any separate distribution terms are not altered by this repository.
