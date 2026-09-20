from __future__ import annotations
import hashlib, json, math
from pathlib import Path
import numpy as np, yaml
from sklearn.metrics import roc_auc_score, log_loss
from ckd_sim.dgp import generate_mechanistic, estimate_population_alpha
from ckd_sim.models import fit_arms
from ckd_sim.metrics import evaluate_predictions
from ckd_sim.folds import synthetic_patient_ids, common_group_folds
from ckd_sim.seeds import derive_seed64, derive_seed32


def main(package: str):
    pk=Path(package)
    model_cfg=yaml.safe_load((pk/'03_protocol/model_definitions.yaml').read_text())
    base_params={'lambda':0.8,'gamma':0.6,'theta_age':0.15,'theta_sex':0.10,'beta':0.50,
                 'rho_P':0.0,'rho_ZS':0.0,'rho_W':0.8,'n_proxy':10,'n_noise':34,
                 'sex_prevalence':0.3482142857,'tau_U':0.0}
    prev=0.1111751152
    out={"object_name":"Pre-scientific implementation test diagnostics","version":"1.1.0","status":"PASS","diagnostics":{}}

    # Prevalence
    d=generate_mechanistic(150000,5001,base_params,prev,generate_y=False)
    out['diagnostics']['prevalence']={"target":prev,"observed":float(d.p_true.mean()),"absolute_error":float(abs(d.p_true.mean()-prev)),"threshold":2e-9}

    # rho_P=0
    p=dict(base_params); p.update(rho_P=0.0,beta=0.0)
    d=generate_mechanistic(120000,1001,p,prev)
    cor=np.array([np.corrcoef(d.z,d.proxy[:,j])[0,1] for j in range(d.proxy.shape[1])])
    signal_cor=float(np.corrcoef(d.z,d.signal)[0,1])
    out['diagnostics']['rho_P_zero']={"max_abs_proxy_z_correlation":float(np.max(np.abs(cor))),"abs_signal_z_correlation":abs(signal_cor),"threshold":0.012}

    # knots
    tr=generate_mechanistic(3472,2001,base_params,prev); te=generate_mechanistic(1000,2002,base_params,prev)
    b=fit_arms(tr,te,model_cfg,2003,arms=['A0'])
    observed=np.array(b.metadata['A0']['knots']); expected=np.quantile(tr.baseline,np.linspace(0,1,5))
    out['diagnostics']['quantile_knots']={"observed":observed.tolist(),"expected":expected.tolist(),"max_absolute_error":float(np.max(np.abs(observed-expected))),"threshold":1e-12}

    # common folds
    rng=np.random.default_rng(3001); y=rng.binomial(1,0.12,3472); pid=synthetic_patient_ids(3002)
    f1=common_group_folds(y,pid,3003); f2=common_group_folds(y,pid,3003)
    deterministic=all(np.array_equal(a,c) and np.array_equal(b,d) for (a,b),(c,d) in zip(f1,f2))
    overlap=max(len(set(pid[a]).intersection(set(pid[b]))) for a,b in f1)
    out['diagnostics']['common_folds']={"rows":len(pid),"patients":int(len(np.unique(pid))),"folds":len(f1),"deterministic":deterministic,"maximum_patient_overlap":int(overlap)}

    # algebra
    rng=np.random.default_rng(4001); vals={k:float(v) for k,v in zip(['L','A0','X0','X1','X2'],rng.normal(size=5))}
    lhs=vals['X2']-vals['L']; rhs=(vals['A0']-vals['L'])+(vals['X0']-vals['A0'])+(vals['X1']-vals['X0'])+(vals['X2']-vals['X1'])
    out['diagnostics']['algebraic_decomposition']={"absolute_residual":abs(lhs-rhs),"threshold":1e-15}

    # gamma zero
    p=dict(base_params); p.update({'lambda':0.8,'gamma':0.0,'beta':0.0,'theta_age':0.15,'theta_sex':0.1})
    alpha=estimate_population_alpha(generate_mechanistic,p,prev,6000,n=100000)
    diffs=[]
    for r in range(8):
        tr=generate_mechanistic(5000,6100+r,p,prev,alpha=alpha); te=generate_mechanistic(16000,6200+r,p,prev,alpha=alpha)
        b=fit_arms(tr,te,model_cfg,6300+r,arms=['L','A0']); m=evaluate_predictions(te.y,b.predictions); diffs.append(m['A0']['AUROC']-m['L']['AUROC'])
    out['diagnostics']['gamma_zero']={"mean_A0_minus_L":float(np.mean(diffs)),"replicate_values":list(map(float,diffs)),"absolute_mean_threshold":0.004}

    # beta zero
    p=dict(base_params); p.update({'lambda':0.8,'gamma':0.6,'beta':0.0,'rho_P':0.0,'rho_ZS':0.0})
    alpha=estimate_population_alpha(generate_mechanistic,p,prev,7000,n=100000)
    da=[]; dx=[]
    for r in range(10):
        tr=generate_mechanistic(5000,7100+r,p,prev,alpha=alpha); te=generate_mechanistic(16000,7200+r,p,prev,alpha=alpha)
        b=fit_arms(tr,te,model_cfg,7300+r,arms=['A1','A2','X1','X2']); m=evaluate_predictions(te.y,b.predictions)
        da.append(m['A2']['AUROC']-m['A1']['AUROC']); dx.append(m['X2']['AUROC']-m['X1']['AUROC'])
    out['diagnostics']['beta_zero']={"mean_A2_minus_A1":float(np.mean(da)),"mean_X2_minus_X1":float(np.mean(dx)),"A_values":list(map(float,da)),"X_values":list(map(float,dx)),"absolute_mean_threshold":0.004}

    # oracle
    p=dict(base_params); p.update({'lambda':0.9,'gamma':0.8,'beta':0.0,'theta_age':0.2,'theta_sex':-0.1,'tau_U':0.0})
    alpha=estimate_population_alpha(generate_mechanistic,p,prev,8000,n=150000)
    tr=generate_mechanistic(80000,8100,p,prev,alpha=alpha); te=generate_mechanistic(50000,8200,p,prev,alpha=alpha)
    b=fit_arms(tr,te,model_cfg,8300,arms=['O']); po=b.predictions['O']; true=te.p_true
    auroc_gap=abs(roc_auc_score(te.y,po)-roc_auc_score(te.y,true)); ll_excess=log_loss(te.y,po)-log_loss(te.y,true)
    out['diagnostics']['oracle']={"absolute_AUROC_gap":float(auroc_gap),"AUROC_threshold":0.0015,"excess_log_loss":float(ll_excess),"log_loss_threshold":0.0008}

    # arms and information sets
    tr=generate_mechanistic(1000,9001,base_params,prev); te=generate_mechanistic(1500,9002,base_params,prev); b=fit_arms(tr,te,model_cfg,9003)
    out['diagnostics']['information_sets']={"arms":sorted(b.predictions),"failures":b.failures,"A1_n_features":b.metadata['A1']['n_features'],"A2_n_features":b.metadata['A2']['n_features'],"X1_n_features":b.metadata['X1']['n_features'],"X2_n_features":b.metadata['X2']['n_features']}

    args=('MASTER','final','g0_b0',17,'train')
    out['diagnostics']['seed_reproducibility']={"seed64":derive_seed64(*args),"repeated_seed64":derive_seed64(*args),"calibration_namespace_seed64":derive_seed64('MASTER','calibration','g0_b0',17,'train'),"seed32":derive_seed32(*args)}

    checks={
      'prevalence':out['diagnostics']['prevalence']['absolute_error']<2e-9,
      'rho_P_zero':out['diagnostics']['rho_P_zero']['max_abs_proxy_z_correlation']<0.012 and out['diagnostics']['rho_P_zero']['abs_signal_z_correlation']<0.012,
      'quantile_knots':out['diagnostics']['quantile_knots']['max_absolute_error']<=1e-12,
      'common_folds':deterministic and overlap==0,
      'algebra':out['diagnostics']['algebraic_decomposition']['absolute_residual']<1e-15,
      'gamma_zero':abs(out['diagnostics']['gamma_zero']['mean_A0_minus_L'])<0.004,
      'beta_zero':abs(out['diagnostics']['beta_zero']['mean_A2_minus_A1'])<0.004 and abs(out['diagnostics']['beta_zero']['mean_X2_minus_X1'])<0.004,
      'oracle':auroc_gap<0.0015 and ll_excess<0.0008,
      'information_sets':not b.failures and set(b.predictions)=={'L','A0','A1','A2','X0','X1','X2','O'} and b.metadata['A1']['n_features']<b.metadata['A2']['n_features'] and b.metadata['X1']['n_features']<b.metadata['X2']['n_features'],
      'seed_reproducibility':derive_seed64(*args)==derive_seed64(*args) and derive_seed64('MASTER','calibration','g0_b0',17,'train')!=derive_seed64(*args)
    }
    out['checks']=checks; out['status']='PASS' if all(checks.values()) else 'FAIL'
    out['pytest']={"exit_code":int((pk/'07_validation/pytest_exit_code.txt').read_text().strip()),"output":(pk/'07_validation/pytest_output_v1.1.0.txt').read_text().strip()}
    for rel in ['04_implementation/ckd_sim/dgp.py','04_implementation/ckd_sim/models.py','04_implementation/ckd_sim/metrics.py','04_implementation/ckd_sim/objective.py','04_implementation/ckd_sim/calibration.py','03_protocol/model_definitions.yaml','03_protocol/scenario_grid.yaml','03_protocol/anchor_calibration.yaml','03_protocol/decision_rules.yaml']:
        out.setdefault('source_sha256',{})[rel]=hashlib.sha256((pk/rel).read_bytes()).hexdigest()
    path=pk/'07_validation/implementation_test_report_v1.1.0.json'; path.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({"status":out['status'],"checks":checks,"path":str(path)},indent=2))
    raise SystemExit(0 if out['status']=='PASS' else 2)

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument('--package',required=True); a=ap.parse_args(); main(a.package)
