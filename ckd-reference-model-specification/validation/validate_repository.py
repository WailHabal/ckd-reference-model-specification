from pathlib import Path
import json, sys

ROOT = Path(__file__).resolve().parents[1]
required = [
    "README.md",
    "original_simulation/03_protocol/scenario_registry_v1.2.0.csv",
    "original_simulation/03_protocol/model_definitions.yaml",
    "original_simulation/04_implementation/ckd_sim",
    "original_simulation/05_anchor/empirical_anchor_parameters_v1.1.0.json",
    "original_simulation/08_results/final_execution_validation_v1.2.0.json",
    "original_simulation/06_provenance/A006_external_execution_recovery_amendment_v1.0.json",
    "original_simulation/07_operator_logs/WAIL_POSTRUN_VALIDATION.json",
    "posthoc/injection_recovery/RUN_SPECIFICATION.json",
    "posthoc/injection_recovery/code/run_experiment.py",
    "posthoc/noise_perturbation/RUN_SPECIFICATION.json",
    "posthoc/noise_perturbation/code/run_clinical.py",
    "supplementary_data/CKD_Supplementary_Data_1_Empirical_and_Simulation.xlsx",
    "supplementary_data/CKD_Supplementary_Data_2_Injection_Recovery.xlsx",
    "supplementary_data/CKD_Supplementary_Data_3_Noise_Perturbation.xlsx",
    "figures/figure4/reproduce_figure4.py",
    "figures/figure6/reproduce_figure6.py",
]
missing = [x for x in required if not (ROOT / x).exists()]
if missing:
    print("FAIL: missing required objects")
    for x in missing:
        print(" -", x)
    sys.exit(1)

v = json.loads((ROOT / "original_simulation/08_results/final_execution_validation_v1.2.0.json").read_text())
if v.get("status") != "PASS" or v.get("scenario_count") != 100 or v.get("replicate_records") != 21200:
    print("FAIL: final execution metadata does not match expected validated run")
    sys.exit(1)

forbidden = {"QUANZHOU_Complete_dataset.zip", "replicate_results_v1.2.0.jsonl.gz"}
hits = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file() and p.name in forbidden]
if hits:
    print("FAIL: restricted/Zenodo-only files found:")
    for x in hits:
        print(" -", x)
    sys.exit(1)

print("PASS: GitHub repository structure and core execution metadata validated.")
