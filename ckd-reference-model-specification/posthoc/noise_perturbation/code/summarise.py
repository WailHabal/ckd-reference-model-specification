#!/usr/bin/env python3
from pathlib import Path
import pandas as pd,numpy as np,json,hashlib
from scipy.special import ndtr
ROOT=Path(__file__).resolve().parents[1]

def summarize_values(d,keys,value,filename):
    # Unit of Monte Carlo replication is an independent antithetic PAIR, not its two signs.
    means=d.groupby(['bootstrap']+keys,dropna=False)[value].agg(['mean','std','count']).reset_index()
    means['inner_mc_variance']=(means['std']**2/means['count']).fillna(0)
    means.to_csv(ROOT/'results'/f'bootstrap_{filename}',index=False)
    rows=[]
    for key,p in means.groupby(keys,dropna=False):
        key=(key,) if not isinstance(key,tuple) else key
        a=p[p.bootstrap==0];b=p[p.bootstrap>0]
        if len(a)!=1 or len(b)!=200:raise ValueError(f'Unexpected replication {key}: {len(a)},{len(b)}')
        a=a.iloc[0];v=float(b['mean'].var(ddof=1));vm=float(b.inner_mc_variance.mean())
        r=dict(zip(keys,key));r.update(estimate=float(a['mean']),perturbation_mcse=float(np.sqrt(a.inner_mc_variance)),antithetic_pairs=int(a['count']),bootstrap_resamples=len(b),bootstrap_mean=float(b['mean'].mean()),bootstrap_se=float(np.sqrt(v)),ci_lower=float(b['mean'].quantile(.025)),ci_upper=float(b['mean'].quantile(.975)),mean_inner_mc_variance=vm,estimated_inner_mc_variance_fraction=vm/v if v>0 else np.nan)
        rows.append(r)
    out=pd.DataFrame(rows);out.to_csv(ROOT/'results'/filename,index=False);return out

def main():
    rec=json.loads((ROOT/'logs/production_complete.json').read_text())
    assert rec['tasks']==210 and rec['status']=='COMPLETE'
    chunks=ROOT/'results/chunks'
    def gather(kind):
        fs=sorted(chunks.glob(f'point_*_{kind}.csv'))+sorted(chunks.glob(f'boot_*_{kind}.csv'))
        assert len(fs)==210
        d=pd.concat([pd.read_csv(p) for p in fs],ignore_index=True)
        d.to_csv(ROOT/'results'/f'all_pair_{kind}.csv',index=False)
        return d
    p=gather('performance');d=gather('diagnostics');c=gather('curves')
    keys=['injected_sd','encoding','model','branch','threshold']
    pm=p.melt(id_vars=['bootstrap','pair']+keys,value_vars=['auroc','brier','logloss','event_rate'],var_name='metric',value_name='value')
    ps=summarize_values(pm,keys+['metric'],'value','performance_summary.csv')
    idx=['bootstrap','pair','injected_sd','encoding','branch','threshold']
    rows=[]
    for metric in ['auroc','brier','logloss']:
        wide=p.pivot(index=idx,columns='model',values=metric)
        # Oriented advantage: positive always means spline performs better.
        gain=wide['spline']-wide['linear'] if metric=='auroc' else wide['linear']-wide['spline']
        q=gain.rename('value').reset_index();q['metric']=metric;rows.append(q)
    gains=pd.concat(rows,ignore_index=True)
    gains.to_csv(ROOT/'results/paired_spline_advantages.csv',index=False)
    gs=summarize_values(gains,['injected_sd','encoding','branch','threshold','metric'],'value','spline_advantage_summary.csv')
    wide=gains.pivot(index=['bootstrap','pair','injected_sd','encoding','threshold','metric'],columns='branch',values='value')
    eff=(wide.shared-wide.separated).rename('value').reset_index()
    eff.to_csv(ROOT/'results/paired_shared_minus_separated_effects.csv',index=False)
    es=summarize_values(eff,['injected_sd','encoding','threshold','metric'],'value','decoupling_effect_summary.csv')
    cols=[x for x in d if x not in ['bootstrap','pair','injected_sd']]
    dm=d.melt(id_vars=['bootstrap','pair','injected_sd'],value_vars=cols,var_name='diagnostic',value_name='value')
    ds=summarize_values(dm,['injected_sd','diagnostic'],'value','diagnostic_summary.csv')
    # Curves are ratios of pooled expected event counts to expected band counts.
    cb=c.groupby(['bootstrap','injected_sd','band']).sum(numeric_only=True).reset_index()
    curve_rows=[]
    for (sd,band),q in cb.groupby(['injected_sd','band']):
        a=q[q.bootstrap==0].iloc[0];b=q[q.bootstrap>0]
        for branch in ['shared','separated']:
            for threshold in ['primary','reference_change']:
                col=f'{branch}_{threshold}_events';r=a[col]/a.denominator
                vv=b[col]/b.denominator
                cp=c[(c.bootstrap==0)&(c.injected_sd==sd)&(c.band==band)]
                mc=0. if len(cp)<2 else float(((cp[col]-r*cp.denominator)/cp.denominator.mean()).std(ddof=1)/np.sqrt(len(cp)))
                curve_rows.append({'injected_sd':sd,'band':band,'branch':branch,'threshold':threshold,'estimate':r,'perturbation_mcse':mc,'ci_lower':float(vv.quantile(.025)),'ci_upper':float(vv.quantile(.975)),'mean_band_size':a.denominator/(100 if sd>0 else 1),'mean_log_predictor':a.sum_log_predictor/a.denominator})
    cs=pd.DataFrame(curve_rows);cs.to_csv(ROOT/'results/band_curve_summary.csv',index=False)
    # Analytical expectations conditional on observed pairs, no latent error model required.
    arr=np.load(ROOT/'private/clinical_arrays.npz');x=arr['x'];D=arr['z']-x;n=len(x)
    cov=float(np.mean((x-x.mean())*(D-D.mean())))
    spec=json.loads((ROOT/'RUN_SPECIFICATION.json').read_text())
    analytic=[]
    for sd in [0]+spec['noise_sds']:
        for name,tau in spec['thresholds'].items():
            rates=(np.abs(D)>tau).astype(float) if sd==0 else ndtr((D-tau)/sd)+ndtr((-D-tau)/sd)
            analytic.append({'injected_sd':sd,'threshold':name,'expected_event_rate_each_branch':float(rates.mean()),'expected_shared_covariance':cov-sd**2*(1-1/n),'expected_separated_covariance':cov+sd**2*(1-1/n)})
    pd.DataFrame(analytic).to_csv(ROOT/'results/analytic_perturbation_expectations.csv',index=False)
    # Compact principal table without claiming noise SDs are measurement error estimates.
    kr=[]
    for enc,sds in [('log_only',[0,.07,.08,.09,.103,.11,.12,.13]),('raw_age_sex',[0,.07,.103,.13])]:
        for sd in sds:
            for outcome in ['primary','reference_change']:
                row={'encoding':enc,'injected_sd':sd,'threshold':outcome}
                for br in ['shared','separated']:
                    for mo in ['linear','spline']:
                        v=ps[(ps.encoding==enc)&(ps.injected_sd==sd)&(ps.threshold==outcome)&(ps.branch==br)&(ps.model==mo)&(ps.metric=='auroc')].iloc[0]
                        row[f'{br}_{mo}_auroc']=v.estimate
                    v=gs[(gs.encoding==enc)&(gs.injected_sd==sd)&(gs.threshold==outcome)&(gs.branch==br)&(gs.metric=='auroc')].iloc[0]
                    row[f'{br}_spline_advantage']=v.estimate;row[f'{br}_advantage_lower']=v.ci_lower;row[f'{br}_advantage_upper']=v.ci_upper
                e=es[(es.encoding==enc)&(es.injected_sd==sd)&(es.threshold==outcome)&(es.metric=='auroc')].iloc[0]
                row.update(reduction=e.estimate,reduction_lower=e.ci_lower,reduction_upper=e.ci_upper,reduction_perturbation_mcse=e.perturbation_mcse,bootstrap_inner_noise_fraction=e.estimated_inner_mc_variance_fraction)
                v=ps[(ps.encoding==enc)&(ps.injected_sd==sd)&(ps.threshold==outcome)&(ps.branch=='shared')&(ps.model=='linear')&(ps.metric=='event_rate')].iloc[0]
                row['event_rate_both_branches']=v.estimate
                kr.append(row)
    k=pd.DataFrame(kr);k.to_csv(ROOT/'results/key_empirical_results.csv',index=False)
    print(k[(k.injected_sd.isin([0,.07,.103,.13]))&(k.threshold=='primary')].to_string(index=False))
    print('\nSIGNED COVARIANCE AT .103')
    print(ds[(ds.injected_sd==.103)&(ds.diagnostic.str.contains('covariance'))].to_string(index=False))
    print('Maximum inner MC variance fractions (AUROC decoupling contrasts):')
    print(es[es.metric=='auroc'].sort_values('estimated_inner_mc_variance_fraction',ascending=False).head(5).to_string(index=False))
    (ROOT/'logs/summary_complete.json').write_text(json.dumps({'status':'COMPLETE','performance_pair_rows':len(p),'diagnostic_pair_rows':len(d),'curve_pair_rows':len(c),'key_rows':len(k)},indent=2))
if __name__=='__main__':main()
