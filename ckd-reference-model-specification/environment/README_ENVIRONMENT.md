# Reproducible environment choices

Use one route only. The complete preflight is mandatory whichever route is used. The first setup requires internet access to install the exact pinned packages unless an equivalent environment or Docker image already exists.

The frozen versions are Python 3.13.5, NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0, scikit-learn 1.8.0, XGBoost 3.1.3, Matplotlib 3.10.8, PyYAML 6.0.3, python-docx 1.2.0 and pytest 9.0.2.

## Preferred route on Windows

WSL2/Linux or Docker most closely matches the validated Linux environment. Native Windows is also supported by the supplied PowerShell/batch launchers, but it must pass every local preflight gate before the final seed branch is opened.

Keep the extracted bundle on a local, non-synchronised disk. Avoid OneDrive, Dropbox, network shares and removable media. A short path such as `C:\CKD_Wail` or `~/CKD_Wail` is recommended.

## Option A: Python 3.13.5 virtual environment

Run the supplied setup launcher:

- Windows: `02_launchers/00_Setup_Environment_Windows.bat`
- Linux/macOS: `bash 02_launchers/00_Setup_Environment_Linux_macOS.sh`

The launcher creates `.venv` inside the bundle and installs `requirements-wail.txt`. It stops if the base interpreter is not exactly Python 3.13.5.

Then run the complete preflight launcher. Do not start the final execution unless `07_operator_logs/WAIL_PREFLIGHT_REPORT.json` has `"status": "PASS"`.

## Option B: Miniforge/Conda

From the bundle root:

```text
conda env create -f 04_environment/environment-wail.yml
conda activate ckd-comparator-v1-2-0
python 03_scripts/wail_cli.py preflight
python 03_scripts/wail_cli.py recommend-workers
python 03_scripts/wail_cli.py run --workers <N>
```

After an interruption, use only:

```text
python 03_scripts/wail_cli.py resume --workers <N>
```

After the runner finishes:

```text
python 03_scripts/wail_cli.py validate
python 03_scripts/wail_cli.py package-return
```

## Option C: Docker

Build the image once from the bundle root:

```text
docker build -t ckd-comparator-wail -f 04_environment/Dockerfile .
```

Linux/macOS commands:

```text
docker run --rm -it -v "$PWD:/work" -w /work ckd-comparator-wail \
  python 03_scripts/wail_cli.py preflight

docker run --rm -it -v "$PWD:/work" -w /work ckd-comparator-wail \
  python 03_scripts/wail_cli.py recommend-workers

docker run --rm -it -v "$PWD:/work" -w /work ckd-comparator-wail \
  python 03_scripts/wail_cli.py run --workers <N>
```

Windows PowerShell commands:

```text
docker run --rm -it -v "${PWD}:/work" -w /work ckd-comparator-wail `
  python 03_scripts/wail_cli.py preflight
docker run --rm -it -v "${PWD}:/work" -w /work ckd-comparator-wail `
  python 03_scripts/wail_cli.py recommend-workers
docker run --rm -it -v "${PWD}:/work" -w /work ckd-comparator-wail `
  python 03_scripts/wail_cli.py run --workers <N>
```

Resume and final validation use the same mounted directory:

```text
docker run --rm -it -v "$PWD:/work" -w /work ckd-comparator-wail \
  python 03_scripts/wail_cli.py resume --workers <N>
docker run --rm -it -v "$PWD:/work" -w /work ckd-comparator-wail \
  python 03_scripts/wail_cli.py validate
docker run --rm -it -v "$PWD:/work" -w /work ckd-comparator-wail \
  python 03_scripts/wail_cli.py package-return
```

Results and checkpoints are written to the mounted host bundle, not only inside the container. Do not use a container without the host volume mount. Prevent the host computer from sleeping or hibernating during execution.

## Resource guidance

The preflight requires at least 16 GB RAM and 30 GB free disk. Thirty-two GB RAM and 50 GB free local disk are preferred. The supplied `recommend-workers` command is memory-aware and caps the recommendation at four scenario workers. Begin conservatively; an interrupted run may be resumed with fewer workers without changing the scientific specification.

The complete analysis may run for many hours and may extend overnight. Completion is determined from the receipt and validators, not elapsed time.
