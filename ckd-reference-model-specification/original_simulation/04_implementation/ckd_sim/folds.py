from __future__ import annotations
import numpy as np
from sklearn.model_selection import StratifiedGroupKFold
from .seeds import seed32_from_seed64


def synthetic_patient_ids(seed: int, n_episodes: int = 3472, n_patients: int = 3461) -> np.ndarray:
    if n_episodes < n_patients:
        raise ValueError("episodes must be >= patients")
    rng = np.random.default_rng(int(seed))
    ids = np.arange(n_patients, dtype=int)
    extra_count = n_episodes - n_patients
    if extra_count > n_patients:
        raise ValueError("A-004 cluster constructor permits at most one duplicate episode per patient")
    extra = rng.choice(ids, size=extra_count, replace=False) if extra_count else np.array([], dtype=int)
    pid = np.concatenate([ids, extra])
    rng.shuffle(pid)
    return pid


def common_group_folds(y: np.ndarray, pid: np.ndarray, seed: int, n_splits: int = 5):
    seed32 = seed32_from_seed64(int(seed))
    splitter = StratifiedGroupKFold(n_splits=int(n_splits), shuffle=True, random_state=seed32)
    x = np.zeros((len(y), 1))
    folds = [(tr.copy(), te.copy()) for tr, te in splitter.split(x, y, groups=pid)]
    seen = np.zeros(len(y), dtype=int)
    for _, te in folds:
        seen[te] += 1
    if not np.all(seen == 1):
        raise RuntimeError("OOF fold construction did not assign every row exactly once")
    return folds
