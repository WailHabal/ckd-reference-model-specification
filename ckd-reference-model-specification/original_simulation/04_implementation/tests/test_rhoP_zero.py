import numpy as np
from ckd_sim.dgp import generate_mechanistic

def test_rhoP_zero_construction(base_params):
    p=dict(base_params); p.update(rho_P=0.0,beta=0.0)
    d=generate_mechanistic(120000,1001,p,0.1111751152)
    cor=np.array([np.corrcoef(d.z,d.proxy[:,j])[0,1] for j in range(d.proxy.shape[1])])
    assert np.max(np.abs(cor)) < 0.012
    assert abs(np.corrcoef(d.z,d.signal)[0,1]) < 0.012
