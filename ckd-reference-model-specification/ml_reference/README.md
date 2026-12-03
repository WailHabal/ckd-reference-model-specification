# Model-family reference implementations

This directory contains **specification-level example implementations** of model families used in the CKD comparator-specification study. It is not a copy of the exact original empirical training pipeline and should not be used to claim pointwise reproduction of its historical fitted predictions.

## Model families

- **S:** baseline logistic regression with a spline representation of index eGFR, alongside age and recorded sex.
- **B:** baseline XGBoost using index eGFR, age and recorded sex.
- **F:** full-panel XGBoost using the baseline predictors and the original ordered 45-analyte laboratory panel.
- **Simulation X₀/X₁/X₂:** XGBoost arms with the information sets specified in the frozen simulation protocol.

The reported XGBoost configuration includes a binary logistic objective, 350 trees, maximum depth 3, learning rate 0.05, row and column subsampling 0.8, L2 penalty 2, L1 penalty 0, minimum child weight 5, histogram fitting, max_bin 256, and one CPU thread. Exact training-fold preprocessing and feature handling must be taken from the relevant executed study implementation rather than inferred from this minimal reference module.

## Empirical recovery and limits

The ordered original F analyte manifest and original terminal source code **were recovered in October 2026** and the original S/B/F saved predictions passed the documented saved-output audit. They are not redistributed here as restricted clinical inputs or prediction arrays. Consequently, `reference_models.py` remains a **reference implementation**, not the recovered terminal fitting code or a stand-alone empirical reproduction package.

The separately specified R45 panel used in `posthoc/injection_recovery/` is not F, even though each panel contains 45 analyte channels. Original simulation code is provided under `original_simulation/`, rather than being reconstructed from these reference examples.
