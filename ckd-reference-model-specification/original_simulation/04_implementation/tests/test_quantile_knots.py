import numpy as np
from ckd_sim.dgp import generate_mechanistic
from ckd_sim.models import fit_arms

def test_exact_five_quantile_knots(model_cfg, base_params):
    tr=generate_mechanistic(3472,2001,base_params,0.1111751152)
    te=generate_mechanistic(1000,2002,base_params,0.1111751152)
    out=fit_arms(tr,te,model_cfg,2003,arms=["A0"])
    assert not out.failures
    observed=np.array(out.metadata["A0"]["knots"])
    expected=np.quantile(tr.baseline,np.linspace(0,1,5))
    assert observed.shape==(5,)
    assert np.allclose(observed,expected,rtol=0,atol=1e-12)
