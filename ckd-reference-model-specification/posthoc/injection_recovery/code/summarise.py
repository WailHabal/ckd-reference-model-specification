#!/usr/bin/env python3
"""Aggregate every completed prespecified post-hoc cell; no selection by outcome."""
from pathlib import Path
import json,sys,hashlib,math
import numpy as np,pandas as pd
from scipy.stats import beta as beta_dist
ROOT=Path(__file__).resolve().parents[1]
F=sorted((ROOT/'results/replicates').glob('*.json'))
if len(F)!=1200:raise SystemExit(f'Incomplete production: {len(F)}/1200 files. No final summaries published.')
rec=[json.loads(f.read_text()) for f in F]
meta=[];perf=[];con=[];ga=[];checks=[]
for r in rec:
    m={k:r[k] for k in ['generator','beta','replicate','events','n','patients','fits','runtime_seconds','seed','expected_prevalence_draw','generator_probability_auroc']}
    meta.append(m)
    for a in r['performance']:perf.append({**m,**a})
    c={d['comparison']:d for d in r['contrasts']}
    for a in r['contrasts']:
        con.append({**m,**a})
        assert a['valid_bootstrap']==2000
        assert a['gate']==int(a['auroc_delta']>=.02 and a['auroc_ci_low']>0)
        assert a['auroc_ci_low']<=a['auroc_ci_high']
    for met in ['auroc','brier','logloss']:
        v=sum(c[n][met+'_delta'] for n in ['S-L','B-S','R45-B'])
        checks.append(abs(v-c['R45-L'][met+'_delta']))
    for lab in ['R45_gate','R45_W_gate']:
        row=r[lab];assert row['both']+row['L_only']+row['S_only']+row['neither']==1
        ga.append({**m,'candidate':lab.removesuffix('_gate'),**row})
meta=pd.DataFrame(meta);perf=pd.DataFrame(perf);con=pd.DataFrame(con);ga=pd.DataFrame(ga)
for (g,b),d in meta.groupby(['generator','beta']): assert len(d)==(200 if b==0 else 100)
assert not meta[['generator','beta','replicate']].duplicated().any()
for name,d in [('replicate_metadata',meta),('replicate_performance',perf),('replicate_contrasts',con),('replicate_joint_gates',ga)]:d.to_csv(ROOT/'results'/f'{name}.csv',index=False)

def summ(d,cols):
    out={'replicates':len(d)}
    for c in cols:
        mean=float(d[c].mean());sd=float(d[c].std(ddof=1));se=sd/math.sqrt(len(d))
        out[c+'_mean']=mean;out[c+'_sd']=sd;out[c+'_mcse']=se;out[c+'_mc_lower']=mean-1.96*se;out[c+'_mc_upper']=mean+1.96*se
    return out

def prop(k,n):
    p=k/n
    lo=0. if k==0 else float(beta_dist.ppf(.025,k,n-k+1))
    hi=1. if k==n else float(beta_dist.ppf(.975,k+1,n-k))
    return {'count':k,'replicates':n,'probability':p,'exact_95_low':lo,'exact_95_high':hi,'plugin_mcse':math.sqrt(p*(1-p)/n)}
ps=[];cs=[];gs=[]
for (g,b,a),d in perf.groupby(['generator','beta','arm']):ps.append({'generator':g,'beta':b,'arm':a,**summ(d,['auroc','average_precision','brier','logloss'])})
for (g,b,c),d in con.groupby(['generator','beta','comparison']):
    row={'generator':g,'beta':b,'comparison':c,**summ(d,['auroc_delta','brier_delta','logloss_delta'])}
    cs.append(row)
    for stat in ['gate','positive_lower']:
        gs.append({'generator':g,'beta':b,'comparison':c,'statistic':stat,**prop(int(d[stat].sum()),len(d))})
for (g,b,c),d in ga.groupby(['generator','beta','candidate']):
    for stat in ['pass_L','pass_S','L_only','both','S_only','neither']:
        gs.append({'generator':g,'beta':b,'comparison':c,'statistic':stat,**prop(int(d[stat].sum()),len(d))})
ps=pd.DataFrame(ps);cs=pd.DataFrame(cs);gs=pd.DataFrame(gs)
for name,d in [('arm_summary',ps),('contrast_summary',cs),('gate_summary',gs)]:d.to_csv(ROOT/'results'/f'{name}.csv',index=False)
null=gs[(gs.beta==0)&(gs.comparison=='R45')&gs.statistic.isin(['pass_L','pass_S','L_only'])]
null.to_csv(ROOT/'results/null_gate_summary.csv',index=False)
cs[(cs.beta==0)&cs.comparison.isin(['S-L','B-S','R45-B','R45-L','R45-S'])].to_csv(ROOT/'results/null_contrasts.csv',index=False)
cs[cs.comparison.isin(['R45_W-R45','B_W-B','S_W-S'])].to_csv(ROOT/'results/signal_recovery.csv',index=False)
summary={'production_datasets':len(meta),'analysis_model_fits':int(meta.fits.sum()),'nuisance_generator_fits':3,'completed_cells':int(meta.groupby(['generator','beta']).ngroups),'bootstrap_per_dataset':2000,'total_patient_cluster_bootstrap_draws':len(meta)*2000,'max_ordered_identity_error':float(max(checks)),'all_expected_cells_and_replicates':True,'failures':int((ROOT/'logs/failure.json').exists()),'panel_identity':'RECONSTRUCTED R45, NOT VERIFIED TERMINAL PANEL','result_files':'all production records retained','aggregate_cohort_identity':'3472 episodes / 3461 patients / 386 observed primary events','private_patient_level_intermediates_excluded_from_export':True}
(ROOT/'results/execution_validation.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2));print(null.to_string(index=False))
