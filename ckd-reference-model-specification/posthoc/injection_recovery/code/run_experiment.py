#!/usr/bin/env python3
"""Post-hoc, fixed-design semi-synthetic injection recovery.

This is NOT the sealed empirical F model: R45 is explicitly reconstructed by
an outcome-blind 24-hour availability rule. No original analysis is overwritten.
Patient-level intermediates are PRIVATE and excluded from the public package.
"""
from __future__ import annotations
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS']:
    os.environ[k]='1'
from pathlib import Path
from datetime import datetime, timezone
import sys,json,hashlib,time,traceback,warnings,argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np,pandas as pd
from scipy.special import expit,logit
from scipy.optimize import brentq
from numpy.polynomial.hermite import hermgauss
from sklearn.preprocessing import SplineTransformer,StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import roc_auc_score,average_precision_score,log_loss,brier_score_loss
from sklearn.exceptions import ConvergenceWarning
from xgboost import XGBClassifier
from numba import njit
ROOT=Path(__file__).resolve().parents[1]
EPS=1e-12
ARMS=['L','S','B','R45','S_W','B_W','R45_W']
PAIRS=[('S','L'),('B','S'),('R45','B'),('R45','L'),('R45','S'),('R45_W','L'),('R45_W','S'),('R45_W','R45'),('B_W','B'),('S_W','S')]
MASTER=2026091801

def seed(*keys):
    return int.from_bytes(hashlib.sha256('|'.join(map(str,(MASTER,)+keys)).encode()).digest()[:8],'little')%(2**32-1) or 1

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()

def dump(x,p):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n');tmp.replace(p)

def utc():return datetime.now(timezone.utc).isoformat()

def logistic(xtr,xte,y,knots=None,wtr=None,wte=None,return_model=False):
    if knots is None:
        sc=StandardScaler().fit(xtr[:,:2]);a=np.column_stack((sc.transform(xtr[:,:2]),xtr[:,2]));b=np.column_stack((sc.transform(xte[:,:2]),xte[:,2]))
    else:
        sp=SplineTransformer(n_knots=knots,degree=3,knots='quantile',include_bias=False,extrapolation='constant')
        atr=np.column_stack((sp.fit_transform(xtr[:,[0]]),xtr[:,1]));ate=np.column_stack((sp.transform(xte[:,[0]]),xte[:,1]));sc=StandardScaler().fit(atr)
        a=np.column_stack((sc.transform(atr),xtr[:,2]));b=np.column_stack((sc.transform(ate),xte[:,2]))
    if wtr is not None:
        sw=StandardScaler().fit(wtr[:,None]);a=np.column_stack((a,sw.transform(wtr[:,None])));b=np.column_stack((b,sw.transform(wte[:,None])))
    model=LogisticRegression(C=1,solver='lbfgs',tol=1e-6,max_iter=5000)
    with warnings.catch_warnings(record=True) as ws:
        warnings.simplefilter('always',ConvergenceWarning);model.fit(a,y)
    if any(issubclass(w.category,ConvergenceWarning) for w in ws):raise RuntimeError('Logistic convergence warning')
    return np.clip(model.predict_proba(b)[:,1],EPS,1-EPS)

def xgb(xtr,xte,y,rs,labtr=None,labte=None,wtr=None,wte=None):
    a=xtr.copy();b=xte.copy()
    if labtr is not None:
        ind=np.flatnonzero(np.isnan(labtr).any(axis=0))
        a=np.column_stack((a,labtr,np.isnan(labtr[:,ind])));b=np.column_stack((b,labte,np.isnan(labte[:,ind])))
    if wtr is not None:a=np.column_stack((a,wtr));b=np.column_stack((b,wte))
    model=XGBClassifier(n_estimators=350,max_depth=3,learning_rate=.05,subsample=.8,colsample_bytree=.8,reg_lambda=2,reg_alpha=0,min_child_weight=5,tree_method='hist',max_bin=256,n_jobs=1,objective='binary:logistic',eval_metric='logloss',random_state=rs)
    model.fit(a,y)
    return np.clip(model.predict_proba(b)[:,1].astype(float),EPS,1-EPS)

@njit(cache=True)
def auc_boot_kernel(y,orders,ends,weights,group):
    nboot=weights.shape[0];m=orders.shape[0];n=len(y)
    out=np.empty((nboot,m))
    for k in range(nboot):
        for a in range(m):
            cn=0.;tp=0.;num=0.;gp=0.;gn=0.
            for j in range(n):
                i=orders[a,j];w=float(weights[k,group[i]])
                if y[i]:gp+=w
                else:gn+=w
                if ends[a,j]:
                    num+=gp*(cn+.5*gn);cn+=gn;tp+=gp;gp=0.;gn=0.
            out[k,a]=num/(tp*cn) if tp>0 and cn>0 else np.nan
    return out

def bootstrap_metrics(y,p,g,nboot,rs):
    m=p.shape[1];ng=g.max()+1
    rng=np.random.default_rng(rs);counts=rng.multinomial(ng,np.full(ng,1/ng),size=nboot).astype(np.uint16)
    order=np.argsort(p,axis=0,kind='stable').T.copy();end=np.ones_like(order,dtype=np.bool_)
    for a in range(m):end[a,:-1]=np.diff(p[order[a],a])!=0
    auc=auc_boot_kernel(y,order,end,counts,g)
    gs=np.bincount(g,minlength=ng);den=counts @ gs
    br=(p-y[:,None])**2;ll=-(y[:,None]*np.log(p)+(1-y[:,None])*np.log1p(-p))
    loss=np.empty((ng,2*m))
    for a in range(m):
        loss[:,a]=np.bincount(g,weights=br[:,a],minlength=ng)
        loss[:,m+a]=np.bincount(g,weights=ll[:,a],minlength=ng)
    bootloss=(counts @ loss)/den[:,None]
    return auc,bootloss[:,:m],bootloss[:,m:]

def initialise():
    global X,LAB,G,YOBS,GEN,ALPHA
    q=np.load(ROOT/'private/design.npz');X=q['x'];LAB=q['lab'];G=q['g'];YOBS=q['y']
    GEN=np.load(ROOT/'private/generators.npz')
    ALPHA=json.loads((ROOT/'results/intercept_calibration.json').read_text())

def one(task):
    gen,beta,rep=task;t0=time.monotonic();gl=GEN[gen];rs=seed('rep',gen,rep)
    w=np.random.default_rng(seed(rs,'W')).normal(size=len(X))
    u=np.random.default_rng(seed(rs,'Y')).uniform(size=len(X))
    prob=expit(gl+ALPHA[gen][str(beta)]+beta*w);y=(u<prob).astype(np.int64)
    cv=StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=seed(rs,'fold',beta))
    pred=np.full((len(X),len(ARMS)),np.nan);fold=np.full(len(X),-1)
    for f,(tr,te) in enumerate(cv.split(X,y,G)):
        if np.intersect1d(G[tr],G[te]).size:raise AssertionError('Group leakage')
        if len(np.unique(y[tr]))!=2 or len(np.unique(y[te]))!=2:raise RuntimeError('Single class fold')
        fold[te]=f;sr=seed(rs,'xgb',beta,f)
        pred[te,0]=logistic(X[tr],X[te],y[tr])
        pred[te,1]=logistic(X[tr],X[te],y[tr],knots=5)
        pred[te,2]=xgb(X[tr],X[te],y[tr],sr)
        pred[te,3]=xgb(X[tr],X[te],y[tr],sr,LAB[tr],LAB[te])
        pred[te,4]=logistic(X[tr],X[te],y[tr],knots=5,wtr=w[tr],wte=w[te])
        pred[te,5]=xgb(X[tr],X[te],y[tr],sr,wtr=w[tr],wte=w[te])
        pred[te,6]=xgb(X[tr],X[te],y[tr],sr,LAB[tr],LAB[te],w[tr],w[te])
    if not np.isfinite(pred).all():raise AssertionError('Missing predictions')
    au=np.array([roc_auc_score(y,pred[:,a]) for a in range(len(ARMS))]);br=((pred-y[:,None])**2).mean(axis=0);ll=(-(y[:,None]*np.log(pred)+(1-y[:,None])*np.log1p(-pred))).mean(axis=0)
    boot=bootstrap_metrics(y,pred,G,2000,seed(rs,'boot',beta))
    perf=[{'arm':a,'auroc':float(au[j]),'average_precision':float(average_precision_score(y,pred[:,j])),'brier':float(br[j]),'logloss':float(ll[j])} for j,a in enumerate(ARMS)]
    contrasts=[]
    for aa,bb in PAIRS:
        a=ARMS.index(aa);b=ARMS.index(bb)
        c={'comparison':aa+'-'+bb,'auroc_delta':float(au[a]-au[b]),'brier_delta':float(br[a]-br[b]),'logloss_delta':float(ll[a]-ll[b])}
        for k,nm in enumerate(['auroc','brier','logloss']):
            ds=boot[k][:,a]-boot[k][:,b];ok=np.isfinite(ds)
            if ok.sum()<1900:raise RuntimeError('Less than 95% valid bootstrap')
            lo,hi=np.quantile(ds[ok],[.025,.975]);c[nm+'_ci_low']=float(lo);c[nm+'_ci_high']=float(hi)
        c['gate']=int(c['auroc_delta']>=.020 and c['auroc_ci_low']>0);c['positive_lower']=int(c['auroc_ci_low']>0);c['valid_bootstrap']=int(np.isfinite(boot[0][:,a]-boot[0][:,b]).sum());contrasts.append(c)
    cg={r['comparison']:r for r in contrasts}
    def joint(arm):
        l=cg[arm+'-L']['gate'];s=cg[arm+'-S']['gate'];return {'pass_L':l,'pass_S':s,'L_only':int(l and not s),'both':int(l and s),'S_only':int(s and not l),'neither':int(not l and not s)}
    result={'generator':gen,'beta':beta,'replicate':rep,'events':int(y.sum()),'expected_prevalence_draw':float(prob.mean()),'n':len(X),'patients':int(G.max()+1),'fits':35,'runtime_seconds':time.monotonic()-t0,'performance':perf,'contrasts':contrasts,'R45_gate':joint('R45'),'R45_W_gate':joint('R45_W'),'generator_probability_auroc':float(roc_auc_score(y,prob)),'seed':rs}
    key=f'{gen}_b{beta:g}_r{rep:04d}'
    p=ROOT/'private/predictions'/f'{key}.npz';p.parent.mkdir(exist_ok=True)
    np.savez_compressed(p,y=y.astype(np.int8),pred=pred,fold=fold.astype(np.int8),prob=prob,w=w)
    result['prediction_hash']=sha(p)
    return key,result

def prepare():
    cohort=pd.read_pickle(ROOT/'private/cohort.pkl');man=pd.read_csv(ROOT/'results/RECONSTRUCTED_R45_manifest.csv')
    pan=pd.read_pickle(ROOT/'private/panel_all_24h.pkl')[man.analyte.tolist()]
    x=cohort[['numeric','age','female']].to_numpy(float);y=cohort.event.to_numpy(int);g=cohort.group.to_numpy(int);lab=pan.to_numpy(float)
    assert (len(y),g.max()+1,y.sum())==(3472,3461,386)
    np.savez_compressed(ROOT/'private/design.npz',x=x,y=y,g=g,lab=lab)
    # Generators estimated using baseline variables only. These in-sample fitted
    # functions are nuisance models, NOT estimates of out-of-sample performance.
    gens={'spline5':logit(logistic(x,x,y,knots=5)),'spline8':logit(logistic(x,x,y,knots=8)), 'xgb':logit(xgb(x,x,y,seed('baseline_generator')))}
    np.savez_compressed(ROOT/'private/generators.npz',**gens)
    node,weight=hermgauss(60);alpha={};rows=[]
    for gen,gl in gens.items():
        alpha[gen]={}
        for beta in [0.0,.4,.8]:
            def fun(a):return float((expit(gl[:,None]+a+np.sqrt(2)*beta*node[None,:])@(weight/np.sqrt(np.pi))).mean())-386/3472
            a=float(brentq(fun,-40,40,xtol=1e-12));alpha[gen][str(beta)]=a
            assert abs(fun(a))<1e-10
        pp=expit(gl)
        rows.append({'generator':gen,'fit_kind':'baseline-only full-data nuisance fit, not a validation result','training_auroc':float(roc_auc_score(y,pp)),'training_brier':float(brier_score_loss(y,pp)),'min_probability':float(pp.min()),'max_probability':float(pp.max())})
    dump(alpha,ROOT/'results/intercept_calibration.json');pd.DataFrame(rows).to_csv(ROOT/'results/generator_diagnostics.csv',index=False)
    spec={'study_kind':'POST_HOC_SEMI_SYNTHETIC_FIXED_DESIGN_RECONSTRUCTED_PANEL_EXTENSION', 'declared_utc':utc(),'master_seed':MASTER,'original_frozen_analysis_unchanged':True,'exact_terminal_panel_verified':False,'panel_label':'R45: 45 non-eGFR/non-cystatin-C analytes ranked by valid availability within preceding 24 hours, ties lexical, outcomes unused','panel_quartiles':np.quantile(np.isfinite(lab).sum(axis=1),[.25,.5,.75]).tolist(),'baseline_variables':['index eGFR','age','recorded female sex'],'generators':['spline5','spline8','xgb'],'generator_fit':'Full-cohort real primary outcome, baseline inputs only; fitted functions held fixed during outcome simulation','beta_levels':[0.0,.4,.8],'replicates':{'0.0':200,'0.4':100,'0.8':100},'replicate_policy':'Fixed counts before outcome generation. No outcome-based extension. Failed attempts halt and are logged.','bootstrap_draws':2000,'gate':'observed AUROC contrast >=0.020 and 2.5% percentile paired lower limit >0','arms':ARMS,'comparisons':PAIRS,'injected_marker':'Independent N(0,1) variable drawn anew per episode and replicate; fully observed; additional to R45','synthetic_outcomes':'Independent Bernoulli given baseline fitted probabilities and injected marker; patient grouping retained but no within-patient outcome dependence introduced','target_expected_prevalence':386/3472,'cross_validation':'5-fold shuffled StratifiedGroupKFold; common splits across arms per generated outcome','uncertainty':'Paired exact patient cluster bootstrap of fixed OOF predictions, common multiplicities, no refitting within bootstrap','model_settings':'As documented in run_experiment.py; novel preprocessing frozen for this extension, not verified terminal implementation','input_zip_sha256':sha('/mnt/data/QUANZHOU_Complete_dataset(1).zip'),'design_sha256':sha(ROOT/'private/design.npz'),'manifest_sha256':sha(ROOT/'results/RECONSTRUCTED_R45_manifest.csv'),'source_code_sha256':sha(Path(__file__))}
    dump(spec,ROOT/'RUN_SPECIFICATION.json');(ROOT/'RUN_SPECIFICATION.sha256').write_text(sha(ROOT/'RUN_SPECIFICATION.json')+'\n')
    print('Prepared and frozen',json.dumps(rows),flush=True)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--prepare',action='store_true');ap.add_argument('--workers',type=int,default=4);ap.add_argument('--pilot',action='store_true');args=ap.parse_args()
    if args.prepare:prepare();return
    tasks=[(g,b,r) for b,n in [(0.,200),(.4,100),(.8,100)] for g in ['spline5','spline8','xgb'] for r in range(n)]
    if args.pilot:
        # Technical timing on a disjoint replicate index, not part of production estimates.
        tasks=[('spline5',0.,900000)]
    out=ROOT/('private/pilot' if args.pilot else 'results/replicates');out.mkdir(exist_ok=True,parents=True)
    dump({'start_utc':utc(),'planned_outcomes':len(tasks),'workers':args.workers,'spec_sha256':sha(ROOT/'RUN_SPECIFICATION.json')},ROOT/'logs'/('pilot_start.json' if args.pilot else 'production_start.json'))
    t0=time.monotonic();done=0
    with ProcessPoolExecutor(max_workers=args.workers,initializer=initialise) as ex:
        fs={ex.submit(one,t):t for t in tasks if not (out/f'{t[0]}_b{t[1]:g}_r{t[2]:04d}.json').exists()}
        for f in as_completed(fs):
            task=fs[f]
            try:key,r=f.result()
            except Exception as e:
                dump({'task':task,'error':repr(e),'traceback':traceback.format_exc()},ROOT/'logs/failure.json');raise
            dump(r,out/(key+'.json'));done+=1
            if done%20==0 or args.pilot:
                print(f'done={done}/{len(fs)} elapsed={time.monotonic()-t0:.1f}s last_runtime={r["runtime_seconds"]:.2f}s',flush=True)
    dump({'completed_utc':utc(),'newly_executed':done,'elapsed_seconds':time.monotonic()-t0,'spec_sha256':sha(ROOT/'RUN_SPECIFICATION.json')},ROOT/'logs'/('pilot_complete.json' if args.pilot else 'production_complete.json'))
if __name__=='__main__':main()
