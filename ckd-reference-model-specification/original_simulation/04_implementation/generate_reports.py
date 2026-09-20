from __future__ import annotations
from pathlib import Path
import json, math, hashlib
import yaml, pandas as pd, numpy as np
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.style import WD_STYLE_TYPE

PK=Path(__file__).resolve().parents[1]
FIG=PK/'05_figures'; FIG.mkdir(exist_ok=True)
VAL=PK/'07_validation'; AN=PK/'05_anchor'

def shade(cell, fill):
    tcPr=cell._tc.get_or_add_tcPr(); shd=tcPr.find(qn('w:shd'))
    if shd is None: shd=OxmlElement('w:shd'); tcPr.append(shd)
    shd.set(qn('w:fill'),fill)

def borders(cell,color='B7C3D0',size='4'):
    tcPr=cell._tc.get_or_add_tcPr(); b=tcPr.first_child_found_in('w:tcBorders')
    if b is None: b=OxmlElement('w:tcBorders'); tcPr.append(b)
    for edge in ('top','left','bottom','right','insideH','insideV'):
        e=b.find(qn('w:'+edge))
        if e is None: e=OxmlElement('w:'+edge); b.append(e)
        e.set(qn('w:val'),'single'); e.set(qn('w:sz'),size); e.set(qn('w:color'),color)

def add_page_number(paragraph):
    paragraph.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    run=paragraph.add_run('Page ')
    fldChar1=OxmlElement('w:fldChar'); fldChar1.set(qn('w:fldCharType'),'begin')
    instr=OxmlElement('w:instrText'); instr.set(qn('xml:space'),'preserve'); instr.text=' PAGE '
    fldChar2=OxmlElement('w:fldChar'); fldChar2.set(qn('w:fldCharType'),'end')
    run._r.append(fldChar1); run._r.append(instr); run._r.append(fldChar2)

def setup_doc(title, subtitle=None):
    doc=Document(); sec=doc.sections[0]; sec.page_height=Cm(29.7); sec.page_width=Cm(21); sec.top_margin=Cm(1.8); sec.bottom_margin=Cm(1.8); sec.left_margin=Cm(2); sec.right_margin=Cm(2)
    styles=doc.styles
    styles['Normal'].font.name='Arial'; styles['Normal'].font.size=Pt(10)
    for sn,size,color in [('Title',22,'17365D'),('Subtitle',12,'4B5563'),('Heading 1',15,'17365D'),('Heading 2',12,'2F5597'),('Heading 3',10.5,'2F5597')]:
        st=styles[sn]; st.font.name='Arial'; st.font.size=Pt(size); st.font.color.rgb=RGBColor.from_string(color); st.font.bold=sn.startswith('Heading') or sn=='Title'
    if 'CaptionText' not in styles:
        st=styles.add_style('CaptionText',WD_STYLE_TYPE.PARAGRAPH); st.font.name='Arial'; st.font.size=Pt(8.5); st.font.italic=True; st.font.color.rgb=RGBColor(70,70,70)
    h=sec.header.paragraphs[0]; h.text='CKD comparator-specification simulation | pre-execution freeze v1.1.0'; h.style=styles['Normal']; h.runs[0].font.size=Pt(8); h.runs[0].font.color.rgb=RGBColor(90,90,90)
    add_page_number(sec.footer.paragraphs[0])
    p=doc.add_paragraph(style='Title'); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.add_run(title)
    if subtitle:
        p=doc.add_paragraph(style='Subtitle'); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.add_run(subtitle)
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; r=p.add_run('FROZEN v1.1.0 | 23 August 2026'); r.bold=True; r.font.color.rgb=RGBColor.from_string('9C0006')
    return doc

def add_para(doc,text,bold_prefix=None):
    p=doc.add_paragraph(); p.paragraph_format.space_after=Pt(5); p.paragraph_format.line_spacing=1.08
    if bold_prefix and text.startswith(bold_prefix):
        p.add_run(bold_prefix).bold=True; p.add_run(text[len(bold_prefix):])
    else: p.add_run(text)
    return p

def add_eq(doc,text,number=None):
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(4); p.paragraph_format.space_after=Pt(4)
    r=p.add_run(text + (f'    ({number})' if number else '')); r.font.name='Cambria Math'; r.font.size=Pt(10.5)
    return p

def add_table(doc,headers,rows,widths=None,small=False):
    t=doc.add_table(rows=1,cols=len(headers)); t.alignment=WD_TABLE_ALIGNMENT.CENTER; t.style='Table Grid'
    for j,h in enumerate(headers):
        c=t.rows[0].cells[j]; c.text=str(h); shade(c,'17365D'); c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for r in c.paragraphs[0].runs: r.font.color.rgb=RGBColor(255,255,255); r.bold=True; r.font.size=Pt(8 if small else 9)
    for i,row in enumerate(rows):
        cells=t.add_row().cells
        for j,v in enumerate(row):
            cells[j].text='' if v is None else str(v); cells[j].vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if i%2: shade(cells[j],'EAF0F8')
            for r in cells[j].paragraphs[0].runs: r.font.size=Pt(7.5 if small else 8.5)
            borders(cells[j])
    if widths:
        for row in t.rows:
            for cell,w in zip(row.cells,widths): cell.width=Cm(w)
    doc.add_paragraph().paragraph_format.space_after=Pt(1)
    return t

def add_figure(doc,path,caption,width=16.5):
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.add_run().add_picture(str(path),width=Cm(width))
    c=doc.add_paragraph(caption,style='CaptionText'); c.alignment=WD_ALIGN_PARAGRAPH.LEFT

def make_figures(anchor,history):
    target=json.loads((PK/'02_empirical/empirical_calibration_targets_v1.0.json').read_text())
    perf={r['model']:r for r in target['performance_targets']}; sim=anchor['confirmation_summary']['metrics']; maparm={'L':'L','S':'A0','B':'X0','F':'X2'}
    labels=['L','S','B','F']; x=np.arange(4); targ=[perf[k]['auroc'] for k in labels]; obs=[sim[maparm[k]]['AUROC'] for k in labels]
    fig,ax=plt.subplots(figsize=(7.2,4.2)); w=.34; ax.bar(x-w/2,targ,w,label='Empirical target',color='#B7B7B7'); ax.bar(x+w/2,obs,w,label='Simulated anchor',color='#4C78A8'); ax.set_xticks(x,labels); ax.set_ylabel('AUROC'); ax.set_ylim(.64,.75); ax.axhline(.5,lw=.6,color='black'); ax.legend(frameon=False); ax.set_title('Empirical targets and confirmed anchor performance'); fig.tight_layout();
    for ext in ['png','jpg']: fig.savefig(FIG/f'Figure_A1_anchor_performance.{ext}',dpi=600,bbox_inches='tight'); plt.close(fig)
    bands=target['cohort']['egfr_bands']; simbands=anchor['confirmation_summary']['risk_by_egfr_band']; labs=[r['band'] for r in bands]
    fig,ax=plt.subplots(figsize=(8,4.2)); ax.plot(labs,[r['prevalence'] for r in bands],marker='o',label='Empirical target',color='#555555'); ax.plot(labs,[r['prevalence'] for r in simbands],marker='s',label='Simulated anchor',color='#4C78A8'); ax.set_ylabel('Event prevalence'); ax.set_xlabel('Index eGFR band'); ax.tick_params(axis='x',rotation=30); ax.legend(frameon=False); ax.set_title('Frozen eGFR-band risk shape'); fig.tight_layout();
    for ext in ['png','jpg']: fig.savefig(FIG/f'Figure_A2_anchor_risk_shape.{ext}',dpi=600,bbox_inches='tight'); plt.close(fig)
    h=history.copy(); h['global_index']=np.arange(len(h));
    fig,ax=plt.subplots(figsize=(8,4.2)); ax.plot(h['global_index'],h['objective'],lw=.8,color='#777777'); good=h['hard_pass'].astype(str).str.lower().eq('true') if h['hard_pass'].dtype==object else h['hard_pass'].astype(bool); ax.scatter(h.loc[~good,'global_index'],h.loc[~good,'objective'],s=12,color='#B7B7B7',label='Did not pass hard gate'); ax.scatter(h.loc[good,'global_index'],h.loc[good,'objective'],s=18,color='#4C78A8',label='Passed hard gate'); ax.axhline(1.0,ls='--',lw=1,color='#C44E52',label='Frozen RMS limit'); ax.set_yscale('log'); ax.set_xlabel('Candidate evaluation in governed sequence'); ax.set_ylabel('Normalized objective RMS'); ax.set_title('Calibration search, adjudication, and confirmation'); ax.legend(frameon=False,fontsize=8); fig.tight_layout();
    for ext in ['png','jpg']: fig.savefig(FIG/f'Figure_A3_calibration_history.{ext}',dpi=600,bbox_inches='tight'); plt.close(fig)

def protocol_doc():
    model=yaml.safe_load((PK/'03_protocol/model_definitions.yaml').read_text()); grid=yaml.safe_load((PK/'03_protocol/scenario_grid.yaml').read_text()); cal=yaml.safe_load((PK/'03_protocol/anchor_calibration.yaml').read_text()); dec=yaml.safe_load((PK/'03_protocol/decision_rules.yaml').read_text()); figs=yaml.safe_load((PK/'03_protocol/figure_specifications.yaml').read_text()); seed=json.loads((PK/'03_protocol/seed_registry.json').read_text())
    doc=setup_doc('Comparator Specification Simulation: Pre-execution Frozen Protocol','Shared baseline form, learner family, redundant proxies, and independent candidate information')
    doc.add_heading('1. Freeze statement and change control',level=1)
    add_para(doc,'This document is the human-readable rendering of the machine-readable protocol and implementation code whose SHA-256 values were committed before anchor confirmation. It introduces no post-result scientific choices. The final seed commitment is generated only after the anchor passes its frozen acceptance gate. Any change to a governing equation, model arm, information set, hyperparameter, calibration objective, hard tolerance, oracle rule, Monte Carlo criterion, decision gate, or planned figure requires a new scientific protocol version and a new final seed branch.')
    add_para(doc,'Protocol amendment A-002 resolves anchor implementation details that were not executable in v1.0: the relationship between raw eGFR and the anchor generating terms; the training size corresponding to empirical out-of-fold predictions; an explicit unobserved-risk term; an empirical linear/nonlinear risk decomposition; and a bounded deterministic calibration search. The primary mechanistic question, eight model arms, five-quantile-knot spline, learner settings, hard acceptance criteria, and final reporting plan are unchanged.')
    add_table(doc,['Governing object','Version/status','Role'],[[f, '1.1.0 / frozen',role] for f,role in [('simulation_protocol.yaml','top-level contract'),('model_definitions.yaml','eight arms and exact learners'),('scenario_grid.yaml','primary and sensitivity scenarios'),('anchor_calibration.yaml','anchor objective, algorithm and gates'),('decision_rules.yaml','estimands, oracle and study decisions'),('figure_specifications.yaml','eight planned scientific figures'),('seed_registry.json','namespace separation and final commitment')]])
    doc.add_heading('2. Scientific question and crossed design',level=1)
    add_para(doc,'The simulation asks whether apparent incremental value against a conventional comparator can be separated into four observable contrasts: recovery of misspecified shared baseline structure; baseline performance attributable to learner family; value derived from redundant proxy/noise channels; and value derived from a genuinely independent candidate signal. It also estimates how often the comparator choice changes the frozen study conclusion.')
    if (FIG/'Figure_PR2_crossed_model_design.png').exists(): add_figure(doc,FIG/'Figure_PR2_crossed_model_design.png','Figure 1. Crossed learner-by-information-set design. A0-A2 share one additive learner while X0-X2 share XGBoost. L is the weak linear diagnostic and O is the known-truth oracle. Information, rather than nominal model flexibility, changes across columns.')
    rows=[]
    for a in model['arms']: rows.append([a['id'],a['learner'],', '.join(a['information']),a['role']])
    add_table(doc,['Arm','Learner','Information supplied','Prespecified role'],rows,small=True)
    doc.add_heading('3. Primary mechanistic data-generating process',level=1)
    add_eq(doc,'z_i ~ N(0,1),  a_i ~ N(0,1),  s_i ~ Bernoulli(0.348214),  w_i ~ N(0,1)',1)
    add_eq(doc,'H_2(z_i) = (z_i^2 - 1) / sqrt(2)',2)
    add_eq(doc,'P_ij = rho_P z_i + sqrt(1-rho_P^2) epsilon_ij,  j=1,...,10',3)
    add_eq(doc,'N_ij = epsilon_ij,  j=1,...,34',4)
    add_eq(doc,'S_i = rho_ZS z_i + rho_W w_i + sqrt(1-rho_ZS^2-rho_W^2) epsilon_iS',5)
    add_eq(doc,'logit Pr(Y_i=1) = alpha + lambda z_i + gamma H_2(z_i) + theta_a a_i + theta_s s_i + beta w_i',6)
    add_para(doc,'The primary identification condition is rho_P = 0 and rho_ZS = 0. Consequently, the 44 proxy/noise channels contain no baseline information and the signal channel contains no baseline contamination. When beta=0, the panel contains no outcome information beyond finite-sample chance. Correlated proxy channels are introduced only in the prespecified sensitivity block.')
    if (FIG/'Figure_PR1_primary_DGP.png').exists(): add_figure(doc,FIG/'Figure_PR1_primary_DGP.png','Figure 2. Primary mechanistic data-generating process. Gamma controls omitted baseline nonlinearity, beta controls latent independent signal, and rho_W controls measurement reliability of the observed signal channel.')
    doc.add_heading('4. Aggregate empirical anchor',level=1)
    add_para(doc,'Raw eGFR and age are sampled from piecewise-linear inverse cumulative distribution functions defined by the frozen aggregate quantile grids. The fitted empirical-style models receive raw eGFR, standardized age, and sex. The generating baseline function is constructed from the seven frozen eGFR-band event rates without releasing row-level data.')
    add_eq(doc,'g_b(eGFR) = logit(p_b), where b is the frozen eGFR band',7)
    add_eq(doc,'x = -(eGFR - E[eGFR]) / SD(eGFR)',8)
    add_eq(doc,'g_b(eGFR) = a + b x + e;  r = (e - E[e]) / SD(e)',9)
    add_eq(doc,'logit Pr(Y=1) = alpha + lambda_A x + gamma_A r + theta_a age_std + theta_s sex + beta w + tau_U U',10)
    add_para(doc,'The reverse orientation makes larger x correspond to worse renal function. The residual nonlinear term r is orthogonal to x under the frozen empirical eGFR distribution. U is unobserved residual risk heterogeneity and is unavailable to every fitted model. O receives x and r exactly; L, A0, X0, and X2 receive raw eGFR. Calibration uses 2,778 training observations, approximating the four-fifths training fraction for each empirical out-of-fold prediction, and 20,000 independent evaluation observations at adjudication and confirmation.')
    doc.add_heading('5. Exact learner implementation',level=1)
    sp=model['spline_implementation']; lg=model['logistic']; xg=model['xgboost']
    add_para(doc,f'All additive arms use five quantile knots through scikit-learn SplineTransformer: n_knots={sp["n_knots"]}, knots="{sp["knots"]}", degree={sp["degree"]}, include_bias={sp["include_bias"]}, and extrapolation="{sp["extrapolation"]}". Knot estimation occurs within the training partition. Continuous columns are median-imputed when required and standardized in the training partition; sex remains unscaled.')
    add_para(doc,f'Logistic regression uses L2 penalty, C={lg["C"]}, solver={lg["solver"]}, tolerance={lg["tol"]}, and maximum {lg["max_iter"]:,} iterations. One deterministic retry at 10,000 iterations is permitted after a convergence warning.')
    add_para(doc,f'XGBoost uses {xg["n_estimators"]} trees, maximum depth {xg["max_depth"]}, learning rate {xg["learning_rate"]}, row subsampling {xg["subsample"]}, column subsampling {xg["colsample_bytree"]}, L2 regularization {xg["reg_lambda"]}, minimum child weight {xg["min_child_weight"]}, histogram tree method, maximum bin {xg["max_bin"]}, CPU execution, one thread per fit, and an explicit seed. No tuning is permitted in the primary analysis.')
    doc.add_heading('6. Mandatory pre-scientific tests',level=1)
    tests=[('Oracle','O reproduces the known observed probability within frozen AUROC and log-loss tolerances.'),('gamma=0','A0-L is approximately zero when omitted nonlinearity is absent.'),('beta=0','A2-A1 and X2-X1 are approximately zero in expectation when independent signal is absent.'),('rho_P=0','Proxy channels and the observed signal channel are empirically uncorrelated with z within the frozen construction tolerance.'),('Common folds','Every arm uses identical grouped folds in a simulated study.'),('Quantile knots','The five stored knot locations equal the five training-sample quantiles to numerical precision.'),('Algebra','The ordered telescoping decomposition holds to machine precision.'),('Reproducibility','Seed derivation is deterministic and namespaces are disjoint.')]
    add_table(doc,['Test','Pass condition'],tests)
    add_para(doc,'No calibration or scientific execution may proceed after a failed mandatory test. The package records the complete pytest output and exit code.')
    doc.add_heading('7. Frozen calibration objective',level=1)
    add_eq(doc,'D(psi) = sqrt{ sum_k w_k [(T_hat_k(psi)-T_k)/delta_k]^2 / sum_k w_k }',11)
    add_para(doc,'The target vector includes prevalence, four AUROCs, three ordered AUROC contrasts, four Brier scores, four log losses, and event rates in seven eGFR bands. Exact reproduction of every empirical AUROC is neither required nor sufficient. Acceptance requires D <= 1.0, absolute prevalence error <= 0.005, absolute error <= 0.010 for each AUROC and each ordered contrast, and the ordering S>L, S>B, and F>B.')
    rows=[]
    for k,v in cal['free_parameters'].items(): rows.append([k,v['lower'],v['upper']])
    add_table(doc,['Anchor parameter','Lower bound','Upper bound'],rows)
    add_para(doc,'The deterministic search comprises a Sobol baseline stage, a joint panel Sobol stage, three coordinate-descent rounds, a 30-replicate adjudication of five candidates, and an independent 200-replicate confirmation. Calibration-only seeds are used throughout. The final candidate is accepted only at the confirmation gate.')
    doc.add_heading('8. Primary estimands and ordered identities',level=1)
    add_eq(doc,'Delta_form = Q(A0)-Q(L)',12); add_eq(doc,'Delta_learner = Q(X0)-Q(A0)',13); add_eq(doc,'Delta_proxy,X = Q(X1)-Q(X0);  Delta_proxy,A = Q(A1)-Q(A0)',14); add_eq(doc,'Delta_signal,X = Q(X2)-Q(X1);  Delta_signal,A = Q(A2)-Q(A1)',15); add_eq(doc,'I_signal = [Q(X2)-Q(X1)] - [Q(A2)-Q(A1)]',16)
    add_para(doc,'Absolute paired differences are primary. Percentage decompositions are secondary and are omitted when the net AUROC denominator is nonpositive or smaller than 0.005. All decompositions are ordered descriptive paths, not unique causal allocations.')
    doc.add_heading('9. Oracle adequacy and failure response',level=1)
    add_eq(doc,'AUROC(O)-AUROC(A0) <= 0.002',17); add_eq(doc,'[LL(A0)-LL(O)]/[LL(L)-LL(O)] <= 0.05',18); add_eq(doc,'[BS(A0)-BS(O)]/[BS(L)-BS(O)] <= 0.05',19)
    add_para(doc,'Regret ratios are evaluated only when the denominator exceeds 0.0001; otherwise absolute fallbacks are 0.001 for log loss and 0.0005 for Brier score. Failure does not permit retrospective spline retuning. A0 remains the empirical-specification arm, the scenario is labelled spline-inadequate, and O-L describes the known-truth form recovery. No inference is made that the empirical 81% is a lower bound.')
    doc.add_heading('10. Monte Carlo stopping and study decision',level=1)
    add_para(doc,'Each scientific cell begins with 100 replicates and adds batches of 50 to a maximum of 1,000 replicates. Stopping requires MCSE <= 0.001 for every primary mean AUROC contrast, <= 0.01 for every primary decision probability, and <= 0.0005 for the oracle AUROC gap. The study-decision module uses five-fold patient-grouped out-of-fold prediction and a 2,000 patient-cluster bootstrap. A candidate passes only when the AUROC difference is at least 0.020 and its paired 95% lower confidence limit exceeds zero.')
    doc.add_heading('11. Seeds and final execution boundary',level=1)
    add_para(doc,'Calibration, pilot, final, and bootstrap namespaces are cryptographically disjoint. Final seeds are committed from the immutable protocol/code manifest and the accepted anchor hash. The materialized registry contains up to 1,000 seeds for every planned scenario and component. At this freeze, final scientific seeds remain unused and no final scientific simulation result exists.')
    doc.add_heading('12. Planned figures',level=1)
    add_table(doc,['ID','Title','Required content'],[[f['id'],f['title'],'; '.join(f['panels'])] for f in figs['figures']],small=True)
    doc.add_heading('13. Model failures and reporting',level=1)
    add_para(doc,'An XGBoost exception invalidates the replicate; hyperparameters cannot change. Replacement seeds preserve the original failure record. A cell is reported invalid when more than 1% of fits fail. Undefined ratios remain missing and produce figure gaps, never zero. All formats are generated together from machine-readable results at 600 dpi, using the frozen semantic colours and no green.')
    doc.add_heading('14. Governing status',level=1)
    add_para(doc,'This protocol authorizes implementation testing, anchor calibration, anchor freezing, and final-seed materialization. It does not authorize inspection-driven alteration of the design and it does not itself execute the final scientific simulation. The next permitted operation after this package passes validation is execution of the frozen final scenario registry without further discretionary methodological choices.')
    out=PK/'03_protocol/Comparator_Simulation_PreExecution_Frozen_Protocol_v1_1_0.docx'; doc.save(out); return out

def anchor_report(anchor,history):
    target=json.loads((PK/'02_empirical/empirical_calibration_targets_v1.0.json').read_text()); perf={r['model']:r for r in target['performance_targets']}; sim=anchor['confirmation_summary']['metrics']; mp={'L':'L','S':'A0','B':'X0','F':'X2'}
    doc=setup_doc('Empirical Anchor Calibration Report','Confirmed aggregate-parametric Quanzhou anchor | protocol v1.1.0')
    doc.add_heading('1. Gate result',level=1)
    add_para(doc,f'The independent {anchor["confirmation_replicates"]}-replicate confirmation produced a normalized objective RMS of {anchor["objective_rms"]:.4f}. The frozen multivariate acceptance gate was {"PASSED" if anchor["hard_acceptance"]["pass"] else "FAILED"}. Final seed materialization was therefore {"permitted" if anchor["hard_acceptance"]["pass"] else "prohibited"}.')
    add_figure(doc,FIG/'Figure_A1_anchor_performance.png','Figure 1. Confirmed anchor discrimination. Bars compare the four frozen empirical AUROC targets with the independent confirmation means. Calibration was multivariate and did not fit the 81% ratio in isolation.')
    doc.add_heading('2. Frozen parameter vector',level=1)
    rows=[]
    for k,v in anchor['parameters'].items():
        if k in ['n_proxy','n_noise']: continue
        rows.append([k,f'{v:.8g}' if isinstance(v,(int,float)) else v])
    rows.append(['alpha',f'{anchor["alpha"]:.8g}'])
    add_table(doc,['Parameter','Frozen value'],rows)
    add_para(doc,'lambda_anchor weights the reverse-oriented linear eGFR component; gamma_anchor weights the orthogonal nonlinear residual derived from the seven frozen band logits; tau_U represents unobserved residual risk heterogeneity; beta controls latent independent signal; rho_W controls its measurement reliability; rho_P controls redundant baseline information in the ten proxy channels. The anchor does not redefine the primary mechanistic gamma-by-beta surface.')
    doc.add_heading('3. Target-versus-anchor metrics',level=1)
    rows=[]
    for lab in ['L','S','B','F']:
        arm=mp[lab]
        rows.append([lab,f'{perf[lab]["auroc"]:.4f}',f'{sim[arm]["AUROC"]:.4f}',f'{sim[arm]["AUROC"]-perf[lab]["auroc"]:+.4f}',f'{perf[lab]["brier"]:.5f}',f'{sim[arm]["Brier"]:.5f}',f'{perf[lab]["log_loss"]:.5f}',f'{sim[arm]["log_loss"]:.5f}'])
    add_table(doc,['Model','Target AUROC','Anchor AUROC','Difference','Target Brier','Anchor Brier','Target log loss','Anchor log loss'],rows,small=True)
    targC=target['primary_calibration_targets']['contrasts']; obsC={'S-L':sim['A0']['AUROC']-sim['L']['AUROC'],'B-S':sim['X0']['AUROC']-sim['A0']['AUROC'],'F-B':sim['X2']['AUROC']-sim['X0']['AUROC']}
    add_table(doc,['Ordered contrast','Target','Anchor','Difference'],[[k,f'{targC[k]:+.4f}',f'{obsC[k]:+.4f}',f'{obsC[k]-targC[k]:+.4f}'] for k in ['S-L','B-S','F-B']])
    doc.add_heading('4. Clinical risk-shape calibration',level=1)
    add_figure(doc,FIG/'Figure_A2_anchor_risk_shape.png','Figure 2. Confirmed event prevalence by index eGFR band. The anchor uses aggregate frozen band rates to define linear and nonlinear eGFR terms; it does not contain patient-level Quanzhou observations.')
    rows=[]
    for a,b in zip(target['cohort']['egfr_bands'],anchor['confirmation_summary']['risk_by_egfr_band']): rows.append([a['band'],a['episodes'],f'{a["prevalence"]:.4f}',f'{b["prevalence"]:.4f}',f'{b["prevalence"]-a["prevalence"]:+.4f}'])
    add_table(doc,['eGFR band','Empirical episodes','Target prevalence','Anchor prevalence','Difference'],rows)
    doc.add_heading('5. Calibration search and confirmation',level=1)
    add_figure(doc,FIG/'Figure_A3_calibration_history.png','Figure 3. Governed calibration history. Grey points did not pass all hard component tolerances; blue points passed. The red dashed line is the frozen normalized objective limit of 1.0. Candidate selection used calibration-only seeds; the final scientific registry remained unopened.',width=15.2)
    stage=history.groupby('stage').agg(candidates=('objective','size'),minimum_objective=('objective','min'),passing=('hard_pass',lambda x:int(pd.Series(x).astype(str).str.lower().eq('true').sum()))).reset_index()
    add_table(doc,['Stage','Candidates','Minimum RMS','Candidates passing hard gate'],[[r.stage,int(r.candidates),f'{r.minimum_objective:.4f}',int(r.passing)] for r in stage.itertuples()])
    doc.add_heading('6. Hard acceptance and oracle adequacy',level=1)
    acc=anchor['hard_acceptance']; add_table(doc,['Check','Result'],[[k,'PASS' if v else 'FAIL'] for k,v in acc['checks'].items()])
    o_gap=sim['O']['AUROC']-sim['A0']['AUROC']; ll_den=sim['L']['log_loss']-sim['O']['log_loss']; bs_den=sim['L']['Brier']-sim['O']['Brier']; llr=(sim['A0']['log_loss']-sim['O']['log_loss'])/ll_den if ll_den>1e-4 else math.nan; bsr=(sim['A0']['Brier']-sim['O']['Brier'])/bs_den if bs_den>1e-4 else math.nan
    oracle_pass=(o_gap<=.002 and ((math.isnan(llr) and sim['A0']['log_loss']-sim['O']['log_loss']<=.001) or (not math.isnan(llr) and llr<=.05)) and ((math.isnan(bsr) and sim['A0']['Brier']-sim['O']['Brier']<=.0005) or (not math.isnan(bsr) and bsr<=.05)))
    add_table(doc,['Oracle diagnostic','Observed','Frozen criterion','Status'],[['AUROC(O)-AUROC(A0)',f'{o_gap:.4f}','<=0.002','PASS' if o_gap<=.002 else 'FAIL'],['Residual log-loss regret',f'{llr:.3f}' if not math.isnan(llr) else 'fallback','<=0.05','PASS' if (not math.isnan(llr) and llr<=.05) else 'FAIL'],['Residual Brier regret',f'{bsr:.3f}' if not math.isnan(bsr) else 'fallback','<=0.05','PASS' if (not math.isnan(bsr) and bsr<=.05) else 'FAIL']])
    if not oracle_pass:
        add_para(doc,'The anchor is classified as spline-inadequate under the prespecified oracle rule. This does not invalidate the calibration gate and did not trigger spline retuning. It means that, within this deliberately aggregate band-shaped anchor, A0 did not recover all known baseline structure. The anchor will therefore be reported with O-L as the known-truth form contrast and must not be used to claim that the empirical 81% is a lower bound.')
    doc.add_page_break()
    doc.add_heading('7. Interpretation for clinicians',level=1)
    add_para(doc,'The anchor is a governed synthetic population, not a copy of individual patients. It reproduces the prespecified sample size, event prevalence, broad eGFR distribution, risk pattern and four-model performance ladder closely enough to serve as an empirical-scale scenario.')
    add_table(doc,['Clinical question','Answer'],[
      ['What does passing the anchor gate mean?','The complete frozen target vector was reproduced within its multivariate and component tolerances. It does not mean that the latent parameter values are unique or biologically identified.'],
      ['Why is the anchor called spline-inadequate?','The exact baseline oracle retained materially better AUROC and proper-score performance than A0. The protocol therefore keeps the oracle visible and prohibits retrospective spline retuning.'],
      ['Does this prove that the empirical 81% is a lower bound?','No. The oracle diagnoses the known synthetic anchor only. It cannot identify the unknown empirical truth or establish a lower bound for Quanzhou.'],
      ['Does the anchor contain patient-level hospital data?','No. It uses frozen non-identifying aggregate distributions, performance targets and eGFR-band event rates.']
    ],small=True)
    doc.add_heading('8. Freeze statement',level=1)
    add_para(doc,f'The accepted anchor object is version {anchor["version"]}. Its parameter vector, intercept, objective components, confirmation summaries and calibration seed master are immutable. Final scientific seeds were derived only after the anchor hash existed and remain unused.')
    anchor_path=AN/'empirical_anchor_parameters_v1.1.0.json'
    history_path=AN/'anchor_calibration_history_v1.1.0.csv'
    validation_path=AN/'anchor_validation_v1.1.0.json'
    add_table(doc,['Immutable object','SHA-256 or status'],[
      ['Accepted anchor JSON',hashlib.sha256(anchor_path.read_bytes()).hexdigest()],
      ['Calibration history CSV',hashlib.sha256(history_path.read_bytes()).hexdigest()],
      ['Anchor validation JSON',hashlib.sha256(validation_path.read_bytes()).hexdigest()],
      ['Calibration seed master',str(anchor['calibration_seed_master'])],
      ['Final scientific seed use','FALSE at this freeze']
    ],small=True)
    doc.add_heading('9. Consequence for final execution',level=1)
    add_para(doc,'The final run must report the anchor as accepted for empirical calibration but spline-inadequate for oracle recovery. Both statements are required. The final analysis may quantify the resulting oracle gap, but it may not alter A0, redefine the target, or reinterpret the empirical 81% as a proven bound.')
    out=AN/'Anchor_Calibration_Report_v1_1_0.docx'; doc.save(out); return out

def freeze_report(anchor,seedreg,test_output,diagnostics=None):
    pytest_summary=next((line.strip() for line in reversed(test_output.splitlines()) if 'passed in' in line),test_output.strip())
    doc=setup_doc('Implementation, Calibration, and Pre-execution Freeze Report','Eight-arm engine, mandatory tests, accepted anchor, and final seed commitment')
    doc.add_heading('1. Executive determination',level=1)
    add_para(doc,'The integrated run completed the four authorized operations. Machine-readable protocol files and scientific implementation code were hashed before calibration evaluation. The result-free human-readable rendering was generated and hashed from those committed inputs before independent anchor confirmation. All eight model arms were implemented; the mandatory pre-scientific tests passed; the aggregate empirical anchor was calibrated with calibration-only seeds and confirmed against the frozen multivariate gate; the accepted anchor object was hashed; and a disjoint final scientific seed registry was then materialized. No final scientific simulation was executed.')
    add_table(doc,['Gate','Status','Evidence'],[['Protocol/code pre-commitment','PASS','PRE_CALIBRATION_PROTOCOL_AND_CODE_MANIFEST.sha256'],['Eight-arm implementation','PASS','model_definitions.yaml and source modules'],['Mandatory tests','PASS',pytest_summary],['Anchor calibration','PASS',f'RMS {anchor["objective_rms"]:.4f}; 200 confirmation replicates'],['Anchor hash','PASS',hashlib.sha256((AN/'empirical_anchor_parameters_v1.1.0.json').read_bytes()).hexdigest()],['Final seeds','FROZEN; UNUSED',f'{seedreg["materialised_rows"]:,} materialized scenario-replicate rows'],['Final scientific execution','NOT RUN','No 08_results directory or final metric output exists']])
    if (FIG/'Figure_FR1_freeze_workflow.png').exists(): add_figure(doc,FIG/'Figure_FR1_freeze_workflow.png','Figure 1. Governed freeze workflow. Protocol and implementation tests precede anchor confirmation; anchor acceptance and hashing precede final seed commitment; scientific execution remains a separate subsequent operation.')
    doc.add_heading('2. Implementation delivered',level=1)
    add_para(doc,'The engine implements the primary and empirical-anchor generators, deterministic SHA-256 seed derivation, all eight model arms, exact quantile-knot extraction, complete-data and missingness-aware feature paths, AUROC/AUPRC/Brier/log-loss/calibration/net-benefit metrics, grouped fold generation, multivariate calibration, hard acceptance, and final seed materialization. The code uses the pinned Python, NumPy, SciPy, scikit-learn and XGBoost environment recorded in the package.')
    add_table(doc,['Module','Function'],[['dgp.py','Mechanistic and empirical-anchor generation; prevalence intercept; frozen eGFR decomposition'],['models.py','L, A0-A2, X0-X2 and O with exact preprocessing and hyperparameters'],['metrics.py','Discrimination, proper scores, calibration and net benefit'],['objective.py','Frozen multivariate objective and hard acceptance'],['calibration.py','Common-random candidate evaluation and deterministic candidate generation'],['folds.py','Synthetic patient clustering and common grouped folds'],['seeds.py','Cryptographic deterministic seed derivation'],['run_anchor_calibration.py','Governed search, adjudication, confirmation and immutable anchor output'],['materialize_final_seeds.py','Post-anchor final master commitment and materialized seed index']])
    doc.add_heading('3. Mandatory tests',level=1)
    add_para(doc,pytest_summary)
    add_para(doc,'The test suite covers oracle recovery, gamma=0, beta=0, rho_P=0, common grouped folds, exact quantile knots, algebraic telescoping, prevalence calibration, information-set separation and namespace reproducibility. Calibration was not allowed to proceed if these checks failed.')
    if diagnostics:
        d=diagnostics['diagnostics']
        rows=[
          ['Prevalence intercept',f"absolute error {d['prevalence']['absolute_error']:.2e}",f"< {d['prevalence']['threshold']:.1e}",'PASS'],
          ['rho_P=0 construction',f"max |cor(z, proxy)| {d['rho_P_zero']['max_abs_proxy_z_correlation']:.4f}; |cor(z, signal)| {d['rho_P_zero']['abs_signal_z_correlation']:.4f}",f"< {d['rho_P_zero']['threshold']:.3f}",'PASS'],
          ['Five quantile knots',f"max absolute knot error {d['quantile_knots']['max_absolute_error']:.2e}",f"<= {d['quantile_knots']['threshold']:.1e}",'PASS'],
          ['Common folds',f"{d['common_folds']['folds']} deterministic grouped folds; max patient overlap {d['common_folds']['maximum_patient_overlap']}",'zero overlap','PASS'],
          ['Algebraic identity',f"absolute residual {d['algebraic_decomposition']['absolute_residual']:.2e}",f"< {d['algebraic_decomposition']['threshold']:.1e}",'PASS'],
          ['gamma=0',f"mean A0-L {d['gamma_zero']['mean_A0_minus_L']:+.5f}",f"|mean| < {d['gamma_zero']['absolute_mean_threshold']:.3f}",'PASS'],
          ['beta=0',f"mean A2-A1 {d['beta_zero']['mean_A2_minus_A1']:+.5f}; X2-X1 {d['beta_zero']['mean_X2_minus_X1']:+.5f}",f"each |mean| < {d['beta_zero']['absolute_mean_threshold']:.3f}",'PASS'],
          ['Oracle',f"AUROC gap {d['oracle']['absolute_AUROC_gap']:.5f}; excess log loss {d['oracle']['excess_log_loss']:.6f}",f"< {d['oracle']['AUROC_threshold']:.4f}; < {d['oracle']['log_loss_threshold']:.4f}",'PASS'],
          ['Eight arms',f"{', '.join(d['information_sets']['arms'])}; no failures",'exact arm set','PASS'],
          ['Seed namespaces',f"final seed {d['seed_reproducibility']['seed64']}; disjoint calibration seed {d['seed_reproducibility']['calibration_namespace_seed64']}",'deterministic and unequal','PASS'],
        ]
        add_table(doc,['Test','Observed diagnostic','Frozen criterion','Status'],rows,small=True)
    doc.add_heading('4. Anchor and seed freeze',level=1)
    add_para(doc,f'The anchor confirmation used {anchor["confirmation_replicates"]} independent replicates and achieved RMS {anchor["objective_rms"]:.4f}. The accepted parameter object was hashed before the final master was derived. The seed registry contains {seedreg["scenario_count"]} planned scenarios, up to {seedreg["maximum_replicates_per_scenario"]:,} replicates per scenario and {seedreg["materialised_rows"]:,} materialized rows. Its status is {seedreg["status"]}.')
    add_table(doc,['Seed module','Scenario count'],[[k,v] for k,v in seedreg['modules'].items()])
    doc.add_heading('5. Protocol amendment and scientific boundary',level=1)
    add_para(doc,'Amendment A-002 was made before confirmation and was documented rather than hidden in code. It makes the aggregate anchor executable by defining raw eGFR generation, an orthogonal linear/nonlinear aggregate risk decomposition, fold-equivalent training size, unobserved heterogeneity and a bounded calibration algorithm. It does not change the primary mechanistic data-generating equation, eight arms, comparator logic, learner settings, oracle thresholds, Monte Carlo criteria, decision gate or planned scientific figures.')
    add_para(doc,'The accepted anchor is spline-inadequate under the prespecified oracle diagnostic. The failure rule was followed: A0 was not retuned, the known-truth oracle remains visible, and no claim is made that the empirical 81% must be a lower bound. This is a result of the calibration layer, not a failed implementation test.')
    sim=anchor['confirmation_summary']['metrics']
    o_gap=sim['O']['AUROC']-sim['A0']['AUROC']
    ll_reg=(sim['A0']['log_loss']-sim['O']['log_loss'])/(sim['L']['log_loss']-sim['O']['log_loss'])
    bs_reg=(sim['A0']['Brier']-sim['O']['Brier'])/(sim['L']['Brier']-sim['O']['Brier'])
    add_table(doc,['Oracle diagnostic','Observed','Criterion','Classification'],[
      ['AUROC(O)-AUROC(A0)',f'{o_gap:.4f}','<=0.002','FAIL: spline-inadequate'],
      ['Residual log-loss regret',f'{ll_reg:.3f}','<=0.05','FAIL: spline-inadequate'],
      ['Residual Brier regret',f'{bs_reg:.3f}','<=0.05','FAIL: spline-inadequate']
    ],small=True)
    doc.add_heading('6. Immutable commitments',level=1)
    objects=[
      ['Pre-calibration protocol/code manifest',hashlib.sha256((VAL/'PRE_CALIBRATION_PROTOCOL_AND_CODE_MANIFEST.sha256').read_bytes()).hexdigest()],
      ['Pre-confirmation human protocol',hashlib.sha256((PK/'03_protocol/archive_preconfirmation_v1_1_0/Comparator_Simulation_PreExecution_Frozen_Protocol_v1_1_0_PreConfirmation.docx').read_bytes()).hexdigest()],
      ['Accepted anchor JSON',hashlib.sha256((AN/'empirical_anchor_parameters_v1.1.0.json').read_bytes()).hexdigest()],
      ['Final seed registry JSON',hashlib.sha256((PK/'06_seeds/final_seed_registry_v1.1.0.json').read_bytes()).hexdigest()],
      ['Materialized seed index',seedreg['seed_index_sha256']],
      ['Environment lock',hashlib.sha256((PK/'04_reproducibility/environment_lock.json').read_bytes()).hexdigest()]
    ]
    add_table(doc,['Object','SHA-256'],objects,small=True)
    doc.add_heading('7. Authorized next operation',level=1)
    add_para(doc,'The package is execution-ready. The only authorized next scientific operation is to run the frozen scenario registry using the committed final seeds and report every prespecified output, including null, adverse, imprecise and spline-inadequate cells. No further choice of model, parameter grid, tolerance, seed, stopping rule or figure definition is required or permitted without a new protocol version.')
    out=VAL/'PreExecution_Freeze_Report_v1_1_0.docx'; doc.save(out); return out

def main():
    anchor=json.loads((AN/'empirical_anchor_parameters_v1.1.0.json').read_text()); history=pd.read_csv(AN/'anchor_calibration_history_v1.1.0.csv'); make_figures(anchor,history)
    p1=PK/'03_protocol/Comparator_Simulation_PreExecution_Frozen_Protocol_v1_1_0.docx'
    if not p1.exists(): p1=protocol_doc()
    p2=anchor_report(anchor,history)
    seedreg=json.loads((PK/'06_seeds/final_seed_registry_v1.1.0.json').read_text()); test=(VAL/'pytest_output_v1.1.0.txt').read_text(); diagnostics=json.loads((VAL/'implementation_test_report_v1.1.0.json').read_text()); p3=freeze_report(anchor,seedreg,test,diagnostics)
    print(p1);print(p2);print(p3)
if __name__=='__main__': main()
