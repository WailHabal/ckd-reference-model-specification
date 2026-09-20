# Original frozen 100-scenario simulation package: deposition status

The executed manuscript record identifies the following objects as the governing original simulation package. They should be included in the same Zenodo record. They are **not present in the active runtime used to create this archive**, so this directory is an inventory/validator rather than a substitute implementation.

## Required scientific configuration and code

- `03_protocol/scenario_registry_v1.2.0.csv`
- `03_protocol/execution_contract.yaml`
- `03_protocol/model_definitions.yaml`
- `03_protocol/decision_rules.yaml`
- `03_protocol/anchor_calibration.yaml`
- `04_implementation/ckd_sim/` (complete executed implementation)

## Anchor calibration provenance

- `05_anchor/empirical_anchor_parameters_v1.1.0.json`
- `05_anchor/anchor_calibration_history_v1.1.0.csv`
- `05_anchor/anchor_validation_v1.1.0.json`

## Execution / seed / validation provenance

- `08_results/FINAL_SEED_USE_RECEIPT_v1.2.0.json`
- `08_results/final_execution_validation_v1.2.0.json`
- `07_operator_logs/WAIL_POSTRUN_VALIDATION.json`
- `06_provenance/A006_external_execution_recovery_amendment_v1.0.json`
- pinned software environment / requirements used by the frozen run
- test suite and seed registry used by the frozen run

The exhaustive numerical result matrices are represented separately in Supplementary Data 1 and need not be duplicated here, although the final execution receipt and validation metadata should be retained.

## Recorded identities from the project record

- Accepted anchor v1.1.0 SHA-256: `e1337ca03757d1f3fe405e5c58e5c74b47b1253bfc867c78c4e419cd9e31ca97`
- Executed identity: `366c79eae56ddb4c23510e7e9ce6d1624e56def0d4f96776ce6c4aab2dc8df9b`
- Pre-final-seed protocol/code manifest SHA-256: `90b1992f406943ef09d8c6c859d656ed0798d66d152429d174002b60bbc6e97f`
- All-scenario long-form output SHA-256: `823918f63492ea27f125cd8d5bcf68552980530798f1552006c7e421ca9d5d68`
- Final scientific validation SHA-256: `abb01d020fb2fbce72615b6721d4d932e18379962c0267347e92d1a596a24c1f`

Do not replace these files with a rewritten implementation and describe it as the frozen code. A later reference implementation can coexist, but the executed source should remain identifiable.
