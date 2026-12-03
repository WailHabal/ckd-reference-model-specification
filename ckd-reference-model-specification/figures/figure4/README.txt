CKD Figure 4 — Reproduction from aggregate scenario results
=========================================================

Scientific scope
----------------
Figure 4 summarises proxy/noise, signal-contamination and one-factor
sensitivity scenarios from the completed frozen simulation. The script
`reproduce_figure4.py` plots already computed aggregate estimates; it
neither retrains models nor reruns simulations.

Inputs available in this repository
-----------------------------------
The executable script is in this folder. The input used for a reproducible
plot is the final aggregate scenario-results CSV at:

  ../../original_simulation/08_results/all_prespecified_scenario_results_v1.2.0.csv

The `plot_data/` folder retains panel-specific numerical summaries. The
historical `MANIFEST.sha256` in this directory documents a larger figure
production bundle, including original Word documents and artwork not all
shipped as individual files in this GitHub folder. It should not be used as
a completeness manifest for the current GitHub directory.

Reproduction
------------
From the `figures/figure4/` directory, after installing the dependencies
in `requirements.txt` and making `pdftops` (Poppler) available:

  python reproduce_figure4.py --source ../../original_simulation/08_results/all_prespecified_scenario_results_v1.2.0.csv --out figure4_reproduced

The script produces SVG, PDF, EPS, PNG, JPEG and panel-summary CSV output in
the chosen output folder. `pdftops` is required for EPS conversion; CairoSVG
and Pillow are also required. Figure appearance can depend on installed fonts
and rendering software.

Verification of the supplied code
---------------------------------
On 3 December 2026, the plotting script was executed against the
repository's own `all_prespecified_scenario_results_v1.2.0.csv` in a separate
output directory. The generated SVG, 600-dpi PNG, JPEG and EPS files matched
the historical artwork hashes in the figure manifest. The generated vector
PDF differed byte-for-byte from the historic PDF, consistent with an output
that is sensitive to the rendering/conversion environment; an exact PDF
binary match is not claimed. No model fitting was performed.

Historical documentation
------------------------
The original figure-production README described a separate Word-document
production bundle with different source paths. The current instructions
refer only to files available in this repository. The full scientific
numerical sources and reported figure interpretation are unchanged.
