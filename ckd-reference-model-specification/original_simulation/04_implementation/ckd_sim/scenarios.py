from __future__ import annotations

from dataclasses import asdict, dataclass
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml


MODULE_ORDER = [
    "primary_mechanistic",
    "proxy_sensitivity",
    "signal_contamination",
    "one_factor",
    "empirical_anchor",
]


@dataclass(frozen=True)
class ScenarioDefinition:
    module: str
    scenario_id: str
    generator: str
    decision_layer: bool
    baseline_shape: str
    lambda_value: float | None
    gamma: float | None
    beta: float
    theta_age: float
    theta_sex: float
    sex_prevalence: float
    rho_P: float
    rho_ZS: float
    rho_W: float
    panel_total: int
    n_proxy: int
    n_noise: int
    n_signal: int
    prevalence: float
    performance_training_n: int
    performance_evaluation_n: int
    study_episodes: int
    study_patients: int
    missingness: str
    missingness_target_rate: float
    missingness_mar_slope: float
    spline_n_knots: int
    factor: str
    factor_level: str
    factor_reference: bool
    anchor_version: str
    notes: str
    definition_sha256: str = ""

    def canonical_payload(self) -> dict[str, Any]:
        payload = asdict(self)
        payload.pop("definition_sha256", None)
        return payload

    def with_hash(self) -> "ScenarioDefinition":
        payload = json.dumps(self.canonical_payload(), sort_keys=True, separators=(",", ":"), allow_nan=False)
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        return ScenarioDefinition(**{**self.canonical_payload(), "definition_sha256": digest})


def round_half_up(value: float) -> int:
    return int(math.floor(float(value) + 0.5))


def panel_allocation(panel_total: int) -> tuple[int, int, int]:
    total = int(panel_total)
    if total < 2:
        raise ValueError("panel_total must allow at least one signal and one non-signal channel")
    n_signal = 1
    n_proxy = round_half_up((total - n_signal) * 10.0 / 44.0)
    n_noise = total - n_signal - n_proxy
    if n_proxy < 1 or n_noise < 0:
        raise ValueError(f"invalid panel allocation for panel_total={total}")
    return n_proxy, n_noise, n_signal


def study_patient_count(episodes: int) -> int:
    duplicates = round_half_up(int(episodes) * 11.0 / 3472.0)
    return int(episodes) - duplicates


def fmt(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.6g}".replace("-", "m").replace(".", "p")
    return str(value).replace(" ", "_")


def _base_mechanistic() -> dict[str, Any]:
    return {
        "generator": "mechanistic",
        "decision_layer": False,
        "baseline_shape": "second_Hermite",
        "lambda_value": 0.55,
        "gamma": 0.5,
        "beta": 0.4,
        "theta_age": 0.2,
        "theta_sex": 0.1,
        "sex_prevalence": 0.3482142857,
        "rho_P": 0.0,
        "rho_ZS": 0.0,
        "rho_W": 0.8,
        "panel_total": 45,
        "n_proxy": 10,
        "n_noise": 34,
        "n_signal": 1,
        "prevalence": 0.11117511520737328,
        "performance_training_n": 3472,
        "performance_evaluation_n": 20000,
        "study_episodes": 3472,
        "study_patients": 3461,
        "missingness": "none",
        "missingness_target_rate": 0.0,
        "missingness_mar_slope": 0.0,
        "spline_n_knots": 5,
        "factor": "",
        "factor_level": "",
        "factor_reference": False,
        "anchor_version": "",
        "notes": "",
    }


def _make(module: str, scenario_id: str, values: Mapping[str, Any]) -> ScenarioDefinition:
    data = dict(values)
    data["module"] = module
    data["scenario_id"] = scenario_id
    return ScenarioDefinition(**data).with_hash()


def build_scenarios(grid: Mapping[str, Any], anchor: Mapping[str, Any]) -> list[ScenarioDefinition]:
    out: list[ScenarioDefinition] = []
    base = _base_mechanistic()

    primary = grid["primary_mechanistic"]
    fixed = primary["fixed"]
    for gamma, beta in itertools.product(primary["grid"]["gamma"], primary["grid"]["beta"]):
        v = dict(base)
        v.update(
            decision_layer=True,
            baseline_shape=str(primary.get("baseline_shape", "second_Hermite")),
            lambda_value=float(fixed["lambda"]),
            gamma=float(gamma),
            beta=float(beta),
            theta_age=float(fixed["theta_age"]),
            theta_sex=float(fixed["theta_sex"]),
            rho_P=float(fixed["rho_P"]),
            rho_ZS=float(fixed["rho_ZS"]),
            rho_W=float(fixed["rho_W"]),
            n_proxy=int(fixed["n_proxy"]),
            n_noise=int(fixed["n_noise"]),
            n_signal=int(fixed["n_signal"]),
            panel_total=int(fixed["panel_total"]),
            prevalence=float(fixed["prevalence"]),
            performance_training_n=int(fixed["training_n"]),
            performance_evaluation_n=int(fixed["evaluation_n"]),
            study_episodes=int(fixed["training_n"]),
            study_patients=study_patient_count(int(fixed["training_n"])),
            missingness=str(fixed["missingness"]),
            spline_n_knots=int(fixed["spline_n_knots"]),
            notes="Primary mechanistic factorial cell; repeated-study decision layer enabled.",
        )
        out.append(_make("primary_mechanistic", f"primary_g{fmt(float(gamma))}_b{fmt(float(beta))}", v))

    for gamma, beta, rho_p in itertools.product(
        grid["proxy_sensitivity"]["gamma"],
        grid["proxy_sensitivity"]["beta"],
        grid["proxy_sensitivity"]["rho_P"],
    ):
        v = dict(base)
        v.update(gamma=float(gamma), beta=float(beta), rho_P=float(rho_p), notes="Correlated-proxy sensitivity cell; performance layer only.")
        out.append(_make("proxy_sensitivity", f"proxy_g{fmt(float(gamma))}_b{fmt(float(beta))}_rp{fmt(float(rho_p))}", v))

    sc = grid["signal_contamination_sensitivity"]
    for gamma, beta, rho_p, rho_zs in itertools.product(sc["gamma"], sc["beta"], sc["rho_P"], sc["rho_ZS"]):
        if float(rho_zs) ** 2 + float(sc["rho_W"]) ** 2 >= 1.0:
            raise ValueError("invalid signal-contamination grid cell")
        v = dict(base)
        v.update(
            gamma=float(gamma), beta=float(beta), rho_P=float(rho_p), rho_ZS=float(rho_zs), rho_W=float(sc["rho_W"]),
            notes="Signal-contamination sensitivity cell; performance layer only.",
        )
        out.append(_make("signal_contamination", f"contam_g{fmt(float(gamma))}_b{fmt(float(beta))}_rp{fmt(float(rho_p))}_rzs{fmt(float(rho_zs))}", v))

    refs: dict[str, Any] = {
        "sample_size": 3472,
        "event_prevalence": 0.11117511520737328,
        "signal_reliability_rho_W": 0.8,
        "panel_dimension": 45,
        "missingness": "none",
        "spline_n_knots": 5,
        "alternative_baseline_shapes": "second_Hermite",
    }
    for factor, levels in grid["one_factor_sensitivities"].items():
        for level in levels:
            v = dict(base)
            v.update(factor=str(factor), factor_level=str(level), factor_reference=(level == refs[factor]))
            if factor == "sample_size":
                n = int(level)
                v.update(performance_training_n=n, study_episodes=n, study_patients=study_patient_count(n))
            elif factor == "event_prevalence":
                v["prevalence"] = float(level)
            elif factor == "signal_reliability_rho_W":
                v["rho_W"] = float(level)
            elif factor == "panel_dimension":
                np_, nn_, ns_ = panel_allocation(int(level))
                v.update(panel_total=int(level), n_proxy=np_, n_noise=nn_, n_signal=ns_)
            elif factor == "missingness":
                mechanism = str(level)
                v["missingness"] = mechanism
                if mechanism == "none":
                    v.update(missingness_target_rate=0.0, missingness_mar_slope=0.0)
                elif mechanism == "empirical_like_MCAR":
                    v.update(missingness_target_rate=0.20, missingness_mar_slope=0.0)
                elif mechanism == "baseline_dependent_MAR":
                    v.update(missingness_target_rate=0.20, missingness_mar_slope=0.8)
                else:
                    raise ValueError(f"unknown missingness mechanism: {mechanism}")
            elif factor == "spline_n_knots":
                v["spline_n_knots"] = int(level)
            elif factor == "alternative_baseline_shapes":
                v["baseline_shape"] = str(level)
            else:
                raise KeyError(factor)
            v["notes"] = f"One-factor sensitivity: {factor}={level}; all other fields equal the frozen A-004 reference cell."
            out.append(_make("one_factor", f"one_{factor}_{fmt(level)}", v))

    ap = anchor["parameters"]
    av = dict(base)
    av.update(
        generator="empirical_anchor",
        decision_layer=True,
        baseline_shape="anchor_seven_band_orthogonal_basis",
        lambda_value=None,
        gamma=None,
        beta=float(ap["beta"]),
        theta_age=float(ap["theta_age"]),
        theta_sex=float(ap["theta_sex"]),
        rho_P=float(ap["rho_P"]),
        rho_ZS=float(ap["rho_ZS"]),
        rho_W=float(ap["rho_W"]),
        n_proxy=int(ap["n_proxy"]),
        n_noise=int(ap["n_noise"]),
        n_signal=1,
        panel_total=int(ap["n_proxy"] + ap["n_noise"] + 1),
        prevalence=float(anchor["confirmation_summary"]["prevalence"] if "confirmation_summary" in anchor else 0.11117511520737328),
        performance_training_n=2778,
        performance_evaluation_n=20000,
        study_episodes=3472,
        study_patients=3461,
        missingness="none",
        missingness_target_rate=0.0,
        missingness_mar_slope=0.0,
        spline_n_knots=5,
        anchor_version=str(anchor["version"]),
        notes="Accepted v1.1.0 empirical anchor; alpha and parameters reused without recalibration; repeated-study decision layer enabled.",
    )
    out.append(_make("empirical_anchor", "empirical_anchor_v1p1p0", av))

    if len(out) != 100:
        raise AssertionError(f"expected 100 scenarios, found {len(out)}")
    ids = [s.scenario_id for s in out]
    if len(ids) != len(set(ids)):
        raise AssertionError("scenario identifiers are not unique")
    return out


CSV_FIELDS = [field.name for field in ScenarioDefinition.__dataclass_fields__.values()]


def write_registry(path: Path, scenarios: Iterable[ScenarioDefinition]) -> None:
    rows = [asdict(s) for s in scenarios]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def _parse_optional_float(value: str) -> float | None:
    return None if value == "" else float(value)


def load_registry(path: Path) -> list[ScenarioDefinition]:
    out: list[ScenarioDefinition] = []
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            kwargs: dict[str, Any] = dict(row)
            kwargs["decision_layer"] = row["decision_layer"].strip().lower() == "true"
            kwargs["factor_reference"] = row["factor_reference"].strip().lower() == "true"
            for name in ["panel_total", "n_proxy", "n_noise", "n_signal", "performance_training_n", "performance_evaluation_n", "study_episodes", "study_patients", "spline_n_knots"]:
                kwargs[name] = int(row[name])
            for name in ["lambda_value", "gamma"]:
                kwargs[name] = _parse_optional_float(row[name])
            for name in ["beta", "theta_age", "theta_sex", "sex_prevalence", "rho_P", "rho_ZS", "rho_W", "prevalence", "missingness_target_rate", "missingness_mar_slope"]:
                kwargs[name] = float(row[name])
            scenario = ScenarioDefinition(**kwargs)
            expected = scenario.with_hash().definition_sha256
            if scenario.definition_sha256 != expected:
                raise ValueError(f"scenario definition hash mismatch: {scenario.scenario_id}")
            out.append(scenario)
    return out


def build_registry_from_package(package: Path) -> list[ScenarioDefinition]:
    grid = yaml.safe_load((package / "03_protocol/scenario_grid.yaml").read_text())
    anchor = json.loads((package / "05_anchor/empirical_anchor_parameters_v1.1.0.json").read_text())
    return build_scenarios(grid, anchor)
