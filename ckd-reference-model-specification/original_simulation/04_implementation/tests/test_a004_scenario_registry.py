from collections import Counter
import csv
from pathlib import Path
from ckd_sim.scenarios import load_registry, panel_allocation


def test_a004_scenario_registry_complete(package_root: Path):
    rows = load_registry(package_root / "03_protocol/scenario_registry_v1.2.0.csv")
    assert len(rows) == 100
    assert Counter(r.module for r in rows) == {
        "primary_mechanistic": 25,
        "proxy_sensitivity": 36,
        "signal_contamination": 16,
        "one_factor": 22,
        "empirical_anchor": 1,
    }
    assert sum(r.decision_layer for r in rows) == 26
    assert len({r.scenario_id for r in rows}) == 100
    assert all(len(r.definition_sha256) == 64 for r in rows)
    assert panel_allocation(6) == (1, 4, 1)
    assert panel_allocation(45) == (10, 34, 1)
    assert panel_allocation(100) == (23, 76, 1)


def test_one_factor_reference_and_single_change(package_root: Path):
    rows = [r for r in load_registry(package_root / "03_protocol/scenario_registry_v1.2.0.csv") if r.module == "one_factor"]
    factors = Counter(r.factor for r in rows)
    assert factors == {
        "sample_size": 3,
        "event_prevalence": 3,
        "signal_reliability_rho_W": 3,
        "panel_dimension": 3,
        "missingness": 3,
        "spline_n_knots": 4,
        "alternative_baseline_shapes": 3,
    }
    assert sum(r.factor_reference for r in rows) == 7
