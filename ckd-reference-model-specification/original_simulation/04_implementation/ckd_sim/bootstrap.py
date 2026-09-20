from __future__ import annotations
from collections import defaultdict
from typing import Mapping, Sequence
import numpy as np
from .metrics import evaluate_predictions


def _point_contrasts(metrics: Mapping[str, Mapping[str, float]], thresholds: Sequence[float]) -> dict[str, float]:
    out: dict[str, float] = {}
    for comparator in ("L", "A0"):
        out[f"AUROC_X2-{comparator}"] = float(metrics["X2"]["AUROC"] - metrics[comparator]["AUROC"])
    out["AUPRC_X2-A0"] = float(metrics["X2"]["AUPRC"] - metrics["A0"]["AUPRC"])
    out["Brier_oriented_X2-A0"] = float(metrics["A0"]["Brier"] - metrics["X2"]["Brier"])
    out["log_loss_oriented_X2-A0"] = float(metrics["A0"]["log_loss"] - metrics["X2"]["log_loss"])
    for threshold in thresholds:
        key = f"net_benefit_{threshold:g}"
        out[f"NB{threshold:g}_X2-A0"] = float(metrics["X2"][key] - metrics["A0"][key])
    return out


def paired_patient_cluster_bootstrap(y: np.ndarray, predictions: Mapping[str, np.ndarray],
                                     patient_ids: np.ndarray, seed: int, replicates: int,
                                     thresholds: Sequence[float],
                                     minimum_valid_fraction: float = 0.95) -> dict:
    """Paired nonparametric patient-cluster bootstrap using multiplicity weights."""
    y = np.asarray(y, dtype=int)
    pid = np.asarray(patient_ids)
    unique, inverse = np.unique(pid, return_inverse=True)
    n_clusters = unique.size
    if n_clusters < 2:
        raise ValueError("patient-cluster bootstrap requires at least two clusters")
    required_arms = {"L", "A0", "X2"}
    if not required_arms.issubset(predictions):
        raise KeyError(f"bootstrap missing arms: {required_arms - set(predictions)}")
    point_metrics = evaluate_predictions(
        y, {a: predictions[a] for a in sorted(required_arms)},
        include_calibration=False, net_benefit_thresholds=list(thresholds),
    )
    point = _point_contrasts(point_metrics, thresholds)
    draws: dict[str, list[float]] = defaultdict(list)
    rng = np.random.default_rng(int(seed))
    invalid = 0
    for _ in range(int(replicates)):
        sampled = rng.integers(0, n_clusters, size=n_clusters)
        counts = np.bincount(sampled, minlength=n_clusters).astype(float)
        weights = counts[inverse]
        weighted_events = float(weights[y == 1].sum())
        weighted_nonevents = float(weights[y == 0].sum())
        if weighted_events <= 0.0 or weighted_nonevents <= 0.0:
            invalid += 1
            continue
        try:
            metrics = evaluate_predictions(
                y, {a: predictions[a] for a in sorted(required_arms)},
                include_calibration=False, net_benefit_thresholds=list(thresholds),
                sample_weight=weights,
            )
            values = _point_contrasts(metrics, thresholds)
            if not all(np.isfinite(v) for v in values.values()):
                invalid += 1
                continue
            for key, value in values.items():
                draws[key].append(float(value))
        except Exception:
            invalid += 1
    valid = int(replicates) - invalid
    if valid < int(np.ceil(float(minimum_valid_fraction) * int(replicates))):
        raise RuntimeError(f"only {valid}/{replicates} valid patient-cluster bootstrap draws")
    intervals = {}
    for key in point:
        values = np.asarray(draws[key], dtype=float)
        intervals[key] = {
            "point": float(point[key]),
            "lower": float(np.quantile(values, 0.025)),
            "upper": float(np.quantile(values, 0.975)),
            "bootstrap_mean": float(values.mean()),
            "bootstrap_sd": float(values.std(ddof=1)) if values.size > 1 else 0.0,
        }
    return {
        "replicates_requested": int(replicates),
        "valid_draws": valid,
        "invalid_draws": invalid,
        "minimum_valid_fraction": float(minimum_valid_fraction),
        "intervals": intervals,
    }
