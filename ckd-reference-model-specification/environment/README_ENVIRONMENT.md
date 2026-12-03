# Recorded computational environments

This directory documents versions used for the original frozen CKD simulation. It does **not** provide a complete standalone launcher for the historical full execution bundle: that bundle's `02_launchers/`, `03_scripts/` and `04_environment/` layout is not reproduced in this GitHub tree.

The recorded simulation environment used Python **3.13.5** with NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0, scikit-learn 1.8.0, XGBoost 3.1.3, Matplotlib 3.10.8, PyYAML 6.0.3, python-docx 1.2.0 and pytest 9.0.2. The exact specifications are retained in `requirements-wail.txt` and `environment-wail.yml`. The original execution environment and version records are also described in `original_simulation/04_reproducibility/environment_lock.json` and `requirements-frozen.txt`.

## Set up a local inspection environment

Run from the **repository root** with a compatible Python 3.13.5 interpreter:

```bash
python -m venv .venv
```

Activate the environment for your operating system, then install the recorded requirements:

```bash
python -m pip install -r environment/requirements-wail.txt
python validation/validate_repository.py
```

This repository validator checks required files and archived execution metadata. A `PASS` is **not** equivalent to independently replaying the 100-scenario clinical/simulation programme. Some analyses require restricted clinical inputs and original execution-bundle components, which are not in the public repository.

Specific components may have their own requirements files, for example `figures/figure4/requirements.txt`, `figures/figure6/requirements.txt`, `posthoc/injection_recovery/requirements.txt` and `posthoc/noise_perturbation/requirements.txt`.

## Archived execution evidence and reproducibility boundaries

- The simulation implementation, protocol, seed records, validation reports and aggregate outputs are in `original_simulation/`.
- The original frozen simulation was executed separately; its full historical orchestration workflow is not reproduced by this top-level environment directory.
- Hardware guidance and commands from the original execution bundle are historical context, not instructions that can be run from this GitHub root.
- Repository-level file identity checks and original historical execution manifests have different scopes. Historical manifests should not be rewritten to fit a revised GitHub layout.
- The archived original environment's full package inventory is retained in the controlled research records; the public environment files contain the intended pinned project dependencies.

See the [original simulation README](../original_simulation/README.md) and the [published Zenodo record](https://doi.org/10.5281/zenodo.22862896) for scientific scope and available results.
