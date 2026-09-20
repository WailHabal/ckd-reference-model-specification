from pathlib import Path
import json,pandas as pd,numpy as np
from docx import Document
from docx.shared import Inches,Pt,RGBColor,Mm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
ROOT=Path(__file__).resolve().parents[1]
K=pd.read_csv(ROOT/'results/key_empirical_results.csv');G=pd.read_csv(ROOT/'results/spline_advantage_summary.csv');E=pd.read_csv(ROOT/'results/decoupling_effect_summary.csv');P=pd.read_csv(ROOT/'results/performance_summary.csv');D=pd.read_csv(ROOT/'results/diagnostic_summary.csv');C=pd.read_csv(ROOT/'results/band_curve_summary.csv')
receipt=json.loads((ROOT/'logs/production_complete.json').read_text());valid=json.loads((ROOT/'logs/execution_validation.json').read_text())

def get(t,**kw):
 mask=np.ones(len(t),dtype=bool)
 for k,v in kw.items():mask&=t[k].eq(v).to_numpy()
 r=t[mask]
 if len(r)!=1:raise ValueError((kw,len(r)))
 return r.iloc[0]
def fmt(x,n=4):return f'{x:.{n}f}'
def ci(r,n=4):return f'{r.ci_lower:.{n}f} to {r.ci_upper:.{n}f}'
def setup(title):
 d=Document();s=d.sections[0];s.page_width=Mm(210);s.page_height=Mm(297);s.top_margin=Mm(18);s.bottom_margin=Mm(18);s.left_margin=Mm(20);s.right_margin=Mm(20)
 for name in ['Normal','Body Text']:
  st=d.styles[name];st.font.name='Arial';st.font.size=Pt(10.5);st.paragraph_format.space_after=Pt(7);st.paragraph_format.line_spacing=1.13
 for name,size in [('Title',22),('Heading 1',15),('Heading 2',12)]:
  st=d.styles[name];st.font.name='Arial';st.font.size=Pt(size);st.font.color.rgb=RGBColor.from_string('202020');st.paragraph_format.space_after=Pt(8)
 d.styles['Caption'].font.name='Arial';d.styles['Caption'].font.size=Pt(9);d.styles['Caption'].font.color.rgb=RGBColor.from_string('444444')
 h=s.header.paragraphs[0];h.text='CKD  |  EMPIRICAL PAIRED NOISE-DECOUPLING';h.style=d.styles['Caption']
 f=s.footer.paragraphs[0];f.alignment=WD_ALIGN_PARAGRAPH.RIGHT
 f.add_run('Exploratory follow-up | 18 September 2026 | ')
 fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');f._p.append(fld)
 for r in f.runs:r.font.size=Pt(8)
 d.core_properties.title=title;d.core_properties.author='CKD study';d.core_properties.subject='Exploratory empirical PNDT, separate from the frozen manuscript analyses'
 return d

def p(d,text,bold=False):
 q=d.add_paragraph();r=q.add_run(text);r.bold=bold;return q

def table(d,headers,rows,widths=None):
 t=d.add_table(rows=1,cols=len(headers));t.style='Table Grid';t.autofit=False
 for j,s in enumerate(headers):t.rows[0].cells[j].text=str(s)
 prop=t.rows[0]._tr.get_or_add_trPr();rep=OxmlElement('w:tblHeader');rep.set(qn('w:val'),'true');prop.append(rep)
 for row in rows:
  cells=t.add_row().cells
  for j,s in enumerate(row):cells[j].text=str(s)
 for i,row in enumerate(t.rows):
  trPr=row._tr.get_or_add_trPr();cs=OxmlElement('w:cantSplit');trPr.append(cs)
  for j,cell in enumerate(row.cells):
   if widths:cell.width=Inches(widths[j])
   if i==0:
    sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'F0F0F0');cell._tc.get_or_add_tcPr().append(sh)
   for para in cell.paragraphs:
    para.paragraph_format.space_after=Pt(3);para.paragraph_format.space_before=Pt(3);para.paragraph_format.line_spacing=1.05
    for run in para.runs:run.font.name='Arial';run.font.size=Pt(9);run.bold=(i==0)
 return t

def figure(d,name,caption):
 d.add_picture(str(ROOT/'figures'/name),width=Inches(6.65));d.add_paragraph(caption,style='Caption')

r=get(K,encoding='log_only',injected_sd=.103,threshold='primary');ra=get(K,encoding='raw_age_sex',injected_sd=.103,threshold='primary');rc=get(K,encoding='log_only',injected_sd=.103,threshold='reference_change')
red=get(E,encoding='log_only',injected_sd=.103,threshold='primary',metric='auroc')
origcov=get(D,injected_sd=.103,diagnostic='original_covariance');sepCov=get(D,injected_sd=.103,diagnostic='separated_covariance')
report=setup('Empirical paired noise-decoupling experiment')
report.add_heading('Paired noise-decoupling\nin the clinical cohort',0)
p(report,'EXECUTION REPORT  |  Post hoc, assumption-dependent sensitivity analysis',True)
p(report,'The empirical experiment is complete. The reconstructed input matched 3,472 episodes from 3,461 patients, including 386 primary events and 1,019 reference-change events. Unlike the earlier synthetic validation, this run perturbed the observed paired eGFR measurements. No original manuscript predictions, outcomes or simulation results were overwritten.')
p(report,f'At injected log-scale noise standard deviation 0.103, the primary log-eGFR spline advantage decreased from {r.shared_spline_advantage:.5f} to {r.separated_spline_advantage:.5f} AUROC between the shared-error and separation constructions. The paired decrease was {red.estimate:.5f}, with an approximate 95% patient-refit bootstrap interval of {ci(red,5)} and perturbation MCSE {red.perturbation_mcse:.5f}. A positive spline advantage remained in the separation construction. This is evidence of sensitivity of the fitted comparison to the perturbation design, not identification of the physiological or measurement-error origin of the association.')
report.add_heading('Principal result',1)
rows=[]
for sd in [.07,.103,.13]:
 q=get(K,encoding='log_only',injected_sd=sd,threshold='primary')
 rows.append([f'{sd:.3f}',fmt(q.shared_spline_advantage,5),fmt(q.separated_spline_advantage,5),f'{q.reduction:.5f} ({q.reduction_lower:.5f} to {q.reduction_upper:.5f})'])
table(report,['Injected SD','Spline advantage: shared','Spline advantage: separated','Paired decrease (approx. 95% interval)'],rows,[.85,1.45,1.45,2.9])
report.add_paragraph('Primary models: linear versus cubic-spline log-eGFR only. Positive advantage denotes higher spline AUROC. Noise SDs are assumed sensitivity settings, not measured assay-error parameters. All seven positive noise levels are reported in the accompanying CSV files.',style='Caption')
p(report,f'The age-and-sex-adjusted raw-eGFR sensitivity showed the same direction: {ra.shared_spline_advantage:.5f} versus {ra.separated_spline_advantage:.5f} AUROC at SD 0.103. The reference-change threshold also retained a positive decrease between constructions. None of these comparisons estimates what fraction of the original S−L contrast was measurement artefact. In particular, the nominal separation construction is not a validated correction of the clinical measurements.')

report.add_page_break();report.add_heading('1. Input and experimental design',1)
p(report,'The supplied raw archive was read using GB18030 encoding. The source contained 26,056 eGFR records from 9,645 patients. Applying the documented age, measurement-range, confirmation-time and recorded-history criteria reproduced all six published participant-flow stages. The resulting age and sex summaries, event counts, timing summaries and all seven baseline-band counts matched the available manuscript checks; this is not a comparison with an unavailable sealed row-level identity file.')
table(report,['Item','Executed specification'],[
 ['Cohort','3,472 episodes; 3,461 patients; 3,450 singletons and 11 pairs'],
 ['Outcomes','|log(confirm/index)| > 0.2855014; alternative > log(1.165) = 0.1527211'],
 ['Noise SDs','0.070, 0.080, 0.090, 0.103, 0.110, 0.120, 0.130, plus a zero-noise control'],
 ['Primary models','Linear versus five-knot cubic spline log-eGFR; no age/sex'],
 ['Secondary models','Linear versus spline raw eGFR plus age and sex at SD 0, 0.070, 0.103 and 0.130'],
 ['Evaluation','Five fixed, shuffled patient-grouped folds; training-only weighted knots and scaling'],
 ['Uncertainty','200 full patient-group bootstrap refits; no duplicate patient crosses folds']],[1.55,5.1])
p(report,'Write X = log(index eGFR), Z = log(confirming eGFR), D = Z − X and η as added independent Gaussian noise. Both constructions use X + η as the predictor. The shared construction defines change as D − η; the separation construction defines it as D + η. The latter is termed separation by design, not because independent clinical errors have been verified.')
p(report,'For each independent noise vector, both its positive and negative versions were evaluated. Averaging these antithetic pairs exactly matches mean event frequency between constructions, while preserving their different predictor–outcome relationships. Point estimates average 100 independent pairs, equivalent to 200 perturbations; each patient bootstrap averages 10 pairs, equivalent to 20 perturbations. The same draws are paired across noise levels, thresholds and models, and artificial repetitions do not increase the number of patients.')
p(report,'All selected episodes were retained after perturbation; no new eligibility filter or outcome threshold was fitted. Primary models follow the narrow log-eGFR-only runner proposed previously. The raw-eGFR, age-and-sex models are an explicitly separate sensitivity and are not a replay of the frozen L/S models. The 45-analyte panel and the original 0.020 study gate are not used in this diagnostic.')

report.add_page_break();report.add_heading('2. Discrimination and probability prediction',1)
figure(report,'01_spline_advantage_noise_sensitivity.png','Figure 1. Spline-minus-linear AUROC across the seven specified noise levels. Intervals are approximate patient-refit bootstrap percentiles and include residual inner-randomisation uncertainty. Comparisons within a noise level have exactly matched mean event frequency.')
p(report,f'At SD 0.103, linear and spline AUROCs were {r.shared_linear_auroc:.5f} and {r.shared_spline_auroc:.5f} in the shared construction, versus {r.separated_linear_auroc:.5f} and {r.separated_spline_auroc:.5f} in the separation construction. The spline advantage remained {r.separated_spline_advantage:.5f} (approximate 95% interval {r.separated_advantage_lower:.5f} to {r.separated_advantage_upper:.5f}). Spline advantages were positive at all seven evaluated noise levels. These are comparisons on constructed diagnostic outcomes, not revised estimates of the original empirical performance ladder.')
rows=[]
for m,label in [('auroc','AUROC advantage'),('brier','Brier improvement'),('logloss','Log-loss improvement')]:
 a=get(G,encoding='log_only',injected_sd=.103,threshold='primary',branch='shared',metric=m);b=get(G,encoding='log_only',injected_sd=.103,threshold='primary',branch='separated',metric=m);e=get(E,encoding='log_only',injected_sd=.103,threshold='primary',metric=m)
 rows.append([label,fmt(a.estimate,5),fmt(b.estimate,5),f'{e.estimate:.5f} ({ci(e,5)})'])
table(report,['Positive-oriented measure','Shared','Separated','Shared minus separated (95% interval)'],rows,[1.55,.95,.95,3.2])
report.add_paragraph('Positive denotes better spline performance: spline minus linear for AUROC; linear minus spline for Brier score and log loss. The improvement decreased in the separation construction for all three measures.',style='Caption')

report.add_page_break();report.add_heading('3. Event curves did not become flat',1)
figure(report,'02_event_curves_at_0p103.png','Figure 2. Diagnostic event rates by perturbed baseline eGFR band at injected SD 0.103. Band denominators vary with perturbation. These are averages of constructed outcomes, not original clinical event counts.')
a=get(C,injected_sd=.103,threshold='primary',branch='separated',band='30-<45');b=get(C,injected_sd=.103,threshold='primary',branch='separated',band='90-<120')
p(report,f'Mean event frequency was identical across constructions at each noise level, exactly so after antithetic averaging. At SD 0.103 it was {100*r.event_rate_both_branches:.3f}% under the primary threshold, compared with 11.118% in the unperturbed data. The separation construction retained rates of approximately {100*a.estimate:.1f}% at 30–<45 and {100*b.estimate:.1f}% at 90–<120. Accordingly, the reduction in spline advantage was not a disappearance of all baseline-dependent event structure.')
p(report,f'The original signed log-baseline/change covariance was {origcov.estimate:.6f}. At SD 0.103 the separation covariance was {sepCov.estimate:.6f}, with an approximate bootstrap interval of {ci(sepCov,6)}. It remained negative throughout the tested noise range. This covariance shift is imposed by the artificial perturbation and is not independent evidence that the original covariance represented measurement error.')
p(report,'For fixed observed pairs, expected shared and separated covariances are the original covariance minus and plus the added noise variance, respectively, with a finite-sample adjustment. Genuine recovery of a latent physiological covariance additionally requires an appropriate independent-error model and a correctly matched error variance. Those requirements are not established by the supplied estimate of operational variability. Persistent prediction can therefore reflect true change, changing error variance, correlated/non-Gaussian errors, selection or their combination.')

report.add_page_break();report.add_heading('4. Outcome and model sensitivities',1)
figure(report,'03_two_thresholds.png','Figure 3. Paired change in spline advantage for the primary and reference-change thresholds. Positive values indicate attenuation in the separation construction. Each threshold defines a different diagnostic prediction task; no cross-threshold interaction is asserted.')
p(report,f'At SD 0.103, the reference-change threshold produced shared and separated spline advantages of {rc.shared_spline_advantage:.5f} and {rc.separated_spline_advantage:.5f}. Their paired decrease was {rc.reduction:.5f}, with an approximate 95% interval of {rc.reduction_lower:.5f} to {rc.reduction_upper:.5f}. Mean event frequency was {100*rc.event_rate_both_branches:.3f}% in both constructions. The pattern therefore persisted at the lower threshold, without identifying a preferred clinical definition.')
p(report,f'With raw eGFR, age and sex, the primary-threshold spline advantage at SD 0.103 decreased from {ra.shared_spline_advantage:.5f} to {ra.separated_spline_advantage:.5f}. The paired difference was {ra.reduction:.5f} ({ra.reduction_lower:.5f} to {ra.reduction_upper:.5f}). These are newly fitted diagnostic models with a common new fold allocation. Their zero-noise estimates differ slightly from the sealed empirical L/S estimates, and the original numerical results remain unchanged.')
p(report,'Neither analysis includes the full laboratory panel, estimates an original-panel signal contribution or tests the manuscript’s continuation gate. The experiment therefore does not replace the R45 semi-synthetic injection–recovery study, which asks a different question. The paired measurement test examines sensitivity to a specified error-sharing construction. Its causal and biological interpretation remains conditional on assumptions not identified here.')

report.add_page_break();report.add_heading('5. Precision, verification and interpretation',1)
p(report,f'All {receipt["tasks"]} production tasks completed, encompassing {receipt["model_fits"]:,} fold-level logistic response fits, including repeated identical zero-noise response columns. This count is computational work, not independent clinical information. Every fit met the stated final mean-gradient tolerance and all held-out metrics were finite. Patient-group separation, zero-noise equivalence, antithetic event-rate matching and deterministic replay checks passed.')
p(report,f'Independent sklearn validation covered 24 clinical fits. The maximum predicted-probability difference was {valid["clinical_predictions_max_difference_vs_sklearn"]:.2e}, and score recomputation differences were at most {valid["clinical_metrics_max_difference_vs_sklearn"]:.2e}. Covariance identities held to {receipt["max_covariance_identity_error"]:.2e}. Source and specification hashes were unchanged.')
p(report,f'Perturbation MCSE for the central AUROC decrease was {red.perturbation_mcse:.5f}, calculated across 100 independent antithetic pair means. Bootstrap intervals refit the models but average only 10 independent pairs per outer sample. Estimated inner-randomisation variance comprised {100*red.estimated_inner_mc_variance_fraction:.1f}% of the central contrast’s total bootstrap variance and reached approximately 35.4% across evaluated AUROC contrasts. The reported intervals therefore include residual artificial-randomisation variability; with 200 outer resamples, their tail endpoints are approximate. The fixed execution plan was not extended after inspection of these estimates.')
p(report,'The principal inference is that the fitted nonlinear advantage was attenuated under the separation construction but persisted across the examined error scales, outcome thresholds and model encodings. This does not show that the original empirical relationship was physiological, nor that a fixed proportion of it was artefact. The clinical error variance, Gaussianity, constant variance and independence assumptions were not estimated or verified by the perturbation. The cohort’s selection and observation processes remain part of the conditional setting.')
p(report,'For manuscript use, describe this as a post hoc empirical noise-perturbation sensitivity analysis. Do not replace the original S−L contrast, combine its estimates with the original frozen simulation, or call its intervals proof of a corrected biological effect. Describe the procedures in the main Methods and place the full dose-response tables in supplementary material if included. The accompanying manuscript text makes these boundaries explicit.')
report.add_heading('Methodological references',2)
p(report,'1. Leiner, J., Duan, B., Wasserman, L. & Ramdas, A. Data fission: splitting a single data point. Journal of the American Statistical Association 120, 135–146 (2025). doi:10.1080/01621459.2023.2270748.')
p(report,'2. Sheldon, E. S. & Huff, E. M. Practical weak-lensing shear measurement with metacalibration. The Astrophysical Journal 841, 24 (2017). doi:10.3847/1538-4357/aa704b.')
report.save('/mnt/data/CKD_Paired_Noise_Decoupling_Empirical_Report_2026-09-18.docx')

# Separate copy-ready insertions, explicitly new and post hoc.
md=setup('Empirical PNDT manuscript additions')
md.styles['Title'].font.size=Pt(18)
md.styles['Title'].paragraph_format.space_after=Pt(6)
md.styles['Heading 1'].font.size=Pt(13)
md.styles['Heading 1'].paragraph_format.space_before=Pt(10)
md.styles['Heading 1'].paragraph_format.space_after=Pt(5)
md.styles['Normal'].paragraph_format.line_spacing=1.08
md.styles['Normal'].paragraph_format.space_after=Pt(5)
md.add_heading('Paired noise-decoupling\nManuscript additions',0)
p(md,'Post hoc exploratory analysis; not a revision of the original frozen estimates.',True)
methods=('We performed a post hoc paired noise-perturbation sensitivity analysis on the reconstructed 3,472-episode cohort. For log-index eGFR X, log-confirming eGFR Z and independent Gaussian perturbation η, both constructions used X+η as predictor; change was (Z−X)−η in the shared construction and (Z−X)+η in the separation construction. Injected standard deviations were 0.070, 0.080, 0.090, 0.103, 0.110, 0.120 and 0.130, treated as sensitivity assumptions rather than measurement-error estimates. The primary and reference-change log thresholds remained fixed, and perturbed records were not reselected for eligibility. Primary linear and five-knot cubic-spline logistic models used log-eGFR only; a separate analysis used raw eGFR, age and sex at standard deviations 0.070, 0.103 and 0.130. Training-fold quantiles and scaling were refitted within five common patient-grouped folds. Point estimates averaged 100 independent antithetic noise pairs, matching mean event frequency between constructions; 200 patient-cluster bootstrap resamples, each averaging 10 antithetic pairs, refitted all models and preprocessing. We report paired shared-minus-separated spline advantages and approximate percentile intervals, which include residual perturbation Monte Carlo error. The original prediction models, laboratory-panel comparisons and continuation gate were not modified. Conditional error independence requires a correctly specified error distribution and matched error variance and was not assumed to have been verified in this cohort.')
results=(f'The noise-separation construction attenuated but did not eliminate the baseline spline advantage. At injected log-scale standard deviation 0.103, the primary-threshold AUROC advantage was {r.shared_spline_advantage:.4f} in the shared construction and {r.separated_spline_advantage:.4f} in the separation construction, a paired decrease of {red.estimate:.4f} (approximate 95% patient-refit bootstrap interval {ci(red,4)}; perturbation MCSE {red.perturbation_mcse:.5f}). Mean event frequency was {100*r.event_rate_both_branches:.2f}% in both constructions after antithetic averaging. The age-and-sex-adjusted raw-eGFR analysis gave a corresponding decrease of {ra.reduction:.4f} ({ra.reduction_lower:.4f} to {ra.reduction_upper:.4f}), with residual spline advantage {ra.separated_spline_advantage:.4f}. Under the reference-change threshold, the primary log-eGFR spline advantage decreased by {rc.reduction:.4f} ({rc.reduction_lower:.4f} to {rc.reduction_upper:.4f}) and remained positive. Residual artificial-randomisation variability contributed an estimated {100*red.estimated_inner_mc_variance_fraction:.1f}% of bootstrap variance for the central primary contrast, so these intervals are approximate and conditional on the perturbation design.')
discussion=('The paired perturbation analysis shows that the fitted nonlinear baseline advantage is sensitive to an assumed separation of shared measurement error, but the advantage did not disappear. This neither establishes that the residual relationship is physiological nor identifies the fraction of the original empirical S−L contrast attributable to measurement processes. The noise scales were not validated assay-error estimates, and baseline-dependent variance, correlated or non-Gaussian errors, genuine change and selection remain possible explanations. Moreover, the change in signed covariance is imposed by the perturbation algebra and is not independent confirmation of error removal. These results support retaining uncertainty about the origin of the empirical nonlinearity while showing that the same qualitative comparator advantage persists under the evaluated noise-perturbation constructions.')
for h,tx in [('Methods',methods),('Results',results),('Discussion',discussion)]:
 md.add_heading(h,1);p(md,tx)
md.add_heading('Reference for the construction',1);p(md,'Leiner, J., Duan, B., Wasserman, L. & Ramdas, A. Data fission: splitting a single data point. Journal of the American Statistical Association 120, 135–146 (2025). doi:10.1080/01621459.2023.2270748. Assign a main-manuscript number at first citation when integrating; the renal adaptation is exploratory.')
md.save('/mnt/data/CKD_Paired_Noise_Decoupling_Empirical_Manuscript_Text_2026-09-18.docx')
(ROOT/'report/manuscript_insertions.json').write_text(json.dumps({'Methods':methods,'Results':results,'Discussion':discussion},indent=2))
print('Reports written.')
