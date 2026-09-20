from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
R=Path(__file__).resolve().parents[1]
gates=pd.read_csv(R/'results/gate_summary.csv');contrasts=pd.read_csv(R/'results/contrast_summary.csv')
labels={'spline5':'Five-knot spline','spline8':'Eight-knot spline','xgb':'XGBoost'}
generators=list(labels)
fig,ax=plt.subplots(figsize=(8.3,4.8))
x=np.arange(3)
for stat,offset,marker,label in [('pass_L',-.08,'o','R45 candidate versus linear reference'),('pass_S',.08,'s','R45 candidate versus spline reference')]:
    rows=[gates[(gates.generator==g)&(gates.beta==0)&(gates.comparison=='R45')&(gates.statistic==stat)].iloc[0] for g in generators]
    p=np.array([d.probability for d in rows]);lo=np.array([d.exact_95_low for d in rows]);hi=np.array([d.exact_95_high for d in rows])
    ax.errorbar(x+offset,100*p,yerr=100*np.array([p-lo,hi-p]),fmt=marker,capsize=4,linestyle='none',label=label)
ax.set_xticks(x,[labels[g] for g in generators]);ax.set_xlabel('Baseline outcome-generating model')
ax.set_ylabel('Studies meeting the criterion (%)')
null_bounds=gates[(gates.beta==0)&(gates.comparison=='R45')&gates.statistic.isin(['pass_L','pass_S'])].exact_95_high.max()
ax.set_ylim(-0.6,max(15,5*np.ceil((100*null_bounds+2)/5)))
ax.set_title('No added outcome information: gate passage depends on the generator')
ax.legend(frameon=False,fontsize=9,loc='upper left')
fig.text(.5,.015,'200 synthetic outcomes per generator; bars: exact 95% binomial intervals.\nReconstructed clinical predictors and R45 panel; not the original F model.',ha='center',fontsize=8)
fig.tight_layout(rect=(0,.09,1,1));fig.savefig(R/'figures/01_null_gate_probabilities.png',dpi=240);fig.savefig(R/'figures/01_null_gate_probabilities.svg');plt.close(fig)
fig,ax=plt.subplots(figsize=(8.3,4.8))
for g,marker in zip(generators,['o','s','^']):
    d=contrasts[(contrasts.generator==g)&(contrasts.comparison=='R45_W-R45')].sort_values('beta')
    ax.errorbar(d.beta,d.auroc_delta_mean,yerr=1.96*d.auroc_delta_mcse,marker=marker,capsize=3,label=labels[g])
ax.axhline(0,linestyle='--',linewidth=1)
ax.set_xlabel('Injected marker log-odds coefficient, β');ax.set_ylabel('Mean AUROC increment from injected marker')
ax.set_xticks([0,.4,.8]);ax.set_title('Signal recovery within the same reconstructed-panel learner')
ax.legend(title='Baseline generator',frameon=False,fontsize=9)
fig.text(.5,.015,'R45 + injected marker versus R45. Bars: ±1.96 Monte Carlo SE of the mean.\n200 repetitions at β = 0; 100 at each positive strength. These are not clinical confidence intervals.',ha='center',fontsize=8)
fig.tight_layout(rect=(0,.09,1,1));fig.savefig(R/'figures/02_injected_signal_recovery.png',dpi=240);fig.savefig(R/'figures/02_injected_signal_recovery.svg');plt.close(fig)
print('Saved two figures from the completed post hoc semi-synthetic rerun.')
