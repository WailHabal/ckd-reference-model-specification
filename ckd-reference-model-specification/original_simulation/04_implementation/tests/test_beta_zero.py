import numpy as np
from ckd_sim.dgp import generate_mechanistic, estimate_population_alpha
from ckd_sim.models import fit_arms
from ckd_sim.metrics import evaluate_predictions

def test_beta_zero_no_systematic_signal_gain(model_cfg, base_params):
    p=dict(base_params); p.update({"lambda":0.8,"gamma":0.6,"beta":0.0,"rho_P":0.0,"rho_ZS":0.0})
    prev=0.1111751152
    alpha=estimate_population_alpha(generate_mechanistic,p,prev,7000,n=100000)
    da=[]; dx=[]
    for r in range(10):
        tr=generate_mechanistic(5000,7100+r,p,prev,alpha=alpha)
        te=generate_mechanistic(16000,7200+r,p,prev,alpha=alpha)
        b=fit_arms(tr,te,model_cfg,7300+r,arms=["A1","A2","X1","X2"])
        m=evaluate_predictions(te.y,b.predictions)
        da.append(m["A2"]["AUROC"]-m["A1"]["AUROC"])
        dx.append(m["X2"]["AUROC"]-m["X1"]["AUROC"])
    assert abs(float(np.mean(da))) < 0.004
    assert abs(float(np.mean(dx))) < 0.004
