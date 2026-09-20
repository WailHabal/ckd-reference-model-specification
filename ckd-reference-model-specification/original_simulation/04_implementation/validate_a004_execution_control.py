from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def run_command(package: Path, output: Path, workers: int, ids: list[str], extra=None, expected=0) -> dict:
    cmd = [
        sys.executable, str(package / "04_implementation/run_final_simulation.py"),
        "--package", str(package), "--output-dir", str(output), "--seed-branch", "pilot",
        "--profile", "small", "--workers", str(workers), "--scenario-ids", *ids,
    ]
    if extra:
        cmd.extend(extra)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(package / "04_implementation")
    result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=300)
    if result.returncode != expected:
        raise RuntimeError(f"command failed ({result.returncode} != {expected})\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
    return {"command": cmd, "returncode": result.returncode, "stdout_sha256": hashlib.sha256(result.stdout.encode()).hexdigest(),
            "stderr_sha256": hashlib.sha256(result.stderr.encode()).hexdigest()}


def records(output: Path) -> list[dict]:
    path = output / "replicate_results_pilot_small.jsonl.gz"
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def canonical_sha(rows: list[dict]) -> str:
    payload = json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(payload).hexdigest()


def main(package: Path, output_json: Path, retain_dir: Path | None = None) -> None:
    base = retain_dir or Path(tempfile.mkdtemp(prefix="ckd_a004_exec_"))
    base.mkdir(parents=True, exist_ok=True)
    diagnostics = {"object_name": "A-004 execution-control equivalence tests", "version": "1.2.0", "tests": {}}
    try:
        ids = ["primary_g0p5_b0p4", "one_missingness_baseline_dependent_MAR"]
        serial = base / "serial"
        parallel = base / "parallel"
        c1 = run_command(package, serial, 1, ids)
        c2 = run_command(package, parallel, 2, ids)
        r1, r2 = records(serial), records(parallel)
        serial_parallel_pass = r1 == r2
        diagnostics["tests"]["serial_parallel_equivalence"] = {
            "pass": serial_parallel_pass, "record_count": len(r1),
            "serial_canonical_sha256": canonical_sha(r1), "parallel_canonical_sha256": canonical_sha(r2),
            "commands": [c1, c2],
        }
        if not serial_parallel_pass:
            raise RuntimeError("serial and parallel canonical records differ")

        ids = ["one_missingness_empirical_like_MCAR"]
        full = base / "full"
        resumed = base / "resumed"
        c3 = run_command(package, full, 1, ids)
        c4 = run_command(package, resumed, 1, ids, extra=["--stop-after-batches", "1"], expected=75)
        c5 = run_command(package, resumed, 1, ids, extra=["--resume"])
        rf, rr = records(full), records(resumed)
        resume_pass = rf == rr
        diagnostics["tests"]["interruption_resume_equivalence"] = {
            "pass": resume_pass, "record_count": len(rf),
            "uninterrupted_canonical_sha256": canonical_sha(rf), "resumed_canonical_sha256": canonical_sha(rr),
            "commands": [c3, c4, c5],
        }
        if not resume_pass:
            raise RuntimeError("uninterrupted and resumed canonical records differ")
        diagnostics["status"] = "PASS"
    except Exception as exc:
        diagnostics["status"] = "FAIL"
        diagnostics["exception_type"] = type(exc).__name__
        diagnostics["message"] = str(exc)
        raise
    finally:
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(diagnostics, indent=2, sort_keys=True) + "\n")
        if retain_dir is None:
            shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", type=Path, required=True)
    ap.add_argument("--output-json", type=Path, required=True)
    ap.add_argument("--retain-dir", type=Path)
    args = ap.parse_args()
    main(args.package.resolve(), args.output_json.resolve(), args.retain_dir.resolve() if args.retain_dir else None)
