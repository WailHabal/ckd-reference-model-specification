from ckd_sim.dgp import generate_mechanistic
from ckd_sim.models import fit_arms

def test_all_eight_arms_and_information_sets(model_cfg, base_params):
    tr=generate_mechanistic(1000,9001,base_params,0.1111751152)
    te=generate_mechanistic(1500,9002,base_params,0.1111751152)
    b=fit_arms(tr,te,model_cfg,9003)
    assert not b.failures
    assert set(b.predictions)=={"L","A0","A1","A2","X0","X1","X2","O"}
    assert b.metadata["A1"]["n_features"] < b.metadata["A2"]["n_features"]
    assert b.metadata["X1"]["n_features"] < b.metadata["X2"]["n_features"]
