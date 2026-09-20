import numpy as np
from ckd_sim.dgp import generate_mechanistic, estimate_population_alpha
from ckd_sim.models import fit_arms
from ckd_sim.metrics import evaluate_predictions

def test_gamma_zero_removes_form_recovery(model_cfg, base_params):
    p=dict(base_params); p.update({"lambda":0.8,"gamma":0.0,"beta":0.0,"theta_age":0.15,"theta_sex":0.1})
    prev=0.1111751152
    alpha=estimate_population_alpha(generate_mechanistic,p,prev,6000,n=100000)
    diffs=[]
    for r in range(8):
        tr=generate_mechanistic(5000,6100+r,p,prev,alpha=alpha)
        te=generate_mechanistic(16000,6200+r,p,prev,alpha=alpha)
        b=fit_arms(tr,te,model_cfg,6300+r,arms=["L","A0"])
        m=evaluate_predictions(te.y,b.predictions)
        diffs.append(m["A0"]["AUROC"]-m["L"]["AUROC"])
    assert abs(float(np.mean(diffs))) < 0.004
