import numpy as np

def test_ordered_decomposition_machine_precision():
    rng=np.random.default_rng(4001)
    vals={k:float(v) for k,v in zip(["L","A0","X0","X1","X2"],rng.normal(size=5))}
    lhs=vals["X2"]-vals["L"]
    rhs=(vals["A0"]-vals["L"])+(vals["X0"]-vals["A0"])+(vals["X1"]-vals["X0"])+(vals["X2"]-vals["X1"])
    assert abs(lhs-rhs) < 1e-15
