# Zenodo upload checklist

## Include in the single Zenodo record

- [ ] `CKD_Zenodo_Code_Reproducibility_2026-09-20.zip` (this archive)
- [ ] `CKD_Supplementary_Data_1_Empirical_and_Simulation.xlsx`
- [ ] `CKD_Supplementary_Data_2_Injection_Recovery.xlsx`
- [ ] `CKD_Supplementary_Data_3_Noise_Perturbation.xlsx`
- [ ] Original frozen simulation implementation/configuration package or the missing files listed in `01_original_prespecified_simulation/ORIGINAL_PACKAGE_STATUS.md`
- [ ] Final licence selected by the authors/institution
- [ ] Final README updated with Zenodo DOI, manuscript citation, and data-access statement

## Do not upload publicly unless separately authorised

- patient-level clinical records;
- individual-level empirical predictions or fold assignments;
- reversible linkage keys or identifiers;
- any source file restricted by the collaborating institution.

## Before publication

- [ ] Run bundle validation.
- [ ] Confirm that the deposited original simulation code matches the frozen execution identity/checksums.
- [ ] Confirm the post hoc master seeds and environments against the manuscript.
- [ ] Verify that Figures 3–6 can be regenerated from deposited aggregate data plus code.
- [ ] Replace manuscript `[CONFIRM: deposited executable contents.]` with the actual deposited inventory.
- [ ] Insert the final Zenodo DOI/version in Data and Code Availability statements.
