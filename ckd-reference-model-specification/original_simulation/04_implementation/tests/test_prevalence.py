from ckd_sim.dgp import generate_mechanistic

def test_prevalence_intercept(base_params):
    target=0.1111751152
    d=generate_mechanistic(150000,5001,base_params,target,generate_y=False)
    assert abs(d.p_true.mean()-target) < 2e-9
