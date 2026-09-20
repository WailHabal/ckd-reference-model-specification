# CKD comparator-specification study: code and reproducibility archive

This archive is prepared for the **single Zenodo record** accompanying the manuscript
**“How reference-model specification shapes apparent incremental predictive value.”**

## Scope

This ZIP contains reproducibility materials that are **not duplicated in Supplementary Data 1–3**:

1. an inventory and validator for the original frozen 100-scenario simulation package;
2. executable code, run specifications, software environments, tests/validation records, and execution receipts for the post hoc injection–recovery analysis;
3. corresponding executable materials for the post hoc paired noise-perturbation analysis;
4. a specification-level reference implementation and machine-learning model inventory for the logistic/spline/XGBoost arms;
5. figure-reproduction code for Figures 4 and 6;
6. bundle-level manifests and validation scripts.

The three numerical Excel appendices are intentionally **not** included here and should be uploaded as separate files to the same Zenodo record:

- `CKD_Supplementary_Data_1_Empirical_and_Simulation.xlsx`
- `CKD_Supplementary_Data_2_Injection_Recovery.xlsx`
- `CKD_Supplementary_Data_3_Noise_Perturbation.xlsx`

## Important limitations

- **No patient-level clinical data, individual predictions, or reversible identifiers are included.**
- The original frozen simulation source package (`CKD_Wail.zip` in the project record) is not present in the active runtime used to build this archive. `01_original_prespecified_simulation/` therefore records the exact files that must be merged into the final Zenodo software release before publication.
- The original empirical full-panel model F cannot be claimed to be exactly reproducible until the terminal 45-analyte manifest and terminal preprocessing specification are recovered. R45 is a separate post hoc panel and must not be substituted for F.
- `04_ml_reference/` is a **specification-level reference implementation**, not the unrecovered terminal empirical training code.

## Recommended Zenodo record

Upload this ZIP plus Supplementary Data 1–3 to one Zenodo record. If the original frozen simulation package is recovered, either merge the required files into this archive before upload or add the original execution package as another file in the same Zenodo record and update `01_original_prespecified_simulation/ORIGINAL_PACKAGE_STATUS.md`.

Run `python 06_validation/validate_bundle.py` after assembly. After the original simulation source is merged, also run `python 01_original_prespecified_simulation/validate_original_package.py <path-to-original-package-root>`.
