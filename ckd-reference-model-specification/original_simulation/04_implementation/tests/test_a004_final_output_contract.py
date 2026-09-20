from __future__ import annotations

import csv
from pathlib import Path

import yaml

from ckd_sim.scenarios import load_registry
from run_final_simulation import FINAL_OUTPUT_NAMES, _write_long_scenario_results, output_names


ARMS = ["L", "A0", "A1", "A2", "X0", "X1", "X2", "O"]


def _record(scenario, replicate_id: int, regret):
    metrics = {
        arm: {
            "AUROC": 0.60 + 0.001 * replicate_id,
            "AUPRC": 0.20,
            "Brier": 0.10,
            "log_loss": 0.30,
            "calibration_intercept": 0.0,
            "calibration_slope": 1.0,
            "net_benefit_0.05": 0.02,
            "net_benefit_0.1": 0.01,
            "net_benefit_0.2": 0.0,
        }
        for arm in ARMS
    }
    contrasts = {
        metric: {
            "A0-L": 0.01,
            "X0-A0": 0.0,
            "X1-X0": 0.0,
            "X2-X1": 0.02,
            "A1-A0": 0.0,
            "A2-A1": 0.01,
            "proxy_interaction": 0.0,
            "signal_interaction": 0.01,
        }
        for metric in ("AUROC", "AUPRC", "Brier", "log_loss")
    }
    interval = {"point": 0.02, "lower": 0.001, "upper": 0.04, "bootstrap_mean": 0.021, "bootstrap_sd": 0.01}
    return {
        "status": "valid",
        "module": scenario.module,
        "scenario_id": scenario.scenario_id,
        "scenario_definition_sha256": scenario.definition_sha256,
        "replicate_id": replicate_id,
        "replacement_index": 0,
        "performance": {
            "metrics": metrics,
            "contrasts": contrasts,
            "oracle_adequacy": {
                "AUROC_O-A0": 0.001,
                "log_loss_regret": regret,
                "Brier_regret": 0.02,
                "AUROC_fraction_recovered": 0.98,
                "spline_adequate": regret is not None,
            },
        },
        "decision": {
            "state": "passes_against_L_and_A0",
            "candidate_below_A0": False,
            "metric_domains_disagree": False,
            "pass_L_AUROC": True,
            "pass_A0_AUROC": True,
            "AUPRC_domain": "favourable",
            "proper_score_domain": "favourable",
            "net_benefit_domain": "indeterminate",
            "bootstrap": {"intervals": {"AUROC_X2-A0": interval}},
        },
    }


def test_final_output_names_match_frozen_contract(package_root: Path):
    contract = yaml.safe_load((package_root / "03_protocol/execution_contract.yaml").read_text())
    names = output_names("final", {"name": "production"})
    assert names == FINAL_OUTPUT_NAMES
    assert set(contract["standard_outputs"]["files"]) == set(FINAL_OUTPUT_NAMES.values())
    assert "all_prespecified_scenario_results_v1.2.0.csv" in names.values()
    assert "final_execution_validation_v1.2.0.json" in names.values()
    assert "FINAL_SEED_USE_RECEIPT_v1.2.0.json" in names.values()


def test_long_scenario_output_retains_undefined_oracle_ratio(package_root: Path, tmp_path: Path):
    scenario = load_registry(package_root / "03_protocol/scenario_registry_v1.2.0.csv")[0]
    records = [_record(scenario, 1, None), _record(scenario, 2, 0.04)]
    summaries = [{
        "module": scenario.module,
        "scenario_id": scenario.scenario_id,
        "status": "COMPLETE",
        "terminal_reason": "maximum_successful_replicates",
        "successful_replicates": 2,
        "invalid_attempts": 0,
        "invalid_attempt_fraction": 0.0,
        "maximum_run_imprecision": True,
    }]
    output = tmp_path / "all_results.csv"
    count = _write_long_scenario_results(output, [scenario], records, summaries)
    assert count > 100
    rows = list(csv.DictReader(output.open(newline="", encoding="utf-8")))
    row = next(
        item for item in rows
        if item["estimand_group"] == "oracle_diagnostic"
        and item["metric"] == "log_loss"
        and item["estimand"] == "residual_oracle_regret"
    )
    assert row["n"] == "1"
    assert row["undefined"] == "1"
    assert abs(float(row["mean"]) - 0.04) < 1e-12
    assert all(item["scenario_definition_sha256"] == scenario.definition_sha256 for item in rows)
