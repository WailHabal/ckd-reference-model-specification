from pathlib import Path
import sys

REQUIRED = [
    '03_protocol/scenario_registry_v1.2.0.csv',
    '03_protocol/execution_contract.yaml',
    '03_protocol/model_definitions.yaml',
    '03_protocol/decision_rules.yaml',
    '03_protocol/anchor_calibration.yaml',
    '05_anchor/empirical_anchor_parameters_v1.1.0.json',
    '05_anchor/anchor_calibration_history_v1.1.0.csv',
    '05_anchor/anchor_validation_v1.1.0.json',
    '08_results/FINAL_SEED_USE_RECEIPT_v1.2.0.json',
    '08_results/final_execution_validation_v1.2.0.json',
    '07_operator_logs/WAIL_POSTRUN_VALIDATION.json',
    '06_provenance/A006_external_execution_recovery_amendment_v1.0.json',
]

if len(sys.argv) != 2:
    raise SystemExit('usage: python validate_original_package.py <original-package-root>')
root = Path(sys.argv[1])
missing = [p for p in REQUIRED if not (root/p).exists()]
impl = root/'04_implementation'/'ckd_sim'
if not impl.is_dir() or not any(impl.rglob('*.py')):
    missing.append('04_implementation/ckd_sim/ (Python implementation)')
if missing:
    print('MISSING:')
    for p in missing: print(' -', p)
    raise SystemExit(1)
print('PASS: required original simulation objects are present.')
