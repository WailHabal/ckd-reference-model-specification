# Figure 6 reproduction

`reproduce_figure6.py` regenerates the three-panel Figure 6 from the two deposited numerical workbooks:

- `CKD_Supplementary_Data_2_Injection_Recovery.xlsx`
- `CKD_Supplementary_Data_3_Noise_Perturbation.xlsx`

Place both workbooks in a directory and provide that directory with `--data-dir`. The script writes a 600-dpi PNG. It uses the exact gate probabilities / exact binomial intervals and the paired-noise point estimates / bootstrap intervals stored in the workbooks.
