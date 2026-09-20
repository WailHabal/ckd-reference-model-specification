from pathlib import Path
import pandas as pd,numpy as np
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
g=pd.read_csv(ROOT/'results/spline_advantage_summary.csv')
p=pd.read_csv(ROOT/'results/performance_summary.csv')
c=pd.read_csv(ROOT/'results/band_curve_summary.csv')
e=pd.read_csv(ROOT/'results/decoupling_effect_summary.csv')

def errs(d):return np.maximum(0,np.array([d.estimate-d.ci_lower,d.ci_upper-d.estimate]))
# Each chart is a separate figure; colors follow matplotlib defaults.
fig,ax=plt.subplots(figsize=(8.8,5.2))
for br,label,marker in [('shared','Shared-error construction','o'),('separated','Separation construction','s')]:
 d=g[(g.encoding=='log_only')&(g.threshold=='primary')&(g.metric=='auroc')&(g.branch==br)&(g.injected_sd>0)].sort_values('injected_sd')
 ax.errorbar(d.injected_sd,d.estimate,yerr=errs(d),fmt=marker+'-',capsize=3,label=label)
ax.axhline(0,linestyle='--',linewidth=1)
ax.set(xlabel='Injected noise standard deviation on the log-eGFR scale',ylabel='Spline minus linear AUROC',title='Spline advantage decreased but did not disappear')
ax.set_xticks([.07,.08,.09,.103,.11,.12,.13]);ax.legend(frameon=False)
fig.text(.5,.015,'Baseline-only log-eGFR models; primary threshold. Bars: approximate 95% refit patient-bootstrap intervals.\nNoise levels are assumptions, not estimated assay-error standard deviations.',ha='center',fontsize=8)
fig.tight_layout(rect=(0,.075,1,1));fig.savefig(ROOT/'figures/01_spline_advantage_noise_sensitivity.png',dpi=240,bbox_inches='tight');plt.close(fig)

fig,ax=plt.subplots(figsize=(8.8,5.2));bands=['<30','30-<45','45-<60','60-<75','75-<90','90-<120','>=120']
for br,label,marker in [('shared','Shared-error construction','o'),('separated','Separation construction','s')]:
 d=c[(c.injected_sd==.103)&(c.threshold=='primary')&(c.branch==br)].set_index('band').loc[bands].reset_index()
 ax.errorbar(np.arange(7),100*d.estimate,yerr=100*errs(d),fmt=marker+'-',capsize=3,label=label)
ax.set_xticks(np.arange(7),bands)
ax.set(xlabel='Perturbed baseline eGFR band (mL/min/1.73 m²)',ylabel='Diagnostic event frequency (%)',title='The two constructions retain different baseline–event curves')
ax.legend(frameon=False);fig.text(.5,.015,'Injected log-scale SD 0.103. Mean overall event frequency is exactly matched across branches.\nThese are perturbed diagnostic outcomes, not counts of newly diagnosed clinical events.',ha='center',fontsize=8)
fig.tight_layout(rect=(0,.075,1,1));fig.savefig(ROOT/'figures/02_event_curves_at_0p103.png',dpi=240,bbox_inches='tight');plt.close(fig)

fig,ax=plt.subplots(figsize=(8.8,5.2))
for out,label,marker in [('primary','Primary change threshold','o'),('reference_change','Reference-change threshold','s')]:
 d=e[(e.encoding=='log_only')&(e.threshold==out)&(e.metric=='auroc')&(e.injected_sd>0)].sort_values('injected_sd')
 ax.errorbar(d.injected_sd,d.estimate,yerr=errs(d),fmt=marker+'-',capsize=3,label=label)
ax.axhline(0,linestyle='--',linewidth=1)
ax.set(xlabel='Injected noise standard deviation on the log-eGFR scale',ylabel='Shared minus separated spline AUROC advantage',title='Outcome-definition sensitivity in the decoupling contrast')
ax.set_xticks([.07,.08,.09,.103,.11,.12,.13]);ax.legend(frameon=False)
fig.text(.5,.015,'Positive values indicate a smaller spline advantage in the separation construction.\nBars: approximate 95% refit patient-bootstrap intervals; conditional on the stated perturbation design.',ha='center',fontsize=8)
fig.tight_layout(rect=(0,.075,1,1));fig.savefig(ROOT/'figures/03_two_thresholds.png',dpi=240,bbox_inches='tight');plt.close(fig)
print('Saved three figures from the completed empirical paired noise-decoupling experiment.')
