from __future__ import annotations
from typing import Mapping
import math
import numpy as np


def _target_map(targets: Mapping) -> dict:
    perf = {r["model"]: r for r in targets["performance_targets"]}
    return perf


def objective_components(summary: Mapping, targets: Mapping, cfg: Mapping) -> list[dict]:
    perf = _target_map(targets)
    comps: list[dict] = []
    def add(name, observed, target, scale, weight):
        z = (float(observed) - float(target)) / float(scale)
        comps.append({"name": name, "observed": float(observed), "target": float(target),
                      "scale": float(scale), "weight": float(weight), "standardized": float(z),
                      "weighted_sq": float(weight) * z * z})

    # prevalence
    c = next(x for x in cfg["objective_components"] if x["name"] == "prevalence")
    add("prevalence", summary["prevalence"], targets["cohort"]["prevalence"], c["scale"], c["weight"])
    # AUROCs
    c = next(x for x in cfg["objective_components"] if x["name"] == "model_aurocs")
    map_arm = {"L":"L", "S":"A0", "B":"X0", "F":"X2"}
    for label, arm in map_arm.items():
        add(f"AUROC_{label}", summary["metrics"][arm]["AUROC"], perf[label]["auroc"], c["scale"], c["weight_each"])
    # contrasts
    c = next(x for x in cfg["objective_components"] if x["name"] == "ordered_contrasts")
    values = {
        "S-L": summary["metrics"]["A0"]["AUROC"] - summary["metrics"]["L"]["AUROC"],
        "B-S": summary["metrics"]["X0"]["AUROC"] - summary["metrics"]["A0"]["AUROC"],
        "F-B": summary["metrics"]["X2"]["AUROC"] - summary["metrics"]["X0"]["AUROC"],
    }
    for name, val in values.items():
        add(name, val, targets["primary_calibration_targets"]["contrasts"][name], c["scale"], c["weight_each"])
    # Brier
    c = next(x for x in cfg["objective_components"] if x["name"] == "brier_scores")
    for label, arm in map_arm.items():
        add(f"Brier_{label}", summary["metrics"][arm]["Brier"], perf[label]["brier"], c["scale"], c["weight_each"])
    # Log loss
    c = next(x for x in cfg["objective_components"] if x["name"] == "log_losses")
    for label, arm in map_arm.items():
        add(f"log_loss_{label}", summary["metrics"][arm]["log_loss"], perf[label]["log_loss"], c["scale"], c["weight_each"])
    # Bands
    c = next(x for x in cfg["objective_components"] if x["name"] == "egfr_band_event_rates")
    target_bands = {r["band"]: r for r in targets["cohort"]["egfr_bands"]}
    observed_bands = {r["band"]: r for r in summary["risk_by_egfr_band"]}
    for band, target in target_bands.items():
        p = float(target["prevalence"]); n = int(target["episodes"])
        scale = max(0.03, 2.0 * math.sqrt(max(1e-15, p * (1.0 - p) / n)))
        add(f"band_{band}", observed_bands[band]["prevalence"], p, scale, c["weight_each"])
    return comps


def objective_rms(components: list[dict]) -> float:
    numerator = sum(c["weighted_sq"] for c in components)
    denominator = sum(c["weight"] for c in components)
    return float(math.sqrt(numerator / denominator))


def hard_acceptance(summary: Mapping, targets: Mapping, cfg: Mapping, rms: float) -> dict:
    h = cfg["hard_acceptance"]
    perf_t = {r["model"]: r for r in targets["performance_targets"]}
    map_arm = {"L":"L", "S":"A0", "B":"X0", "F":"X2"}
    auroc_errors = {label: abs(summary["metrics"][arm]["AUROC"] - perf_t[label]["auroc"])
                    for label, arm in map_arm.items()}
    contrast_obs = {
        "S-L": summary["metrics"]["A0"]["AUROC"] - summary["metrics"]["L"]["AUROC"],
        "B-S": summary["metrics"]["X0"]["AUROC"] - summary["metrics"]["A0"]["AUROC"],
        "F-B": summary["metrics"]["X2"]["AUROC"] - summary["metrics"]["X0"]["AUROC"],
    }
    contrast_errors = {k: abs(v - targets["primary_calibration_targets"]["contrasts"][k])
                       for k, v in contrast_obs.items()}
    ordering = {
        "S>L": summary["metrics"]["A0"]["AUROC"] > summary["metrics"]["L"]["AUROC"],
        "S>B": summary["metrics"]["A0"]["AUROC"] > summary["metrics"]["X0"]["AUROC"],
        "F>B": summary["metrics"]["X2"]["AUROC"] > summary["metrics"]["X0"]["AUROC"],
    }
    checks = {
        "prevalence": abs(summary["prevalence"] - targets["cohort"]["prevalence"]) <= float(h["absolute_prevalence_error_max"]),
        "aurocs": all(v <= float(h["absolute_each_auroc_error_max"]) for v in auroc_errors.values()),
        "contrasts": all(v <= float(h["absolute_each_ordered_contrast_error_max"]) for v in contrast_errors.values()),
        "objective": rms <= float(h["normalized_objective_rms_max"]),
        "ordering": all(ordering.values()),
    }
    return {"pass": all(checks.values()), "checks": checks, "auroc_errors": auroc_errors,
            "contrast_errors": contrast_errors, "ordering": ordering, "rms": float(rms)}
