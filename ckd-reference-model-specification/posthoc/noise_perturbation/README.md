# Empirical paired noise-decoupling experiment

Exploratory follow-up to **How reference-model specification shapes apparent incremental predictive value**.
This is an application to the reconstructed real paired-eGFR cohort, not another wholly synthetic validation or the R45 injection–recovery experiment. No frozen manuscript predictions or original simulation outputs were overwritten.

## Scope and source

The input is the supplied QUANZHOU raw archive, decoded as GB18030. `load_sources.py` and `reconstruct_cohort.py` recover 3,472 episodes from 3,461 patients, 386 primary events and 1,019 reference-change events, with 1,209 female episodes. Age/sex, dates and all seven baseline-band counts match the published aggregates. This establishes reconstruction consistency; it is not a comparison with an unavailable sealed row-level identity file.

No 45-analyte panel is used. The original laboratory manifest is therefore not required for this narrow diagnostic. No patient records, identifiers, birth dates or individual predictions are included in this distribution.

## Fixed design

See RUN_SPECIFICATION.json and its pre-execution SHA-256. On log-eGFR, write X=log(index), Z=log(confirming), D=Z-X, eta~N(0,s^2). Both branches use X+eta as predictor. The shared branch uses D-eta as change; the separation branch uses D+eta. Events are defined by the original two absolute-log-change thresholds. Perturbed values are not used to reselect eligibility, and thresholds are not retuned.

Injected SDs: 0.07, 0.08, 0.09, 0.103, 0.11, 0.12 and 0.13. They are sensitivity values, not a confidence interval for assay noise. A zero-noise control is included.

Primary models follow the earlier unrun PNDT empirical runner: L2 logistic models with linear versus five-knot cubic spline **log-eGFR only**. A separately labelled secondary analysis uses **raw eGFR, age and sex** at SDs 0, 0.07, 0.103 and 0.13. Those are newly fitted diagnostic models, not the frozen empirical L/S models. The common new patient-grouped folds differ from the unavailable original fold allocation.

100 independent antithetic noise pairs (=200 perturbations) give each full-cohort point estimate. 200 patient-cluster bootstrap samples use 10 independent antithetic pairs (=20 perturbations) each, refitting preprocessing and models. Both signs are averaged within a pair; MCSE is calculated across independent pair means. Exact mean event-rate matching across branches is enforced by this symmetry. Artificial repetitions do not increase the number of patients.

Five shuffled GroupKFold partitions remain fixed across outcomes, models, perturbations and resamples. Patient multiplicities are weights; all copies of a patient remain in their original fold. Weighted training quantiles and scaling are refitted. Logistic fits minimize the same sum-of-loss plus L2-penalty objective as sklearn C=1, with unpenalized intercept. An optimized batched Newton solver fits independent response columns and is checked against sklearn lbfgs. All reported predictions are held out from their corresponding fits.

No 0.020 gate is applied, and no clinical false-positive rate is estimated.

## Interpretation and uncertainty

Performance statistics are averaged over newly constructed diagnostic outcomes. They do not estimate the performance of the original outcome after a validated correction. The positive-oriented spline advantage is spline minus linear for AUROC, and linear minus spline for Brier/log loss. The paired decoupling contrast is shared advantage minus separated advantage; positive means a smaller spline advantage after separation.

Patient-bootstrap percentile intervals include residual inner perturbation Monte Carlo error. `estimated_inner_mc_variance_fraction` quantifies it. These intervals condition on the original selection, fixed folds, and perturbation assumptions; they do not incorporate uncertainty about the true measurement-error model. With only 200 outer resamples, percentile endpoints are approximate, not high-precision tail estimates.

For fixed empirical data the expected covariance shift +/-s^2 (finite-sample adjusted) is imposed by the perturbation. Its occurrence is an implementation check, not proof of the empirical error mechanism. Conditional error independence requires appropriate Gaussian error assumptions and the correctly matched error variance. Remaining nonlinearity is not evidence of physiology alone: heteroscedasticity, selection, correlated or non-Gaussian errors and true change remain possible contributors.

## Reproduce

Use the listed Python environment (executed with Python 3.13.5):

    python -m pip install -r requirements.txt
    python code/reproduce.py --archive /secure/QUANZHOU_Complete_dataset.zip --out /work/new_pndt_run --workers 4

The replay verifies the archive checksum. The output directory must be new or empty. The raw input archive is intentionally not redistributed. A reconstruction-only mode is available using `--reconstruct-only`.

Use `results/key_empirical_results.csv` for the compact main table; `performance_summary.csv`, `spline_advantage_summary.csv`, `decoupling_effect_summary.csv`, `diagnostic_summary.csv` and `band_curve_summary.csv` hold full summaries. All independent pair-level statistics and bootstrap mean statistics are retained. Production chunk receipts record fit counts, gradient convergence, covariance checks and prediction hashes. `logs/execution_validation.json` summarizes independent numerical and deterministic replay checks.

The reference to an empirically calibrated synthetic anchor in the manuscript does not apply here. This experiment uses measured index/confirming pairs and adds controlled diagnostic perturbations.

## References

Leiner J, Duan B, Wasserman L, Ramdas A. Data fission: splitting a single data point. JASA 120, 135–146 (2025). DOI: 10.1080/01621459.2023.2270748.

Sheldon ES, Huff EM. Practical weak-lensing shear measurement with metacalibration. Astrophysical Journal 841, 24 (2017). DOI: 10.3847/1538-4357/aa704b.

The present application is an exploratory adaptation, not a clinical validation of either astronomical metacalibration or statistical data fission.
