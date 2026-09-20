#!/usr/bin/env python3
"""Reconstruct the terminal Quanzhou renal episode cohort from controlled raw data.

The raw patient-level archive is intentionally not included in the public/frozen
package. Run this script only inside an approved controlled environment.

By default the script writes only aggregate, non-identifying outputs. Use
--write-private-episodes only when a row-level audit file is required inside the
controlled environment; never move that file into a public repository.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

EXPECTED = {
    "episodes": 3472,
    "patients": 3461,
    "primary_events": 386,
    "band_counts": [457, 282, 375, 449, 536, 1157, 216],
    "band_events": [64, 69, 76, 69, 55, 37, 16],
}
BINS = [5, 30, 45, 60, 75, 90, 120, 250]
LABELS = ["5-<30", "30-<45", "45-<60", "60-<75", "75-<90", "90-<120", "120-<250"]
TAU = 1.96 * math.sqrt(2.0) * 0.103


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def resolve_data_dir(source: Path, temporary_root: Path) -> tuple[Path, dict[str, Any]]:
    """Return the directory containing the seven source CSV files and archive metadata."""
    if source.is_dir():
        candidates = [source, source / "Quanzhou data Jan2026"]
        for candidate in candidates:
            if (candidate / "检验.csv").exists() and (candidate / "门诊检验.csv").exists():
                return candidate, {"type": "directory", "path": str(source.resolve())}
        raise FileNotFoundError("Could not find the expected Chinese-named CSV files in the supplied directory.")

    if source.suffix.lower() != ".zip":
        raise ValueError("--source must be the controlled raw ZIP or an extracted source directory.")
    extract_dir = temporary_root / "raw_extract"
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source) as archive:
        archive.extractall(extract_dir)
    candidate = extract_dir / "Quanzhou data Jan2026"
    if not (candidate / "检验.csv").exists():
        raise FileNotFoundError("The ZIP does not contain the expected Quanzhou data directory.")
    return candidate, {
        "type": "zip",
        "file": source.name,
        "bytes": source.stat().st_size,
        "sha256": sha256_file(source),
    }


def read_renal_labs(base: Path, filename: str, source_name: str) -> pd.DataFrame:
    columns = ["LSH", "检验时间", "检验指标", "检验结果"]
    data = pd.read_csv(base / filename, encoding="gb18030", usecols=columns, low_memory=False)
    analyte = (
        data["检验指标"]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.replace(r"^\*\s*", "", regex=True)
        .str.replace(" ", "", regex=False)
    )
    keep = analyte.isin(["肾小球滤过率", "肌酐"])
    data = data.loc[keep].copy()
    data["analyte"] = analyte.loc[keep]

    if source_name == "inpatient":
        timestamp = data["检验时间"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
        data["timestamp"] = pd.to_datetime(timestamp, format="%Y%m%d%H%M%S", errors="coerce")
    else:
        data["timestamp"] = pd.to_datetime(data["检验时间"], errors="coerce")

    raw_result = data["检验结果"].astype(str).str.replace(",", "", regex=False)
    numeric = raw_result.str.extract(r"([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", expand=False)
    data["result"] = pd.to_numeric(numeric, errors="coerce")
    data["patient_id"] = data["LSH"].astype(str).str.strip()
    data["source"] = source_name
    data["source_row"] = data.index.astype(int)
    return data[["patient_id", "timestamp", "analyte", "result", "source", "source_row"]]


def reconstruct(base: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    renal = pd.concat(
        [
            read_renal_labs(base, "检验.csv", "inpatient"),
            read_renal_labs(base, "门诊检验.csv", "outpatient"),
        ],
        ignore_index=True,
    ).dropna(subset=["timestamp", "result"])

    demographics = pd.read_csv(
        base / "2型糖尿病病人.csv",
        encoding="gb18030",
        usecols=["LSH", "出生日期", "性别"],
        low_memory=False,
    )
    demographics["patient_id"] = demographics["LSH"].astype(str).str.strip()
    demographics["dob"] = pd.to_datetime(demographics["出生日期"], errors="coerce")
    demographics = demographics.drop_duplicates("patient_id")[["patient_id", "dob", "性别"]]

    egfr = renal[
        (renal["analyte"] == "肾小球滤过率")
        & (renal["result"] > 5)
        & (renal["result"] < 250)
    ].copy()
    creatinine = renal[(renal["analyte"] == "肌酐") & (renal["result"] > 0)].copy()

    index_pool = egfr.merge(demographics, on="patient_id", how="left")
    index_pool["age_years"] = (
        (index_pool["timestamp"] - index_pool["dob"]).dt.total_seconds() / (365.2425 * 86400)
    )
    index_pool = index_pool[(index_pool["age_years"] >= 18) & (index_pool["age_years"] <= 100)]

    egfr_groups = {
        patient: group.sort_values(["timestamp", "source", "source_row"])
        for patient, group in egfr.groupby("patient_id", sort=False)
    }
    history = pd.concat(
        [egfr[["patient_id", "timestamp"]], creatinine[["patient_id", "timestamp"]]],
        ignore_index=True,
    )
    history_groups = {
        patient: group.sort_values("timestamp")
        for patient, group in history.groupby("patient_id", sort=False)
    }

    records: list[pd.DataFrame] = []
    for patient, candidates in index_pool.groupby("patient_id", sort=False):
        confirmations = egfr_groups.get(patient)
        if confirmations is None:
            continue
        candidates = candidates.sort_values(["timestamp", "source", "source_row"])
        index_times = candidates["timestamp"].to_numpy(dtype="datetime64[ns]")
        confirm_times = confirmations["timestamp"].to_numpy(dtype="datetime64[ns]")

        next_positions = np.searchsorted(confirm_times, index_times, side="right")
        has_future = next_positions < len(confirm_times)
        if not has_future.any():
            continue
        candidate_positions = np.where(has_future)[0]
        confirm_positions = next_positions[has_future]
        elapsed_seconds = (
            (confirm_times[confirm_positions] - index_times[has_future])
            .astype("timedelta64[ns]")
            .astype(np.int64)
            / 1e9
        )
        within_window = (elapsed_seconds > 0) & (elapsed_seconds <= 7 * 86400)
        candidate_positions = candidate_positions[within_window]
        confirm_positions = confirm_positions[within_window]
        elapsed_seconds = elapsed_seconds[within_window]
        if len(candidate_positions) == 0:
            continue

        history_times = history_groups[patient]["timestamp"].to_numpy(dtype="datetime64[ns]")
        previous_positions = np.searchsorted(history_times, index_times[candidate_positions], side="left") - 1
        has_previous = previous_positions >= 0
        cold_start = np.ones(len(candidate_positions), dtype=bool)
        cold_start[has_previous] = (
            (index_times[candidate_positions][has_previous] - history_times[previous_positions[has_previous]])
            .astype("timedelta64[ns]")
            .astype(np.int64)
            / 1e9
        ) >= 90 * 86400
        candidate_positions = candidate_positions[cold_start]
        confirm_positions = confirm_positions[cold_start]
        elapsed_seconds = elapsed_seconds[cold_start]
        if len(candidate_positions) == 0:
            continue

        index_rows = candidates.iloc[candidate_positions].reset_index(drop=True)
        confirm_rows = confirmations.iloc[confirm_positions].reset_index(drop=True)
        ratio = confirm_rows["result"].to_numpy() / index_rows["result"].to_numpy()
        event = (np.abs(np.log(ratio)) > TAU).astype(int)
        records.append(
            pd.DataFrame(
                {
                    "patient_id": patient,
                    "index_time": index_rows["timestamp"],
                    "confirm_time": confirm_rows["timestamp"],
                    "dt_seconds": elapsed_seconds,
                    "index_egfr": index_rows["result"].to_numpy(float),
                    "confirm_egfr": confirm_rows["result"].to_numpy(float),
                    "event": event,
                    "age_years": index_rows["age_years"].to_numpy(float),
                    "sex": index_rows["性别"].astype(str).to_numpy(),
                    "index_source": index_rows["source"].astype(str).to_numpy(),
                    "confirm_source": confirm_rows["source"].astype(str).to_numpy(),
                    "index_row": index_rows["source_row"].to_numpy(int),
                    "confirm_row": confirm_rows["source_row"].to_numpy(int),
                }
            )
        )

    episodes = pd.concat(records, ignore_index=True)
    episodes["band"] = pd.cut(episodes["index_egfr"], BINS, right=False, labels=LABELS)
    band_table = episodes.groupby("band", observed=False)["event"].agg(["size", "sum"]).reindex(LABELS)
    interval_days = episodes["dt_seconds"] / 86400

    summary = {
        "episodes": int(len(episodes)),
        "patients": int(episodes["patient_id"].nunique()),
        "primary_events": int(episodes["event"].sum()),
        "prevalence": float(episodes["event"].mean()),
        "age": {
            "median": float(episodes["age_years"].median()),
            "q25": float(episodes["age_years"].quantile(0.25)),
            "q75": float(episodes["age_years"].quantile(0.75)),
            "mean": float(episodes["age_years"].mean()),
            "sd": float(episodes["age_years"].std()),
        },
        "women": {
            "n": int((episodes["sex"] == "女").sum()),
            "pct": float((episodes["sex"] == "女").mean() * 100),
        },
        "index_egfr": {
            "median": float(episodes["index_egfr"].median()),
            "q25": float(episodes["index_egfr"].quantile(0.25)),
            "q75": float(episodes["index_egfr"].quantile(0.75)),
            "mean": float(episodes["index_egfr"].mean()),
            "sd": float(episodes["index_egfr"].std()),
            "min": float(episodes["index_egfr"].min()),
            "max": float(episodes["index_egfr"].max()),
            "quantiles": {
                str(q): float(episodes["index_egfr"].quantile(q))
                for q in [0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99]
            },
        },
        "confirmation_interval_days": {
            "median": float(interval_days.median()),
            "q25": float(interval_days.quantile(0.25)),
            "q75": float(interval_days.quantile(0.75)),
            "min": float(interval_days.min()),
            "max": float(interval_days.max()),
        },
        "egfr_bands": [
            {
                "band": label,
                "episodes": int(band_table.loc[label, "size"]),
                "events": int(band_table.loc[label, "sum"]),
                "prevalence": float(band_table.loc[label, "sum"] / band_table.loc[label, "size"]),
            }
            for label in LABELS
        ],
        "rules": {
            "adult_age_years": "18 to 100 inclusive",
            "index_egfr": "5 < eGFR < 250",
            "confirming_measurement": "first valid eGFR strictly after index and within 7*24 hours",
            "cold_start": "no prior valid eGFR or positive numeric serum creatinine in the preceding 90*24 hours",
            "event_threshold_log": TAU,
            "event_ratio_lower": math.exp(-TAU),
            "event_ratio_upper": math.exp(TAU),
        },
    }
    return episodes, summary


def build_source_manifest(base: Path, source_metadata: dict[str, Any]) -> dict[str, Any]:
    members = []
    for path in sorted(base.glob("*.csv")):
        members.append({"file": path.name, "bytes": path.stat().st_size, "sha256": sha256_file(path)})
    return {"source": source_metadata, "members": members}


def assert_terminal_gate(summary: dict[str, Any]) -> None:
    failures: list[str] = []
    for key in ("episodes", "patients", "primary_events"):
        if summary[key] != EXPECTED[key]:
            failures.append(f"{key}: observed {summary[key]}, expected {EXPECTED[key]}")
    observed_counts = [entry["episodes"] for entry in summary["egfr_bands"]]
    observed_events = [entry["events"] for entry in summary["egfr_bands"]]
    if observed_counts != EXPECTED["band_counts"]:
        failures.append(f"band counts: observed {observed_counts}, expected {EXPECTED['band_counts']}")
    if observed_events != EXPECTED["band_events"]:
        failures.append(f"band events: observed {observed_events}, expected {EXPECTED['band_events']}")
    if failures:
        raise RuntimeError("Terminal reconstruction gate failed:\n- " + "\n- ".join(failures))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Controlled raw ZIP or extracted source directory.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Controlled output directory.")
    parser.add_argument(
        "--write-private-episodes",
        action="store_true",
        help="Also write patient-level reconstructed episodes. Keep this output inside the controlled environment.",
    )
    parser.add_argument(
        "--skip-terminal-gate",
        action="store_true",
        help="Write diagnostic outputs even when the frozen count/band gate is not met.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="quanzhou_reconstruct_") as tmp:
        data_dir, source_metadata = resolve_data_dir(args.source, Path(tmp))
        episodes, summary = reconstruct(data_dir)
        if not args.skip_terminal_gate:
            assert_terminal_gate(summary)
        manifest = build_source_manifest(data_dir, source_metadata)

    (args.output_dir / "terminal_episode_reconstruction_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (args.output_dir / "source_data_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    band_rows = pd.DataFrame(summary["egfr_bands"])
    band_rows.to_csv(args.output_dir / "terminal_event_counts_by_egfr_band.csv", index=False)

    if args.write_private_episodes:
        private_path = args.output_dir / "terminal_episode_reconstruction_PRIVATE.csv"
        episodes.to_csv(private_path, index=False)
        print(f"WARNING: wrote patient-level data to {private_path}; do not publish or move outside control.")

    print(json.dumps({"status": "PASS", **{key: summary[key] for key in ["episodes", "patients", "primary_events"]}}, indent=2))


if __name__ == "__main__":
    main()
