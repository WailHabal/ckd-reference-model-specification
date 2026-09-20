# Machine-learning content

This directory documents the machine-learning components used in the CKD comparator-specification study and provides a small specification-level reference implementation.

## What it represents

- Empirical baseline XGBoost B: index eGFR, age, recorded sex.
- Empirical full-panel XGBoost F: baseline information plus the original fixed 45-analyte panel.
- Simulation XGBoost arms X0/X1/X2 with corresponding information sets.
- Fixed XGBoost settings reported in the manuscript: binary logistic objective, 350 trees, max depth 3, learning rate 0.05, row and column subsampling 0.8, L2 penalty 2, L1 penalty 0, minimum child weight 5, histogram fitting, max_bin 256, one CPU thread.

## Critical limitation

The original terminal empirical F implementation cannot be certified as exactly reproducible from this directory because the terminal 45-analyte manifest and terminal empirical preprocessing specification are not recovered. The code in `reference_models.py` is therefore labelled a **reference implementation**, not the frozen terminal empirical code. The post hoc execution folders contain the exact code used for the later R45 and perturbation analyses.

The original frozen simulation source should be deposited separately/merged from the executed package identified in `../01_original_prespecified_simulation/`.
