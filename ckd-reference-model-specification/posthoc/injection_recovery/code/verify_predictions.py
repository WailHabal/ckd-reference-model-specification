#!/usr/bin/env python3
"""Independently recompute metrics and group integrity from saved private predictions."""
from pathlib import Path
import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
import json,hashlib
import numpy as np
from scipy.special import expit
from sklearn.metrics import roc_auc_score,average_precision_score,brier_score_loss,log_loss
R=Path(__file__).resolve().parents[1]
fs=sorted((R/'results/replicates').glob('*.json'))
assert len(fs)==1200,'Do not verify a partial run as complete.'
g=np.load(R/'private/design.npz')['g'];unique,cnt=np.unique(g,return_counts=True);paired=unique[cnt>1]
alpha=json.loads((R/'results/intercept_calibration.json').read_text());gg=np.load(R/'private/generators.npz')
maxerr=0.;npreds=0;hash_errors=0;fold_errors=0;generator_errors=0
for f in fs:
    d=json.loads(f.read_text());p=R/'private/predictions'/f.with_suffix('.npz').name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==d['prediction_hash']
    a=np.load(p);y=a['y'];pr=a['pred'];fold=a['fold'];w=a['w'];prob=a['prob']
    assert pr.shape==(3472,7) and np.isfinite(pr).all()
    assert set(np.unique(fold))==set(range(5))
    for x in paired:assert len(np.unique(fold[g==x]))==1
    expected=expit(gg[d['generator']]+alpha[d['generator']][str(d['beta'])]+d['beta']*w)
    assert np.max(np.abs(expected-prob))<1e-14
    assert y.sum()==d['events']
    for j,r in enumerate(d['performance']):
        metrics={'auroc':roc_auc_score(y,pr[:,j]),'average_precision':average_precision_score(y,pr[:,j]),'brier':brier_score_loss(y,pr[:,j]),'logloss':log_loss(y,pr[:,j],labels=[0,1])}
        for k,v in metrics.items():maxerr=max(maxerr,abs(v-r[k]))
        npreds+=1
assert maxerr<1e-12
out={'status':'PASS','outcome_datasets_checked':len(fs),'model_prediction_vectors_checked':npreds,'metrics_checked':4*npreds,'prediction_hash_checks':len(fs),'all_patient_groups_within_single_fold':True,'all_generating_probabilities_recomputed':True,'maximum_difference_in_metric_recomputation':maxerr,'patient_level_details_released':False}
(R/'logs/prediction_verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
