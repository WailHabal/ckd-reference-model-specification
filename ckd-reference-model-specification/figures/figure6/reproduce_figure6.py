from pathlib import Path
import argparse
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt


def read_embedded_source(path, sheet):
    raw = pd.read_excel(path, sheet_name=sheet, header=None)
    # locate row containing the true header ('generator' or 'encoding')
    keys = {'generator','encoding'}
    idx = next(i for i,row in raw.iterrows() if any(str(v).strip() in keys for v in row.values))
    header=[str(v).strip() for v in raw.iloc[idx].tolist()]
    df=raw.iloc[idx+1:].copy(); df.columns=header
    df=df.dropna(how='all')
    return df

p=argparse.ArgumentParser()
p.add_argument('--data-dir', required=True)
p.add_argument('--out', default='Figure6_600dpi.png')
a=p.parse_args()
d=Path(a.data_dir)
ir=d/'CKD_Supplementary_Data_2_Injection_Recovery.xlsx'
npf=d/'CKD_Supplementary_Data_3_Noise_Perturbation.xlsx'
g=read_embedded_source(ir,'Source_Gate_statistics')
n=read_embedded_source(npf,'Source_Key_results')
for c in ['beta','count','replicates','probability','exact_95_low','exact_95_high']:
    if c in g: g[c]=pd.to_numeric(g[c],errors='coerce')
for c in n.columns[1:]: n[c]=pd.to_numeric(n[c],errors='ignore')

blue='#8E1B2E'  # manuscript users may replace with final semantic palette
orange='#B85068'
# Use current matplotlib default cycle if exact published RGBs are not supplied in repository.
blue=None; orange=None

fig=plt.figure(figsize=(7.1,10.0))
gs=fig.add_gridspec(2,2,height_ratios=[1,1.2],hspace=.65,wspace=.85)
axA=fig.add_subplot(gs[0,0]); axB=fig.add_subplot(gs[0,1]); axC=fig.add_subplot(gs[1,:])
for ax in (axA,axB,axC):
    ax.spines['top'].set_visible(False); ax.spines['right'].set_visible(False)

order=['spline5','spline8','xgb']; labs={'spline5':'5-knot spline','spline8':'8-knot spline','xgb':'Baseline XGBoost'}
y=np.arange(3)[::-1]; off=.12
for comp,fmt,dy,label in [('R45-L','o',off,'R45 vs L'),('R45-S','s',-off,'R45 vs S')]:
    vals=[]
    for gen in order:
        r=g[(g.generator==gen)&(g.beta==0)&(g.comparison==comp)&(g.statistic=='gate')].iloc[0]
        vals.append(r)
    pp=np.array([float(r.probability) for r in vals]); lo=np.array([float(r.exact_95_low) for r in vals]); hi=np.array([float(r.exact_95_high) for r in vals])
    axA.errorbar(pp,y+dy,xerr=np.vstack([pp-lo,hi-pp]),fmt=fmt,capsize=3,label=label)
axA.set_yticks(y,[labs[x] for x in order]); axA.set_xlim(-.005,.125); axA.set_xlabel('Proportion meeting criterion'); axA.legend(frameon=False,loc='upper center',bbox_to_anchor=(.5,-.14),ncol=2); axA.text(-.18,1.05,'A',transform=axA.transAxes,fontweight='bold',fontsize=16)

orderB=[('spline5',.4),('spline5',.8),('spline8',.4),('spline8',.8),('xgb',.4),('xgb',.8)]
y=np.arange(6)[::-1]
for comp,fmt,dy,label in [('R45_W-R45','o',off,'Added marker: R45+W vs R45'),('R45_W-S','s',-off,'Reference comparison: R45+W vs S')]:
    vals=[]
    for gen,b in orderB:
        vals.append(g[(g.generator==gen)&(g.beta==b)&(g.comparison==comp)&(g.statistic=='gate')].iloc[0])
    pp=np.array([float(r.probability) for r in vals]); lo=np.array([float(r.exact_95_low) for r in vals]); hi=np.array([float(r.exact_95_high) for r in vals])
    axB.errorbar(pp,y+dy,xerr=np.vstack([pp-lo,hi-pp]),fmt=fmt,capsize=3,label=label)
axB.set_yticks(y,[f"{labs[g]}, β={b:.1f}" for g,b in orderB]); axB.set_xlim(-.02,1.03); axB.set_xlabel('Proportion meeting criterion'); axB.legend(frameon=False,loc='upper center',bbox_to_anchor=(.5,-.18)); axB.text(-.18,1.05,'B',transform=axB.transAxes,fontweight='bold',fontsize=16)

nn=n[(n.encoding=='log_only')&(n.threshold=='primary')&(pd.to_numeric(n.injected_sd)>0)].copy(); nn['injected_sd']=pd.to_numeric(nn.injected_sd); nn=nn.sort_values('injected_sd')
x=nn.injected_sd.to_numpy(float)
for prefix,fmt,label in [('shared','o-','Shared-error construction'),('separated','s--','Separation construction')]:
    val=pd.to_numeric(nn[f'{prefix}_spline_advantage']).to_numpy(float); lo=pd.to_numeric(nn[f'{prefix}_advantage_lower']).to_numpy(float); hi=pd.to_numeric(nn[f'{prefix}_advantage_upper']).to_numpy(float)
    axC.errorbar(x,val,yerr=np.vstack([val-lo,hi-val]),fmt=fmt,capsize=3,label=label)
axC.axhline(0,ls=':',lw=1); axC.axvline(.103,ls=':',lw=1); axC.set_xlim(.067,.133); axC.set_xlabel('Injected noise standard deviation on log-eGFR scale'); axC.set_ylabel('Spline minus linear AUROC'); axC.legend(frameon=False,loc='upper center',bbox_to_anchor=(.5,-.08),ncol=2); axC.text(-.08,1.05,'C',transform=axC.transAxes,fontweight='bold',fontsize=16)
r=nn[np.isclose(nn.injected_sd,.103)].iloc[0]; axC.text(.103,axC.get_ylim()[1]*.95,'0.103',ha='center',va='top'); axC.text(.104,float(r.shared_spline_advantage)+.005,f'{float(r.shared_spline_advantage):.4f}'); axC.text(.104,float(r.separated_spline_advantage)-.003,f'{float(r.separated_spline_advantage):.4f}',va='top')
plt.savefig(a.out,dpi=600,bbox_inches='tight',facecolor='white')
print(a.out)
