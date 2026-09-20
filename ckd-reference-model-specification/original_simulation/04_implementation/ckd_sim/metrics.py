from __future__ import annotations
from typing import Mapping, Optional
import warnings
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score


def calibration_intercept_slope(y: np.ndarray, p: np.ndarray, sample_weight: Optional[np.ndarray] = None) -> tuple[float, float]:
    p = np.clip(np.asarray(p, dtype=float), 1e-8, 1.0 - 1e-8)
    lp = np.log(p / (1.0 - p)).reshape(-1, 1)
    try:
        model = LogisticRegression(
            solver="lbfgs", C=float("inf"), l1_ratio=0.0,
            max_iter=10000, tol=1e-9
        )
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=FutureWarning, module="sklearn")
            warnings.filterwarnings("ignore", category=UserWarning, module="sklearn")
            model.fit(lp, y, sample_weight=sample_weight)
        return float(model.intercept_[0]), float(model.coef_[0, 0])
    except Exception:
        return float("nan"), float("nan")


def net_benefit(y: np.ndarray, p: np.ndarray, threshold: float, sample_weight: Optional[np.ndarray] = None) -> float:
    pred = np.asarray(p) >= float(threshold)
    y = np.asarray(y)
    weights = np.ones(y.size, dtype=float) if sample_weight is None else np.asarray(sample_weight, dtype=float)
    denominator = float(weights.sum())
    if denominator <= 0:
        return float("nan")
    tp = float(weights[pred & (y == 1)].sum())
    fp = float(weights[pred & (y == 0)].sum())
    return float(tp / denominator - fp / denominator * float(threshold) / (1.0 - float(threshold)))


def evaluate_predictions(y: np.ndarray, predictions: Mapping[str, np.ndarray],
                         include_calibration: bool = False,
                         net_benefit_thresholds: Optional[list[float]] = None,
                         sample_weight: Optional[np.ndarray] = None) -> dict[str, dict]:
    out: dict[str, dict] = {}
    y = np.asarray(y)
    for arm, p_raw in predictions.items():
        p = np.asarray(p_raw, dtype=float)
        if p.shape[0] != y.shape[0] or not np.isfinite(p).all():
            raise ValueError(f"invalid prediction vector for {arm}")
        row = {
            "AUROC": float(roc_auc_score(y, p, sample_weight=sample_weight)),
            "AUPRC": float(average_precision_score(y, p, sample_weight=sample_weight)),
            "Brier": float(brier_score_loss(y, p, sample_weight=sample_weight)),
            "log_loss": float(log_loss(y, p, labels=[0, 1], sample_weight=sample_weight)),
        }
        if include_calibration:
            ci, cs = calibration_intercept_slope(y, p, sample_weight=sample_weight)
            row["calibration_intercept"] = ci
            row["calibration_slope"] = cs
        for threshold in net_benefit_thresholds or []:
            row[f"net_benefit_{threshold:g}"] = net_benefit(y, p, threshold, sample_weight=sample_weight)
        out[arm] = row
    return out


def oriented(metric: str, value: float) -> float:
    return -float(value) if metric in {"Brier", "log_loss"} else float(value)


def contrast(metrics: Mapping[str, Mapping[str, float]], left: str, right: str,
             metric: str = "AUROC", orient: bool = False) -> float:
    a = metrics[left][metric]
    b = metrics[right][metric]
    return oriented(metric, a) - oriented(metric, b) if orient else float(a) - float(b)


def ordered_contrasts(metrics: Mapping[str, Mapping[str, float]], metric: str = "AUROC", orient: bool = False) -> dict[str, float]:
    return {
        "A0-L": contrast(metrics, "A0", "L", metric, orient),
        "X0-A0": contrast(metrics, "X0", "A0", metric, orient),
        "X1-X0": contrast(metrics, "X1", "X0", metric, orient) if "X1" in metrics else float("nan"),
        "X2-X1": contrast(metrics, "X2", "X1", metric, orient) if "X1" in metrics and "X2" in metrics else float("nan"),
        "A1-A0": contrast(metrics, "A1", "A0", metric, orient) if "A1" in metrics else float("nan"),
        "A2-A1": contrast(metrics, "A2", "A1", metric, orient) if "A1" in metrics and "A2" in metrics else float("nan"),
    }


def factorial_interactions(metrics: Mapping[str, Mapping[str, float]], metric: str = "AUROC", orient: bool = False) -> dict[str, float]:
    return {
        "proxy_interaction": contrast(metrics, "X1", "X0", metric, orient) - contrast(metrics, "A1", "A0", metric, orient),
        "signal_interaction": contrast(metrics, "X2", "X1", metric, orient) - contrast(metrics, "A2", "A1", metric, orient),
    }


def risk_by_egfr_band(raw_egfr: np.ndarray, y: np.ndarray) -> list[dict]:
    edges = [5.0, 30.0, 45.0, 60.0, 75.0, 90.0, 120.0, 250.0]
    labels = ["5-<30", "30-<45", "45-<60", "60-<75", "75-<90", "90-<120", "120-<250"]
    rows = []
    for lo, hi, label in zip(edges[:-1], edges[1:], labels):
        mask = (raw_egfr >= lo) & (raw_egfr < hi)
        n = int(mask.sum())
        events = int(y[mask].sum())
        rows.append({"band": label, "episodes": n, "events": events,
                     "prevalence": float(events / n) if n else float("nan")})
    return rows
