# Archival supplementary-file identity

The published [Zenodo record](https://doi.org/10.5281/zenodo.22862896) is the authoritative archival source for deposited materials. This GitHub repository retains the `Zenodo_release/` directory as received; it has not been altered to force agreement with an earlier checksum manifest.

In the local GitHub copy, the three reproducibility ZIPs and Supplementary Data 2 match the identities listed in `Zenodo_release/SHA256SUMS.txt`. The listed hashes for Supplementary Data 1 and Supplementary Data 3 do **not** match those two local XLSX files. This is a byte-integrity discrepancy and is not described as a passing checksum verification.

Comparison with the separately prepared release files found the same worksheet and cell structure. Most numerical differences were Excel numeric serialization at approximately floating-point precision. The local Supplementary Data 1 copy also retains an older cached validation display for the count of 11 ceiling-imprecise simulation scenarios (`0 / CHECK` instead of `11 / PASS` in the prepared release file); its underlying scenario flags are present. This statement documents a file-version difference, not an independent rerun of the full simulations.

Neither the published Zenodo record nor files in `Zenodo_release/` are rewritten by the GitHub documentation cleanup. Downloaders should use the published DOI for archival file identity and should not expect the older local `SHA256SUMS.txt` to verify all of the GitHub mirror's workbook bytes.
