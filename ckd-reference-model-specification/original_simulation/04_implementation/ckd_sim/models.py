from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable, Mapping, Optional
import warnings
import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler, SplineTransformer
from xgboost import XGBClassifier
from .dgp import SimData, h2
from .seeds import seed32_from_seed64


class LogisticConvergenceError(RuntimeError):
    pass


@dataclass
class PredictionBundle:
    predictions: dict[str, np.ndarray]
    metadata: dict[str, dict]
    failures: list[dict]


def _continuous_and_sex(data: SimData, arm: str) -> tuple[np.ndarray, np.ndarray, int]:
    base = [data.baseline.reshape(-1, 1), data.age_std.reshape(-1, 1)]
    panel_start = 2
    if arm in {"A1", "X1", "A2", "X2"}:
        base.extend([data.proxy, data.noise])
    if arm in {"A2", "X2"}:
        base.append(data.signal.reshape(-1, 1))
    return np.column_stack(base), data.sex.reshape(-1, 1), panel_start


def _fit_logistic(train_cont: np.ndarray, train_sex: np.ndarray, y: np.ndarray,
                  test_cont: np.ndarray, test_sex: np.ndarray, cfg: Mapping,
                  unpenalized: bool = False, seed32: int = 1) -> tuple[np.ndarray, dict]:
    imputer = SimpleImputer(strategy="median", add_indicator=True)
    tr_imp = imputer.fit_transform(train_cont)
    te_imp = imputer.transform(test_cont)
    scaler = StandardScaler()
    tr_scaled = scaler.fit_transform(tr_imp)
    te_scaled = scaler.transform(te_imp)
    xtr = np.column_stack([tr_scaled, train_sex])
    xte = np.column_stack([te_scaled, test_sex])
    kwargs = dict(
        solver=str(cfg["solver"]), max_iter=int(cfg["max_iter"]),
        tol=float(cfg["tol"]), fit_intercept=bool(cfg["fit_intercept"]),
        random_state=int(seed32),
    )
    kwargs["l1_ratio"] = 0.0
    kwargs["C"] = float("inf") if unpenalized else float(cfg["C"])

    def fit_once(local_kwargs: dict) -> tuple[LogisticRegression, bool]:
        model = LogisticRegression(**local_kwargs)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ConvergenceWarning)
            model.fit(xtr, y)
        warned = any(issubclass(w.category, ConvergenceWarning) for w in caught)
        return model, warned

    model, warned = fit_once(kwargs)
    retry = bool(warned)
    if retry:
        retry_kwargs = dict(kwargs)
        retry_kwargs["max_iter"] = 10000
        model, warned_again = fit_once(retry_kwargs)
        if warned_again:
            raise LogisticConvergenceError("lbfgs emitted ConvergenceWarning after the frozen one-retry policy")
    pred = model.predict_proba(xte)[:, 1]
    if not np.isfinite(pred).all():
        raise FloatingPointError("non-finite logistic probabilities")
    indicator_features = int(getattr(imputer, "indicator_", None).features_.size) if getattr(imputer, "indicator_", None) is not None else 0
    return pred, {
        "retry": retry,
        "n_features": int(xtr.shape[1]),
        "missingness_indicator_features": indicator_features,
        "coef": model.coef_.ravel().tolist(),
        "intercept": model.intercept_.ravel().tolist(),
        "seed32": int(seed32),
    }


def _spline_design(train: SimData, test: SimData, arm: str, spline_cfg: Mapping):
    spline = SplineTransformer(
        n_knots=int(spline_cfg["n_knots"]), knots=str(spline_cfg["knots"]),
        degree=int(spline_cfg["degree"]), include_bias=bool(spline_cfg["include_bias"]),
        extrapolation=str(spline_cfg["extrapolation"])
    )
    btr = spline.fit_transform(train.baseline.reshape(-1, 1))
    bte = spline.transform(test.baseline.reshape(-1, 1))
    cont_tr = [btr, train.age_std.reshape(-1, 1)]
    cont_te = [bte, test.age_std.reshape(-1, 1)]
    if arm in {"A1", "A2"}:
        cont_tr.extend([train.proxy, train.noise])
        cont_te.extend([test.proxy, test.noise])
    if arm == "A2":
        cont_tr.append(train.signal.reshape(-1, 1))
        cont_te.append(test.signal.reshape(-1, 1))
    t = spline.bsplines_[0].t
    degree = int(spline_cfg["degree"])
    original_knots = t[degree:-degree].copy()
    return np.column_stack(cont_tr), np.column_stack(cont_te), spline, original_knots


def _xgb_design(train: SimData, test: SimData, arm: str) -> tuple[np.ndarray, np.ndarray, int]:
    tr_cont, tr_sex, panel_start = _continuous_and_sex(train, arm)
    te_cont, te_sex, _ = _continuous_and_sex(test, arm)
    if tr_cont.shape[1] != te_cont.shape[1]:
        raise ValueError("XGBoost train/test feature mismatch")
    if arm in {"X1", "X2"}:
        panel_cols = np.arange(panel_start, tr_cont.shape[1], dtype=int)
        missing_cols = panel_cols[np.isnan(tr_cont[:, panel_cols]).any(axis=0)]
    else:
        missing_cols = np.array([], dtype=int)
    if missing_cols.size:
        tr_ind = np.isnan(tr_cont[:, missing_cols]).astype(float)
        te_ind = np.isnan(te_cont[:, missing_cols]).astype(float)
        xtr = np.column_stack([tr_cont, tr_sex, tr_ind])
        xte = np.column_stack([te_cont, te_sex, te_ind])
    else:
        xtr = np.column_stack([tr_cont, tr_sex])
        xte = np.column_stack([te_cont, te_sex])
    return xtr, xte, int(missing_cols.size)


def _fit_xgb(train: SimData, test: SimData, arm: str, cfg: Mapping, seed32: int):
    xtr, xte, n_indicators = _xgb_design(train, test, arm)
    params = dict(cfg)
    params["random_state"] = int(seed32)
    model = XGBClassifier(**params)
    model.fit(xtr, train.y)
    pred = model.predict_proba(xte)[:, 1]
    if not np.isfinite(pred).all():
        raise FloatingPointError("non-finite XGBoost probabilities")
    return pred, {"n_features": int(xtr.shape[1]), "missingness_indicator_features": n_indicators, "seed32": int(seed32)}


def fit_arms(train: SimData, test: SimData, config: Mapping, seed: int,
             arms: Optional[Iterable[str]] = None) -> PredictionBundle:
    requested = list(arms) if arms is not None else ["L", "A0", "A1", "A2", "X0", "X1", "X2", "O"]
    preds: dict[str, np.ndarray] = {}
    meta: dict[str, dict] = {}
    failures: list[dict] = []
    logistic_cfg = config["logistic"]
    spline_cfg = config["spline_implementation"]
    xgb_cfg = config["xgboost"]
    base_seed64 = int(seed)

    for arm in requested:
        arm_seed32 = seed32_from_seed64(base_seed64)
        try:
            if arm == "L":
                tr_cont = np.column_stack([train.baseline, train.age_std])
                te_cont = np.column_stack([test.baseline, test.age_std])
                preds[arm], meta[arm] = _fit_logistic(tr_cont, train.sex[:, None], train.y,
                                                       te_cont, test.sex[:, None], logistic_cfg, seed32=arm_seed32)
            elif arm in {"A0", "A1", "A2"}:
                tr_cont, te_cont, _, knots = _spline_design(train, test, arm, spline_cfg)
                preds[arm], meta[arm] = _fit_logistic(tr_cont, train.sex[:, None], train.y,
                                                       te_cont, test.sex[:, None], logistic_cfg, seed32=arm_seed32)
                meta[arm]["knots"] = knots.tolist()
            elif arm in {"X0", "X1", "X2"}:
                preds[arm], meta[arm] = _fit_xgb(train, test, arm, xgb_cfg, arm_seed32)
            elif arm == "O":
                tr_oracle = train.oracle_terms if train.oracle_terms is not None else np.column_stack([train.z, h2(train.z)])
                te_oracle = test.oracle_terms if test.oracle_terms is not None else np.column_stack([test.z, h2(test.z)])
                tr_cont = np.column_stack([tr_oracle, train.age_std])
                te_cont = np.column_stack([te_oracle, test.age_std])
                preds[arm], meta[arm] = _fit_logistic(tr_cont, train.sex[:, None], train.y,
                                                       te_cont, test.sex[:, None], logistic_cfg,
                                                       unpenalized=True, seed32=arm_seed32)
            elif arm == "O_signal":
                tr_oracle = train.oracle_terms if train.oracle_terms is not None else np.column_stack([train.z, h2(train.z)])
                te_oracle = test.oracle_terms if test.oracle_terms is not None else np.column_stack([test.z, h2(test.z)])
                tr_cont = np.column_stack([tr_oracle, train.age_std, train.w])
                te_cont = np.column_stack([te_oracle, test.age_std, test.w])
                preds[arm], meta[arm] = _fit_logistic(tr_cont, train.sex[:, None], train.y,
                                                       te_cont, test.sex[:, None], logistic_cfg,
                                                       unpenalized=True, seed32=arm_seed32)
            else:
                raise KeyError(f"Unknown arm: {arm}")
        except Exception as exc:
            failures.append({"arm": arm, "type": type(exc).__name__, "message": str(exc)})
    return PredictionBundle(preds, meta, failures)
