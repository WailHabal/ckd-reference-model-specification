#!/usr/bin/env python3
"""Recompute Stage B paired intervals from sealed OOF predictions.

This audit utility never fits or refits a model. It accepts either:
  1. two or three NPZ files containing arrays ``pred``, ``y`` and ``pid``;
  2. one CSV/Parquet file with patient_id, event, pred_S, pred_B and
     optionally pred_F.

The default validation profile uses the exact AUROCs reported for the sealed
OOF arrays in the evidence amendment. A separate aggregate-result profile is
retained only to document the sub-1e-5 export differences; it is not the
default gate for NPZ inputs.

Bootstrap fractions above zero are descriptive fractions of bootstrap draws,
not posterior probabilities.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

TARGET_PROFILES = {
    "sealed_oof": {
        "S": 0.7153491113133355,
        "B": 0.7078083707467117,
        "F": 0.7245113314685409,
    },
    "terminal_aggregate": {
        "S": 0.7153474018295017,
        "B": 0.7078078590613059,
        "F": 0.7245033285758804,
    },
}
TOL = 1e-10
SEED = 20260819
R = 2000
N_ROWS = 3472
N_PATIENTS = 3461
N_EVENTS = 386


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _normalise_pid(x: np.ndarray) -> np.ndarray:
    arr = np.asarray(x)
    if arr.dtype == object:
        raise SystemExit(
            "Patient identifiers are stored as an object array. For security, this script "
            "does not enable pickle loading. Export pid as an integer or fixed-width string array."
        )
    return arr.astype(str)


def load_npz(path: Path) -> dict[str, np.ndarray]:
    with np.load(path, allow_pickle=False) as z:
        missing = {"pred", "y", "pid"} - set(z.files)
        if missing:
            raise SystemExit(f"{path}: missing arrays {sorted(missing)}")
        return {
            "pred": np.asarray(z["pred"], dtype=float),
            "y": np.asarray(z["y"], dtype=int),
            "pid": _normalise_pid(z["pid"]),
        }


def resolve(df: pd.DataFrame, names: list[str]) -> str:
    for name in names:
        if name in df.columns:
            return name
    raise SystemExit(f"Missing one of required columns: {names}")


def load_tabular(path: Path) -> dict[str, np.ndarray]:
    df = pd.read_parquet(path) if path.suffix.lower() == ".parquet" else pd.read_csv(path)
    pid = resolve(df, ["patient_id", "LSH", "group_id", "pid"])
    ycol = resolve(df, ["event", "y", "y_true"])
    scol = resolve(df, ["pred_S", "M0_spline", "spline_probability"])
    bcol = resolve(df, ["pred_B", "M1_xgb_renal", "renal_xgb_probability"])
    out = {
        "pid": df[pid].astype(str).to_numpy(),
        "y": df[ycol].to_numpy(dtype=int),
        "S": df[scol].to_numpy(dtype=float),
        "B": df[bcol].to_numpy(dtype=float),
    }
    for candidate in ["pred_F", "M2_xgb_full", "full_xgb_probability"]:
        if candidate in df.columns:
            out["F"] = df[candidate].to_numpy(dtype=float)
            break
    return out


def validate_common(y: np.ndarray, pid: np.ndarray) -> None:
    if len(y) != N_ROWS:
        raise SystemExit(f"Cohort row check failed: {len(y)} != {N_ROWS}")
    if len(np.unique(pid)) != N_PATIENTS:
        raise SystemExit(f"Patient-count check failed: {len(np.unique(pid))} != {N_PATIENTS}")
    if int(y.sum()) != N_EVENTS:
        raise SystemExit(f"Event-count check failed: {int(y.sum())} != {N_EVENTS}")
    if set(np.unique(y)) != {0, 1}:
        raise SystemExit("Outcome must be binary with both classes present.")


def validate_prediction(name: str, y: np.ndarray, pred: np.ndarray, targets: dict[str, float]) -> float:
    if len(pred) != len(y):
        raise SystemExit(f"{name}: prediction length differs from outcome length")
    if not np.all(np.isfinite(pred)):
        raise SystemExit(f"{name}: non-finite predictions")
    if np.any((pred < 0) | (pred > 1)):
        raise SystemExit(f"{name}: predictions outside [0,1]")
    auc = float(roc_auc_score(y, pred))
    if abs(auc - targets[name]) > TOL:
        raise SystemExit(
            f"{name}: AUROC gate failed. observed={auc:.16g}, "
            f"target={targets[name]:.16g}, tolerance={TOL:g}"
        )
    return auc


def metric_values(y: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    eps = np.finfo(float).eps
    p = np.clip(pred, eps, 1 - eps)
    return {
        "auroc": float(roc_auc_score(y, p)),
        "brier": float(brier_score_loss(y, p)),
        "log_loss": float(log_loss(y, p, labels=[0, 1])),
    }


def bootstrap_contrast(
    y: np.ndarray,
    pid: np.ndarray,
    pred_a: np.ndarray,
    pred_b: np.ndarray,
) -> dict[str, Any]:
    point_a = metric_values(y, pred_a)
    point_b = metric_values(y, pred_b)
    point = {m: point_a[m] - point_b[m] for m in point_a}

    unique = np.unique(pid)
    index = {g: np.flatnonzero(pid == g) for g in unique}
    rng = np.random.default_rng(SEED)
    values = {"auroc": [], "brier": [], "log_loss": []}

    for _ in range(R):
        draw = rng.choice(unique, size=len(unique), replace=True)
        ii = np.concatenate([index[g] for g in draw])
        yy = y[ii]
        if yy.min() == yy.max():
            continue
        ma = metric_values(yy, pred_a[ii])
        mb = metric_values(yy, pred_b[ii])
        for metric in values:
            values[metric].append(ma[metric] - mb[metric])

    result: dict[str, Any] = {
        "point": point,
        "n_successful": len(values["auroc"]),
        "seed": SEED,
        "replicates_requested": R,
        "metrics": {},
    }
    for metric, raw in values.items():
        arr = np.asarray(raw, dtype=float)
        result["metrics"][metric] = {
            "bootstrap_mean": float(arr.mean()),
            "ci_lower": float(np.quantile(arr, 0.025)),
            "ci_upper": float(np.quantile(arr, 0.975)),
            "bootstrap_fraction_above_zero": float(np.mean(arr > 0)),
        }
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--table", type=Path, help="Combined CSV or Parquet file")
    mode.add_argument("--spline-npz", type=Path, help="Sealed spline NPZ")
    ap.add_argument("--renal-npz", type=Path, help="Sealed renal XGBoost NPZ")
    ap.add_argument("--full-npz", type=Path, help="Optional sealed full XGBoost NPZ")
    ap.add_argument(
        "--target-profile",
        choices=sorted(TARGET_PROFILES),
        default="sealed_oof",
        help="Use sealed_oof for the retained NPZ arrays; terminal_aggregate documents the alternate export only.",
    )
    ap.add_argument("--out", type=Path, default=Path("stageB_intervals_recomputed.json"))
    args = ap.parse_args()

    source_hashes: dict[str, str] = {}
    if args.table is not None:
        data = load_tabular(args.table)
        source_hashes[str(args.table)] = sha256_file(args.table)
        y, pid = data["y"], data["pid"]
        preds = {k: data[k] for k in ["S", "B", "F"] if k in data}
    else:
        if args.renal_npz is None:
            raise SystemExit("--renal-npz is required with --spline-npz")
        s = load_npz(args.spline_npz)
        b = load_npz(args.renal_npz)
        source_hashes[str(args.spline_npz)] = sha256_file(args.spline_npz)
        source_hashes[str(args.renal_npz)] = sha256_file(args.renal_npz)
        if not np.array_equal(s["y"], b["y"]) or not np.array_equal(s["pid"], b["pid"]):
            raise SystemExit("Spline and renal NPZ y/pid arrays are not identical.")
        y, pid = s["y"], s["pid"]
        preds = {"S": s["pred"], "B": b["pred"]}
        if args.full_npz is not None:
            f = load_npz(args.full_npz)
            source_hashes[str(args.full_npz)] = sha256_file(args.full_npz)
            if not np.array_equal(s["y"], f["y"]) or not np.array_equal(s["pid"], f["pid"]):
                raise SystemExit("Spline and full NPZ y/pid arrays are not identical.")
            preds["F"] = f["pred"]

    validate_common(y, pid)
    targets = TARGET_PROFILES[args.target_profile]
    observed_auroc = {name: validate_prediction(name, y, pred, targets) for name, pred in preds.items()}

    output: dict[str, Any] = {
        "status": "recomputed from validated fixed OOF predictions; no model refitting",
        "target_profile": args.target_profile,
        "target_auroc": targets,
        "alternate_target_profile": TARGET_PROFILES[
            "terminal_aggregate" if args.target_profile == "sealed_oof" else "sealed_oof"
        ],
        "source_sha256": source_hashes,
        "cohort": {"rows": len(y), "patients": len(np.unique(pid)), "events": int(y.sum())},
        "validated_auroc": observed_auroc,
        "bootstrap": {"seed": SEED, "replicates": R, "unit": "patient cluster"},
        "contrasts": {"B-S": bootstrap_contrast(y, pid, preds["B"], preds["S"])},
        "interpretation_note": (
            "Positive Brier/log-loss contrasts mean worse probability accuracy for the first-named model. "
            "Bootstrap fractions above zero are descriptive replicate frequencies, not posterior probabilities."
        ),
    }
    if "F" in preds:
        output["contrasts"]["F-B"] = bootstrap_contrast(y, pid, preds["F"], preds["B"])

    args.out.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
