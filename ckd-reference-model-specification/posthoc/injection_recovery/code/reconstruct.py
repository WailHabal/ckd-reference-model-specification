#!/usr/bin/env python3
"""Reconstruct cohort from supplied raw streams; exports no direct identifiers."""
from pathlib import Path
import numpy as np,pandas as pd,json,hashlib,zipfile
ROOT=Path(__file__).resolve().parents[1]
def dump(x,p): p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
labs=pd.read_pickle(ROOT/'private/labs.pkl');demo=pd.read_pickle(ROOT/'private/demo.pkl')
flow=[]
def log(stage,d):
 r={'stage':stage,'records':int(len(d)),'patients':int(d.pid.nunique())};flow.append(r);print(r,flush=True)
e=labs.loc[labs.analyte.eq('肾小球滤过率'),['pid','time','numeric']].copy();e['original_row']=e.index
log('All source eGFR',e)
e=e.loc[e.time.notna() & e.numeric.gt(5) & e.numeric.lt(250)].copy();log('Valid time and eGFR 5<x<250',e)
hist=e[['pid','time']].copy()
e=e.merge(demo,on='pid',how='left',validate='many_to_one')
e['age']=(e.time-e.dob).dt.total_seconds()/(365.25*24*3600)
e=e.loc[e.age.ge(18)&e.age.le(100)].sort_values(['pid','time','original_row']).reset_index(drop=True)
log('Age 18-100',e)
# Confirmation is the first strictly later valid renal value (age eligibility applies to index).
v=labs.loc[labs.analyte.eq('肾小球滤过率')&labs.time.notna()&labs.numeric.gt(5)&labs.numeric.lt(250),['pid','time','numeric']].sort_values(['pid','time'],kind='mergesort')
cf_t=np.full(len(e),np.datetime64('NaT','ns'),dtype='datetime64[ns]');cf_v=np.full(len(e),np.nan)
vg={p:d for p,d in v.groupby('pid',sort=False)}
for p,idx in e.groupby('pid',sort=False).groups.items():
 a=vg[p];t=a.time.to_numpy();val=a.numeric.to_numpy();ii=np.asarray(idx);j=np.searchsorted(t,e.loc[ii,'time'].to_numpy(),side='right');ok=j<len(t)
 cf_t[ii[ok]]=t[j[ok]];cf_v[ii[ok]]=val[j[ok]]
e['confirm_time']=cf_t;e['confirm_egfr']=cf_v
e=e.loc[e.confirm_time.notna()].copy();log('Strictly later valid eGFR',e)
e['lag_hours']=(e.confirm_time-e.time).dt.total_seconds()/3600
e=e.loc[e.lag_hours.le(168)].copy();log('Within 168 hours',e)
cr=labs.loc[labs.analyte.eq('肌酐')&labs.time.notna()&labs.numeric.gt(0),['pid','time']]
hist=pd.concat([hist,cr]).drop_duplicates().sort_values(['pid','time'])
hg={p:d.time.to_numpy() for p,d in hist.groupby('pid',sort=False)}
no_prior=[]
for row in e.itertuples():
 t=hg[row.pid];i=np.searchsorted(t,np.datetime64(row.time),side='left')
 no_prior.append(i==0 or np.datetime64(row.time)-t[i-1]>np.timedelta64(90,'D'))
e=e.loc[no_prior].copy().sort_values(['pid','time','original_row']).reset_index(drop=True)
log('No renal history in preceding 90 days',e)
e['event']=(np.abs(np.log(e.confirm_egfr/e.numeric))>1.96*np.sqrt(2)*.103).astype(int)
e['event_rcv']=(np.abs(np.log(e.confirm_egfr/e.numeric))>np.log(1.165)).astype(int)
e['female']=e.sex.eq('女').astype(int)
e['group']=pd.factorize(e.pid,sort=True)[0]
checks={'episodes':len(e),'patients':e.pid.nunique(),'events':int(e.event.sum()),'events_rcv':int(e.event_rcv.sum()),'female_episodes':int(e.female.sum()),'age_quartiles':e.age.quantile([.25,.5,.75]).tolist(),'index_egfr_quartiles':e.numeric.quantile([.25,.5,.75]).tolist(),'lag_days_quartiles':(e.lag_hours/24).quantile([.25,.5,.75]).tolist(),'group_sizes':{str(int(k)):int(v) for k,v in e.groupby('group').size().value_counts().items()},'source_labs':len(labs)}
print(json.dumps(checks,indent=2),flush=True)
assert (len(e),e.pid.nunique(),e.event.sum(),e.event_rcv.sum(),e.female.sum())==(3472,3461,386,1019,1209)
assert checks['group_sizes']=={'1':3450,'2':11}
bands=pd.cut(e.numeric,[5,30,45,60,75,90,120,250],right=False)
b=e.groupby(bands,observed=True).event.agg(['size','sum','mean']);b.index=b.index.astype(str)
print(b.to_string());b.to_csv(ROOT/'results/reconstructed_band_counts.csv')
e.to_pickle(ROOT/'private/cohort.pkl')
dump(checks,ROOT/'results/cohort_checks.json');pd.DataFrame(flow).to_csv(ROOT/'results/cohort_flow.csv',index=False)
# Test-time-safe availability audit, independent of outcome. Does not certify original panel identity.
ll=labs.loc[labs.numeric.notna()&labs.time.notna() & ~labs.analyte.isin(['肾小球滤过率','胱抑素C'])].copy()
ll=ll.loc[np.isfinite(ll.numeric)]
# Ambiguous same-timestamp values use last stream-row, recorded explicitly for the new experiment.
ll['order']=ll.index
ll=ll.sort_values(['time','order'],kind='mergesort').drop_duplicates(['pid','time','analyte'],keep='last')
left=e[['pid','time']].reset_index().sort_values('time'); matrices={};av=[]
for an,d in ll.groupby('analyte',observed=True,sort=True):
 if d.pid.nunique()<100:continue
 j=pd.merge_asof(left,d[['pid','time','numeric','unit']].sort_values('time'),on='time',by='pid',direction='backward',tolerance=pd.Timedelta(hours=24)).sort_values('index')
 matrices[str(an)]=j.numeric.to_numpy()
 units=d['unit'].value_counts().loc[lambda s:s>0]
 av.append({'analyte':str(an),'available':int(j.numeric.notna().sum()),'fraction':float(j.numeric.notna().mean()),'units':' / '.join(str(x) for x in units.index),'unit_counts':' / '.join(str(x) for x in units.values)})
av=pd.DataFrame(av).sort_values(['available','analyte'],ascending=[False,True])
av.to_csv(ROOT/'results/analyte_availability_audit.csv',index=False)
pd.DataFrame(matrices).to_pickle(ROOT/'private/panel_all_24h.pkl')
print('Channels >=30% available:',len(av.loc[av.fraction.ge(.30)]))
print(av.head(60)[['analyte','available','fraction','units']].to_string(index=False))
