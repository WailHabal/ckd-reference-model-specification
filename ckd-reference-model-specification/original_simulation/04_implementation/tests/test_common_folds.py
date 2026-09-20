import numpy as np
from ckd_sim.folds import synthetic_patient_ids, common_group_folds

def test_common_fold_contract():
    rng=np.random.default_rng(3001)
    y=rng.binomial(1,0.12,3472)
    pid=synthetic_patient_ids(3002)
    folds1=common_group_folds(y,pid,3003)
    folds2=common_group_folds(y,pid,3003)
    assert len(np.unique(pid))==3461
    assert len(pid)==3472
    for (a,b),(c,d) in zip(folds1,folds2):
        assert np.array_equal(a,c) and np.array_equal(b,d)
        assert not set(pid[a]).intersection(set(pid[b]))
