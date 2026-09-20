CKD Figure 4 revised publication set — v3
============================================

SCIENTIFIC SOURCE
The scenario output CSV in source_data/ is byte-identical to the corresponding
final-results CSV in CKD_Wail.zip.
SHA-256: 823918f63492ea27f125cd8d5bcf68552980530798f1552006c7e421ca9d5d68

The attached Figure 4 v1 Word documents supplied the title, terminology and
Results structure. Revision v3 changes the reporting presentation only.
No fitted model, simulation, scenario definition or saved numerical result changed.

ARTWORK
CKD_Figure_4_v3.eps              Vector EPS, not a bitmap wrapped as EPS
CKD_Figure_4_600dpi_v3.png       4320 x 3960 pixels, nominal 600 dpi
CKD_Figure_4_600dpi_v3.jpg       4320 x 3960 pixels, 600 dpi
CKD_Figure_4_v3.svg             Outlined, vector source
CKD_Figure_4_v3_vector.pdf      Vector intermediate, independently checked for raster images

DOCUMENTS
CKD_Figure_4_Title_and_Legend_v3.docx       One page: figure with title and legend
CKD_Figure_4_Results_Text_v3.docx          One page: question, context, observations, interpretation, conclusion
CKD_Figure_4_Legend_and_Results_v3.docx     Two pages combining the above

CHANGES FROM THE ATTACHED VERSION
- Four uppercase panels A–D, no panel titles.
- No connecting lines between condition summaries in A/B.
- Large symbols use arithmetic means of scenario means, not medians.
- All scenarios have equal weight in each summary, irrespective of replicate count.
- C isolates X1-X0; D shows A0-L and X2-X1 on aligned factor rows.
- Pale filled strips span scenario minima and maxima; small points show each level.
  These are design-variation ranges, not confidence intervals.
- All series keys are in dedicated margin space outside the axes.
- Rose squares consistently identify additive-model contrasts, carmine circles
  identify XGBoost contrasts, and dark triangles identify the signal interaction.
  Read the revised keys rather than carrying over the old bottom-panel symbol mapping.
- Small graphical offsets separate symbols only.
- The slight negative monotonic-saturation A0-L mean is retained.
- Results and legend specify the arithmetic aggregation and the prespecified
  scope restriction of the study-decision layer.
- The small interaction is interpreted as similar AUROC increments, not proof of equivalence.

REPRODUCTION
From this folder:
  python reproduce_figure4.py --source source_data/CKD_Wail_All_Prespecified_Scenario_Results.csv --out .
  python reproduce_word_files.py --root .

Dependencies: Python, NumPy, pandas, Matplotlib, CairoSVG, Pillow, python-docx;
Poppler pdftops is needed for EPS export. Ghostscript was used for an independent
EPS-rendering check. No external network access or new simulation is required.
A suitable sans-serif font is selected from Arial, Arimo, Liberation Sans or
DejaVu Sans; fonts are not distributed. The delivered figure used Arimo.
The SVG uses vector glyph outlines for stable rendering.

plot_data/ includes every plotted scenario mean and the exact group summaries.
figure4_validation.json records the numerical and layout checks.
text_number_checks.json records the full-precision ranges behind the Results.
The "median_for_audit_only" column is included solely to distinguish the former
aggregation; it is not used for any plotted large symbol.

Figure 4 v3 supersedes the earlier median-based artwork and its Word files.
