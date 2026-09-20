import numpy as np
from sklearn.model_selection import StratifiedGroupKFold
from xgboost import XGBClassifier
from ckd_sim.seeds import child_seed64, derive_seed64, seed32_from_seed64


def test_uint64_to_library_seed_mapping_is_frozen_and_accepted():
    seed64 = derive_seed64("A004", "module", "scenario", 1, "model")
    assert seed64 > 2**32 - 1
    seed32 = seed32_from_seed64(seed64)
    assert 1 <= seed32 <= 2**32 - 2
    assert seed32 == seed32_from_seed64(seed64)
    assert child_seed64(seed64, "fold:0") == child_seed64(seed64, "fold:0")

    x = np.arange(80, dtype=float).reshape(40, 2)
    y = np.array([0, 1] * 20)
    model = XGBClassifier(n_estimators=2, max_depth=1, n_jobs=1, verbosity=0, random_state=seed32)
    model.fit(x, y)

    groups = np.arange(40)
    splitter = StratifiedGroupKFold(n_splits=2, shuffle=True, random_state=seed32)
    folds = list(splitter.split(x, y, groups))
    assert len(folds) == 2
