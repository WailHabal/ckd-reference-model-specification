# Verification and test entry points

Run these commands from the scientific repository root (the folder containing
`original_simulation/`, `validation/`, and `ml_reference/`) in the pinned
Python environment described in `environment/README_ENVIRONMENT.md`.

```bash
python validation/validate_repository.py
python validation/validate_original_package.py original_simulation
python ml_reference/test_reference_models.py
```

These commands check repository structure, required original-simulation objects,
and basic numerical execution of the illustrative model-family helpers. The
structure validators do not rerun the reported simulations or the original
clinical training. The illustrative `ml_reference/` spline example transforms
all input columns and is **not** the original empirical eGFR-only spline model.

For the original simulation implementation, run tests from its module root:

```bash
cd original_simulation/04_implementation
python -m pytest -q tests/test_beta_zero.py tests/test_gamma_zero.py tests/test_information_sets.py tests/test_algebraic_decomposition.py
```

The complete test suite can be invoked with `python -m pytest -q tests/` from
the same directory. Use `python -m pytest` rather than an unrelated
`pytest` executable so the local `ckd_sim` package is importable. Some
computational tests can be lengthy. Recorded historical validation evidence
resides in `original_simulation/07_validation/` and
`original_simulation/08_results/`. It should be distinguished from tests
executed in a fresh environment.

Original clinical model fitting and certain post hoc analyses require
restricted source data that are not included in this public repository.
The recorded original S/B/F saved-prediction audit is available in the
consolidated empirical reproducibility archive under `Zenodo_release/`.
The absence of public source data prevents an independent raw-data replay.

## Archival supplementary-file identity

The archived workbook checksum differences in the local `Zenodo_release/` mirror are documented in [ARCHIVE_INTEGRITY_NOTE.md](ARCHIVE_INTEGRITY_NOTE.md). This is separate from the version-specific GitHub repository manifest, `CHECKSUMS.sha256`.
