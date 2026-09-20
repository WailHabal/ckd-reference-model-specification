# GitHub versus Zenodo

GitHub and Zenodo serve different purposes in this project.

## GitHub

GitHub is the working and public-facing reproducibility repository. It is intended for:

- readable source code;
- configuration files;
- compact validation records;
- figure-reproduction scripts;
- supplementary-data workbooks;
- version control and release history.

The repository can remain private while the manuscript is in preparation and be made public when the
publication and release metadata are final.

## Zenodo

Zenodo is the archival research deposit. It is intended to preserve the fixed release associated with
the publication and to provide a permanent DOI.

The Zenodo record can contain material that is unsuitable for the normal GitHub tree, including:

- the curated reproducibility archive;
- Supplementary Data 1–3;
- the original frozen simulation package/material;
- large machine-readable result files such as `replicate_results_v1.2.0.jsonl.gz`.

## Relationship between them

The GitHub repository is the clean code/reproducibility interface.

The Zenodo record is the permanent archival snapshot of the publication release.

The two should remain consistent, but they do not need to contain identical file layouts. The Zenodo
deposit should preserve the exact frozen research objects required for archival reproducibility, while
GitHub can use a cleaner directory structure for navigation and version control.
