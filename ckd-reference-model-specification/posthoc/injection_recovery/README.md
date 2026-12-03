# Exact-cohort, reconstructed-panel injection–recovery extension

**Study status:** new post hoc, fixed-design semi-synthetic experiment. The original
100-scenario/21,200-replicate manuscript analyses were not overwritten or rerun.

## Critical distinction

The raw archive reproduces all reported cohort-flow and band-count checks:
3,472 episodes, 3,461 patients, 386 primary events, 1,019 alternative events,
1,209 female episodes, 3,450 singleton patients and 11 pairs. Age and sex are included.
A record-level sealed cohort file was not supplied for a row-by-row comparison.

At the time this extension was implemented, the original terminal 45-analyte manifest
and original preprocessing code had not yet been recovered for use in the extension.
These original empirical materials were subsequently recovered and verified in October
2026, without changing this separately specified analysis. The expanded model in this
extension remains **R45**, never F. R45 is a distinct, outcome-blind panel consisting
of the 45 non-eGFR/non-cystatin-C analytes with highest valid availability in the 24
hours at or before index time, ties lexical. Its median
availability is 33 (IQR 23–42), not the manuscript's 31 (25–32). This discrepancy must
not be erased by changing panels until a desired result or missingness pattern is obtained.

This package can support a separately described sensitivity analysis. It cannot be
represented as exact validation of the original F model or its 45-analyte panel.

## Scientific design

Real baseline predictors and reconstructed laboratory values/missingness are held
fixed. Three baseline-only nuisance generating functions (5-knot spline, 8-knot spline,
XGBoost) are fitted to the observed primary endpoint, then held fixed. Their in-sample
performance is not a validation result. Independent standard-normal marker W is drawn
per episode and simulation replicate. Synthetic Y is Bernoulli with log odds
alpha + g(baseline) + beta*W, beta = 0, 0.4, 0.8. The intercept holds expected prevalence
at 386/3472. There are 200 repetitions per zero-signal generator and 100 at each positive
strength: 1,200 outcome datasets in nine cells. W is a new fully observed variable.

Seven arms are refitted for every synthetic dataset: L, S, B, R45, S_W, B_W and R45_W.
All use common stratified patient-grouped five-fold CV. The 2,000 paired bootstrap draws
resample patients with replacement and retain all episode multiplicities; predictions
are fixed within those draws. The AUROC gate is point increment >=0.020 and percentile
95% lower limit >0. The original saved terminal fold-membership vector was not available to this
extension; it uses its own recorded seeds. No empirical clinical-utility calculation is performed.

At beta=0, the panel supplies no **additional conditional outcome information beyond
baseline under the generating model**. It is not necessarily independent noise and can
encode baseline proxies. Comparator gate passage is not a generic statistical false
positive. Report conditional no-added-information gate passage and paired same-learner
contrasts separately. Do not subtract null contrasts from the manuscript's observed
contrasts to invent a 'true panel signal'.

Patient grouping is preserved for CV and resampling, but outcomes are independent
conditional on their generating probabilities. Generating new Y does NOT preserve the
original outcome-noise or within-patient outcome correlation. Generator uncertainty and
patient-population uncertainty are not included in the reported Monte Carlo intervals.

## Reproduction

Requires the original restricted-access archive, which is not included.

Use a new, empty workspace:

```bash
python code/reproduce.py --archive /path/to/QUANZHOU_Complete_dataset.zip --workspace /path/to/new_rerun --workers 4
```

Add `--prepare-only` to validate the cohort and prepare generators without running
production outcomes. The launcher copies the recorded execution source and changes
only its literal raw-archive path; the copy records a new source hash. It does not
alter any numerical procedure or seed. This convenience launcher was added for
portability after the reported execution source was frozen.

The individual stages are load_sources.py, reconstruct.py, build_manifest.py,
test_math.py, run_experiment.py --prepare, run_experiment.py --workers 4,
summarise.py, verify_inputs.py, verify_predictions.py and verify_replay.py.

Do not overwrite the supplied specification when checking its hash. Copy the package
into a new working directory for reexecution. Execution uses NumPy/SciPy/scikit-learn/
XGBoost versions recorded in environment.json. Pinning versions and CPU execution aids
reproduction but does not guarantee identical results across unrelated environments.

## Privacy

The public/review package omits raw records, DOB, patient identifiers, episode timestamps,
individual predictor matrices, nuisance predictions and per-episode simulation outputs.
`private/` files are local intermediates and are NEVER intended for public deposition.
Included outputs are aggregated by experiment or simulation replicate, with no patient rows.

## Reporting

95% rate intervals are two-sided Clopper–Pearson intervals conditional on fixed inputs
and fitted generators. Mean-contrast uncertainty is replicate SD / sqrt(R); it is not a
patient-level confidence interval. Zero observed gates is not evidence of zero probability.
No formal familywise error claim or empirical prevalence estimate is made.
