from __future__ import annotations
from dataclasses import asdict
import copy
import json
from pathlib import Path
from typing import Any, Mapping, Sequence
import numpy as np
import yaml

from .bootstrap import paired_patient_cluster_bootstrap
from .decisions import assign_decision_state
from .dgp import SimData, generate_anchor, generate_mechanistic, population_alpha_mechanistic
from .folds import common_group_folds, synthetic_patient_ids
from .metrics import evaluate_predictions, factorial_interactions, ordered_contrasts
from .models import fit_arms
from .scenarios import ScenarioDefinition
from .seeds import child_seed64


ARMS = ["L", "A0", "A1", "A2", "X0", "X1", "X2", "O"]
METRICS = ["AUROC", "AUPRC", "Brier", "log_loss"]
NET_BENEFIT_THRESHOLDS = [0.05, 0.10, 0.20]


def subset_data(data: SimData, index: np.ndarray) -> SimData:
    idx = np.asarray(index, dtype=int)
    def take_optional(value):
        return None if value is None else value[idx]
    return SimData(
        baseline=data.baseline[idx], z=data.z[idx], age_std=data.age_std[idx], sex=data.sex[idx],
        proxy=data.proxy[idx], noise=data.noise[idx], signal=data.signal[idx], w=data.w[idx],
        y=data.y[idx], p_true=data.p_true[idx], alpha=float(data.alpha),
        raw_egfr=take_optional(data.raw_egfr), raw_age=take_optional(data.raw_age),
        oracle_terms=take_optional(data.oracle_terms),
    )


def scenario_params(scenario: ScenarioDefinition, anchor: Mapping[str, Any] | None = None) -> dict[str, Any]:
    if scenario.generator == "empirical_anchor":
        if anchor is None:
            raise ValueError("anchor object required")
        params = dict(anchor["parameters"])
        params.update(
            n_proxy=scenario.n_proxy, n_noise=scenario.n_noise,
            rho_P=scenario.rho_P, rho_ZS=scenario.rho_ZS, rho_W=scenario.rho_W,
            missingness=scenario.missingness,
            missingness_target_rate=scenario.missingness_target_rate,
            missingness_mar_slope=scenario.missingness_mar_slope,
        )
        return params
    return {
        "lambda": float(scenario.lambda_value),
        "gamma": float(scenario.gamma),
        "baseline_shape": scenario.baseline_shape,
        "theta_age": scenario.theta_age,
        "theta_sex": scenario.theta_sex,
        "sex_prevalence": scenario.sex_prevalence,
        "beta": scenario.beta,
        "rho_P": scenario.rho_P,
        "rho_ZS": scenario.rho_ZS,
        "rho_W": scenario.rho_W,
        "n_proxy": scenario.n_proxy,
        "n_noise": scenario.n_noise,
        "missingness": scenario.missingness,
        "missingness_target_rate": scenario.missingness_target_rate,
        "missingness_mar_slope": scenario.missingness_mar_slope,
    }


def load_execution_objects(package: Path) -> dict[str, Any]:
    return {
        "model": yaml.safe_load((package / "03_protocol/model_definitions.yaml").read_text()),
        "decision": yaml.safe_load((package / "03_protocol/decision_rules.yaml").read_text()),
        "contract": yaml.safe_load((package / "03_protocol/execution_contract.yaml").read_text()),
        "targets": json.loads((package / "02_empirical/empirical_calibration_targets_v1.0.json").read_text()),
        "anchor": json.loads((package / "05_anchor/empirical_anchor_parameters_v1.1.0.json").read_text()),
    }


def scenario_alpha(scenario: ScenarioDefinition, objects: Mapping[str, Any]) -> float:
    if scenario.generator == "empirical_anchor":
        return float(objects["anchor"]["alpha"])
    params = scenario_params(scenario)
    return population_alpha_mechanistic(params, scenario.prevalence, nodes=80, tol=1e-12)


def generate_data(scenario: ScenarioDefinition, n: int, seed: int, alpha: float,
                  objects: Mapping[str, Any]) -> SimData:
    params = scenario_params(scenario, objects["anchor"])
    if scenario.generator == "empirical_anchor":
        return generate_anchor(int(n), int(seed), params, objects["targets"], alpha=float(alpha))
    return generate_mechanistic(int(n), int(seed), params, scenario.prevalence, alpha=float(alpha))


def model_config_for_scenario(objects: Mapping[str, Any], scenario: ScenarioDefinition,
                              xgboost_n_estimators_override: int | None = None) -> dict[str, Any]:
    cfg = copy.deepcopy(objects["model"])
    cfg["spline_implementation"]["n_knots"] = int(scenario.spline_n_knots)
    if xgboost_n_estimators_override is not None:
        cfg["xgboost"]["n_estimators"] = int(xgboost_n_estimators_override)
    return cfg


def oracle_adequacy(metrics: Mapping[str, Mapping[str, float]]) -> dict[str, Any]:
    gap = float(metrics["O"]["AUROC"] - metrics["A0"]["AUROC"])
    ll_num = float(metrics["A0"]["log_loss"] - metrics["O"]["log_loss"])
    ll_den = float(metrics["L"]["log_loss"] - metrics["O"]["log_loss"])
    bs_num = float(metrics["A0"]["Brier"] - metrics["O"]["Brier"])
    bs_den = float(metrics["L"]["Brier"] - metrics["O"]["Brier"])
    ll_ratio = float(ll_num / ll_den) if ll_den > 0.0001 else None
    bs_ratio = float(bs_num / bs_den) if bs_den > 0.0001 else None
    ll_pass = (ll_ratio <= 0.05) if ll_ratio is not None else (ll_num <= 0.001)
    bs_pass = (bs_ratio <= 0.05) if bs_ratio is not None else (bs_num <= 0.0005)
    denom = float(metrics["O"]["AUROC"] - metrics["L"]["AUROC"])
    fraction = float((metrics["A0"]["AUROC"] - metrics["L"]["AUROC"]) / denom) if abs(denom) > 1e-12 else None
    adequate = bool(gap <= 0.002 and ll_pass and bs_pass)
    return {
        "AUROC_O-A0": gap,
        "log_loss_numerator": ll_num,
        "log_loss_denominator": ll_den,
        "log_loss_regret": ll_ratio,
        "Brier_numerator": bs_num,
        "Brier_denominator": bs_den,
        "Brier_regret": bs_ratio,
        "AUROC_fraction_recovered": fraction,
        "spline_adequate": adequate,
        "classification": "spline-adequate" if adequate else "spline-inadequate",
    }


def performance_layer(scenario: ScenarioDefinition, seeds: Mapping[str, int], alpha: float,
                      objects: Mapping[str, Any], profile: Mapping[str, Any]) -> dict[str, Any]:
    n_train = int(profile.get("performance_training_n", scenario.performance_training_n))
    n_eval = int(profile.get("performance_evaluation_n", scenario.performance_evaluation_n))
    train = generate_data(scenario, n_train, int(seeds["performance_train_seed64"]), alpha, objects)
    test = generate_data(scenario, n_eval, int(seeds["performance_evaluation_seed64"]), alpha, objects)
    model_cfg = model_config_for_scenario(objects, scenario, profile.get("xgboost_n_estimators"))
    bundle = fit_arms(train, test, model_cfg, int(seeds["model_seed64"]), arms=ARMS)
    if bundle.failures or set(bundle.predictions) != set(ARMS):
        raise RuntimeError(f"performance model failure: {bundle.failures}")
    metrics = evaluate_predictions(test.y, bundle.predictions, include_calibration=True,
                                   net_benefit_thresholds=NET_BENEFIT_THRESHOLDS)
    contrasts: dict[str, dict[str, float]] = {}
    for metric in METRICS:
        orient = metric in {"Brier", "log_loss"}
        values = ordered_contrasts(metrics, metric, orient=orient)
        values.update(factorial_interactions(metrics, metric, orient=orient))
        contrasts[metric] = values
    return {
        "training_n": n_train,
        "evaluation_n": n_eval,
        "observed_training_prevalence": float(train.y.mean()),
        "observed_evaluation_prevalence": float(test.y.mean()),
        "metrics": metrics,
        "contrasts": contrasts,
        "AUROC_contrasts": contrasts["AUROC"],
        "oracle_adequacy": oracle_adequacy(metrics),
        "model_metadata": bundle.metadata,
    }


def oof_predictions(scenario: ScenarioDefinition, seeds: Mapping[str, int], alpha: float,
                    objects: Mapping[str, Any], profile: Mapping[str, Any]) -> tuple[SimData, np.ndarray, dict[str, np.ndarray], dict]:
    episodes = int(profile.get("study_episodes", scenario.study_episodes))
    patients = int(profile.get("study_patients", max(2, episodes - int(np.floor(episodes * 11.0 / 3472.0 + 0.5)))))
    folds_n = int(profile.get("folds", 5))
    data = generate_data(scenario, episodes, int(seeds["study_data_seed64"]), alpha, objects)
    pid = synthetic_patient_ids(int(seeds["cluster_seed64"]), episodes, patients)
    folds = common_group_folds(data.y, pid, int(seeds["fold_seed64"]), n_splits=folds_n)
    predictions = {arm: np.full(episodes, np.nan, dtype=float) for arm in ARMS}
    fold_meta = []
    model_cfg = model_config_for_scenario(objects, scenario, profile.get("xgboost_n_estimators"))
    for fold_id, (tr_idx, te_idx) in enumerate(folds):
        train = subset_data(data, tr_idx)
        test = subset_data(data, te_idx)
        fold_seed = child_seed64(int(seeds["model_seed64"]), f"oof_fold:{fold_id}")
        bundle = fit_arms(train, test, model_cfg, fold_seed, arms=ARMS)
        if bundle.failures or set(bundle.predictions) != set(ARMS):
            raise RuntimeError(f"OOF fold {fold_id} model failure: {bundle.failures}")
        for arm in ARMS:
            predictions[arm][te_idx] = bundle.predictions[arm]
        fold_meta.append({"fold": fold_id, "training_rows": int(tr_idx.size), "test_rows": int(te_idx.size), "metadata": bundle.metadata})
    if any(not np.isfinite(p).all() for p in predictions.values()):
        raise RuntimeError("OOF predictions contain missing or non-finite values")
    return data, pid, predictions, {"folds": fold_meta, "fold_count": folds_n, "patients": patients, "episodes": episodes}


def decision_layer(scenario: ScenarioDefinition, seeds: Mapping[str, int], alpha: float,
                   objects: Mapping[str, Any], profile: Mapping[str, Any]) -> dict[str, Any] | None:
    if not scenario.decision_layer:
        return None
    data, pid, predictions, metadata = oof_predictions(scenario, seeds, alpha, objects, profile)
    metrics = evaluate_predictions(data.y, predictions, include_calibration=True,
                                   net_benefit_thresholds=NET_BENEFIT_THRESHOLDS)
    bootstrap_reps = int(profile.get("bootstrap_replicates", 2000))
    bootstrap = paired_patient_cluster_bootstrap(
        data.y, predictions, pid, int(seeds["bootstrap_seed64"]), bootstrap_reps,
        NET_BENEFIT_THRESHOLDS, minimum_valid_fraction=0.95,
    )
    state = assign_decision_state(bootstrap, NET_BENEFIT_THRESHOLDS, worthwhileness=0.020)
    return {
        **state,
        "OOF_metrics": metrics,
        "bootstrap": bootstrap,
        "metadata": metadata,
        "observed_prevalence": float(data.y.mean()),
    }


def run_replicate(package: Path, scenario: ScenarioDefinition, replicate_id: int,
                  replacement_index: int, seeds: Mapping[str, int], profile: Mapping[str, Any]) -> dict[str, Any]:
    objects = load_execution_objects(package)
    alpha = scenario_alpha(scenario, objects)
    perf = performance_layer(scenario, seeds, alpha, objects, profile)
    decision = decision_layer(scenario, seeds, alpha, objects, profile)
    return {
        "schema_version": "1.2.0",
        "status": "valid",
        "module": scenario.module,
        "scenario_id": scenario.scenario_id,
        "scenario_definition_sha256": scenario.definition_sha256,
        "replicate_id": int(replicate_id),
        "replacement_index": int(replacement_index),
        "seed_branch": str(profile["seed_branch"]),
        "seeds": {k: int(v) for k, v in seeds.items()},
        "alpha": float(alpha),
        "performance": perf,
        "decision": decision,
    }
