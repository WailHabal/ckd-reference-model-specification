#!/usr/bin/env python3
"""Validate the frozen v1.1.0 machine-readable simulation contract."""
from __future__ import annotations
import json
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
PROTO = ROOT / "03_protocol"

def load_yaml(name: str):
    return yaml.safe_load((PROTO / name).read_text(encoding="utf-8"))

def main() -> None:
    protocol = load_yaml("simulation_protocol.yaml")
    models = load_yaml("model_definitions.yaml")
    grid = load_yaml("scenario_grid.yaml")
    calibration = load_yaml("anchor_calibration.yaml")
    decisions = load_yaml("decision_rules.yaml")
    figures = load_yaml("figure_specifications.yaml")
    seeds = json.loads((PROTO / "seed_registry.json").read_text(encoding="utf-8"))
    final_registry = json.loads((ROOT / "06_seeds" / "final_seed_registry_v1.1.0.json").read_text(encoding="utf-8"))

    assert protocol["version"] == "1.1.0"
    assert protocol["status"] == "FROZEN AFTER IMPLEMENTATION TESTS; BEFORE ANCHOR CONFIRMATION AND FINAL SCIENTIFIC EXECUTION"
    assert protocol["monte_carlo"] == {
        "minimum_replicates": 100,
        "batch_size": 50,
        "maximum_replicates": 1000,
        "stop_when_all": [
            "MCSE of every primary mean AUROC contrast <=0.001",
            "MCSE of every primary decision probability <=0.01",
            "MCSE of oracle AUROC gap <=0.0005",
        ],
        "if_not_met": "report maximum-run MCSE and flag imprecision; do not extend after seeing effect direction",
    }

    spline = models["spline_implementation"]
    assert spline == {
        "library": "scikit-learn",
        "class": "SplineTransformer",
        "n_knots": 5,
        "knots": "quantile",
        "degree": 3,
        "include_bias": False,
        "extrapolation": "constant",
        "definition": spline["definition"],
    }
    assert "training data only" in spline["definition"]

    arms = {arm["id"] for arm in models["arms"]}
    assert arms == {"L", "A0", "A1", "A2", "X0", "X1", "X2", "O"}
    xgb = models["xgboost"]
    expected_xgb = {
        "n_estimators": 350, "max_depth": 3, "learning_rate": 0.05,
        "subsample": 0.8, "colsample_bytree": 0.8, "reg_lambda": 2.0,
        "reg_alpha": 0.0, "min_child_weight": 5.0, "tree_method": "hist",
        "max_bin": 256, "device": "cpu", "n_jobs": 1,
    }
    for key, value in expected_xgb.items():
        assert xgb[key] == value, (key, xgb[key], value)

    fixed = grid["primary_mechanistic"]["fixed"]
    assert fixed["rho_P"] == 0.0 and fixed["rho_ZS"] == 0.0 and fixed["rho_W"] == 0.8
    assert fixed["panel_total"] == 45
    assert fixed["n_proxy"] + fixed["n_noise"] + fixed["n_signal"] == 45
    assert grid["primary_mechanistic"]["grid"]["gamma"] == [0.0, 0.25, 0.5, 0.75, 1.0]
    assert grid["primary_mechanistic"]["grid"]["beta"] == [0.0, 0.2, 0.4, 0.6, 0.8]

    gate = decisions["study_gate"]
    assert gate["worthwhileness_threshold"] == 0.02
    assert gate["bootstrap_replicates"] == 2000
    assert "paired 95% patient-cluster bootstrap lower bound > 0" in gate["pass_requires"]
    oracle = decisions["oracle_adequacy"]
    assert "<= 0.002" in oracle["auroc"]
    assert oracle["absolute_proper_score_fallback"] == {"log_loss": 0.001, "brier": 0.0005}
    assert "Do not retune" in oracle["failure_rule"]
    assert decisions["model_failure_policy"]["cell_failure_threshold"].startswith("if invalid replicates exceed 1%")
    assert decisions["missing_values_in_figures"].startswith("remain missing")

    hard = calibration["hard_acceptance"]
    assert hard["absolute_prevalence_error_max"] == 0.005
    assert hard["absolute_each_auroc_error_max"] == 0.01
    assert hard["absolute_each_ordered_contrast_error_max"] == 0.01
    assert hard["normalized_objective_rms_max"] == 1.0
    assert calibration["stage_0_input_distribution"]["training_n"] == 2778
    assert calibration["stage_0_input_distribution"]["evaluation_n"] == 20000
    assert calibration["optimizer"]["stage_4_confirmation"]["independent_replicates"] == 200

    assert len(figures["figures"]) == 8
    assert figures["global"]["dpi_raster"] == 600
    assert figures["global"]["undefined_values"] == "display as NA or gaps, never zero"
    assert figures["global"]["no_green"] is True

    assert seeds["version"] == "1.1.0"
    assert seeds["status"] == "FINAL SEED MASTER AND INDEX FROZEN; UNUSED"
    assert seeds["final_scientific_seeds_used"] is False
    assert seeds["masters"]["calibration"] != seeds["masters"]["pilot"]
    assert seeds["masters"]["final"] != seeds["masters"]["bootstrap"]
    assert final_registry["status"] == "FROZEN; UNUSED"
    assert final_registry["scenario_count"] == 100
    assert final_registry["materialised_rows"] == 100000
    assert final_registry["final_scientific_seeds_used"] is False

    print(json.dumps({
        "status": "PASS", "protocol_version": "1.1.0", "arms": sorted(arms),
        "figures": len(figures["figures"]), "anchor_confirmation_replicates": 200,
        "final_scenarios": final_registry["scenario_count"], "final_seeds_used": False,
    }, indent=2))

if __name__ == "__main__":
    main()
