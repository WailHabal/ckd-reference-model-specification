#!/usr/bin/env bash
set -euo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
while [[ ! -f "$R/logs/production_complete.json" ]]; do
    if [[ -f "$R/logs/failure.json" ]]; then echo 'Production failure; no final reporting.'; exit 1; fi
    sleep 5
done
python "$R/code/summarise.py"
python "$R/code/verify_inputs.py"
python "$R/code/verify_predictions.py"
python "$R/code/verify_replay.py"
echo 'POSTPROCESSING_COMPLETE'
