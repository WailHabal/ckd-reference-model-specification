#!/usr/bin/env python3
"""Empirical paired noise-decoupling sensitivity, separate from frozen manuscript models.
No raw identifiers or individual predictions are written to the shareable results directory.
"""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import numpy as np,pandas as pd,json,hashlib,time,datetime,argparse
from scipy.special import ndtr
from sklearn.model_selection import GroupKFold
from joblib import Parallel,delayed
from pndt_core import design_blocks,predict_all,all_scores,wcov
ROOT=Path(__file__).resolve().parents[1]
METRICS=['auroc','brier','logloss'];BRANCH=['shared','separated','shared','separated'];OUTCOME=['primary','primary','reference_change','reference_change']
BINS=np.array([-np.inf,30,45,60,75,90,120,np.inf]);BAND_NAMES=['<30','30-<45','45-<60','60-<75','75-<90','90-<120','>=120']

def dumps(x):return json.dumps(x,indent=2,ensure_ascii=False)+'\n'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def initialize():
    specpath=ROOT/'RUN_SPECIFICATION.json'
    if specpath.exists():return
    d=pd.read_pickle(ROOT/'private/cohort.pkl')
    spec={
      'analysis':'Exploratory empirical paired noise-decoupling experiment',
      'original_manuscript_analysis_modified':False,'patient_data_used':True,
      'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
      'master_seed':2026091811,'fold_seed':2026091802,'outer_bootstrap_resamples':200,
      'point_antithetic_pairs':100,'bootstrap_antithetic_pairs':10,
      'point_perturbations_per_positive_sd':200,'bootstrap_perturbations_per_positive_sd':20,
      'noise_sds':[.07,.08,.09,.103,.11,.12,.13],
      'secondary_raw_age_sex_sds':[.07,.103,.13],
      'unperturbed_control':True,
      'thresholds':{'primary':float(1.96*np.sqrt(2)*.103),'reference_change':float(np.log(1.165))},
      'primary_models':'L2 logistic on log(index eGFR): linear vs cubic quantile B-spline; no age/sex, matching earlier narrow empirical PNDT runner.',
      'secondary_models':'New L2 logistic fits on exp(perturbed log index eGFR), age and sex: linear vs spline eGFR. Not a replay of sealed L/S predictions.',
      'spline':{'n_knots':5,'degree':3,'include_bias':False,'extrapolation':'constant','placement':'training-fold weighted quantiles'},
      'logistic':{'C':1.,'intercept_penalized':False,'solver':'batch independent damped Newton, sklearn lbfgs validated','tol_mean_gradient':1e-10,'max_iter':80},
      'standardization':'weighted training-fold standardization; sex left unscaled in secondary models',
      'group_cv':'Five fixed shuffled GroupKFold folds shared across arms, outcomes, noise levels, and patient bootstraps. Duplicate patient copies remain in original fold.',
      'bootstrap':'Sample 3461 patient groups with replacement; group multiplicity weights; refit transformations and models for each randomized outcome. No discarded patients.',
      'randomisation':'Independent standard-normal noise per episode. Same base noise across levels, thresholds and encodings; paired +/- signs for exact marginal event-rate balance. Bootstrap duplicates share the same per-episode draw. Draws independent across outer replicates.',
      'estimand':'Mean cross-validated performance across artificial noise draws conditional on cohort and injected SD; paired shared-minus-separated spline advantage.',
      'uncertainty':'Patient-cluster percentile intervals of refitted mean statistics (200 bootstraps), conditional on cohort, fixed folds, error assumption. 20 draws per bootstrap leave residual randomization error, separately quantified; MCSE based on independent antithetic pair means.',
      'no_gate':'No 0.020 study gate and no false-positive/attribution rate calculated.',
      'no_eligibility_reapplication':'All selected pairs retained after perturbation, including perturbed eGFR outside 5-250. Primary and RCV thresholds fixed.',
      'restriction':'Injected SDs are sensitivity settings, not estimates or confidence limits for measurement error. No choice based on curve flattening.',
      'panel':'No laboratory panel fitted or substituted; manifest not needed for this baseline-only diagnostic.',
      'cohort_source_archive':'QUANZHOU_Complete_dataset(1).zip',
      'source_archive_sha256':sha('/mnt/data/QUANZHOU_Complete_dataset(1).zip'),
      'cohort_pickle_sha256':sha(ROOT/'private/cohort.pkl'),
      'expected_cohort':{'episodes':3472,'patients':3461,'events':386,'events_rcv':1019,'female_episodes':1209},
      'precision_plan':'Fixed 200 patient bootstraps; no result-driven extension. Report conditional intervals as approximate and disclose inner Monte Carlo variance fraction.',
      'changes_from_unrun_prior_runner':'Antithetic +/- pairs, 200 rather than 20 full-cohort draws, optimized algebraically equivalent logistic solver, added separate raw-eGFR+age+sex sensitivity; prior seven SDs and 200-refit bootstrap retained.'
    }
    specpath.write_text(dumps(spec));(ROOT/'RUN_SPECIFICATION.sha256').write_text(sha(specpath)+'  RUN_SPECIFICATION.json\n')
    x=np.log(d.numeric.to_numpy());y=d.event.to_numpy();groups=d.group.to_numpy()
    folds=np.full(len(d),-1)
    for k,(_,te) in enumerate(GroupKFold(5,shuffle=True,random_state=spec['fold_seed']).split(x,y,groups=groups)):folds[te]=k
    assert np.all(folds>=0) and pd.DataFrame({'g':groups,'f':folds}).groupby('g').f.nunique().max()==1
    np.savez_compressed(ROOT/'private/clinical_arrays.npz',x=x,z=np.log(d.confirm_egfr.to_numpy()),age=d.age.to_numpy(),sex=d.female.to_numpy(),groups=groups,folds=folds)
    (ROOT/'logs/fold_audit.json').write_text(dumps({'patient_overlap_between_folds':0,'fold_rows':[int((folds==k).sum()) for k in range(5)],'fold_primary_events':[int(y[folds==k].sum()) for k in range(5)]}))
    (ROOT/'results/chunks').mkdir(exist_ok=True)
    (ROOT/'private/prediction_checks').mkdir(exist_ok=True)
    receipt={'initialized_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'specification_sha256':sha(specpath),'code_sha256':{p.name:sha(p) for p in sorted((ROOT/'code').glob('*.py'))},'status':'SPECIFIED_BEFORE_EMPIRICAL_PERTURBATION'}
    (ROOT/'logs/pre_execution.json').write_text(dumps(receipt))
    print(dumps({'status':receipt['status'],'bootstrap':spec['outer_bootstrap_resamples'],'noise_sds':spec['noise_sds'],'point_draws':200,'inner_draws':20}),flush=True)

def run_task(bi,start_pair,stop_pair,tag,save_checks=False):
    spec=json.loads((ROOT/'RUN_SPECIFICATION.json').read_text());master=spec['master_seed'];out=ROOT/'results/chunks'
    done=out/(tag+'_receipt.json')
    if done.exists():return json.loads(done.read_text())
    t0=time.perf_counter();a=np.load(ROOT/'private/clinical_arrays.npz');x=a['x'];z=a['z'];D=z-x;age=a['age'];sex=a['sex'];g=a['groups'];folds=a['folds'];n=len(x);G=int(g.max()+1)
    w=np.ones(n) if bi==0 else np.bincount(np.random.default_rng(np.random.SeedSequence([master,bi,500])).integers(G,size=G),minlength=G)[g].astype(float)
    tau=np.array([spec['thresholds']['primary']]*2+[spec['thresholds']['reference_change']]*2)
    perfs=[];diags=[];curves=[];fitcount=0;maxit=0;maxgrad=0.;maxidentity=0.;predict_digest=hashlib.sha256()
    configs=[(s,'log_only') for s in spec['noise_sds']]+[(s,'raw_age_sex') for s in spec['secondary_raw_age_sex_sds']]
    sw=w.sum();origcov=wcov(x,D,w)
    pairs=list(range(start_pair,stop_pair))
    if start_pair==0:pairs=[-1]+pairs
    for j in pairs:
        base=np.zeros(n) if j<0 else np.random.default_rng(np.random.SeedSequence([master,bi,j,1])).normal(size=n)
        thisconfigs=[(0.,'log_only'),(0.,'raw_age_sex')] if j<0 else configs
        signs=[1.] if j<0 else [1.,-1.]
        for sd,enc in thisconfigs:
            sign_scores=[];sign_rates=[];sign_covs=[];sign_bands=[];sign_misc=[]
            for sign in signs:
                eta=sd*sign*base;xa=x+eta;dd=np.column_stack([D-eta,D+eta,D-eta,D+eta]);Y=(np.abs(dd)>tau).astype(float)
                xx=xa if enc=='log_only' else np.exp(xa)
                aa=None if enc=='log_only' else age;ss=None if enc=='log_only' else sex
                scores=[];predsave=[]
                for kind in ['linear','spline']:
                    blocks=design_blocks(xx,w,folds,kind,aa,ss)
                    P,nf,ni,gr=predict_all(blocks,Y,w);fitcount+=nf;maxit=max(maxit,ni);maxgrad=max(maxgrad,gr)
                    scores.append(all_scores(Y,P,w))
                    predict_digest.update(np.nan_to_num(P,nan=-1).astype('<f8').tobytes())
                    if save_checks and j==0 and sd==.103 and enc=='log_only' and sign==1:predsave.append(P)
                sign_scores.append(np.stack(scores));sign_rates.append(np.sum(Y*w[:,None],axis=0)/sw)
                co=np.array([wcov(xa,dd[:,0],w),wcov(xa,dd[:,1],w)])
                sign_covs.append(co)
                var=wcov(eta,eta,w);cross=wcov(x,eta,w)
                maxidentity=max(maxidentity,abs((co[0]-co[1])-(-2*cross-2*var)))
                sign_misc.append([var,float(np.sum(w*((np.exp(xa)<=5)|(np.exp(xa)>=250)))/sw)])
                if enc=='log_only':
                    band=np.digitize(np.exp(xa),BINS[1:-1]);stats=np.zeros((7,7))
                    for h in range(7):
                        wh=w*(band==h);den=wh.sum();stats[h,0]=den
                        stats[h,1:5]=(Y*wh[:,None]).sum(axis=0)
                        stats[h,5]=np.dot(wh,xa);stats[h,6]=np.dot(wh,D)
                    sign_bands.append(stats)
                if predsave:
                    np.savez_compressed(ROOT/'private/prediction_checks'/f'{tag}_draw0.npz',Y=Y,P=np.stack(predsave),weights=w,x=xa)
            perf=np.mean(sign_scores,axis=0);rates=np.mean(sign_rates,axis=0);cov=np.mean(sign_covs,axis=0);misc=np.mean(sign_misc,axis=0)
            if j>=0:maxidentity=max(maxidentity,abs(cov[0]-origcov+misc[0]),abs(cov[1]-origcov-misc[0]))
            for im,model in enumerate(['linear','spline']):
                for ic in range(4):
                    perfs.append({'bootstrap':bi,'pair':j,'injected_sd':sd,'encoding':enc,'model':model,'branch':BRANCH[ic],'threshold':OUTCOME[ic],'event_rate':float(rates[ic]),'auroc':float(perf[im,ic,0]),'brier':float(perf[im,ic,1]),'logloss':float(perf[im,ic,2])})
            if enc=='log_only':
                diags.append({'bootstrap':bi,'pair':j,'injected_sd':sd,'original_covariance':origcov,'shared_covariance':float(cov[0]),'separated_covariance':float(cov[1]),'empirical_injected_variance':float(misc[0]),'perturbed_outside_eligibility_rate':float(misc[1]),'primary_rate_shared':float(rates[0]),'primary_rate_separated':float(rates[1]),'rcv_rate_shared':float(rates[2]),'rcv_rate_separated':float(rates[3])})
                bm=np.mean(sign_bands,axis=0)
                for h in range(7):
                    row={'bootstrap':bi,'pair':j,'injected_sd':sd,'band':BAND_NAMES[h],'denominator':float(bm[h,0]),'sum_log_predictor':float(bm[h,5])}
                    for ic in range(4):row[f'{BRANCH[ic]}_{OUTCOME[ic]}_events']=float(bm[h,ic+1])
                    curves.append(row)
    pd.DataFrame(perfs).to_csv(out/(tag+'_performance.csv'),index=False)
    pd.DataFrame(diags).to_csv(out/(tag+'_diagnostics.csv'),index=False)
    pd.DataFrame(curves).to_csv(out/(tag+'_curves.csv'),index=False)
    rec={'tag':tag,'bootstrap':bi,'pairs':[start_pair,stop_pair],'model_fits':fitcount,'max_newton_iterations':maxit,'max_final_mean_gradient':maxgrad,'max_covariance_identity_error':maxidentity,'prediction_sha256':predict_digest.hexdigest(),'elapsed_seconds':time.perf_counter()-t0,'status':'COMPLETE','utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    done.write_text(dumps(rec));print(tag,'COMPLETE',fitcount,'fits',round(rec['elapsed_seconds'],1),'s',flush=True)
    return rec

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--initialize',action='store_true');ap.add_argument('--workers',type=int,default=4);ap.add_argument('--pilot',action='store_true');ap.add_argument('--replay',action='store_true');args=ap.parse_args()
    if args.initialize:initialize();return
    spec=json.loads((ROOT/'RUN_SPECIFICATION.json').read_text())
    if args.replay:
        run_task(0,0,1,'replay_point',True);run_task(17,0,1,'replay_bootstrap',True);return
    if args.pilot:run_task(0,0,1,'pilot',True);return
    tasks=[(0,i,min(i+10,spec['point_antithetic_pairs']),f'point_{i:03d}',i==0) for i in range(0,spec['point_antithetic_pairs'],10)]
    tasks +=[(b,0,spec['bootstrap_antithetic_pairs'],f'boot_{b:03d}',b in [1,17]) for b in range(1,spec['outer_bootstrap_resamples']+1)]
    (ROOT/'logs/production_start.json').write_text(dumps({'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'planned_tasks':len(tasks),'workers':args.workers,'specification_sha256':sha(ROOT/'RUN_SPECIFICATION.json')}))
    recs=Parallel(n_jobs=args.workers,backend='loky',verbose=0)(delayed(run_task)(*task) for task in tasks)
    total={'status':'COMPLETE','tasks':len(recs),'model_fits':sum(r['model_fits'] for r in recs),'max_covariance_identity_error':max(r['max_covariance_identity_error'] for r in recs),'max_final_mean_gradient':max(r['max_final_mean_gradient'] for r in recs),'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    (ROOT/'logs/production_complete.json').write_text(dumps(total));print(dumps(total),flush=True)
if __name__=='__main__':main()
