from sklearn.metrics import roc_auc_score, log_loss
from ckd_sim.dgp import generate_mechanistic, estimate_population_alpha
from ckd_sim.models import fit_arms

def test_oracle_recovers_known_observed_probability(model_cfg, base_params):
    p=dict(base_params); p.update({"lambda":0.9,"gamma":0.8,"beta":0.0,"theta_age":0.2,"theta_sex":-0.1,"tau_U":0.0})
    prev=0.1111751152
    alpha=estimate_population_alpha(generate_mechanistic,p,prev,8000,n=150000)
    tr=generate_mechanistic(80000,8100,p,prev,alpha=alpha)
    te=generate_mechanistic(50000,8200,p,prev,alpha=alpha)
    b=fit_arms(tr,te,model_cfg,8300,arms=["O"])
    po=b.predictions["O"]
    true=te.p_true
    assert abs(roc_auc_score(te.y,po)-roc_auc_score(te.y,true)) < 0.0015
    assert log_loss(te.y,po)-log_loss(te.y,true) < 0.0008
