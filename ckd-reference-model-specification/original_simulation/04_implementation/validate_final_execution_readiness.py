from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from ckd_sim.scenarios import load_registry
from ckd_sim.seeds import derive_seed64, seed32_from_seed64

EXPECTED_ANCHOR_SHA = "e1337ca03757d1f3fe405e5c58e5c74b47b1253bfc867c78c4e419cd9e31ca97"
EXPECTED_MODULES = {
    "primary_mechanistic": 25,
    "proxy_sensitivity": 36,
    "signal_contamination": 16,
    "one_factor": 22,
    "empirical_anchor": 1,
}
EXPECTED_PYTESTS = 18
FINAL_CONFIRMATION = "EXECUTE_FROZEN_CKD_COMPARATOR_V1_2_0"
FINAL_OUTPUTS = {
    "FINAL_SEED_USE_RECEIPT_v1.2.0.json",
    "replicate_results_v1.2.0.jsonl.gz",
    "all_prespecified_scenario_results_v1.2.0.csv",
    "decision_probabilities_v1.2.0.csv",
    "failure_log_v1.2.0.csv",
    "final_execution_metadata_v1.2.0.json",
    "final_execution_validation_v1.2.0.json",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sha_manifest(package: Path, manifest: Path) -> dict[str, Any]:
    checked = 0
    failures: list[dict[str, str]] = []
    if not manifest.is_file():
        return {"checked_files": 0, "failures": [{"path": str(manifest), "reason": "missing_manifest"}], "pass": False}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected, relative = line.split(None, 1)
        relative = relative.strip()
        path = package / relative
        if not path.is_file():
            failures.append({"path": relative, "reason": "missing"})
            continue
        actual = sha256(path)
        checked += 1
        if actual != expected:
            failures.append({"path": relative, "reason": "hash_mismatch", "expected": expected, "actual": actual})
    return {"checked_files": checked, "failures": failures, "pass": not failures}


def verify_seed_index(package: Path, registry: dict[str, Any]) -> dict[str, Any]:
    scenario_path = package / "03_protocol/scenario_registry_v1.2.0.csv"
    scenarios = load_registry(scenario_path)
    scenario_map = {(s.module, s.scenario_id): s for s in scenarios}
    index_path = package / "06_seeds" / registry["seed_index_file"]
    if not index_path.is_file():
        return {"pass": False, "reason": "seed_index_missing", "path": str(index_path.relative_to(package))}
    if sha256(index_path) != registry["seed_index_sha256"]:
        return {"pass": False, "reason": "seed_index_hash_mismatch", "actual": sha256(index_path), "expected": registry["seed_index_sha256"]}

    row_count = 0
    duplicate_keys = 0
    bad_derivations = 0
    bad_seed32 = 0
    bad_scenario_hash = 0
    by_scenario: Counter[tuple[str, str]] = Counter()
    seen: set[tuple[str, str, int]] = set()
    minimum_seed32 = 2**32
    maximum_seed32 = 0
    component_map = {
        "performance_train_seed64": (registry["final_master"], "performance_train"),
        "performance_evaluation_seed64": (registry["final_master"], "performance_evaluation"),
        "study_data_seed64": (registry["final_master"], "study_data"),
        "model_seed64": (registry["final_master"], "model"),
        "cluster_seed64": (registry["final_master"], "cluster"),
        "fold_seed64": (registry["final_master"], "folds"),
        "bootstrap_seed64": (registry["bootstrap_master"], "bootstrap"),
    }
    with gzip.open(index_path, "rt", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            row_count += 1
            module = row["module"]
            scenario_id = row["scenario_id"]
            replicate_id = int(row["replicate_id"])
            key = (module, scenario_id, replicate_id)
            if key in seen:
                duplicate_keys += 1
            seen.add(key)
            by_scenario[(module, scenario_id)] += 1
            scenario = scenario_map.get((module, scenario_id))
            if scenario is None or row["scenario_definition_sha256"] != scenario.definition_sha256:
                bad_scenario_hash += 1
            for field, (master, component) in component_map.items():
                actual = int(row[field])
                expected = derive_seed64(master, module, scenario_id, replicate_id, component, 0)
                if actual != expected:
                    bad_derivations += 1
            for seed64_field, seed32_field in (("model_seed64", "model_seed32"), ("fold_seed64", "fold_seed32")):
                expected32 = seed32_from_seed64(int(row[seed64_field]))
                actual32 = int(row[seed32_field])
                minimum_seed32 = min(minimum_seed32, actual32)
                maximum_seed32 = max(maximum_seed32, actual32)
                if actual32 != expected32:
                    bad_seed32 += 1

    wrong_scenario_counts = {
        f"{module}/{scenario_id}": count
        for (module, scenario_id), count in sorted(by_scenario.items())
        if count != 1000
    }
    missing_scenarios = [
        f"{module}/{scenario_id}" for module, scenario_id in sorted(scenario_map)
        if (module, scenario_id) not in by_scenario
    ]
    expected_rows = len(scenarios) * 1000
    passed = all([
        row_count == expected_rows,
        duplicate_keys == 0,
        bad_derivations == 0,
        bad_seed32 == 0,
        bad_scenario_hash == 0,
        not wrong_scenario_counts,
        not missing_scenarios,
        minimum_seed32 >= 1,
        maximum_seed32 <= 2**32 - 2,
    ])
    return {
        "pass": passed,
        "seed_index_sha256": sha256(index_path),
        "rows": row_count,
        "expected_rows": expected_rows,
        "unique_keys": len(seen),
        "duplicate_keys": duplicate_keys,
        "bad_derivations": bad_derivations,
        "bad_seed32_mappings": bad_seed32,
        "bad_scenario_hashes": bad_scenario_hash,
        "wrong_scenario_counts": wrong_scenario_counts,
        "missing_scenarios": missing_scenarios,
        "minimum_seed32": minimum_seed32,
        "maximum_seed32": maximum_seed32,
    }


def no_final_results(package: Path) -> dict[str, Any]:
    results = package / "08_results"
    files = [] if not results.exists() else [str(p.relative_to(package)) for p in results.rglob("*") if p.is_file()]
    return {"pass": not files, "directory_exists": results.exists(), "files": files}


def inspect_production_smoke(package: Path) -> dict[str, Any]:
    root = package / "07_validation/production_smoke_test"
    summary_paths = list(root.rglob("scenario_summary.json"))
    summary = json.loads(summary_paths[0].read_text(encoding="utf-8")) if len(summary_paths) == 1 else {}
    record_path = root / "replicate_results_pilot_production-smoke.jsonl.gz"
    record: dict[str, Any] = {}
    record_count = 0
    if record_path.is_file():
        with gzip.open(record_path, "rt", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    record_count += 1
                    if not record:
                        record = json.loads(line)
    long_path = root / "scenario_results_pilot_production-smoke.csv"
    long_rows = 0
    estimand_groups: set[str] = set()
    if long_path.is_file():
        with long_path.open("r", newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                long_rows += 1
                estimand_groups.add(row.get("estimand_group", ""))
    validation_path = root / "execution_validation_pilot_production-smoke.json"
    validation = json.loads(validation_path.read_text(encoding="utf-8")) if validation_path.is_file() else {}
    expected_groups = {"arm_metric", "ordered_or_factorial_contrast", "oracle_diagnostic", "decision_state", "decision_flag", "decision_domain", "study_bootstrap"}
    passed = all([
        summary.get("status") == "COMPLETE",
        summary.get("successful_replicates") == 1,
        record_count == 1,
        record.get("seed_branch") == "pilot",
        record.get("performance", {}).get("training_n") == 3472,
        record.get("performance", {}).get("evaluation_n") == 20000,
        record.get("decision", {}).get("metadata", {}).get("fold_count") == 5,
        record.get("decision", {}).get("bootstrap", {}).get("replicates_requested") == 50,
        long_rows > 100,
        expected_groups.issubset(estimand_groups),
        validation.get("status") == "PASS",
    ])
    return {
        "pass": passed,
        "status": summary.get("status"),
        "successful_replicates": summary.get("successful_replicates"),
        "record_count": record_count,
        "seed_branch": record.get("seed_branch"),
        "training_n": record.get("performance", {}).get("training_n"),
        "evaluation_n": record.get("performance", {}).get("evaluation_n"),
        "folds": record.get("decision", {}).get("metadata", {}).get("fold_count"),
        "bootstrap_draws": record.get("decision", {}).get("bootstrap", {}).get("replicates_requested"),
        "long_result_rows": long_rows,
        "estimand_groups": sorted(estimand_groups),
        "pilot_validation_status": validation.get("status"),
    }


def main(package: Path, output: Path) -> int:
    package = package.resolve()
    manifest_path = package / "07_validation/PRE_FINAL_SEED_PROTOCOL_AND_CODE_MANIFEST_v1.2.0.sha256"
    pre_manifest = verify_sha_manifest(package, manifest_path)
    scenarios = load_registry(package / "03_protocol/scenario_registry_v1.2.0.csv")
    module_counts = Counter(s.module for s in scenarios)
    decision_count = sum(s.decision_layer for s in scenarios)

    anchor_path = package / "05_anchor/empirical_anchor_parameters_v1.1.0.json"
    seed_registry_path = package / "06_seeds/final_seed_registry_v1.2.0.json"
    seed_registry = json.loads(seed_registry_path.read_text(encoding="utf-8")) if seed_registry_path.is_file() else {}
    seed_index = verify_seed_index(package, seed_registry) if seed_registry else {"pass": False, "reason": "final_seed_registry_missing"}
    pytest_report = json.loads((package / "07_validation/pytest_report_v1.2.0.json").read_text(encoding="utf-8"))
    execution_control = json.loads((package / "07_validation/A004_execution_control_tests_v1.2.0.json").read_text(encoding="utf-8"))
    pre_seed_gate = json.loads((package / "07_validation/A004_pre_final_seed_test_gate_v1.2.0.json").read_text(encoding="utf-8"))
    smoke = inspect_production_smoke(package)
    runner_text = (package / "04_implementation/run_final_simulation.py").read_text(encoding="utf-8")
    model_text = (package / "03_protocol/model_definitions.yaml").read_text(encoding="utf-8")
    active_seed_governance = json.loads((package / "03_protocol/seed_registry.json").read_text(encoding="utf-8"))
    results_absent = no_final_results(package)

    runner_guard_fragments = [
        FINAL_CONFIRMATION,
        'args.profile != "production"',
        "partial final execution is prohibited",
        "--stop-after-batches is a pilot-test control and is prohibited on the final branch",
        "the final seed branch must write to the frozen package 08_results directory",
        "08_results is not empty; a new final execution requires an empty results directory",
        "pilot runs are prohibited from writing inside 08_results",
        "FINAL_SEED_USE_RECEIPT_v1.2.0.json",
        "all_prespecified_scenario_results_v1.2.0.csv",
        "final_execution_validation_v1.2.0.json",
    ]

    checks = {
        "pre_final_seed_manifest": pre_manifest,
        "scenario_registry": {
            "pass": len(scenarios) == 100 and dict(module_counts) == EXPECTED_MODULES and decision_count == 26
                    and len({s.scenario_id for s in scenarios}) == 100
                    and len({s.definition_sha256 for s in scenarios}) == 100,
            "scenario_count": len(scenarios),
            "module_counts": dict(sorted(module_counts.items())),
            "decision_layer_count": decision_count,
            "scenario_ids_unique": len({s.scenario_id for s in scenarios}) == 100,
            "definition_hashes_unique": len({s.definition_sha256 for s in scenarios}) == 100,
        },
        "accepted_anchor": {
            "pass": sha256(anchor_path) == EXPECTED_ANCHOR_SHA,
            "sha256": sha256(anchor_path),
            "expected_sha256": EXPECTED_ANCHOR_SHA,
            "recalibrated": False,
        },
        "anchor_oracle_definition_consistency": {
            "pass": "exact accepted orthogonal linear and seven-band nonlinear terms x and r" in model_text,
            "finding": "Anchor O is explicitly bound to the accepted x/r generating basis rather than an H2 surrogate.",
        },
        "pytest": {
            "pass": pytest_report.get("exitcode") == 0
                    and pytest_report.get("summary", {}).get("passed") == EXPECTED_PYTESTS
                    and pytest_report.get("summary", {}).get("total") == EXPECTED_PYTESTS,
            "passed": pytest_report.get("summary", {}).get("passed"),
            "total": pytest_report.get("summary", {}).get("total"),
            "exitcode": pytest_report.get("exitcode"),
        },
        "execution_control": {
            "pass": execution_control.get("status") == "PASS"
                    and execution_control.get("tests", {}).get("serial_parallel_equivalence", {}).get("pass") is True
                    and execution_control.get("tests", {}).get("interruption_resume_equivalence", {}).get("pass") is True,
            "status": execution_control.get("status"),
            "serial_parallel_hash": execution_control.get("tests", {}).get("serial_parallel_equivalence", {}).get("serial_canonical_sha256"),
            "interruption_resume_hash": execution_control.get("tests", {}).get("interruption_resume_equivalence", {}).get("uninterrupted_canonical_sha256"),
        },
        "production_smoke": smoke,
        "pre_seed_gate": {
            "pass": pre_seed_gate.get("status") == "PASS"
                    and pre_seed_gate.get("final_scientific_seed_branch_used") is False
                    and pre_seed_gate.get("final_seed_index_read_during_tests") is False,
            "status": pre_seed_gate.get("status"),
            "final_scientific_seed_branch_used": pre_seed_gate.get("final_scientific_seed_branch_used"),
            "final_seed_index_read_during_tests": pre_seed_gate.get("final_seed_index_read_during_tests"),
        },
        "final_seed_registry": {
            "pass": seed_registry.get("status") == "FROZEN; UNUSED"
                    and seed_registry.get("final_scientific_seeds_used") is False
                    and seed_registry.get("materialised_rows") == 100000
                    and seed_registry.get("scenario_count") == 100
                    and seed_registry.get("accepted_anchor_sha256") == EXPECTED_ANCHOR_SHA
                    and seed_registry.get("pre_final_seed_protocol_and_code_manifest_sha256") == sha256(manifest_path),
            "status": seed_registry.get("status"),
            "final_scientific_seeds_used": seed_registry.get("final_scientific_seeds_used"),
            "materialised_rows": seed_registry.get("materialised_rows"),
            "registry_sha256": sha256(seed_registry_path) if seed_registry_path.is_file() else None,
        },
        "active_seed_governance": {
            "pass": active_seed_governance.get("final_scientific_seeds_used") is False
                    and active_seed_governance.get("materialised_registry", {}).get("sha256") == (sha256(seed_registry_path) if seed_registry_path.is_file() else None)
                    and active_seed_governance.get("materialised_registry", {}).get("seed_index_sha256") == seed_registry.get("seed_index_sha256"),
            "status": active_seed_governance.get("status"),
        },
        "final_seed_index": seed_index,
        "runner_safeguards": {
            "pass": all(fragment in runner_text for fragment in runner_guard_fragments)
                    and FINAL_OUTPUTS.issubset(set(runner_text.split('"'))),
            "confirmation_literal": FINAL_CONFIRMATION,
            "required_fragments_present": {fragment: fragment in runner_text for fragment in runner_guard_fragments},
            "frozen_output_names": sorted(FINAL_OUTPUTS),
        },
        "final_results_absent": results_absent,
    }
    status = "PASS" if all(item.get("pass") is True for item in checks.values()) else "FAIL"
    report = {
        "object_name": "A-004 final execution readiness validation",
        "version": "1.2.0",
        "status": status,
        "scientific_protocol_status": "FROZEN",
        "final_seed_status": "FROZEN; UNUSED",
        "final_scientific_execution": "NOT RUN",
        "checks": checks,
        "next_authorised_operation": (
            "Execute the frozen v1.2.0 registry once, in the prescribed module order, using the final branch and exact confirmation literal."
            if status == "PASS" else "Resolve failed readiness checks before any final seed is opened."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if status == "PASS" else 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    raise SystemExit(main(arguments.package, arguments.output))
