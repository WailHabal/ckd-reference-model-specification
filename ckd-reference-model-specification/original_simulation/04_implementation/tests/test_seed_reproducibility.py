from ckd_sim.seeds import derive_seed64, derive_seed32

def test_seed_reproducibility_and_namespace_separation():
    args=("MASTER","final","g0_b0",17,"train")
    assert derive_seed64(*args)==derive_seed64(*args)
    assert derive_seed64("MASTER","calibration","g0_b0",17,"train") != derive_seed64(*args)
    s=derive_seed32(*args)
    assert 0 < s < 2**32
