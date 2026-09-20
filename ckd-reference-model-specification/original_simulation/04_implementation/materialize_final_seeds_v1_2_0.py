from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import os
from typing import Iterable

from ckd_sim.scenarios import load_registry
from ckd_sim.seeds import derive_seed64, seed32_from_seed64


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_manifest(package: Path, manifest_path: Path) -> None:
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected, relative = line.split(None, 1)
        path = package / relative.strip()
        if not path.is_file() or sha(path) != expected:
            raise SystemExit(f"pre-final-seed manifest failure: {relative.strip()}")


def deterministic_gzip_text(path: Path):
    raw = path.open("wb")
    gz = gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=9, mtime=0)
    text = io.TextIOWrapper(gz, encoding="utf-8", newline="")
    return raw, gz, text


def main(package: Path) -> None:
    package = package.resolve()
    manifest_path = package / "07_validation/PRE_FINAL_SEED_PROTOCOL_AND_CODE_MANIFEST_v1.2.0.sha256"
    if not manifest_path.exists():
        raise SystemExit("pre-final-seed protocol-and-code manifest is absent")
    verify_manifest(package, manifest_path)
    pytest_exit = (package / "07_validation/pytest_exit_code_v1.2.0.txt")
    control = package / "07_validation/A004_execution_control_tests_v1.2.0.json"
    smoke_exit = package / "07_validation/production_smoke_test_exit_v1.2.0.txt"
    gate_path = package / "07_validation/A004_pre_final_seed_test_gate_v1.2.0.json"
    if not pytest_exit.exists() or pytest_exit.read_text().strip() != "0":
        raise SystemExit("pytest gate has not passed")
    if not control.exists() or json.loads(control.read_text()).get("status") != "PASS":
        raise SystemExit("execution-control equivalence gate has not passed")
    if not smoke_exit.exists() or smoke_exit.read_text().strip() != "0":
        raise SystemExit("production smoke gate has not passed")
    if not gate_path.is_file():
        raise SystemExit("pre-final-seed test gate is absent")
    gate = json.loads(gate_path.read_text(encoding="utf-8"))
    if gate.get("status") != "PASS" or gate.get("final_scientific_seed_branch_used") is not False or gate.get("final_seed_index_read_during_tests") is not False:
        raise SystemExit("pre-final-seed test gate is not a clean PASS")
    results_dir = package / "08_results"
    if results_dir.exists() and any(results_dir.rglob("*")):
        raise SystemExit("final results are already present")
    outdir = package / "06_seeds"
    active_seed_files = [
        outdir / "final_seed_index_v1.2.0.csv.gz",
        outdir / "final_seed_registry_v1.2.0.json",
        outdir / "final_seed_registry_v1.2.0.json.sha256",
    ]
    if any(path.exists() for path in active_seed_files):
        raise SystemExit("an active v1.2.0 final seed branch already exists; materialisation will not overwrite it")

    anchor_path = package / "05_anchor/empirical_anchor_parameters_v1.1.0.json"
    anchor_sha = sha(anchor_path)
    expected_anchor = "e1337ca03757d1f3fe405e5c58e5c74b47b1253bfc867c78c4e419cd9e31ca97"
    if anchor_sha != expected_anchor:
        raise SystemExit("accepted anchor hash mismatch")
    manifest_sha = sha(manifest_path)
    literal = "CKD-COMPARATOR-v1.2.0-FINAL"
    digest = hashlib.sha256(f"{manifest_sha}|{anchor_sha}|{literal}".encode()).hexdigest()
    final_master = f"{literal}-{digest}"
    bootstrap_master = f"CKD-COMPARATOR-v1.2.0-BOOT-{hashlib.sha256((digest+'|BOOT').encode()).hexdigest()}"

    scenarios = load_registry(package / "03_protocol/scenario_registry_v1.2.0.csv")
    outdir.mkdir(exist_ok=True)
    index_path = outdir / "final_seed_index_v1.2.0.csv.gz"
    fields = [
        "module", "scenario_id", "scenario_definition_sha256", "replicate_id",
        "performance_train_seed64", "performance_evaluation_seed64", "study_data_seed64",
        "model_seed64", "model_seed32", "cluster_seed64", "fold_seed64", "fold_seed32",
        "bootstrap_seed64",
    ]
    raw, gz, text = deterministic_gzip_text(index_path)
    try:
        writer = csv.DictWriter(text, fieldnames=fields)
        writer.writeheader()
        for scenario in scenarios:
            for replicate_id in range(1, 1001):
                values = {}
                for component, key in [
                    ("performance_train", "performance_train_seed64"),
                    ("performance_evaluation", "performance_evaluation_seed64"),
                    ("study_data", "study_data_seed64"),
                    ("model", "model_seed64"),
                    ("cluster", "cluster_seed64"),
                    ("folds", "fold_seed64"),
                ]:
                    values[key] = derive_seed64(final_master, scenario.module, scenario.scenario_id, replicate_id, component, 0)
                values["bootstrap_seed64"] = derive_seed64(bootstrap_master, scenario.module, scenario.scenario_id, replicate_id, "bootstrap", 0)
                values["model_seed32"] = seed32_from_seed64(values["model_seed64"])
                values["fold_seed32"] = seed32_from_seed64(values["fold_seed64"])
                writer.writerow({
                    "module": scenario.module,
                    "scenario_id": scenario.scenario_id,
                    "scenario_definition_sha256": scenario.definition_sha256,
                    "replicate_id": replicate_id,
                    **values,
                })
        text.flush()
        gz.flush()
    finally:
        text.close()
        if not raw.closed:
            raw.close()
    index_sha = sha(index_path)
    registry = {
        "object_name": "Final scientific seed registry",
        "version": "1.2.0",
        "status": "FROZEN; UNUSED",
        "derivation": "first 8 bytes of SHA-256(master|namespace|scenario_id|replicate_id|component_id|replacement_index), big endian",
        "library_seed_mapping": "seed32 = seed64 mod (2^32-1); zero maps to one",
        "pre_final_seed_protocol_and_code_manifest_sha256": manifest_sha,
        "accepted_anchor_sha256": anchor_sha,
        "scenario_registry_sha256": sha(package / "03_protocol/scenario_registry_v1.2.0.csv"),
        "final_master": final_master,
        "bootstrap_master": bootstrap_master,
        "scenario_count": len(scenarios),
        "maximum_replicates_per_scenario": 1000,
        "materialised_rows": len(scenarios) * 1000,
        "seed_index_file": index_path.name,
        "seed_index_sha256": index_sha,
        "final_scientific_seeds_used": False,
        "modules": {module: sum(s.module == module for s in scenarios) for module in sorted({s.module for s in scenarios})},
        "pilot_tests_read_final_seed_index": False,
    }
    reg_path = outdir / "final_seed_registry_v1.2.0.json"
    reg_path.write_text(json.dumps(registry, indent=2, sort_keys=True) + "\n")
    (outdir / "final_seed_registry_v1.2.0.json.sha256").write_text(f"{sha(reg_path)}  {reg_path.name}\n")

    gov_path = package / "03_protocol/seed_registry.json"
    gov = json.loads(gov_path.read_text())
    gov["status"] = "V1.2.0 FINAL SEED MASTER AND INDEX FROZEN; UNUSED"
    gov["masters"]["final"] = final_master
    gov["masters"]["bootstrap"] = bootstrap_master
    gov["materialised_registry"] = {
        "path": "../06_seeds/final_seed_registry_v1.2.0.json",
        "sha256": sha(reg_path),
        "seed_index_sha256": index_sha,
    }
    gov["final_scientific_seeds_used"] = False
    gov_path.write_text(json.dumps(gov, indent=2, sort_keys=True) + "\n")
    print(json.dumps(registry, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, required=True)
    args = parser.parse_args()
    main(args.package)
