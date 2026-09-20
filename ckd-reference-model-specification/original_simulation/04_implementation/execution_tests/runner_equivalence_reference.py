import gzip
import json
import os
from pathlib import Path
import subprocess
import sys


def _run(package: Path, out: Path, workers: int, ids: list[str], extra=None, expected=0):
    cmd = [
        sys.executable, str(package / "04_implementation/run_final_simulation.py"),
        "--package", str(package), "--output-dir", str(out), "--seed-branch", "pilot",
        "--profile", "small", "--workers", str(workers), "--scenario-ids", *ids,
    ]
    if extra:
        cmd.extend(extra)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(package / "04_implementation")
    result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=240)
    assert result.returncode == expected, result.stdout + "\n" + result.stderr


def _records(out: Path):
    path = out / "replicate_results_pilot_small.jsonl.gz"
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def test_serial_parallel_equivalence(package_root: Path, tmp_path: Path):
    ids = ["primary_g0p5_b0p4", "one_missingness_baseline_dependent_MAR"]
    serial = tmp_path / "serial"
    parallel = tmp_path / "parallel"
    _run(package_root, serial, 1, ids)
    _run(package_root, parallel, 2, ids)
    assert _records(serial) == _records(parallel)


def test_interruption_resume_equivalence(package_root: Path, tmp_path: Path):
    ids = ["one_missingness_empirical_like_MCAR"]
    full = tmp_path / "full"
    resumed = tmp_path / "resumed"
    _run(package_root, full, 1, ids)
    _run(package_root, resumed, 1, ids, extra=["--stop-after-batches", "1"], expected=75)
    _run(package_root, resumed, 1, ids, extra=["--resume"])
    assert _records(full) == _records(resumed)
