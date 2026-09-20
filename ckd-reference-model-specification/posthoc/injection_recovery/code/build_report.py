#!/usr/bin/env python3
"""Build an aggregate-only report and proposed manuscript additions after validation."""
from pathlib import Path
import json,math,re
import numpy as np,pandas as pd
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
R=Path(__file__).resolve().parents[1]
assert (R/'results/execution_validation.json').exists()
perf=pd.read_csv(R/'results/arm_summary.csv');con=pd.read_csv(R/'results/contrast_summary.csv');gate=pd.read_csv(R/'results/gate_summary.csv');meta=pd.read_csv(R/'results/replicate_metadata.csv')
valid=json.loads((R/'results/execution_validation.json').read_text());spec=json.loads((R/'RUN_SPECIFICATION.json').read_text());env=json.loads((R/'environment.json').read_text());complete=json.loads((R/'logs/production_complete.json').read_text())
LAB={'spline5':'Five-knot spline','spline8':'Eight-knot spline','xgb':'XGBoost'};GEN=list(LAB)
def p(g,b,a):return perf[(perf.generator==g)&(perf.beta==b)&(perf.arm==a)].iloc[0]
def c(g,b,a):return con[(con.generator==g)&(con.beta==b)&(con.comparison==a)].iloc[0]
def gt(g,b,a,s='gate'):return gate[(gate.generator==g)&(gate.beta==b)&(gate.comparison==a)&(gate.statistic==s)].iloc[0]
def rtext(g,b,a,s='gate',ci=False):
    d=gt(g,b,a,s);st=f'{int(d["count"])}/{int(d.replicates)} ({100*d.probability:.1f}%)'
    if ci:st+=f'\n95% CI {100*d.exact_95_low:.1f}–{100*d.exact_95_high:.1f}%'
    return st
def rate(g,b,a,s='gate'):
    d=gt(g,b,a,s);return f'{int(d["count"])}/{int(d.replicates)}'
def delta(g,b,a):return f'{c(g,b,a).auroc_delta_mean:+.4f}'
def smallcap(d,text):
    x=d.add_paragraph();x.paragraph_format.space_after=Pt(4);r=x.add_run(text.upper());r.font.name='Arial';r.font.size=Pt(8.5);r.font.bold=True;r.font.color.rgb=RGBColor.from_string('566575');return x

def setup():
    d=Document();s=d.sections[0];s.page_width=Inches(8.27);s.page_height=Inches(11.69);s.top_margin=Inches(.64);s.bottom_margin=Inches(.65);s.left_margin=Inches(.74);s.right_margin=Inches(.74)
    s.header_distance=Inches(.26);s.footer_distance=Inches(.3)
    normal=d.styles['Normal'];normal.font.name='Arial';normal.font.size=Pt(10.5);normal.paragraph_format.line_spacing=1.05;normal.paragraph_format.space_after=Pt(6)
    for name,size in [('Title',23),('Heading 1',16),('Heading 2',12),('Heading 3',10.8)]:
        z=d.styles[name];z.font.name='Arial';z.font.size=Pt(size);z.font.color.rgb=RGBColor.from_string('17324A');z.paragraph_format.space_before=Pt(8);z.paragraph_format.space_after=Pt(6)
    hd=s.header.paragraphs[0];hd.add_run('CKD | POST HOC INJECTION–RECOVERY').font.size=Pt(8);hd.runs[0].font.color.rgb=RGBColor.from_string('566575')
    ft=s.footer.paragraphs[0];ft.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    rr=ft.add_run('18 September 2026  |  ');rr.font.size=Pt(8)
    fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');ft._p.append(fld)
    d.core_properties.title='Post hoc injection–recovery on the reconstructed Quanzhou cohort';d.core_properties.author='';d.core_properties.subject='Clinical predictor matrix; synthetic outcomes; reconstructed R45 panel'
    return d

def para(d,text,bold=False):
    p=d.add_paragraph();r=p.add_run(text);r.bold=bold;return p

def table(d,headers,rows,widths=None):
    t=d.add_table(rows=1,cols=len(headers));t.style='Light Shading Accent 1';t.autofit=False
    for j,h in enumerate(headers):t.rows[0].cells[j].text=h
    for vals in rows:
        cells=t.add_row().cells
        for j,v in enumerate(vals):cells[j].text=str(v)
    for i,row in enumerate(t.rows):
        pr=row._tr.get_or_add_trPr();ns=OxmlElement('w:cantSplit');pr.append(ns)
        if i==0:hd=OxmlElement('w:tblHeader');pr.append(hd)
        for j,cell in enumerate(row.cells):
            if widths:cell.width=Inches(widths[j])
            for p0 in cell.paragraphs:
                p0.paragraph_format.space_after=Pt(4);p0.paragraph_format.space_before=Pt(3)
                for rr in p0.runs:rr.font.name='Arial';rr.font.size=Pt(9.2);rr.bold=(i==0)
    d.add_paragraph().paragraph_format.space_after=Pt(1)
    return t

def picture(d,name,width=6.7):
    p0=d.add_paragraph();p0.alignment=WD_ALIGN_PARAGRAPH.CENTER;p0.add_run().add_picture(str(R/'figures'/name),width=Inches(width));p0.paragraph_format.space_after=Pt(2)

# Manuscript paragraphs. The panel limitation is part of the scientific description.
methods=[
'We performed a post hoc semi-synthetic injection–recovery analysis using a reconstruction that matched all reported cohort-flow, demographic and outcome checks (3,472 episodes, 3,461 patients and 386 primary events). The original 45-analyte manifest was unavailable. A new panel, R45, therefore comprised the 45 numeric analytes other than eGFR and cystatin C with greatest availability within 24 hours at or before the index timestamp, breaking ties alphabetically by the source analyte label. Selection did not use outcomes. R45 was not treated as the original full-panel model F; its observed availability was 33 analytes per episode (IQR 23–42). Simultaneous analyte records used the last source row in a fixed stream order.',
'Three baseline-only generating functions, five-knot and eight-knot spline logistic regression and XGBoost, were fitted to the observed primary outcome using index eGFR, age and recorded sex, then held fixed. Synthetic binary outcomes had log odds α + g(baseline) + βW, where W was an independently generated, fully observed standard-normal marker and β was 0, 0.4 or 0.8. Intercepts maintained expected prevalence at 386/3,472 using Gaussian quadrature and root finding. Each generator had 200 repetitions at β=0 and 100 at each positive level. The seven fitted arms were L, S, baseline XGBoost B, reconstructed-panel XGBoost R45, and S, B and R45 with W appended. XGBoost retained the reported settings and native missing values with training-defined panel missingness indicators; logistic preprocessing and spline knots were training-fold-specific. Each synthetic dataset used common five-fold stratified patient-grouped cross-validation and 2,000 paired patient-cluster bootstrap resamples of fixed out-of-fold predictions. Gate passage required a plug-in AUROC increment ≥0.020 and a positive 2.5th-percentile bootstrap limit. Gate probabilities used exact binomial 95% intervals and mean paired contrasts used replicate-based Monte Carlo standard errors. Inference was conditional on the fixed predictor matrix and generating functions; the synthetic outcomes did not preserve observed outcome noise or within-patient outcome correlation.'
]
null_L=[rate(g,0,'R45','pass_L') for g in GEN];null_S=[rate(g,0,'R45','pass_S') for g in GEN]
results_text=(f'The post hoc rerun comprised 1,200 generated outcome datasets and 42,000 cross-validation model fits, with 2,000 paired bootstrap resamples per dataset. At zero injected signal, R45 met the incremental-performance criterion against L in {", ".join(null_L)} studies under the five-knot spline, eight-knot spline and XGBoost generators, respectively; corresponding counts against S were {", ".join(null_S)}. The matched-learner R45−B mean AUROC contrasts were {", ".join(delta(g,0,"R45-B") for g in GEN)}, respectively. At β=0.8, appending the injected marker to R45 produced mean AUROC increments of {", ".join(delta(g,.8,"R45_W-R45") for g in GEN)}. At β=0.4 under the five-knot generator, the injected-marker contrast R45+W−R45 met the criterion in {rate("spline5",.4,"R45_W-R45")} studies, whereas R45+W−S met it in {rate("spline5",.4,"R45_W-S")}. These are generator-conditional operating characteristics for the reconstructed R45 panel, not estimates for the original F model or the frequency of overstatement in clinical studies (working Supplementary Tables IR1–IR3).')
discussion_text=('The post hoc semi-synthetic analysis evaluates the comparator mechanism on an observed predictor distribution rather than estimating its prevalence in clinical practice. The baseline generating function remains an assumption, and conditional independence of synthetic outcomes from the panel beyond baseline does not make the panel independent noise: it retains correlations with baseline measurements. Recovering an injected marker within a learner and exceeding a baseline comparator answer different questions: the candidate can learn new information without outperforming the stronger baseline model. Conversely, a favourable comparison with a restricted baseline need not demonstrate additional information. Because the original panel manifest was unavailable, this experiment used a newly declared R45 panel and does not validate or invalidate the sealed F model. Null-panel contrasts cannot be subtracted from the original empirical contrast to identify a latent contribution of genuine panel signal.')
(R/'report/manuscript_insertions.json').write_text(json.dumps({'methods':methods,'results':results_text,'discussion':discussion_text},ensure_ascii=False,indent=2))

# Main execution report.
d=setup();smallcap(d,'Completed experiment | separately declared post hoc extension')
d.add_heading('Injection–recovery on the reconstructed Quanzhou cohort',0)
para(d,'Clinical predictors • synthetic outcomes • reconstructed R45 panel',True)
para(d,'The rerun used age and recorded sex and reproduced all available checks for the 3,472-episode cohort. It completed 1,200 generated outcome datasets across nine generator–signal cells, with the original 2,000-resample gate structure. The original manuscript analyses were not overwritten. The remaining distinction is substantive: R45 is a newly specified panel, not a recovered copy of the terminal 45-analyte panel.')
d.add_heading('Execution at a glance',1)
table(d,['Item','Completed execution'],[
['Cohort','3,472 episodes; 3,461 patients; 386 observed primary events'],['Additional cohort checks','1,019 reference-change events; 1,209 female episodes; all seven band counts match'],['Baseline outcome generators','Five-knot spline; eight-knot spline; XGBoost'],['Injected signal','β = 0, 0.4, 0.8; a new fully observed standard-normal marker'],['Repetitions','200 per generator at β = 0; 100 at each positive level'],['Model fits','42,000 analysis fits; 3 nuisance fits; 35 pilot and 105 replay fits excluded from results'],['Bootstrap','2,000 paired patient-cluster draws per outcome; 2,400,000 draws in total'],['Primary reporting distinction','Conditional gate passage is not a real-data false-positive rate']],[2.1,4.6])
d.add_heading('Panel identity must remain explicit',1)
para(d,'The source documents still identify the terminal panel manifest and parts of empirical preprocessing as unresolved. R45 was selected by availability without using outcomes and was fixed before synthetic outcomes were generated. Its median availability is 33 (IQR 23–42), compared with 31 (25–32) reported for the manuscript panel. Similar panel size does not establish identical predictors, and this analysis must not be labelled an exact rerun of F.')
para(d,'The aggregate findings can support a separately labelled post hoc sensitivity analysis. They do not justify replacing the original empirical estimates, changing the original 100-scenario simulation, or calculating a “true panel signal” by subtracting a semi-synthetic null contrast from an observed contrast.',True)

# Page 2
d.add_page_break();d.add_heading('Experimental specification',0)
d.add_heading('Observed design and reconstructed panel',2)
para(d,'The supplied raw archive was read as GB18030. Inpatient and outpatient streams contained 1,216,188 and 260,518 laboratory rows, respectively. Mixed-format timestamp parsing was used. The documented eligibility sequence reproduced 26,056 source eGFR records in 9,645 patients and all six terminal flow stages; demographic data provided age and recorded sex. Cohort identity is established against all available aggregate checks, not a row-by-row sealed patient table that was not supplied.')
para(d,'Numeric analyte results were linked backward within 24 hours of index time. eGFR and cystatin C were excluded from the reconstructed panel. The 45 most available eligible analytes were selected, with source-label ordering for ties; simultaneous records used the last row in a fixed source-stream order. Missing values remained missing. R45 XGBoost additionally received missingness indicators only for columns missing in that training fold. The manifest, source units and availability counts are provided as machine-readable aggregate outputs.')
d.add_heading('Outcome generation and known injected information',2)
para(d,'Baseline-only nuisance models were fitted to the observed primary outcome using eGFR, age and sex: spline logistic models with five or eight quantile knots, and XGBoost. These full-cohort fits defined alternative synthetic risk functions, not validated estimates of clinical truth. New outcomes were Bernoulli with log odds α + g(X) + βW, where W was a newly drawn independent standard-normal variable. Expected prevalence was held at 386/3,472 through 60-node Gauss–Hermite quadrature and intercept calibration; realised event counts were not fixed. Common marker and uniform draws across signal levels within each generator/replicate aided comparisons. Outcomes were independent conditional on their probabilities; patient grouping did not recreate original outcome correlation.')
d.add_heading('Fitted models, evaluation and estimands',2)
para(d,'Seven arms were fitted to each generated outcome: L, S, B, R45, S with W, B with W and R45 with W. The baseline spline comparator used five knots, degree three, constant extrapolation and L2 logistic regression (C=1, tolerance 10⁻⁶, at most 5,000 iterations). Spline columns and age were standardised in training folds; sex was unscaled. XGBoost used 350 depth-three trees, learning rate 0.05, row and column subsampling 0.8, minimum child weight 5, L2 penalty 2, histogram fitting with 256 bins and one CPU thread. No model selection was performed against the injection results.')
para(d,'All arms shared five patient-grouped stratified folds per generated outcome. Point contrasts came from pooled out-of-fold predictions; paired percentile intervals used 2,000 common patient-cluster resamples of fixed predictions, retaining repeated-episode multiplicities without refitting within the bootstrap. Gate passage required ΔAUROC ≥0.020 and a lower 95% percentile limit above zero. Ten paired comparisons and the raw L/S gate cross-tabulations were recorded. AUROC, average precision, Brier score and log loss were retained. Rate intervals are exact two-sided Clopper–Pearson intervals; mean-contrast MCSE is the replicate standard deviation divided by the square root of repetitions. Counts were fixed before production; no outcome-based extensions or selective exclusions were allowed.')

# Page 3
d.add_page_break();d.add_heading('No additional outcome information',0)
para(d,'At β=0, synthetic outcomes depend only on the selected baseline risk function. The laboratory panel can still encode baseline proxies, but supplies no additional conditional outcome information under that generator. Gate probabilities below describe this experimental condition. They are not estimates of clinical false-positive rates.')
table(d,['Baseline generator','R45 versus L','R45 versus S'],[[LAB[g],rtext(g,0,'R45','pass_L',True),rtext(g,0,'R45','pass_S',True)] for g in GEN],[2.1,2.3,2.3])
table(d,['Baseline generator','S−L mean','B−S mean','R45−B mean'],[[LAB[g],delta(g,0,'S-L'),delta(g,0,'B-S'),delta(g,0,'R45-B')] for g in GEN],[2.1,1.5,1.5,1.6])
para(d,'These are paired AUROC contrasts. R45−B, not R45−L, is the matched-learner panel-inclusion contrast. It incorporates the response of this fixed learning procedure to the reconstructed laboratory values and missingness indicators; it is not a uniquely identified dimensionality effect.')
picture(d,'01_null_gate_probabilities.png',6.65)
para(d,'Figure IR1. Conditional gate passage for a panel with no added outcome information under each baseline generator. Error bars are exact 95% binomial intervals from 200 independently generated outcome datasets, conditional on the fixed design and fitted generating functions. The observed zero rate, where present, does not imply zero population probability.')

# Page 4
d.add_page_break();d.add_heading('Recovery of an injected marker',0)
para(d,'The positive controls add a new fully observed marker with a known log-odds contribution. Its coefficient is not an assigned AUROC increment. Recovery is assessed within the same learner and information set before the marker is appended, separately from comparisons against L or S.')
table(d,['Generator','β','R45+W minus R45\nMean AUROC (MCSE)','Matched increment\nGate passage'],[[LAB[g],f'{b:.1f}',f'{c(g,b,"R45_W-R45").auroc_delta_mean:+.4f} ({c(g,b,"R45_W-R45").auroc_delta_mcse:.5f})',rtext(g,b,'R45_W-R45')] for g in GEN for b in [0,.4,.8]],[1.6,.4,2.5,2.2])
picture(d,'02_injected_signal_recovery.png',6.65)
para(d,'Figure IR2. Mean paired discrimination increment from the injected marker within reconstructed-panel XGBoost. Error bars describe Monte Carlo precision of the mean, not patient-population uncertainty. Lines join the evaluated levels only. S+W versus S and B+W versus B are also reported in the complete results, providing additional learner-matched positive controls.')

# Page 5
d.add_page_break();d.add_heading('Interpretation and validation',0)
para(d,'The baseline generator is an explicit assumption. A spline generator may favour the spline comparator; an XGBoost generator may favour a boosted learner. Reporting all three prevents a single chosen stand-in from being mistaken for the true clinical risk function. Variation across generators is sensitivity to that assumption, not a prevalence estimate across clinical populations.')
para(d,'The fixed predictor matrix preserves the observed distribution, correlations and missingness for R45. It does not preserve the original outcome noise or within-patient outcome dependence after the outcome is regenerated. The reported rate intervals and MCSEs condition on the fitted generators and the retained patients; they do not include uncertainty from selecting another cohort or estimating another generator.')
para(d,'The original empirical F−L, F−S and F−B estimates remain unchanged. The new panel-inclusion contrasts cannot be subtracted from them to recover a “true” contribution of the original panel. Likewise, favourable passage against L under a no-added-information generator can be a genuine performance advantage over L and should not automatically be labelled a statistical false positive.')
d.add_heading('Execution checks',2)
num=json.loads((R/'logs/numerical_unit_checks.json').read_text());iv=json.loads((R/'logs/input_verification.json').read_text());pv=json.loads((R/'logs/prediction_verification.json').read_text());rp=json.loads((R/'logs/deterministic_replay.json').read_text())
table(d,['Check','Result'],[
['Planned cells and counts','All 9 cells and 1,200 repetitions present'],['Group leakage','No patient group split between training and evaluation within a fold'],['Paired bootstrap metric checks',f'{num["comparisons"]:,} checks against independently weighted metrics; maximum error {num["max_error_vs_sklearn"]:.2g}'],['Saved-prediction verification',f'{pv["model_prediction_vectors_checked"]:,} prediction vectors; all four metrics recomputed; maximum error {pv["maximum_difference_in_metric_recomputation"]:.2g}'],['Ordered-contrast identities',f'Maximum discrepancy {valid["max_ordered_identity_error"]:.2g}'],['Deterministic replay','3 outcome datasets replayed; predictions, intervals and gates identical'],['Failures','No failed production datasets; no post-result extensions'],['Production time',f'{complete["elapsed_seconds"]/60:.1f} minutes, four workers; excludes reconstruction and verification']],[2.5,4.2])
d.add_heading('Manuscript use',2)
para(d,'Use this as a post hoc semi-synthetic sensitivity analysis with an explicitly reconstructed R45 panel. Keep its 1,200 new datasets separate from the original 100 scenarios and 21,200 valid replicates. The companion file provides Methods, Results and Discussion wording with temporary IR table identifiers. The final method description belongs in the main manuscript; supporting numerical tables can be integrated with the Supplementary Information [2].')
para(d,'Source archive SHA-256: '+spec['input_zip_sha256'])
para(d,'Frozen extension specification SHA-256: '+(R/'RUN_SPECIFICATION.sha256').read_text().strip())
para(d,'[1] Morris, T. P., White, I. R. & Crowther, M. J. Using simulation studies to evaluate statistical methods. Stat. Med. 38, 2074–2102 (2019). doi:10.1002/sim.8086. [2] npj Digital Medicine, Article content-type instructions, accessed 18 September 2026. Source Methods and frozen-protocol documents supplied in the project govern the original analysis; this report governs only the new extension.')
report=R/'report/Injection_Recovery_Rerun_Report.docx';d.save(report)

# Compact copy-ready manuscript addition; no change to original supplied files.
a=setup();smallcap(a,'Proposed manuscript addition | not an exact rerun of original F')
a.add_heading('Post hoc injection–recovery sensitivity analysis',0)
para(a,'These paragraphs describe the completed R45 extension. They should not be inserted under the label of the original 45-analyte panel. IR1–IR3 are working table identifiers and need reconciliation with the final supplementary sequence.',True)
a.add_heading('Main Methods addition',1)
for t in methods:para(a,t)
a.add_page_break();a.add_heading('Main Results addition',1);para(a,results_text)
a.add_heading('Discussion addition',1);para(a,discussion_text)
a.add_heading('Supporting tables',1)
para(a,'IR1: cohort reconstruction and R45 manifest (cohort_flow.csv, reconstructed_band_counts.csv, RECONSTRUCTED_R45_manifest.csv). IR2: zero-signal gate probabilities and paired contrasts (null_gate_summary.csv, null_contrasts.csv). IR3: injected-marker recovery and all gate comparisons (signal_recovery.csv, gate_summary.csv). These identifiers are not claims that the tables already exist in the current manuscript supplement.')
a.save(R/'report/Manuscript_Insertions_Injection_Recovery.docx')
print('Created',report)
print(results_text)
