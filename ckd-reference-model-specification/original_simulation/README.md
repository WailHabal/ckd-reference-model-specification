# Original frozen comparator-specification simulation

This directory preserves the publication-relevant original frozen **v1.2.0** simulation implementation and its supporting evidence. The execution records report 100 completed scenarios and 21,200 successful replicate records; the archived validation and seed records provide the detailed execution scope.

## Directory guide

- `02_empirical/` — aggregate empirical targets, saved summaries and controlled-data boundary records.
- `03_protocol/` — frozen scenario registry, models, decision criteria and execution specification.
- `04_implementation/` — simulation implementation and tests.
- `04_reproducibility/` — recorded environment and verification helpers.
- `05_anchor/` — accepted aggregate-calibrated anchor materials.
- `06_seeds/` — recorded final seed registry/index.
- `07_validation/` — machine-readable validation and code-manifest evidence.
- `08_results/` — available final aggregate results, metadata and execution receipts.

## Large replicate-level output

The original execution produced `replicate_results_v1.2.0.jsonl.gz` (161,782,329 bytes; recorded SHA-256 `ef3fd63193f0da924905490009890c732c6e015eb1194216bd69dd72e83d5a6d`). **This large file is not included in GitHub or in the published Zenodo upload.** Its identity is preserved as historical provenance, while the compact aggregate outputs remain available. Consequently, not every original replicate can be independently rechecked from the public artifacts alone.

The historical/superseded execution packages are not active components of this directory. Their omission does not imply that the final code was reconstructed or rerun for the GitHub release.
