from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any, Iterable, Mapping


from ckd_sim.execution import run_replicate
from ckd_sim.scenarios import MODULE_ORDER, ScenarioDefinition, load_registry
from ckd_sim.seeds import derive_seed64, seed32_from_seed64
from ckd_sim.stopping import scenario_progress


COMPONENTS = [
    "performance_train", "performance_evaluation", "study_data", "model", "cluster", "folds", "bootstrap"
]
FINAL_CONFIRMATION = "EXECUTE_FROZEN_CKD_COMPARATOR_V1_2_0"
FINAL_RECEIPT_NAME = "FINAL_SEED_USE_RECEIPT_v1.2.0.json"
FINAL_OUTPUT_NAMES = {
    "replicates": "replicate_results_v1.2.0.jsonl.gz",
    "scenario_results": "all_prespecified_scenario_results_v1.2.0.csv",
    "decisions": "decision_probabilities_v1.2.0.csv",
    "failures": "failure_log_v1.2.0.csv",
    "metadata": "final_execution_metadata_v1.2.0.json",
    "validation": "final_execution_validation_v1.2.0.json",
    "receipt": FINAL_RECEIPT_NAME,
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def output_names(branch: str, profile: Mapping[str, Any]) -> dict[str, str]:
    if branch == "final":
        return dict(FINAL_OUTPUT_NAMES)
    suffix = f"pilot_{profile['name']}"
    return {
        "replicates": f"replicate_results_{suffix}.jsonl.gz",
        "scenario_results": f"scenario_results_{suffix}.csv",
        "decisions": f"decision_probabilities_{suffix}.csv",
        "failures": f"failure_log_{suffix}.csv",
        "metadata": f"execution_metadata_{suffix}.json",
        "validation": f"execution_validation_{suffix}.json",
    }


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def execution_identity(package: Path) -> str:
    paths = [
        package / "03_protocol/simulation_protocol.yaml",
        package / "03_protocol/model_definitions.yaml",
        package / "03_protocol/scenario_grid.yaml",
        package / "03_protocol/scenario_registry_v1.2.0.csv",
        package / "03_protocol/decision_rules.yaml",
        package / "03_protocol/execution_contract.yaml",
        package / "03_protocol/seed_registry.json",
        package / "03_protocol/figure_specifications.yaml",
        package / "02_empirical/empirical_calibration_targets_v1.0.json",
        package / "05_anchor/empirical_anchor_parameters_v1.1.0.json",
    ]
    for optional in (
        package / "07_validation/PRE_FINAL_SEED_PROTOCOL_AND_CODE_MANIFEST_v1.2.0.sha256",
        package / "06_seeds/final_seed_registry_v1.2.0.json",
    ):
        if optional.is_file():
            paths.append(optional)
    paths.extend(sorted((package / "04_implementation/ckd_sim").glob("*.py")))
    paths.append(package / "04_implementation/run_final_simulation.py")
    h = hashlib.sha256()
    for path in sorted(paths, key=lambda p: str(p.relative_to(package))):
        h.update(str(path.relative_to(package)).encode("utf-8"))
        h.update(b"\0")
        h.update(hashlib.sha256(path.read_bytes()).digest())
        h.update(b"\0")
    return h.hexdigest()


def atomic_write_json(path: Path, obj: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, sort_keys=True, allow_nan=False)
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(temp, path)


def append_jsonl(path: Path, obj: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(payload + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    lines = path.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            if index == len(lines) - 1:
                break
            raise
    return out


def profile_config(name: str, seed_branch: str) -> dict[str, Any]:
    if name == "production":
        return {
            "name": name, "seed_branch": seed_branch,
            "minimum_successful_replicates": 100, "batch_size": 50, "maximum_successful_replicates": 1000,
            "failure_gate_after_attempts": 100, "failure_fraction_threshold": 0.01,
            "maximum_replacement_indices": 3,
        }
    if name == "small":
        return {
            "name": name, "seed_branch": seed_branch,
            "minimum_successful_replicates": 2, "batch_size": 1, "maximum_successful_replicates": 2,
            "failure_gate_after_attempts": 2, "failure_fraction_threshold": 0.50,
            "maximum_replacement_indices": 1,
            "performance_training_n": 180, "performance_evaluation_n": 360,
            "study_episodes": 180, "study_patients": 179, "folds": 3,
            "bootstrap_replicates": 24, "xgboost_n_estimators": 12,
        }
    if name == "production-smoke":
        return {
            "name": name, "seed_branch": seed_branch,
            "minimum_successful_replicates": 1, "batch_size": 1, "maximum_successful_replicates": 1,
            "failure_gate_after_attempts": 1, "failure_fraction_threshold": 1.0,
            "maximum_replacement_indices": 0,
            "bootstrap_replicates": 50,
        }
    raise ValueError(name)


class SeedProvider:
    def __init__(self, package: Path, branch: str):
        self.package = package
        self.branch = branch
        self.gov = json.loads((package / "03_protocol/seed_registry.json").read_text())
        self.index: dict[tuple[str, int], dict[str, int]] = {}
        if branch == "pilot":
            self.final_master = self.gov["masters"]["pilot"]
            self.bootstrap_master = self.final_master + "|BOOT"
        elif branch == "final":
            registry_path = package / "06_seeds/final_seed_registry_v1.2.0.json"
            if not registry_path.exists():
                raise RuntimeError("v1.2.0 final seed registry has not been materialised")
            registry = json.loads(registry_path.read_text())
            if registry.get("status") != "FROZEN; UNUSED" or registry.get("final_scientific_seeds_used") is not False:
                raise RuntimeError("final seed registry is not in the frozen-unused state")
            self.final_master = registry["final_master"]
            self.bootstrap_master = registry["bootstrap_master"]
            index_path = package / "06_seeds" / registry["seed_index_file"]
            if sha256_file(index_path) != registry["seed_index_sha256"]:
                raise RuntimeError("final seed index checksum mismatch")
            with gzip.open(index_path, "rt", newline="", encoding="utf-8") as fh:
                for row in csv.DictReader(fh):
                    key = (row["scenario_id"], int(row["replicate_id"]))
                    self.index[key] = {k: int(v) for k, v in row.items() if k.endswith("seed64") or k.endswith("seed32")}
        else:
            raise ValueError(branch)

    def seeds(self, scenario: ScenarioDefinition, replicate_id: int, replacement_index: int) -> dict[str, int]:
        namespace = scenario.module
        sid = scenario.scenario_id
        seeds: dict[str, int] = {}
        for component in COMPONENTS:
            master = self.bootstrap_master if component == "bootstrap" else self.final_master
            seed64 = derive_seed64(master, namespace, sid, int(replicate_id), component, int(replacement_index))
            output_key = {
                "performance_train": "performance_train_seed64",
                "performance_evaluation": "performance_evaluation_seed64",
                "study_data": "study_data_seed64",
                "model": "model_seed64",
                "cluster": "cluster_seed64",
                "folds": "fold_seed64",
                "bootstrap": "bootstrap_seed64",
            }[component]
            seeds[output_key] = seed64
        seeds["model_seed32"] = seed32_from_seed64(seeds["model_seed64"])
        seeds["fold_seed32"] = seed32_from_seed64(seeds["fold_seed64"])
        if self.branch == "final" and replacement_index == 0:
            expected = self.index.get((sid, int(replicate_id)))
            if expected is None:
                raise RuntimeError(f"missing final seed row for {sid} replicate {replicate_id}")
            for key, value in seeds.items():
                if key in expected and int(expected[key]) != int(value):
                    raise RuntimeError(f"final seed derivation mismatch for {sid}/{replicate_id}/{key}")
        return seeds


_SEED_PROVIDER_CACHE: dict[tuple[str, str], SeedProvider] = {}


def get_seed_provider(package: Path, branch: str) -> SeedProvider:
    key = (str(package.resolve()), str(branch))
    provider = _SEED_PROVIDER_CACHE.get(key)
    if provider is None:
        provider = SeedProvider(package, branch)
        _SEED_PROVIDER_CACHE[key] = provider
    return provider


def scenario_dir(output_dir: Path, scenario: ScenarioDefinition) -> Path:
    return output_dir / "_work" / scenario.module / scenario.scenario_id


def run_scenario(package_str: str, output_str: str, scenario: ScenarioDefinition,
                 branch: str, profile: Mapping[str, Any], resume: bool,
                 stop_after_batches: int | None = None) -> dict[str, Any]:
    package = Path(package_str)
    output_dir = Path(output_str)
    work = scenario_dir(output_dir, scenario)
    work.mkdir(parents=True, exist_ok=True)
    records_path = work / "replicate_records.jsonl"
    failures_path = work / "failure_records.jsonl"
    checkpoint_path = work / "checkpoint.json"
    identity = execution_identity(package)
    provider = get_seed_provider(package, branch)

    records = read_jsonl(records_path) if resume else []
    failures = read_jsonl(failures_path) if resume else []
    if not resume:
        for path in (records_path, failures_path, checkpoint_path, work / "scenario_summary.json"):
            if path.exists():
                path.unlink()
    elif checkpoint_path.exists():
        checkpoint = json.loads(checkpoint_path.read_text())
        for key, expected in {
            "execution_identity": identity,
            "seed_branch": branch,
            "scenario_definition_sha256": scenario.definition_sha256,
        }.items():
            if checkpoint.get(key) != expected:
                raise RuntimeError(f"resume identity mismatch for {key}")

    valid_records = [r for r in records if r.get("status") == "valid"]
    attempted_pairs = {(int(r["replicate_id"]), int(r["replacement_index"])) for r in failures}
    attempted_pairs.update((int(r["replicate_id"]), int(r["replacement_index"])) for r in records)
    completed_ids = {int(r["replicate_id"]) for r in valid_records}
    next_replicate_id = 1
    while next_replicate_id in completed_ids or any(rid == next_replicate_id for rid, _ in attempted_pairs):
        # A partially failed replicate may still have untried replacement indices.
        attempted_repl = {repl for rid, repl in attempted_pairs if rid == next_replicate_id}
        if next_replicate_id not in completed_ids and len(attempted_repl) <= int(profile["maximum_replacement_indices"]):
            break
        next_replicate_id += 1

    batches_completed = 0
    terminal_reason = ""
    cell_invalid = False
    max_success = int(profile["maximum_successful_replicates"])
    batch_size = int(profile["batch_size"])
    min_success = int(profile["minimum_successful_replicates"])

    while len(valid_records) < max_success and next_replicate_id <= 1000:
        target = min(max_success, len(valid_records) + batch_size)
        while len(valid_records) < target and next_replicate_id <= 1000:
            existing_repls = {repl for rid, repl in attempted_pairs if rid == next_replicate_id}
            succeeded = next_replicate_id in completed_ids
            if succeeded:
                next_replicate_id += 1
                continue
            for replacement_index in range(0, int(profile["maximum_replacement_indices"]) + 1):
                if replacement_index in existing_repls:
                    continue
                seeds = provider.seeds(scenario, next_replicate_id, replacement_index)
                try:
                    record = run_replicate(package, scenario, next_replicate_id, replacement_index, seeds, profile)
                    append_jsonl(records_path, record)
                    records.append(record)
                    valid_records.append(record)
                    attempted_pairs.add((next_replicate_id, replacement_index))
                    completed_ids.add(next_replicate_id)
                    succeeded = True
                    break
                except Exception as exc:
                    failure = {
                        "schema_version": "1.2.0", "status": "invalid_attempt",
                        "module": scenario.module, "scenario_id": scenario.scenario_id,
                        "scenario_definition_sha256": scenario.definition_sha256,
                        "replicate_id": int(next_replicate_id), "replacement_index": int(replacement_index),
                        "seed_branch": branch, "seeds": {k: int(v) for k, v in seeds.items()},
                        "exception_type": type(exc).__name__, "message": str(exc),
                    }
                    append_jsonl(failures_path, failure)
                    failures.append(failure)
                    attempted_pairs.add((next_replicate_id, replacement_index))
            next_replicate_id += 1
            attempts = len(valid_records) + len(failures)
            if attempts >= int(profile["failure_gate_after_attempts"]):
                invalid_fraction = len(failures) / attempts
                if invalid_fraction > float(profile["failure_fraction_threshold"]):
                    cell_invalid = True
                    terminal_reason = "invalid_attempt_fraction_exceeded"
                    break
        batches_completed += 1
        progress = scenario_progress(valid_records, scenario.decision_layer)
        checkpoint = {
            "schema_version": "1.2.0", "execution_identity": identity,
            "seed_branch": branch, "profile": dict(profile),
            "module": scenario.module, "scenario_id": scenario.scenario_id,
            "scenario_definition_sha256": scenario.definition_sha256,
            "successful_replicates": len(valid_records), "invalid_attempts": len(failures),
            "next_replicate_id": next_replicate_id, "batches_completed": batches_completed,
            "progress": progress, "terminal": False,
        }
        atomic_write_json(checkpoint_path, checkpoint)
        if cell_invalid:
            break
        if stop_after_batches is not None and batches_completed >= int(stop_after_batches):
            checkpoint["terminal_reason"] = "test_interruption_after_batch"
            atomic_write_json(checkpoint_path, checkpoint)
            return {"scenario_id": scenario.scenario_id, "status": "INTERRUPTED_TEST", "checkpoint": str(checkpoint_path)}
        if len(valid_records) >= min_success and progress["all_precision_criteria_met"]:
            terminal_reason = "all_precision_criteria_met"
            break

    if not terminal_reason:
        terminal_reason = "maximum_successful_replicates" if len(valid_records) >= max_success else "seed_rows_exhausted"
    progress = scenario_progress(valid_records, scenario.decision_layer)
    attempts = len(valid_records) + len(failures)
    summary = {
        "schema_version": "1.2.0", "module": scenario.module, "scenario_id": scenario.scenario_id,
        "scenario_definition_sha256": scenario.definition_sha256,
        "status": "INVALID_CELL" if cell_invalid else "COMPLETE",
        "terminal_reason": terminal_reason,
        "seed_branch": branch, "profile": dict(profile),
        "successful_replicates": len(valid_records), "invalid_attempts": len(failures),
        "invalid_attempt_fraction": float(len(failures) / attempts) if attempts else 0.0,
        "maximum_run_imprecision": bool(not cell_invalid and not progress["all_precision_criteria_met"]),
        "progress": progress,
    }
    atomic_write_json(work / "scenario_summary.json", summary)
    checkpoint = {**summary, "execution_identity": identity, "terminal": True}
    atomic_write_json(checkpoint_path, checkpoint)
    return {"scenario_id": scenario.scenario_id, "status": summary["status"], "summary": summary}


def selected_scenarios(registry: Iterable[ScenarioDefinition], modules: set[str] | None,
                       ids: set[str] | None) -> list[ScenarioDefinition]:
    rows = [s for s in registry if (not modules or s.module in modules) and (not ids or s.scenario_id in ids)]
    order = {name: i for i, name in enumerate(MODULE_ORDER)}
    return sorted(rows, key=lambda s: (order[s.module], s.scenario_id))


def _summary(values: Iterable[Any]) -> dict[str, Any]:
    usable = []
    undefined = 0
    for value in values:
        if value is None:
            undefined += 1
            continue
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            undefined += 1
            continue
        if not math.isfinite(numeric):
            undefined += 1
            continue
        usable.append(numeric)
    n = len(usable)
    if n == 0:
        return {"n": 0, "undefined": undefined, "mean": None, "sd": None, "mcse": None, "minimum": None, "maximum": None}
    mean = sum(usable) / n
    if n > 1:
        variance = sum((value - mean) ** 2 for value in usable) / (n - 1)
        sd = math.sqrt(variance)
        mcse = sd / math.sqrt(n)
    else:
        sd = 0.0
        mcse = None
    return {
        "n": n, "undefined": undefined, "mean": mean, "sd": sd, "mcse": mcse,
        "minimum": min(usable), "maximum": max(usable),
    }


def _write_long_scenario_results(path: Path, scenarios: list[ScenarioDefinition],
                                 records: list[dict], summaries: list[dict]) -> int:
    by_scenario: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for record in records:
        by_scenario[(record["module"], record["scenario_id"])].append(record)
    summary_map = {(row["module"], row["scenario_id"]): row for row in summaries}
    fields = [
        "module", "scenario_id", "scenario_definition_sha256", "generator", "decision_layer",
        "baseline_shape", "lambda", "gamma", "beta", "rho_P", "rho_ZS", "rho_W",
        "panel_total", "n_proxy", "n_noise", "n_signal", "prevalence",
        "performance_training_n", "performance_evaluation_n", "study_episodes",
        "missingness", "spline_n_knots", "factor", "factor_level", "factor_reference", "anchor_version",
        "scenario_status", "terminal_reason", "successful_replicates", "invalid_attempts",
        "invalid_attempt_fraction", "maximum_run_imprecision",
        "estimand_group", "metric", "estimand", "orientation", "n", "undefined", "mean", "sd", "mcse",
        "minimum", "maximum", "notes",
    ]
    row_count = 0
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for scenario in scenarios:
            key = (scenario.module, scenario.scenario_id)
            scenario_records = by_scenario.get(key, [])
            scenario_summary = summary_map.get(key, {})
            common = {
                "module": scenario.module,
                "scenario_id": scenario.scenario_id,
                "scenario_definition_sha256": scenario.definition_sha256,
                "generator": scenario.generator, "decision_layer": scenario.decision_layer,
                "baseline_shape": scenario.baseline_shape, "lambda": scenario.lambda_value,
                "gamma": scenario.gamma, "beta": scenario.beta, "rho_P": scenario.rho_P,
                "rho_ZS": scenario.rho_ZS, "rho_W": scenario.rho_W,
                "panel_total": scenario.panel_total, "n_proxy": scenario.n_proxy,
                "n_noise": scenario.n_noise, "n_signal": scenario.n_signal,
                "prevalence": scenario.prevalence,
                "performance_training_n": scenario.performance_training_n,
                "performance_evaluation_n": scenario.performance_evaluation_n,
                "study_episodes": scenario.study_episodes, "missingness": scenario.missingness,
                "spline_n_knots": scenario.spline_n_knots, "factor": scenario.factor,
                "factor_level": scenario.factor_level, "factor_reference": scenario.factor_reference,
                "anchor_version": scenario.anchor_version,
                "scenario_status": scenario_summary.get("status", "NOT_RUN"),
                "terminal_reason": scenario_summary.get("terminal_reason", "not_run"),
                "successful_replicates": scenario_summary.get("successful_replicates", 0),
                "invalid_attempts": scenario_summary.get("invalid_attempts", 0),
                "invalid_attempt_fraction": scenario_summary.get("invalid_attempt_fraction", None),
                "maximum_run_imprecision": scenario_summary.get("maximum_run_imprecision", None),
            }

            def emit(group: str, metric: str, estimand: str, orientation: str,
                     values: Iterable[Any], notes: str = "") -> None:
                nonlocal row_count
                stats = _summary(values)
                writer.writerow({**common, "estimand_group": group, "metric": metric, "estimand": estimand,
                                 "orientation": orientation, **stats, "notes": notes})
                row_count += 1

            # Every arm and every stored performance metric, including calibration and net benefit.
            metric_names: set[str] = set()
            for record in scenario_records:
                for arm_values in record["performance"]["metrics"].values():
                    metric_names.update(arm_values.keys())
            for arm in ("L", "A0", "A1", "A2", "X0", "X1", "X2", "O"):
                for metric in sorted(metric_names):
                    orientation = "lower_is_better" if metric in {"Brier", "log_loss"} else (
                        "ideal_0" if metric == "calibration_intercept" else
                        "ideal_1" if metric == "calibration_slope" else "higher_is_better"
                    )
                    emit("arm_metric", metric, arm, orientation,
                         (record["performance"]["metrics"][arm].get(metric) for record in scenario_records))

            # Ordered contrasts and learner-by-information interactions for all stored contrast metrics.
            contrast_metrics: set[str] = set()
            for record in scenario_records:
                contrast_metrics.update(record["performance"].get("contrasts", {}).keys())
            for metric in sorted(contrast_metrics):
                estimands: set[str] = set()
                for record in scenario_records:
                    estimands.update(record["performance"]["contrasts"][metric].keys())
                for estimand in sorted(estimands):
                    emit("ordered_or_factorial_contrast", metric, estimand, "positive_favours_left_or_interaction",
                         (record["performance"]["contrasts"][metric].get(estimand) for record in scenario_records))

            # Oracle diagnostics, retaining undefined ratios rather than replacing them.
            oracle_fields = [
                ("AUROC", "O-A0", "AUROC_O-A0"),
                ("log_loss", "residual_oracle_regret", "log_loss_regret"),
                ("Brier", "residual_oracle_regret", "Brier_regret"),
                ("AUROC", "fraction_recovered_by_A0", "AUROC_fraction_recovered"),
            ]
            for metric, estimand, field in oracle_fields:
                emit("oracle_diagnostic", metric, estimand, "diagnostic",
                     (record["performance"]["oracle_adequacy"].get(field) for record in scenario_records))
            emit("oracle_diagnostic", "binary", "spline_adequate", "1_adequate_0_inadequate",
                 (1.0 if record["performance"]["oracle_adequacy"].get("spline_adequate") else 0.0
                  for record in scenario_records),
                 notes="Mean is the proportion of successful replicates classified spline-adequate.")

            # Decision-state indicators and gate/domain flags for the 26 decision-scope scenarios.
            if scenario.decision_layer:
                decision_fields = [
                    "candidate_below_A0", "metric_domains_disagree", "pass_L_AUROC", "pass_A0_AUROC",
                ]
                states = [
                    "candidate_below_A0", "metric_domains_disagree", "passes_against_L_and_A0",
                    "passes_against_L_only", "passes_against_neither",
                ]
                for state in states:
                    emit("decision_state", "probability", state, "probability",
                         (1.0 if record.get("decision", {}).get("state") == state else 0.0 for record in scenario_records))
                for field in decision_fields:
                    emit("decision_flag", "probability", field, "probability",
                         (1.0 if record.get("decision", {}).get(field) else 0.0 for record in scenario_records))
                domain_fields = ["AUPRC_domain", "proper_score_domain", "net_benefit_domain"]
                for domain in domain_fields:
                    for category in ("favourable", "adverse", "indeterminate"):
                        emit("decision_domain", "probability", f"{domain}:{category}", "probability",
                             (1.0 if record.get("decision", {}).get(domain) == category else 0.0
                              for record in scenario_records))
                bootstrap_estimands: set[str] = set()
                for record in scenario_records:
                    decision = record.get("decision") or {}
                    bootstrap_estimands.update((decision.get("bootstrap") or {}).get("intervals", {}).keys())
                for estimand in sorted(bootstrap_estimands):
                    for component in ("point", "lower", "upper", "bootstrap_mean", "bootstrap_sd"):
                        emit("study_bootstrap", component, estimand, "positive_favours_X2",
                             (((record.get("decision") or {}).get("bootstrap") or {}).get("intervals", {})
                              .get(estimand, {}).get(component) for record in scenario_records),
                             notes="Across-study summary of the within-study paired patient-cluster bootstrap component.")
    return row_count


def _write_final_validation(path: Path, scenarios: list[ScenarioDefinition], records: list[dict],
                            failures: list[dict], summaries: list[dict], output_dir: Path,
                            names: Mapping[str, str], identity: str) -> dict[str, Any]:
    summary_map = {(row["module"], row["scenario_id"]): row for row in summaries}
    expected_keys = {(scenario.module, scenario.scenario_id) for scenario in scenarios}
    found_keys = set(summary_map)
    module_counts = Counter(scenario.module for scenario in scenarios)
    complete = [row for row in summaries if row.get("status") == "COMPLETE"]
    invalid = [row for row in summaries if row.get("status") == "INVALID_CELL"]
    insufficient = [
        f"{row['module']}/{row['scenario_id']}:{row.get('successful_replicates', 0)}"
        for row in summaries if row.get("status") == "COMPLETE" and int(row.get("successful_replicates", 0)) < 100
    ]
    expected_hashes = {(scenario.module, scenario.scenario_id): scenario.definition_sha256 for scenario in scenarios}
    record_keys = [(record.get("module"), record.get("scenario_id"), int(record.get("replicate_id", -1))) for record in records]
    record_hash_mismatches = [
        f"{module}/{scenario_id}/{replicate_id}"
        for (module, scenario_id, replicate_id), record in zip(record_keys, records)
        if expected_hashes.get((module, scenario_id)) != record.get("scenario_definition_sha256")
    ]
    duplicate_record_keys = len(record_keys) - len(set(record_keys))
    receipt = json.loads((output_dir / names["receipt"]).read_text(encoding="utf-8")) if (output_dir / names["receipt"]).is_file() else {}
    receipt_valid = (
        receipt.get("execution_identity") == identity
        and receipt.get("final_scientific_seeds_used") is True
        and receipt.get("confirmation_literal_verified") is True
    )
    scenario_result_path = output_dir / names["scenario_results"]
    long_result_scenarios: set[tuple[str, str]] = set()
    long_result_rows = 0
    if scenario_result_path.is_file():
        with scenario_result_path.open("r", newline="", encoding="utf-8") as result_handle:
            for row in csv.DictReader(result_handle):
                long_result_rows += 1
                long_result_scenarios.add((row.get("module", ""), row.get("scenario_id", "")))
    decision_path = output_dir / names["decisions"]
    decision_rows = 0
    decision_scenarios: set[tuple[str, str]] = set()
    if decision_path.is_file():
        with decision_path.open("r", newline="", encoding="utf-8") as decision_handle:
            for row in csv.DictReader(decision_handle):
                decision_rows += 1
                decision_scenarios.add((row.get("module", ""), row.get("scenario_id", "")))
    expected_decision_keys = {(scenario.module, scenario.scenario_id) for scenario in scenarios if scenario.decision_layer}
    checks = {
        "all_100_scenarios_requested": len(scenarios) == 100,
        "module_inventory": dict(module_counts) == {
            "primary_mechanistic": 25, "proxy_sensitivity": 36, "signal_contamination": 16,
            "one_factor": 22, "empirical_anchor": 1,
        },
        "all_scenario_summaries_present": found_keys == expected_keys,
        "all_scenarios_complete": len(complete) == len(scenarios) and not invalid,
        "minimum_100_successful_replicates": not insufficient,
        "replicate_count_matches_summaries": len(records) == sum(int(row.get("successful_replicates", 0)) for row in summaries),
        "replicate_keys_unique": duplicate_record_keys == 0,
        "replicate_scenario_hashes_match": not record_hash_mismatches,
        "final_seed_receipt_present_and_bound": receipt_valid,
        "long_scenario_output_covers_all_scenarios": long_result_rows > 0 and long_result_scenarios == expected_keys,
        "decision_output_covers_all_decision_scenarios": decision_rows == len(expected_decision_keys) * 5 and decision_scenarios == expected_decision_keys,
        "standard_output_names_exact": dict(names) == FINAL_OUTPUT_NAMES,
        "standard_outputs_present": all((output_dir / names[key]).is_file()
                                        for key in ("replicates", "scenario_results", "decisions", "failures", "metadata", "receipt")),
    }
    status = "PASS" if all(checks.values()) else "FAIL"
    report = {
        "schema_version": "1.2.0", "object_name": "Final scientific execution validation",
        "status": status, "execution_identity": identity, "checks": checks,
        "scenario_count": len(scenarios), "complete_scenarios": len(complete), "invalid_scenarios": len(invalid),
        "missing_scenario_summaries": sorted(f"{m}/{s}" for m, s in expected_keys - found_keys),
        "unexpected_scenario_summaries": sorted(f"{m}/{s}" for m, s in found_keys - expected_keys),
        "scenarios_below_100_successful_replicates": insufficient,
        "replicate_records": len(records), "failure_attempt_records": len(failures),
        "duplicate_replicate_keys": duplicate_record_keys,
        "replicate_scenario_hash_mismatches": record_hash_mismatches,
        "long_scenario_result_rows": long_result_rows,
        "decision_probability_rows": decision_rows,
        "maximum_run_imprecise_scenarios": sorted(
            f"{row['module']}/{row['scenario_id']}" for row in summaries if row.get("maximum_run_imprecision")
        ),
        "invalid_cells": sorted(f"{row['module']}/{row['scenario_id']}" for row in invalid),
    }
    atomic_write_json(path, report)
    return report


def prepare_final_seed_receipt(package: Path, output_dir: Path, resume: bool) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    receipt_path = output_dir / FINAL_RECEIPT_NAME
    identity = execution_identity(package)
    registry_path = package / "06_seeds/final_seed_registry_v1.2.0.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if not resume:
            raise RuntimeError("the final seed branch has already been opened; use --resume only after an interrupted run")
        if receipt.get("status") == "EXECUTION_COMPLETE":
            raise RuntimeError("the final scientific execution is already complete; a second run is prohibited")
        if receipt.get("execution_identity") != identity:
            raise RuntimeError("final seed-use receipt execution identity does not match the current package")
        if receipt.get("final_seed_registry_sha256") != sha256_file(registry_path):
            raise RuntimeError("final seed-use receipt registry hash mismatch")
        return receipt_path
    if resume:
        raise RuntimeError("--resume was requested but no final seed-use receipt exists")
    receipt = {
        "schema_version": "1.2.0", "object_name": "Final scientific seed-use receipt",
        "status": "FINAL_SEED_BRANCH_OPENED", "opened_at_utc": utc_now(),
        "final_scientific_seeds_used": True, "execution_identity": identity,
        "final_seed_registry_file": str(registry_path.relative_to(package)),
        "final_seed_registry_sha256": sha256_file(registry_path),
        "final_seed_index_sha256": registry["seed_index_sha256"],
        "pre_final_seed_protocol_and_code_manifest_sha256": registry["pre_final_seed_protocol_and_code_manifest_sha256"],
        "scenario_registry_sha256": registry["scenario_registry_sha256"],
        "confirmation_literal_verified": True,
    }
    atomic_write_json(receipt_path, receipt)
    return receipt_path


def finalise_final_seed_receipt(receipt_path: Path, status: str, validation_status: str | None) -> None:
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    receipt["status"] = status
    receipt["last_updated_at_utc"] = utc_now()
    receipt["final_execution_validation_status"] = validation_status
    atomic_write_json(receipt_path, receipt)


def consolidate(package: Path, output_dir: Path, scenarios: list[ScenarioDefinition], profile: Mapping[str, Any],
                branch: str) -> dict[str, Any]:
    records: list[dict] = []
    failures: list[dict] = []
    summaries: list[dict] = []
    for scenario in scenarios:
        work = scenario_dir(output_dir, scenario)
        records.extend(read_jsonl(work / "replicate_records.jsonl"))
        failures.extend(read_jsonl(work / "failure_records.jsonl"))
        summary_path = work / "scenario_summary.json"
        if summary_path.exists():
            summaries.append(json.loads(summary_path.read_text()))
    records.sort(key=lambda r: (r["module"], r["scenario_id"], int(r["replicate_id"]), int(r["replacement_index"])))
    failures.sort(key=lambda r: (r["module"], r["scenario_id"], int(r["replicate_id"]), int(r["replacement_index"])))
    output_dir.mkdir(parents=True, exist_ok=True)
    names = output_names(branch, profile)
    with gzip.open(output_dir / names["replicates"], "wt", encoding="utf-8", compresslevel=9) as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")

    long_rows = _write_long_scenario_results(output_dir / names["scenario_results"], scenarios, records, summaries)

    decision_fields = ["module", "scenario_id", "state", "count", "probability", "mcse", "pass"]
    with (output_dir / names["decisions"]).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=decision_fields)
        writer.writeheader()
        for summary in sorted(summaries, key=lambda x: (x["module"], x["scenario_id"])):
            decision = summary["progress"].get("decision_probabilities")
            if not decision:
                continue
            for state, values in decision["states"].items():
                writer.writerow({"module": summary["module"], "scenario_id": summary["scenario_id"], "state": state, **values})

    failure_fields = [
        "module", "scenario_id", "replicate_id", "replacement_index", "seed_branch",
        "exception_type", "message",
    ]
    with (output_dir / names["failures"]).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=failure_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(failures)

    identity = execution_identity(package)
    metadata = {
        "schema_version": "1.2.0", "object_name": "Final scientific execution metadata" if branch == "final" else "Pilot execution metadata",
        "seed_branch": branch, "profile": dict(profile), "execution_identity": identity,
        "scenario_count": len(scenarios), "record_count": len(records), "failure_count": len(failures),
        "long_scenario_result_rows": long_rows, "scenario_ids": [scenario.scenario_id for scenario in scenarios],
        "module_counts": dict(Counter(scenario.module for scenario in scenarios)),
        "pre_final_seed_protocol_and_code_manifest_sha256": sha256_file(
            package / "07_validation/PRE_FINAL_SEED_PROTOCOL_AND_CODE_MANIFEST_v1.2.0.sha256"
        ) if (package / "07_validation/PRE_FINAL_SEED_PROTOCOL_AND_CODE_MANIFEST_v1.2.0.sha256").is_file() else None,
        "output_files": {},
    }
    for key in ("replicates", "scenario_results", "decisions", "failures"):
        path = output_dir / names[key]
        metadata["output_files"][key] = {"file": path.name, "sha256": sha256_file(path), "bytes": path.stat().st_size}
    if branch == "final":
        receipt_path = output_dir / names["receipt"]
        metadata["output_files"]["receipt"] = {
            "file": receipt_path.name, "hash_deferred_to_package_manifest": True,
            "reason": "The receipt is finalised after the execution validation status is known."
        }
    atomic_write_json(output_dir / names["metadata"], metadata)

    validation = None
    if branch == "final":
        validation = _write_final_validation(
            output_dir / names["validation"], scenarios, records, failures, summaries, output_dir, names, identity
        )
    else:
        validation = {
            "schema_version": "1.2.0", "status": "PASS" if len(summaries) == len(scenarios) else "FAIL",
            "scenario_count": len(scenarios), "scenario_summaries": len(summaries),
        }
        atomic_write_json(output_dir / names["validation"], validation)
    return {"metadata": metadata, "validation": validation, "names": names}


def main() -> int:
    parser = argparse.ArgumentParser(description="CKD comparator simulation final runner, protocol v1.2.0")
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--seed-branch", choices=["pilot", "final"], required=True)
    parser.add_argument("--confirm-final-execution")
    parser.add_argument("--profile", choices=["production", "small", "production-smoke"], default="production")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--modules", nargs="*")
    parser.add_argument("--scenario-ids", nargs="*")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--stop-after-batches", type=int)
    args = parser.parse_args()
    package = args.package.resolve()
    output_dir = (args.output_dir or (package / "08_results")).resolve()
    receipt_path: Path | None = None
    if args.seed_branch == "final":
        if args.confirm_final_execution != FINAL_CONFIRMATION:
            raise SystemExit(f"final execution requires --confirm-final-execution {FINAL_CONFIRMATION}")
        if args.profile != "production":
            raise SystemExit("the final seed branch may be used only with the production profile")
        if args.modules or args.scenario_ids:
            raise SystemExit("partial final execution is prohibited: the final branch must execute all 100 scenarios in frozen module order")
        if args.stop_after_batches is not None:
            raise SystemExit("--stop-after-batches is a pilot-test control and is prohibited on the final branch")
        frozen_results_dir = (package / "08_results").resolve()
        if output_dir != frozen_results_dir:
            raise SystemExit("the final seed branch must write to the frozen package 08_results directory")
        if output_dir.exists() and not args.resume and any(output_dir.iterdir()):
            raise SystemExit("08_results is not empty; a new final execution requires an empty results directory")
    else:
        if output_dir == (package / "08_results").resolve() or (package / "08_results").resolve() in output_dir.parents:
            raise SystemExit("pilot runs are prohibited from writing inside 08_results")
    profile = profile_config(args.profile, args.seed_branch)
    registry = load_registry(package / "03_protocol/scenario_registry_v1.2.0.csv")
    rows = selected_scenarios(registry, set(args.modules or []), set(args.scenario_ids or []))
    if not rows:
        raise SystemExit("no scenarios selected")
    if args.seed_branch == "final" and len(rows) != 100:
        raise SystemExit("the final branch requires the complete 100-scenario registry")
    if args.seed_branch == "final":
        try:
            receipt_path = prepare_final_seed_receipt(package, output_dir, args.resume)
        except RuntimeError as exc:
            raise SystemExit(str(exc)) from exc

    results = []
    # Enforce module order; parallelism is only within a module.
    try:
        for module in MODULE_ORDER:
            module_rows = [scenario for scenario in rows if scenario.module == module]
            if not module_rows:
                continue
            if args.workers <= 1:
                for scenario in module_rows:
                    results.append(run_scenario(str(package), str(output_dir), scenario, args.seed_branch, profile,
                                                args.resume, args.stop_after_batches))
            else:
                with ProcessPoolExecutor(max_workers=int(args.workers)) as pool:
                    futures = {
                        pool.submit(run_scenario, str(package), str(output_dir), scenario, args.seed_branch, profile,
                                    args.resume, args.stop_after_batches): scenario
                        for scenario in module_rows
                    }
                    for future in as_completed(futures):
                        results.append(future.result())
            if any(result["status"] == "INTERRUPTED_TEST" for result in results):
                return 75
            if any(result["status"] == "INVALID_CELL" for result in results):
                break
        consolidated = consolidate(package, output_dir, rows, profile, args.seed_branch)
        status = "PASS" if all(result["status"] == "COMPLETE" for result in results) else "FAIL"
        if args.seed_branch == "final" and consolidated["validation"]["status"] != "PASS":
            status = "FAIL"
        if receipt_path is not None:
            finalise_final_seed_receipt(
                receipt_path,
                "EXECUTION_COMPLETE" if status == "PASS" else "EXECUTION_TERMINATED_WITH_FAILURE",
                consolidated["validation"].get("status"),
            )
        print(json.dumps({"status": status, "scenarios": results, "outputs": consolidated["names"]}, indent=2))
        return 0 if status == "PASS" else 2
    except BaseException:
        if receipt_path is not None and receipt_path.exists():
            finalise_final_seed_receipt(receipt_path, "EXECUTION_INTERRUPTED_OR_EXCEPTION", None)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
