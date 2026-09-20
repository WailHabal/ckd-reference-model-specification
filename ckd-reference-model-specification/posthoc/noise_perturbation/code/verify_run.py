from pathlib import Path
import numpy as np,pandas as pd,json,hashlib
from sklearn.metrics import roc_auc_score,brier_score_loss,log_loss
from sklearn.linear_model import LogisticRegression
from pndt_core import *
ROOT=Path(__file__).resolve().parents[1]
def hashfile(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
checks={}
spec=json.loads((ROOT/'RUN_SPECIFICATION.json').read_text());co=json.loads((ROOT/'results/cohort_checks.json').read_text())
checks['cohort_matches_published_checks']=all(co[k]==v for k,v in spec['expected_cohort'].items())
archive=Path(os.environ.get('PNDT_ARCHIVE','/mnt/data/QUANZHOU_Complete_dataset(1).zip'))
checks['source_archive_unchanged']=spec['source_archive_sha256']==hashfile(archive)
checks['specification_unchanged']=hashfile(ROOT/'RUN_SPECIFICATION.json')==(ROOT/'RUN_SPECIFICATION.sha256').read_text().split()[0]
receipt=json.loads((ROOT/'logs/production_complete.json').read_text());checks['all_210_production_tasks_completed']=receipt['tasks']==210
checks['model_fit_count_matches_design']=receipt['model_fits']==1696080
checks['covariance_identities_verified']=receipt['max_covariance_identity_error']<1e-12
checks['every_newton_solution_met_tolerance']=receipt['max_final_mean_gradient']<1e-10
checks['no_patient_crosses_folds']=json.loads((ROOT/'logs/fold_audit.json').read_text())['patient_overlap_between_folds']==0
p=pd.read_csv(ROOT/'results/all_pair_performance.csv');d=pd.read_csv(ROOT/'results/all_pair_diagnostics.csv')
checks['all_performance_metrics_finite']=np.isfinite(p[['auroc','brier','logloss','event_rate']]).all().all()
checks['auroc_in_unit_interval']=p.auroc.between(0,1).all()
idx=['bootstrap','pair','injected_sd','encoding','model','threshold']
w=p.pivot(index=idx,columns='branch',values=['event_rate','auroc','brier','logloss'])
checks['matched_event_prevalence_after_antithetic_averaging']=np.max(abs(w['event_rate']['shared']-w['event_rate']['separated']))<1e-13
z=p[p.injected_sd==0].pivot(index=idx,columns='branch',values=['auroc','brier','logloss'])
checks['zero_noise_branches_identical']=np.max(abs(z.xs('shared',axis=1,level=1).to_numpy()-z.xs('separated',axis=1,level=1).to_numpy()))<1e-12
observed=p[(p.bootstrap==0)&(p.injected_sd==0)].groupby('threshold').event_rate.first().to_dict()
checks['unperturbed_event_counts_match']=all(abs(observed[k]-v)<1e-14 for k,v in {'primary':386/3472,'reference_change':1019/3472}.items())
# Independent sklearn validation on saved clinical out-of-fold predictions.
a=np.load(ROOT/'private/clinical_arrays.npz');xx=a['x'];D=a['z']-xx;f=a['folds'];G=int(a['groups'].max()+1)
maxpdiff=0.;maxmdiff=0.;nfit=0
for file in sorted((ROOT/'private/prediction_checks').glob('*_draw0.npz')):
 if file.name.startswith('pilot') or file.name.startswith('replay'):continue
 save=np.load(file);Y=save['Y'];P=save['P'];ww=save['weights'];x=save['x'];active=ww>0
 for im,kind in enumerate(['linear','spline']):
  ms=all_scores(Y,P[im],ww)
  for j in range(4):
   other=[roc_auc_score(Y[active,j],P[im,active,j],sample_weight=ww[active]),brier_score_loss(Y[active,j],P[im,active,j],sample_weight=ww[active]),log_loss(Y[active,j],P[im,active,j],sample_weight=ww[active],labels=[0,1])]
   maxmdiff=max(maxmdiff,float(np.max(abs(ms[j]-other))))
  tr,te,A,B=design_blocks(x,ww,f,kind)[0]
  for j in range(4):
   mod=LogisticRegression(C=1,solver='lbfgs',tol=1e-11,max_iter=10000).fit(A[:,1:],Y[tr,j],sample_weight=ww[tr]);sp=mod.predict_proba(B[:,1:])[:,1];nfit+=1
   maxpdiff=max(maxpdiff,float(np.max(abs(sp-P[im,te,j]))))
checks['clinical_validation_fits']=nfit;checks['clinical_predictions_max_difference_vs_sklearn']=maxpdiff;checks['clinical_metrics_max_difference_vs_sklearn']=maxmdiff
checks['independent_sklearn_comparison_pass']=maxpdiff<5e-6 and maxmdiff<1e-10
# Numerically compare deterministic replays of first antithetic pairs.
for stem,b,original in [('replay_point',0,'point_000'),('replay_bootstrap',17,'boot_017')]:
 for kind in ['performance','diagnostics','curves']:
  expected=pd.read_csv(ROOT/'results/chunks'/f'{original}_{kind}.csv');expected=expected[expected['pair'].isin([-1,0])].reset_index(drop=True)
  actual=pd.read_csv(ROOT/'results/chunks'/f'{stem}_{kind}.csv')
  checks[f'{stem}_{kind}_identical']=actual.equals(expected)
checks['status']='PASS' if all(bool(v) for k,v in checks.items() if isinstance(v,(bool,np.bool_))) else 'FAIL'
# Native booleans for serialization.
checks={k:bool(v) if isinstance(v,np.bool_) else v for k,v in checks.items()}
(ROOT/'logs/execution_validation.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps(checks,indent=2))
assert checks['status']=='PASS'
